"""How much damage does the artwork do to the code, and where?

A reader fails as soon as one error-correction block has more wrong bytes than it can repair,
so the number to watch is wrong bytes per block, not wrong points. This check samples the
middle of every point in the clean picture and at several smaller, softer sizes. It needs no
Java; with ZXing set up it also shows at which size ZXing reads the picture.

Then it shows the level: which presets the code passes (strict, balanced or loose), how small and
how blurred it can get, and what is missing for the next stricter preset. See docs/scanning.md.

With --preset, the exit code is 0 if the code passes that preset, 1 if it doesn't, and 2 if a
reader that it needs is not installed.
"""
import argparse
import sys
from dataclasses import dataclass
from itertools import product

import cv2
import numpy as np
import zxingcpp

from . import zxing
from .layout import Layout
from .picture import load_picture, save_picture
from .presets import DEFAULT, PRESETS, with_rules
from .reedsolomon import TooManyErrors, repair

COLOURS = [(60, 60, 255), (0, 190, 255), (80, 220, 60), (255, 170, 40), (255, 80, 220),
           (200, 255, 0), (0, 120, 255), (170, 130, 255), (160, 220, 160), (255, 255, 120)]
OFFSETS = [(0, 0), (0.15, 0), (-0.15, 0), (0, 0.15), (0, -0.15)]
POINT_SIZES = (7, 5, 4, 3)  # camera pixels per point
WINDOW = 41  # camera pixels, the neighbourhood that decides what counts as dark
WEAK = 0.4  # a point counts as weak if it is misread in at least this share of the looks


@dataclass
class Code:
    """The exact code behind an artwork, as if it had been drawn without any damage."""
    text: str
    layout: Layout
    matrix: np.ndarray  # in the code's own orientation
    corners: np.ndarray  # corners of the code in the picture, as shares of its width and height

    def to_picture(self, places, width, height):
        """Pixel positions of (column, row) places given in points."""
        n = self.layout.size
        square = np.float32([[0, 0], [n, 0], [n, n], [0, n]])
        change = cv2.getPerspectiveTransform(square, np.float32(self.corners * [width, height]))
        return cv2.perspectiveTransform(np.float32(places).reshape(-1, 1, 2), change).reshape(-1, 2)


def dark_pixels(grey, window):
    """Black or white by the middle between the darkest and lightest tone nearby. Areas
    without contrast are judged by the whole picture."""
    soft = cv2.GaussianBlur(grey, (0, 0), 0.8)
    kernel = np.ones((window, window), np.uint8)
    low, high = cv2.erode(soft, kernel).astype(int), cv2.dilate(soft, kernel).astype(int)
    overall = (int(soft.min()) + int(soft.max())) / 2
    return grey < np.where(high - low > 90, (low + high) / 2, overall)


def dark_map(grey, code):
    """Dark or light for every pixel, judged by a neighbourhood that fits the size of the code."""
    span = np.linalg.norm((code.corners[1] - code.corners[0]) * grey.shape[::-1])
    return dark_pixels(grey, max(WINDOW, int(5 * span / code.layout.size) | 1))


def look_up(dark, code, offset=(0, 0)):
    """Dark or light in the middle of every point, or `offset` (across, down) points beside it.
    Both parts of the offset can be arrays with a value for every point."""
    n, (height, width) = code.layout.size, dark.shape
    rows, columns = np.indices((n, n))
    places = np.stack([columns + 0.5 + offset[0], rows + 0.5 + offset[1]], -1)
    x, y = code.to_picture(places, width, height).T
    return dark[y.astype(int).clip(0, height - 1), x.astype(int).clip(0, width - 1)].reshape(n, n)


def sample(grey, code, offset=(0, 0)):
    """Dark or light in the middle of every point (code's own orientation)."""
    return look_up(dark_map(grey, code), code, offset)


def _grey(picture, width):
    height = round(picture.shape[0] * width / picture.shape[1])
    small = cv2.resize(picture, (width, height), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)


def _repaired(grey, found):
    """Repair every block of a barcode found by zxing-cpp and rebuild the exact code."""
    place, info = found.position, found.extra
    corners = [place.top_left, place.top_right, place.bottom_right, place.bottom_left]
    share = np.array([[p.x, p.y] for p in corners]) / [grey.shape[1], grey.shape[0]]
    layout, mask = Layout(int(info["Version"]), info["ECLevel"]), int(info["DataMask"])
    code = Code(found.text, layout, None, share)
    seen = layout.disassemble(sample(grey, code), mask)
    code.matrix = layout.assemble([repair(b, layout.check_count) for b in seen], mask)
    return code


