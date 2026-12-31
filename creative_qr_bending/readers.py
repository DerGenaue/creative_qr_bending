"""One interface for many QR readers: picture in, text or None out. Readers that are not installed are skipped and say so.

    python -m creative_qr_bending.readers picture.png               the standard readers, at five sizes
    python -m creative_qr_bending.readers picture.png --all         every reader this file knows
    python -m creative_qr_bending.readers picture.png --js FOLDER   FOLDER holds node_modules (default: this folder)

zbar needs pyzbar (pip) and, except on Windows, the zbar library (apt install libzbar0, brew install zbar).
quirc needs its library (apt install libquirc1 on Debian; elsewhere build it from github.com/dlbeer/quirc
and give the path of the library in QUIRC_LIBRARY).
The JavaScript readers need Node.js and: npm install jsqr @zxing/library @undecaf/zbar-wasm

    with Readers() as readers:
        readers.skipped                           {"wechat": "needs opencv-contrib-python-headless", ...}
        readers.read(picture)                     {"zxing-cpp": "https://...", "jsqr": None, ...}

All readers are optional and used unchanged, with the settings their own examples use.
"""
import argparse
import ctypes
import ctypes.util
import importlib.util
import json
import os
import shutil
import struct
import subprocess
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
JS = ("jsqr", "zxing-js", "html5-qrcode", "qr-scanner", "zbar-wasm", "paulmillr-qr")
PACKAGE = {"jsqr": "jsqr", "zxing-js": "@zxing/library", "html5-qrcode": "html5-qrcode",
           "qr-scanner": "qr-scanner", "zbar-wasm": "@undecaf/zbar-wasm", "paulmillr-qr": "qr"}
NAMES = ("zxing-cpp", "opencv", "opencv-aruco", "wechat", "zbar", "quirc") + JS
# One reader per family; the others behave like one of these (html5-qrcode = zxing-js) or are stricter than any scanner app we know.
STANDARD = ("zxing-cpp", "zxing-js", "jsqr", "wechat", "zbar-wasm")
SIZES = (350, 500, 700, 1000, 1400)


class Missing(Exception):
    """The reader is not installed; the message says what it needs."""


def _zxing_cpp():
    if not importlib.util.find_spec("zxingcpp"):
        raise Missing("needs zxing-cpp (pip)")
    import zxingcpp

    def read(picture):
        found = zxingcpp.read_barcodes(cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY),
                                       formats=zxingcpp.BarcodeFormat.QRCode)
        return found[0].text if found else None
    return read


def _opencv(kind):
    if not hasattr(cv2, kind):
        raise Missing("needs OpenCV 4.8 or newer")

    def read(picture):
        try:
            return getattr(cv2, kind)().detectAndDecode(picture)[0]
        except cv2.error:  # some unusual pictures trip an internal check
            return None
    return read


def _wechat():
    if not hasattr(cv2, "wechat_qrcode_WeChatQRCode"):
        raise Missing("needs opencv-contrib-python-headless instead of plain opencv")
    reader = cv2.wechat_qrcode_WeChatQRCode()  # without its neural networks
    return lambda picture: next(iter(reader.detectAndDecode(picture)[0]), None)


def _zbar():
    try:
        from pyzbar import pyzbar
    except ImportError as problem:
        raise Missing("needs pyzbar (pip)" if problem.name == "pyzbar" else
                      "needs the zbar library (libzbar0)") from None

    def read(picture):
        found = pyzbar.decode(cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY),
                              symbols=[pyzbar.ZBarSymbol.QRCODE])
        return found[0].data.decode("utf-8", "replace") if found else None
    return read


def _quirc():
    path = os.environ.get("QUIRC_LIBRARY") or ctypes.util.find_library("quirc")
    try:
        library = ctypes.CDLL(path) if path else None
    except OSError:
        library = None
    if not library:
        raise Missing("needs the quirc library (libquirc1, or its path in QUIRC_LIBRARY)")
    pointer, number = ctypes.c_void_p, ctypes.c_int
    for name, result, *arguments in (
            ("new", pointer), ("destroy", None, pointer), ("resize", number, pointer, number, number),
            ("begin", pointer, pointer, pointer, pointer), ("end", None, pointer),
            ("count", number, pointer), ("extract", None, pointer, number, pointer),
            ("decode", number, pointer, pointer)):
        function = getattr(library, f"quirc_{name}")
        function.restype, function.argtypes = result, arguments

    def read(picture):
        grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
        finder = library.quirc_new()
        try:
            if library.quirc_resize(finder, grey.shape[1], grey.shape[0]) < 0:
                return None
            ctypes.memmove(library.quirc_begin(finder, None, None), grey.tobytes(), grey.size)
            library.quirc_end(finder)
            for i in range(library.quirc_count(finder)):
                # both structures are smaller than this; the text follows after four numbers
                code, data = ctypes.create_string_buffer(16384), ctypes.create_string_buffer(16384)
                library.quirc_extract(finder, i, code)
                if library.quirc_decode(code, data) == 0:
                    return data.raw[16:].split(b"\0", 1)[0].decode("utf-8", "replace")
        finally:
            library.quirc_destroy(finder)
        return None
    return read


