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
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # for creative_qr_bending
APPLE = {"apple-r1": 1, "apple-r2": 2, "apple-r3": 3, "apple-r4": 4, "apple-ci": 0}


@dataclass
class Answer:
    """error: None, or why there is NO answer. That is never the same as "not read"."""
    error: str | None = None
    ms: float = 0
    codes: list = field(default_factory=list)  # one dict per code: text, and what this detector tells; corners in pixels


def png(picture):
    """Lossless and uncompressed: a few ms instead of the 50 to 200 ms of cv2.imencode."""
    import cv2
    high, wide = picture.shape[:2]
    colour = picture.ndim == 3
    raw = cv2.cvtColor(picture, cv2.COLOR_BGR2RGB) if colour else picture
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
        for line in self.process.stdout:  # a library may print something too, even in front of an answer
            _, mark, text = line.partition(b'@{')
            try:
                answer = json.loads(b"{" + text) if mark else {}
            except ValueError:
                continue  # a spoiled line: the time limit ends the wait
            if answer.get("id") == number:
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

    def ask(self, data, size, seconds_left=1e9):
        """data: the picture as PNG, see png(). size: (width, height)."""
        start, (wide, high) = time.perf_counter(), size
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
        except RuntimeError as problem:
            return Answer(str(problem), (time.perf_counter() - start) * 1e3)
        codes = got.get("codes") or []
        for code in codes:
            if "pixel_corners" in code:
                code["corners"] = [[x, high - y] for x, y in code.pop("pixel_corners")]
            elif self.name in APPLE and "corners" in code:  # 0 to 1 from the bottom left
                code["corners"] = [[round(x * wide, 2), round((1 - y) * high, 2)] for x, y in code["corners"]]
        return Answer(got.get("error"), got.get("ms", 0), codes)

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(3)
            except subprocess.TimeoutExpired:
                self.process.kill()


# ---- the processes for the known libraries -------------------------------------------------------

def zxing_cpp():
    import zxingcpp

    def look(picture):
        out = []
        for code in zxingcpp.read_barcodes(picture, formats=zxingcpp.BarcodeFormat.QRCode, return_errors=True):
            p = code.position
            extra = code.extra or {}  # None for a code that is found but can't be decoded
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
    """Another decoder with artificial limits (FAKE = JSON), with the speed and the accidents of a Mac."""
    import cv2
    want = {"contrast": 0, "blur": 0, "flip": 0, "crash": 0, "hang": 0, "error": 0, "wait": 0, "like": "zxing-cpp",
            **json.loads(os.environ.get("FAKE", "{}"))}
    inner, _ = SERVE[want["like"]]()

    def look(picture):
        dice, until = random.random(), time.perf_counter() + want["wait"]
        if dice < want["crash"]:
            os._exit(3)
        if dice < want["crash"] + want["hang"]:
            time.sleep(3600)
        if dice < want["crash"] + want["hang"] + want["error"]:
            raise ValueError("artificial error")
        grey = picture if picture.ndim == 2 else cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
        if want["blur"]:
            grey = cv2.GaussianBlur(grey, (0, 0), want["blur"])
        if np.ptp(np.percentile(grey, [5, 95])) < want["contrast"]:
            codes = []
        else:
            codes = [] if random.random() < want["flip"] else inner(grey)
        time.sleep(max(0, until - time.perf_counter()))
        return codes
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