def read_code(picture):
    """Find the code in a clean picture and repair it completely; None if nothing reads."""
    methods = (zxingcpp.Binarizer.LocalAverage, zxingcpp.Binarizer.GlobalHistogram)
    for width, blur, method in product((1400, 1000, 1200, 800, 600), (0, 0.0012, 0.0025), methods):
        grey = _grey(picture, width)
        edge = width // 10
        grey = cv2.copyMakeBorder(grey, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=255)
        if blur:
            grey = cv2.GaussianBlur(grey, (0, 0), blur * width)
        found = zxingcpp.read_barcodes(grey, zxingcpp.BarcodeFormat.QRCode, binarizer=method,
                                       text_mode=zxingcpp.TextMode.Plain)
        for barcode in found:
            try:
                code = _repaired(grey, barcode)
            except TooManyErrors:
                continue
            full = np.array([grey.shape[1], grey.shape[0]])
            code.corners = (code.corners * full - edge) / (full - 2 * edge)
            return code
    return None


def find_code(picture):
    """(code, inverted): like `read_code`, but also tries light on dark."""
    code = read_code(picture)
    if code:
        return code, False
    code = read_code(255 - picture)
    return code, code is not None


def look(picture, code):
    """(points misread in the clean picture, share of small and soft looks that misread each)."""
    clean = sample(_grey(picture, 1400), code) != code.matrix
    span = np.linalg.norm(code.corners[1] - code.corners[0])
    looks = []
    for size, offset in product(POINT_SIZES, OFFSETS):
        grey = _grey(picture, round(size * code.layout.size / span))
        looks.append(sample(cv2.GaussianBlur(grey, (0, 0), 0.7), code, offset) != code.matrix)
    return clean, np.mean(looks, axis=0)