class _Node:
    """The JavaScript readers, all in one Node process."""

    def __init__(self, names, folder):
        self.process, self.ready = None, []
        node = shutil.which("node")
        if not node:
            self.missing = dict.fromkeys(names, "needs Node.js")
            return
        self.process = subprocess.Popen(
            [node, str(HERE / "readers.mjs"), str(Path(folder).resolve()), ",".join(names)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        answer = json.loads(self.process.stdout.readline())
        self.ready = answer["ready"]
        self.missing = {n: f"needs {PACKAGE[n]} (npm install in {folder})" for n in answer["missing"]}

    def read(self, picture):
        height, width = picture.shape[:2]
        rgb = np.ascontiguousarray(picture[..., ::-1])
        self.process.stdin.write(struct.pack("<ii", width, height) + rgb.tobytes())
        self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())


class Readers:
    def __init__(self, names=STANDARD, js_folder=None):
        native = {"zxing-cpp": _zxing_cpp, "opencv": lambda: _opencv("QRCodeDetector"),
                  "opencv-aruco": lambda: _opencv("QRCodeDetectorAruco"), "wechat": _wechat,
                  "zbar": _zbar, "quirc": _quirc}
        self._native, self.skipped, self._node = {}, {}, None
        for name in names:
            if name in native:
                try:
                    self._native[name] = native[name]()
                except Missing as reason:
                    self.skipped[name] = str(reason)
            elif name not in JS:
                raise ValueError(f"unknown reader {name}, choose from {', '.join(NAMES)}")
        wanted = [n for n in names if n in JS]
        if wanted:
            self._node = _Node(wanted, js_folder or os.environ.get("QR_READERS_JS", "."))
            self.skipped.update(self._node.missing)
        self.ready = [n for n in names if n not in self.skipped]

    def read(self, picture, only=NAMES):
        """{reader: text or None} for one colour picture (BGR, 8 bit)."""
        result = {name: read(picture) or None for name, read in self._native.items() if name in only}
        if self._node and self._node.ready:
            result.update(self._node.read(picture))
        return {name: result[name] for name in self.ready if name in result}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self._node and self._node.process:
            self._node.process.stdin.close()
            self._node.process.wait()


def load(path):
    picture = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if picture is None:
        raise SystemExit(f"cannot open {path}")
    if picture.ndim == 2:
        return cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)
    if picture.shape[2] == 4:
        share = picture[..., 3:] / 255
        picture = (picture[..., :3] * share + 255 * (1 - share)).astype(np.uint8)
    return picture


def at_size(picture, width, border=40):
    """The picture as a clean file of this width, with a white border."""
    height = round(picture.shape[0] * width / picture.shape[1])
    small = cv2.resize(picture, (width, height), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(small, *[border] * 4, cv2.BORDER_CONSTANT, value=(255, 255, 255))


def main():
    parser = argparse.ArgumentParser(prog="python -m creative_qr_bending.readers", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("picture")
    parser.add_argument("--all", action="store_true", help="also the readers outside the standard set")
    parser.add_argument("--js", help="folder that holds node_modules")
    options = parser.parse_args()
    picture = load(options.picture)
    with Readers(NAMES if options.all else STANDARD, options.js) as readers:
        answers = {size: readers.read(at_size(picture, size)) for size in SIZES}
        for name in readers.ready:
            texts = {a[name] for a in answers.values()} - {None}
            marks = " ".join(f"{s}:{'yes' if answers[s][name] else 'no'}" for s in SIZES)
            print(f"{name:14} {marks}   {' | '.join(sorted(texts))}")
        for name, reason in readers.skipped.items():
            print(f"{name:14} SKIPPED, {reason}")


if __name__ == "__main__":
    main()
