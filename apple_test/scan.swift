// Asks Apple's QR detectors to read pictures. Paths come in on stdin, one per line; for each one
// a line goes out: path, then 1/0 per detector (1 = exactly the expected text, given after a tab).
// With detector names as arguments only those are asked, and an error is printed in place of the
// 1/0 instead of ending the run.
import CoreImage
import Foundation
import Vision

let only = CommandLine.arguments.dropFirst()
func asked(_ name: String) -> Bool { only.isEmpty || only.contains(name) }
let revisions = [1, 2, 3, 4].filter { asked("vision_r\($0)") }
print((["path"] + revisions.map { "vision_r\($0)" } + (asked("coreimage") ? ["coreimage"] : [])).joined(separator: "\t"))
let detector = CIDetector(ofType: CIDetectorTypeQRCode, context: nil,
                          options: [CIDetectorAccuracy: CIDetectorAccuracyHigh])
while let line = readLine() {
    let part = line.components(separatedBy: "\t")
    autoreleasepool {
        guard let image = CIImage(contentsOf: URL(fileURLWithPath: part[0])) else {
            FileHandle.standardError.write("cannot open \(part[0])\n".data(using: .utf8)!)
            exit(1)
        }
        var out = [part[0]]
        for revision in revisions {
            let request = VNDetectBarcodesRequest()
            request.revision = revision
            request.symbologies = [.qr]
            do { try VNImageRequestHandler(ciImage: image).perform([request]) } catch {
                if !only.isEmpty {
                    out.append("\(error)".components(separatedBy: .whitespacesAndNewlines).joined(separator: " "))
                    continue
                }
                FileHandle.standardError.write("Vision \(revision): \(error)\n".data(using: .utf8)!)
                exit(1)
            }
            out.append((request.results ?? []).contains { $0.payloadStringValue == part[1] } ? "1" : "0")
        }
        if asked("coreimage") {
            let found = detector!.features(in: image).contains { ($0 as? CIQRCodeFeature)?.messageString == part[1] }
            out.append(found ? "1" : "0")
        }
        print(out.joined(separator: "\t"))
        fflush(nil)  // so the answers so far survive a crash
    }
}