def draw_map(picture, code, weakness, per_block, title):
    """The picture with its weak points: one colour per block, lines join points of one byte."""
    side, layout = 1400, code.layout
    height = round(side * picture.shape[0] / picture.shape[1])
    canvas = cv2.resize(picture, (side, height), interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    canvas = (0.35 * canvas + 0.2 * grey).astype(np.uint8)
    weak = np.argwhere(weakness >= WEAK)
    places = code.to_picture(weak[:, ::-1] + 0.5, side, height) if len(weak) else []
    radius = 0.8 * side * np.linalg.norm(code.corners[1] - code.corners[0]) / layout.size
    limit, groups = layout.repairable, {}
    for (row, column), place in zip(weak, places):
        bit = layout.bit[row, column]
        groups.setdefault(bit // 8 if bit >= 0 else -1, []).append(tuple(int(v) for v in place))
    for byte, dots in groups.items():
        block = layout.block_of[byte]
        colour = COLOURS[block % len(COLOURS)] if byte >= 0 else (170, 170, 170)
        full = byte >= 0 and per_block[block] >= 0.85 * limit
        for a, b in zip(dots, dots[1:]) if byte >= 0 else ():
            cv2.line(canvas, a, b, colour, 3, cv2.LINE_AA)
        for dot in dots:
            cv2.circle(canvas, dot, int(radius * (0.62 if full else 0.42)),
                       (255, 255, 255) if full else (0, 0, 0), -1, cv2.LINE_AA)
            cv2.circle(canvas, dot, int(radius * (0.5 if full else 0.34)), colour, -1, cv2.LINE_AA)
    lines = [f"block {i + 1}: {n:.0f} of {limit}" for i, n in enumerate(per_block)]
    legend = np.full((90 + 30 * -(-len(lines) // 5), side, 3), 255, np.uint8)

    def write(text, x, y, colour=(40, 20, 0)):
        cv2.putText(legend, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 1, cv2.LINE_AA)

    write(f"{title}. One colour per block, lines join points of one byte.", 16, 30)
    for i, line in enumerate(lines):
        x, y = 16 + 275 * (i % 5), 64 + 30 * (i // 5)
        cv2.circle(legend, (x + 8, y - 6), 8, COLOURS[i % len(COLOURS)], -1, cv2.LINE_AA)
        write(line, x + 24, y, (0, 0, 200) if per_block[i] > limit else (40, 20, 0))
    write("Wrong bytes of repairable bytes. Big dots: block nearly full or over its limit, "
          "fix these first. Grey: fixed marks.", 16, legend.shape[0] - 16)
    return np.vstack([canvas, legend])


def print_zxing_sizes(picture, code):
    """At which sizes ZXing reads the clean picture, and where it stops otherwise."""
    reason = zxing.missing()
    if reason:
        print(f"  ZXing sizes: skipped, {reason}")
        return
    span = np.linalg.norm(code.corners[1] - code.corners[0])
    print("  ZXing, by camera pixels per point:")
    with zxing.Reader() as reader:
        for size in (3, 4, 5, 6, 8, 10):
            grey = cv2.copyMakeBorder(_grey(picture, round(size * code.layout.size / span)),
                                      40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
            stage, estimate, grid = reader.detect(grey)
            texts = [text for _, text in reader.read(grey)]
            if zxing.one_line(code.text) in texts:
                result = "reads"
            elif stage == "grid" and grid.shape == code.matrix.shape:
                wrong = min((grid != code.matrix, grid.T != code.matrix), key=np.sum)
                worst = code.layout.wrong_bytes(wrong).max()
                result = f"too many wrong bytes ({worst} in the worst block)"
            else:
                result = "corner markers not found" if stage == "corners" else "wrong grid size"
            if estimate:
                result += f", takes the grid for {estimate:.1f} points (right: {code.layout.size})"
            print(f"    {size:2} px  {result}")


def main(arguments=None):
    parser = argparse.ArgumentParser(
        prog="python -m creative_qr_bending.check", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("picture")
    parser.add_argument("--url", help="the exact address the code must give")
    parser.add_argument("--map", metavar="FILE", help="write a picture of the weak points")
    parser.add_argument("--preset", choices=list(PRESETS),
                        help="how strictly to judge: " + ", ".join(
                            f"{p.name} = {p.subtitle}" for p in PRESETS.values())
                        + f" (default {DEFAULT})")
    parser.add_argument("--rule", action="append", default=[], metavar="NAME=VALUE",
                        help="change one value of the preset, for example width=300 or "
                        "corners=free; can be repeated, the names are in presets.py")
    parser.add_argument("--quick", action="store_true",
                        help="only count wrong bytes, without the level")
    options = parser.parse_args(arguments)
    if options.quick and (options.preset or options.rule):
        parser.error("--quick leaves out the presets")
    asked = options.preset or DEFAULT
    try:
        presets = {**PRESETS, asked: with_rules(PRESETS[asked], options.rule)}
    except ValueError as problem:
        parser.error(str(problem))

    picture = load_picture(options.picture)
    code, inverted = find_code(picture)
    original, picture = picture, 255 - picture if inverted else picture
    if code is None:
        print("FAIL  nothing reads, not even the clean picture")
        return 1
    layout, limit = code.layout, code.layout.repairable
    print(f"{code.text}\n  version {layout.version}-{layout.level}, {layout.size} x {layout.size} "
          f"points, {len(layout.data_counts)} blocks, each can repair {limit} wrong bytes"
          + (", inverted" if inverted else ""))
    clean, weakness = look(picture, code)
    in_clean, when_small = layout.wrong_bytes(clean), layout.wrong_bytes(weakness >= WEAK)
    print("  wrong bytes per block, clean picture:  " + " ".join(map(str, in_clean)))
    print("  wrong bytes per block, small and soft: " + " ".join(map(str, when_small)))
    print_zxing_sizes(picture, code)
    if options.map:
        save_picture(options.map, draw_map(original, code, weakness, when_small, "Weak points"))
        print(f"  map: {options.map}")
    if options.url and code.text != options.url:
        print(f"FAIL  wrong address, expected {options.url}")
        return 1
    if in_clean.max() > limit:
        print("FAIL  a block is over its limit even in the clean picture")
        return 1
    # half the limit is a good target: the camera needs the rest
    worst = max(in_clean.max(), when_small.max())
    weak = ("a block goes over its limit when the code is small" if worst > limit else
            "a block uses more than half of its limit" if worst > limit / 2 else "")
    if options.quick:
        print(f"WEAK  {weak}" if weak else "GOOD")
        return 0
    if weak:  # only a hint, the camera pictures below decide
        print(f"  careful: {weak}")

    from .level import Drawing, report  # here, because level.py needs this file
    for rule in options.rule:
        print(f"  changed for {asked}: {rule}")
    verdict = report(Drawing.of(original, code, inverted), list(presets.values()), asked)
    print("  A simulation. Whatever the level: try the finished code on real phones.")
    if not options.preset and not options.rule:
        return 0
    if verdict.passed is None:
        print(f"UNKNOWN  {asked}: not every reader is installed")
        return 2
    print(f"{'PASS' if verdict.passed else 'FAIL'}  {asked}")
    return 0 if verdict.passed else 1


if __name__ == "__main__":
    sys.exit(main())
