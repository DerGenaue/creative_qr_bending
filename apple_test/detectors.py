"""One interface for every detector: a picture goes in, an Answer comes out.

Every detector runs in its own process and speaks the protocol of detector.swift, so that the time
limit, the restart after a crash and the log are the same code for Apple, ZXing, OpenCV and the
stand-in. `python detectors.py serve NAME` is the process for everything that isn't Apple's.
"""
import json
import os
import random
import struct
import subprocess
import sys
import threading
import time
import zlib
from dataclasses import dataclass, field

import numpy as np

APPLE = {"apple-r1": 1, "apple-r2": 2, "apple-r3": 3, "apple-r4": 4, "apple-ci": 0}
# What an answer can hold besides text and ms. Analyses must ask for these, never for a detector's name.
CAN = {"apple-r4": {"corners", "version", "mask", "level", "codewords", "confidence", "inverted"},
       "zxing-cpp": {"corners", "version", "mask", "level", "wrong_share", "stage"},
       "zxing-java": {"corners", "stage", "version", "grid"},
       "opencv": {"corners", "stage", "version", "grid"},
       "opencv-aruco": {"corners", "stage", "version", "grid"}}
CAN["apple-r3"] = CAN["apple-r4"]
CAN["apple-r1"] = CAN["apple-r2"] = CAN["apple-r4"] - {"inverted"}  # a guess; the run finds out
CAN["apple-ci"] = {"corners"}
CAN["fake"] = CAN["zxing-cpp"]


@dataclass
class Answer:
    """error: None, or why there is NO answer. That is never the same as "not read"."""
    text: str | None = None
    error: str | None = None
    ms: float = 0
    more: dict = field(default_factory=dict)  # the keys named in CAN; corners in pixels, origin top left

    def read(self, text):
        return None if self.error else self.text == text


def png(picture):
    """Lossless and uncompressed: a few ms instead of the 50 to 200 ms of cv2.imencode."""
    high, wide = picture.shape[:2]
    colour = picture.ndim == 3
    raw = picture[..., ::-1] if colour else picture
    rows = np.zeros((high, 1 + wide * (3 if colour else 1)), np.uint8)
    rows[:, 1:] = raw.reshape(high, -1)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2 if colour else 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows.tobytes(), 0)) + chunk(b"IEND", b""))


class Detector:
    """One process. Not for several threads at once: use one Detector per thread."""

    def __init__(self, name, command=None, limit=10, first_limit=60, errors=None):
        self.name, self.limit, self.first_limit, self.errors = name, limit, first_limit, errors
        self.command = command or [sys.executable, os.path.abspath(__file__), "serve", name]
        self.process, self.hello, self.restarts, self.number = None, None, 0, 0

    def _start(self):
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.errors or subprocess.DEVNULL)
        self.warm = False
        self.hello = self._within(self.first_limit, lambda: self._line(-1))

    def _line(self, number):
        for line in self.process.stdout:  # Apple's libraries may print something too: only "@" lines count
            if line.startswith(b"@"):
                answer = json.loads(line[1:])
                if answer["id"] == number:
                    return answer
        raise EOFError

    def _within(self, seconds, work):
        """A timer kills the process, which ends the blocking read. Works on Windows and the Mac."""
        late = threading.Event()
        timer = threading.Timer(seconds, lambda p=self.process: (late.set(), p.kill()))
        timer.start()
        try:
            return work()
        except (EOFError, OSError, ValueError):
            code = self.process.wait()
            raise RuntimeError(f"no answer within {seconds} s" if late.is_set() else f"crashed ({code})") from None
        finally:
            timer.cancel()

    def ask(self, picture, seconds_left=1e9):
        data = png(picture)
        for attempt in range(2):  # a picture that kills it twice is the picture's fault
            start = time.perf_counter()
            try:
                if not self.process or self.process.poll() is not None:
                    self.restarts += self.process is not None
                    self._start()
                self.number += 1
                head = struct.pack("<III", self.number, APPLE.get(self.name, 0), len(data))
                limit = max(1, min(self.limit if self.warm else self.first_limit, seconds_left))

                def trip():
                    self.process.stdin.write(head + data)
                    self.process.stdin.flush()
                    return self._line(self.number)
                got = self._within(limit, trip)
                self.warm = True
                break
            except RuntimeError as problem:
                error = str(problem)
        else:
            return Answer(error=error, ms=(time.perf_counter() - start) * 1e3)
        codes = got.get("codes") or []
        first = next((c for c in codes if c.get("text")), codes[0] if codes else {})
        high, wide = picture.shape[:2]
        if "pixel_corners" in first:
            first["corners"] = [[x, high - y] for x, y in first.pop("pixel_corners")]
        elif self.name in APPLE and "corners" in first:  # 0 to 1 from the bottom left
            first["corners"] = [[round(x * wide, 2), round((1 - y) * high, 2)] for x, y in first["corners"]]
        more = {k: v for k, v in first.items() if k != "text"}
        if len(codes) > 1:
            more["found"] = len(codes)
        if attempt:
            more["second_try"] = True
        return Answer(first.get("text") or None, got.get("error"), got.get("ms", 0), more)

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(3)
            except subprocess.TimeoutExpired:
                self.process.kill()


