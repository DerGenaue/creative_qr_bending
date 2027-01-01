"""Turn a black and white picture into a QR code for your own address.

    python examples/picture_to_code.py picture.png https://example.com code.png

Simple, bold pictures work best. The picture is kept as it is; only where the code needs the
opposite tone, a dot is added. A higher --version means more and smaller points: finer detail,
but harder to scan. Check the result with `python -m creative_qr_bending.check` and `python -m creative_qr_bending.phone`.
"""
import argparse

import cv2
import numpy as np

from creative_qr_bending import solve
from creative_qr_bending.picture import load_picture, save_picture

POINT = 20  # pixels per point
BORDER = 4  # light border in points


def square_picture(path, size):
    """The picture in pure black and white, centred on a light square; True = dark."""
    grey = cv2.cvtColor(load_picture(path), cv2.COLOR_BGR2GRAY)
    height, width = grey.shape
    side = max(height, width)
    square = np.full((side, side), 255, np.uint8)
    top, left = (side - height) // 2, (side - width) // 2
    square[top:top + height, left:left + width] = grey
    small = cv2.resize(square, (size * POINT, size * POINT), interpolation=cv2.INTER_AREA)
    return cv2.threshold(small, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1] < 128


def wishes(dark):
    """(target, weight): clear points matter most, points on an edge least."""
    size = len(dark) // POINT
    cells = dark.reshape(size, POINT, size, POINT)
    middle = cells[:, POINT // 4:-(POINT // 4), :, POINT // 4:-(POINT // 4)].mean(axis=(1, 3))
    return middle > 0.5, 1 + 10 * abs(middle - 0.5)


def draw(dark, solution):
    """The picture, the fixed marks, and a dot wherever picture and code disagree."""
    matrix, kind = solution.matrix, solution.layout.kind
    target, weight = wishes(dark)
    picture = np.where(dark, 0, 255).astype(np.uint8)
    for row, column in np.ndindex(matrix.shape):
        tone = 0 if matrix[row, column] else 255
        y, x = row * POINT, column * POINT
        if kind[row, column] not in ("", "timing"):
            picture[y:y + POINT, x:x + POINT] = tone
        elif kind[row, column] == "" and (target[row, column] != matrix[row, column]
                                          or weight[row, column] < 5):
            cv2.circle(picture, (x + POINT // 2, y + POINT // 2), int(0.36 * POINT), tone, -1)
    return cv2.copyMakeBorder(picture, *[BORDER * POINT] * 4, cv2.BORDER_CONSTANT, value=255)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("picture")
    parser.add_argument("url")
    parser.add_argument("output")
    parser.add_argument("--version", type=int, default=10, choices=range(1, 41),
                        metavar="N", help="1 to 40, size of the grid")
    parser.add_argument("--level", choices="LMQH", default="L",
                        help="error correction; L leaves the most freedom for the picture")
    options = parser.parse_args()
    dark = square_picture(options.picture, 17 + 4 * options.version)
    target, weight = wishes(dark)
    try:
        solution = solve(options.url, target, weight, options.level)
    except ValueError as problem:
        raise SystemExit(str(problem))
    save_picture(options.output, draw(dark, solution))
    free = (solution.layout.kind == "").sum()
    print(f"{options.output}: {free - solution.missed.sum()} of {free} points follow the picture")


if __name__ == "__main__":
    main()
