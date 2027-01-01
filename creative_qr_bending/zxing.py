"""ZXing (Java), the reader inside many Android scanner apps. Optional.

`python -m creative_qr_bending.zxing` downloads it once from Maven Central, checks it and compiles our small
helper. A Java development kit (javac, version 11 or later) must be installed.
"""
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

URL = "https://repo1.maven.org/maven2/com/google/zxing/core/3.5.3/core-3.5.3.jar"
SHA256 = "8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82"
SOURCE = Path(__file__).parent / "java" / "Bench.java"
MAIN = "com.google.zxing.qrcode.detector.Bench"


def _folder():
    root = os.environ.get("CREATIVE_QR_BENDING_CACHE") or os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(root) / "creative_qr_bending"


def _jar():
    return _folder() / URL.rsplit("/", 1)[-1]


def _classes():
    return _folder() / ("classes-" + hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12])


def _jar_is_good():
    return _jar().exists() and hashlib.sha256(_jar().read_bytes()).hexdigest() == SHA256


def one_line(text):
    """The text as our helper answers it: every line break or tab is a space."""
    return re.sub(r"\s", " ", text, flags=re.ASCII)


def missing():
    """What keeps the ZXing checks from running, or None if everything is in place."""
    if not shutil.which("java"):
        return "Java is not installed"
    if not _jar_is_good() or not _classes().exists():
        return "ZXing is not set up (run: python -m creative_qr_bending.zxing)"
    return None


def setup():
    """Download, verify and compile."""
    if not shutil.which("java") or not shutil.which("javac"):
        raise SystemExit("A Java development kit is needed (java and javac)")
    _folder().mkdir(parents=True, exist_ok=True)
    if not _jar_is_good():  # missing or broken
        try:
            with urllib.request.urlopen(URL, timeout=60) as answer:
                data = answer.read()
        except OSError as problem:
            raise SystemExit(f"Could not download ZXing ({problem}). Try again later, or save\n"
                             f"  {URL}\nas\n  {_jar()}\nand run this again.")
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise SystemExit("the downloaded file has the wrong checksum, nothing was installed")
        _jar().write_bytes(data)
    with tempfile.TemporaryDirectory(dir=_folder()) as new:  # so that a failure leaves nothing behind
        subprocess.run(["javac", "--release", "11", "-cp", str(_jar()), "-d", f"{new}/classes",
                        str(SOURCE)], check=True)
        shutil.rmtree(_classes(), ignore_errors=True)
        os.replace(f"{new}/classes", _classes())


class Reader:
    """A running ZXing process. Use it in a `with` block."""

    def __enter__(self):
        path = os.pathsep.join([str(_jar()), str(_classes())])
        self._process = subprocess.Popen(
            ["java", "-Xmx500m", "-XX:+UseSerialGC", "-cp", path, MAIN],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return self

    def __exit__(self, *_):
        self._process.stdin.close()
        self._process.wait()

    def _ask(self, grey, flags):
        height, width = grey.shape
        self._process.stdin.write(struct.pack(">iii", width, height, flags) + grey.tobytes())
        self._process.stdin.flush()
        answer = self._process.stdout.readline().decode()
        if not answer:
            raise RuntimeError("ZXing stopped unexpectedly")
        return answer.rstrip("\r\n").split("\x01")

    def read(self, grey, inverted=False):
        """Everything found: a list of (format, text)."""
        answers = self._ask(grey, 3 if inverted else 1)[:2]
        return [tuple(a.split(" ", 1)) for a in answers if a != "-"]

    def detect(self, grey):
        """How far ZXing gets: (stage, estimated points across, grid of points or None).

        stage is "corners" (markers not found), "gridsize" (their width gives no valid
        size) or "grid" (points were read; whether they decode is another question).
        """
        return self.detect_marks(grey)[:3]

    def detect_marks(self, grey):
        """Like `detect`, plus the pixel positions of the markers it used: bottom left, top left,
        top right and, only if it was found, the small marker at the bottom right."""
        parts = self._ask(grey, 4)[2].split("\t")
        if parts[0] == "corners":
            return "corners", None, None, None
        if parts[0] == "gridsize":
            return "gridsize", float(parts[1]), None, None
        points = np.frombuffer(parts[2].encode(), np.uint8) == ord("1")
        size = int(len(points) ** 0.5)
        marks = np.array([place.split(",") for place in parts[3].split(";")], float)
        return "grid", float(parts[1]), points.reshape(size, size), marks


if __name__ == "__main__":
    setup()
    print("ZXing is ready.")
    sys.exit(0)