class ScanSwift(Detector):
    """Plan B, the contributor's scan.swift, known to compile: says only yes or no, through a file."""

    def __init__(self, name, binary, folder, expected, **more):
        engine = "coreimage" if name == "apple-ci" else name.replace("apple-r", "vision_r")
        super().__init__(name, [binary, engine], **more)
        self.expected, self.path = expected, os.path.join(folder, f"ask{id(self)}.png")

    def _start(self):
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.errors or subprocess.DEVNULL)
        self.process.stdout.readline()

    def ask(self, picture, seconds_left=1e9):
        with open(self.path, "wb") as file:
            file.write(png(picture))
        if not self.process or self.process.poll() is not None:
            self._start()

        def trip():
            self.process.stdin.write(f"{self.path}\t{self.expected}\n".encode())
            self.process.stdin.flush()
            line = self.process.stdout.readline().decode().rstrip("\r\n").split("\t")
            if len(line) < 2:
                raise EOFError
            return line[1]
        start = time.perf_counter()
        try:
            said = self._within(max(1, min(self.first_limit, seconds_left)), trip)
        except RuntimeError as problem:
            return Answer(error=str(problem))
        ms = (time.perf_counter() - start) * 1e3
        return Answer(self.expected if said == "1" else None, None if said in ("0", "1") else said, ms)


# ---- the processes for the known libraries -------------------------------------------------------

def zxing_cpp():
    import zxingcpp

    def look(picture):
        out = []
        for code in zxingcpp.read_barcodes(picture, formats=zxingcpp.BarcodeFormat.QRCode, return_errors=True):
            p, extra = code.position, code.extra
            out.append({"text": code.text if code.valid else None, "stage": "read" if code.valid else str(code.error),
                        "corners": [[q.x, q.y] for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)],
                        "version": int(extra["Version"]) if extra.get("Version", "").isdigit() else None, "mask": extra.get("DataMask"),
                        "level": extra.get("ECLevel"),
                        "wrong_share": None if "UEC" not in extra else round(1 - extra["UEC"], 3)})
        return out
    return look, zxingcpp.__version__ if hasattr(zxingcpp, "__version__") else "?"


def zxing_java():
    import cv2
    from creative_qr_bending.zxing import Reader
    reader = Reader().__enter__()

    def look(picture):
        grey = picture if picture.ndim == 2 else cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
        texts = [text for kind, text in reader.read(grey, inverted=True) if kind == "QR_CODE"]
        stage, _, grid, marks = reader.detect_marks(grey)
        code = {"text": texts[0] if texts else None, "stage": "read" if texts else stage}
        if grid is not None:  # corners: marker centres here, not the edge of the code
            code |= {"version": (len(grid) - 17) // 4, "corners": marks.tolist(),
                     "grid": np.packbits(grid).tobytes().hex()}
        return [code] if texts or stage != "corners" else []
    return look, "3.5.3"


def opencv(kind):
    import cv2
    reader = getattr(cv2, kind)()

    def look(picture):
        text, corners, grid = reader.detectAndDecode(picture)
        if corners is None:
            return []
        code = {"text": text or None, "stage": "read" if text else "corners", "corners": corners.reshape(-1, 2).tolist()}
        if grid is not None and grid.size:
            code |= {"version": (len(grid) - 17) // 4, "grid": np.packbits(grid < 128).tobytes().hex()}
        return [code]
    return look, cv2.__version__


def fake():
    """zxing-cpp with known, artificial limits (FAKE = JSON), and with the accidents a Mac could have."""
    import cv2
    want = {"contrast": 0, "blur": 0, "calm": 0, "flip": 0, "crash": 0, "hang": 0, "error": 0, "wait": 0,
            **json.loads(os.environ.get("FAKE", "{}"))}
    inner, _ = zxing_cpp()

    def look(picture):
        dice = random.random()
        if dice < want["crash"]:
            os._exit(3)
        if dice < want["crash"] + want["hang"]:
            time.sleep(3600)
        if dice < want["crash"] + want["hang"] + want["error"]:
            raise ValueError("artificial error")
        time.sleep(want["wait"])
        grey = picture if picture.ndim == 2 else cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
        if want["blur"]:
            grey = cv2.GaussianBlur(grey, (0, 0), want["blur"])
        if np.ptp(np.percentile(grey, [5, 95])) < want["contrast"]:
            return []
        return [] if random.random() < want["flip"] else inner(grey)
    return look, json.dumps(want)


SERVE = {"zxing-cpp": zxing_cpp, "zxing-java": zxing_java, "opencv": lambda: opencv("QRCodeDetector"),
         "opencv-aruco": lambda: opencv("QRCodeDetectorAruco"), "fake": fake}


def serve(name):
    import cv2
    cv2.setNumThreads(1)
    look, version = SERVE[name]()
    source, out = sys.stdin.buffer, sys.stdout.buffer

    def send(answer):
        out.write(b"@" + json.dumps(answer).encode() + b"\n")
        out.flush()
    send({"id": -1, "version": version})
    while len(head := source.read(12)) == 12:
        number, _, size = struct.unpack("<III", head)
        picture = cv2.imdecode(np.frombuffer(source.read(size), np.uint8), cv2.IMREAD_UNCHANGED)
        start = time.perf_counter()
        try:
            answer = {"codes": look(picture)}
        except Exception as problem:  # the same for every detector: an error is an answer of its own kind
            answer = {"error": f"{type(problem).__name__}: {problem}"[:300]}
        send({"id": number, "ms": round((time.perf_counter() - start) * 1e3, 2), **answer})


if __name__ == "__main__":
    serve(sys.argv[2])
