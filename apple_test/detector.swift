// Asks Apple's QR detectors about pictures until stdin closes.
// In: three little-endian UInt32 (request number, engine, byte count), then that many bytes of PNG.
//     Engine 1 to 4 = Vision revision, 0 = Core Image CIDetector.
// Out: "@" and one line of JSON per request, after a first line that describes this Mac.
// Build with -D RICH for everything beyond text and corners; without it if that doesn't compile.
import CoreImage
import Foundation
import Vision
#if RICH
import CoreML
#endif

// Answers go to the real stdout; whatever Apple's libraries print goes to stderr instead and can't spoil them.
let answers = FileHandle(fileDescriptor: dup(1))
_ = dup2(2, 1)

func receive(_ count: Int) -> Data? {
    var bytes = [UInt8](repeating: 0, count: count)
    var got = 0
    while got < count {
        let start = got
        let n = bytes.withUnsafeMutableBytes { read(0, $0.baseAddress! + start, count - start) }
        if n <= 0 { return nil }
        got += n
    }
    return Data(bytes)
}

func send(_ answer: [String: Any]) {
    // the first check matters: for values that can't be JSON, Apple's version crashes instead of throwing
    guard JSONSerialization.isValidJSONObject(answer), let json = try? JSONSerialization.data(withJSONObject: answer) else {
        let id = answer["id"] as? Int ?? -1
        answers.write("@{\"id\":\(id),\"error\":\"answer is not JSON\"}\n".data(using: .utf8)!)
        return
    }
    answers.write("@".data(using: .utf8)! + json + "\n".data(using: .utf8)!)
}

func number(_ header: [UInt8], _ at: Int) -> Int {
    Int(header[at]) | Int(header[at + 1]) << 8 | Int(header[at + 2]) << 16 | Int(header[at + 3]) << 24
}

func corners(_ points: [CGPoint]) -> [[Double]] {
    points.map { p in [p.x.isFinite ? Double(p.x) : -1, p.y.isFinite ? Double(p.y) : -1] }
}

func describe(_ code: VNBarcodeObservation) -> [String: Any] {
    var out: [String: Any] = ["corners": corners([code.topLeft, code.topRight, code.bottomRight, code.bottomLeft])]
    if let text = code.payloadStringValue { out["text"] = text }
    #if RICH
    out["confidence"] = Double(code.confidence)
    out["inverted"] = code.isColorInverted
    if let data = code.payloadData { out["payload"] = data.base64EncodedString() }
    if let qr = code.barcodeDescriptor as? CIQRCodeDescriptor {
        out["version"] = qr.symbolVersion
        out["mask"] = Int(qr.maskPattern)
        out["level"] = Int(qr.errorCorrectionLevel.rawValue)
        out["codewords"] = qr.errorCorrectedPayload.base64EncodedString()
    }
    #endif
    return out
}

let forced = CommandLine.arguments.dropFirst().first ?? ""  // "cpu" or "gpu": only use that
var hello: [String: Any] = ["id": -1, "revisions": Array(VNDetectBarcodesRequest.supportedRevisions),
                            "default": VNDetectBarcodesRequest.defaultRevision,
                            "os": ProcessInfo.processInfo.operatingSystemVersionString]
#if RICH
hello["rich"] = true
var devices: [String: [String]] = [:]
for revision in VNDetectBarcodesRequest.supportedRevisions {
    let request = VNDetectBarcodesRequest()
    request.revision = revision
    do {
        devices["\(revision)"] = try request.supportedComputeStageDevices.map { "\($0.key.rawValue): \($0.value)" }
    } catch { devices["\(revision)"] = ["\(error)"] }
}
hello["devices"] = devices
#endif
send(hello)

let classic = CIDetector(ofType: CIDetectorTypeQRCode, context: nil, options: [CIDetectorAccuracy: CIDetectorAccuracyHigh])

struct Problem: Error, CustomStringConvertible { let description: String }

func look(_ image: CIImage, _ engine: Int) throws -> [[String: Any]] {
    if engine == 0 {
        let found = (classic?.features(in: image) ?? []).compactMap { $0 as? CIQRCodeFeature }
        return found.map { code in
            var out: [String: Any] = ["pixel_corners": corners([code.topLeft, code.topRight, code.bottomRight, code.bottomLeft])]
            if let text = code.messageString { out["text"] = text }
            return out
        }
    }
    // an unknown revision would crash instead of throwing
    guard VNDetectBarcodesRequest.supportedRevisions.contains(engine) else { throw Problem(description: "revision \(engine) doesn't exist here") }
    let request = VNDetectBarcodesRequest()
    request.revision = engine
    request.symbologies = [.qr]
    #if RICH
    if !forced.isEmpty {
        var chosen = false
        for device in try request.supportedComputeStageDevices[.main] ?? [] {
            switch device {
            case .cpu: if forced == "cpu" { request.setComputeDevice(device, for: .main); chosen = true }
            case .gpu: if forced == "gpu" { request.setComputeDevice(device, for: .main); chosen = true }
            default: break
            }
        }
        if !chosen { throw Problem(description: "no \(forced) offered") }
    }
    #endif
    try VNImageRequestHandler(ciImage: image, options: [:]).perform([request])
    return (request.results ?? []).map(describe)
}

while let header = receive(12).map({ [UInt8]($0) }), let png = receive(number(header, 8)) {
    autoreleasepool {
        var answer: [String: Any] = ["id": number(header, 0)]
        let start = DispatchTime.now().uptimeNanoseconds
        if let image = CIImage(data: png) {
            do { answer["codes"] = try look(image, number(header, 4)) } catch { answer["error"] = "\(error)" }
        } else {
            answer["error"] = "cannot open the picture"
        }
        answer["ms"] = Double(DispatchTime.now().uptimeNanoseconds - start) / 1e6
        send(answer)
    }
}
