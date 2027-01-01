"""The newspaper: a front page that is a QR code.

    python examples/newspaper.py newspaper.svg

How it works. Title, headline and picture come first: every point they cover is a firm wish,
dark or light as it is drawn. The columns take what is left: their "words" are simply the dark
points of the code, joined into bars, and the search below picks a code whose words look like
text: no holes, no endless bars, even grey. The small marker poses as an advertisement.
"""
import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from newspaper_picture import INK, PAPER, WIDTH, path, picture
from creative_qr_bending import Layout
from creative_qr_bending.check import Code, WEAK, look
from creative_qr_bending.picture import save_picture, svg_to_picture
from creative_qr_bending.solve import Solver

ASSETS = Path(__file__).parent / "assets"
VERSION = 14
N = 17 + 4 * VERSION  # points per side
MASK = 3
SHEET, MARGIN = 97, 4  # width of the page and of the light border in drawing units
TITLE_LINE, PICTURE_TOP, CAPTION = 11, 17, 48
LETTERING = [("title.svg", 8.9, 7.86, 55.36),  # file, left, baseline, width
             ("headline-1.svg", 34.95, 20.76, 37.55), ("headline-2.svg", 34.95, 25.43, 36.67)]
BAR = 0.62  # height of the words
FIRM = 20  # wishes from this weight on belong to the drawing


@dataclass
class Box:
    """A text column, given by its first and last row and column."""
    top: int
    bottom: int
    left: int
    right: int


NEWS_IN_BRIEF = [Box(12, 15, a, b) for a, b in ((0, 16), (19, 34), (37, 53), (56, 72))]
COLUMNS = [Box(50, 72, 0, 19), Box(50, 72, 21, 33), Box(27, 72, 35, 51), Box(27, 72, 53, 72)]
BOXES = NEWS_IN_BRIEF + COLUMNS + [Box(CAPTION, CAPTION, 0, 32)]


def zones():
    """What every point of the page belongs to."""
    zone = np.full((N, N), "drawing", dtype="<U7")
    for box in BOXES:
        zone[box.top:box.bottom + 1, box.left:box.right + 1] = "text"
    zone[8, :8] = zone[8, -8:] = "bars"
    zone[:8, :8] = zone[:8, -8:] = zone[-8:, -8:] = "marker"
    zone[N - 9:N - 4, 3:10] = "drawing"  # the small marker
    return zone


ZONE = zones()


# --- drawing

def words(matrix):
    """Bars for all runs of dark points in the text."""
    dark = matrix & (ZONE == "text")
    dark[8, :4] = dark[8, N - 7:N - 3] = True  # short bars below the upper markers
    ends = {(row, box.right) for box in BOXES for row in range(box.top, box.bottom + 1)}
    shape = ""
    for row in range(N):
        column = 0
        while column < N:
            if not dark[row, column]:
                column += 1
                continue
            last = column
            while last + 1 < N and dark[row, last + 1] and (row, last) not in ends:
                last += 1
            extra = 0.08 if last - column < 2 else 0  # short words slightly longer
            left, right = column - extra, last + 1 + extra
            for box in BOXES:
                if box.top <= row <= box.bottom and box.left <= column <= box.right:
                    left, right = max(left, box.left), min(right, box.right + 1)
            if row > N - 9 and last > N - 20:
                right = min(right, N - 8.1)  # light border of the marker
            shape += (f"M{left:.2f} {row + 0.5 - BAR / 2:.3f}H{right:.2f}"
                      f"V{row + 0.5 + BAR / 2:.3f}H{left:.2f}Z")
            column = last + 1
    return path(shape)


def ring(x, y, size, thick):
    inner = size - 2 * thick
    return path(f"M{x} {y}h{size}v{size}h{-size}ZM{x + thick} {y + thick}v{inner}h{inner}v{-inner}Z")


def markers():
    drawing = ""
    for x, y in ((0, 0), (N - 7, 0), (N - 7, N - 7)):
        drawing += ring(x, y, 7, 1) + path(f"M{x + 2} {y + 2}h3v3h-3Z")
    return drawing + ring(4, N - 9, 5, 0.9) + path(f"M6.1 {N - 6.9:g}h.8v.8h-.8Z")


def rules():
    """The thin lines between title, columns and news in brief."""
    scale = N / SHEET

    def line(d, width, extra=""):
        return f'<path d="{d}" stroke="{INK}" stroke-width="{width * scale:.3f}"{extra}/>'

    upright = ""
    for boxes in (NEWS_IN_BRIEF, COLUMNS):
        for a, b in zip(boxes, boxes[1:]):
            bottom = N if b.bottom == N - 1 else b.bottom + 0.8
            upright += f"M{(a.right + 1 + b.left) / 2} {max(a.top, b.top)}V{bottom}"
    return (line(f"M0 {TITLE_LINE}H{N}", 0.24) + line(f"M0 {PICTURE_TOP - 0.85}H{N}", 0.09)
            + line(upright, 0.117, ' stroke-opacity=".32"'))


def lettering():
    """Title and headlines. Their outlines in assets/ are 1000 units wide, baseline at y = 0."""
    drawing = ""
    for name, left, baseline, width in LETTERING:
        outline = re.search(r' d="([^"]*)"', (ASSETS / name).read_text())[1]
        drawing += (f'<g transform="translate({left} {baseline}) scale({width / 1000:g})">'
                    + path(outline, extra=f'stroke="{INK}" stroke-width="2"') + "</g>")
    return drawing


def sheet():
    """Paper with toothed edges, a soft shadow and a fold."""
    low, high = -2.7, SHEET + 2.7
    count = int((high - low) / 0.5)
    tooth = (high - low) / count
    edge = f"M{low} {low}"
    edge += "".join(f"L{low + (i + 0.5) * tooth:.3f} {low - 0.28}L{low + (i + 1) * tooth:.3f} {low}"
                    for i in range(count)) + f"L{high} {high}"
    edge += "".join(f"L{high - (i + 0.5) * tooth:.3f} {high + 0.28}L{high - (i + 1) * tooth:.3f} {high}"
                    for i in range(count)) + "Z"
    shadow = "".join(
        f'<rect x="{low + 0.9 - w / 2}" y="{low + 1.1 - w / 2}" width="{high - low - 0.9 + w}" '
        f'height="{high - low - 0.5 + w}" rx="{w / 2 + 0.1}" fill="{INK}" opacity=".004"/>'
        for w in np.arange(12) * 0.17)
    fold = (CAPTION + 1) * SHEET / N - 1.1
    wide = f'x="{low}" width="{high - low}"'

    def fade(name, colour, start, end):
        return (f'<linearGradient id="{name}" x1="0" x2="0" y1="0" y2="1">'
                f'<stop offset="0" stop-color="{colour}" stop-opacity="{start}"/>'
                f'<stop offset="1" stop-color="{colour}" stop-opacity="{end}"/></linearGradient>')

    return (f'<defs>{fade("above", INK, 0, 0.055)}{fade("below", "#fff", 0.6, 0)}</defs>'
            f'<rect x="{-MARGIN}" y="{-MARGIN}" width="105" height="105" fill="#F1F3F2"/>{shadow}'
            + path(edge, PAPER) + f'<rect {wide} y="{fold - 8.5}" height="8.5" fill="url(#above)"/>'
            f'<rect {wide} y="{fold}" height="5" fill="url(#below)"/>')


def page(matrix, fixed_drawing):
    """The finished page as SVG."""
    side = SHEET + 2 * MARGIN
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-MARGIN} {-MARGIN} {side} {side}">'
            f'{sheet()}<g transform="scale({SHEET / N:.6f})">{fixed_drawing}{words(matrix)}</g></svg>')


# --- finding the code

def misread(svg, matrix, layout):
    """Share of small and soft looks that see a point differently from `matrix`."""
    start, end = MARGIN / (SHEET + 2 * MARGIN), (SHEET + MARGIN) / (SHEET + 2 * MARGIN)
    corners = np.array([[start, start], [end, start], [end, end], [start, end]])
    return look(svg_to_picture(svg, 2200), Code("", layout, matrix, corners))[1]


def line_ends(rng):
    """Short last lines of paragraphs and the usual gaps between words, as two maps."""
    empty, gap = np.zeros((N, N), bool), np.zeros((N, N), bool)
    for box in BOXES:
        width = box.right - box.left + 1
        lines_left = 4 if box in NEWS_IN_BRIEF else rng.integers(3, 7)
        for row in range(box.top, box.bottom + 1):
            lines_left -= 1
            if lines_left == 0:
                empty[row, box.left + int(width * rng.uniform(0.48, 0.8)):box.right + 1] = True
                lines_left = rng.integers(4, 9)
            column = box.left + rng.integers(1, 5)
            while column < box.right:
                gap[row, column] = True
                column += rng.integers(3, 7)
    return empty & (ZONE == "text"), gap


def first_wishes(dark_share, empty, gap, layout):
    """(target, weight) before the search."""
    # One wrong point spoils its byte. So where the drawing asks for too much, give up whole bytes:
    # first those with a point that is hard to tell dark from light, then those full of drawing.
    text, byte = ZONE == "text", layout.bit // 8
    unclear = (abs(dark_share - 0.5) < 0.2) & ~text
    cost = np.bincount(byte[byte >= 0], (20 * unclear + ~text)[byte >= 0])
    target = np.where(text, ~gap & ~empty, dark_share > 0.5)
    weight = np.where(text, np.where(empty, 9, np.where(gap, 4, 5)),
                      100 - cost[byte].clip(0, 50) + byte / 1000)
    return target, weight


def text_faults(matrix, empty, rng):
    """Where the text doesn't look like text: positive = should be dark, negative = light."""
    fault = np.zeros((N, N))
    for box in BOXES:
        for row in range(box.top, box.bottom + 1):
            columns = [c for c in range(box.left, box.right + 1)
                       if ZONE[row, c] == "text" and not empty[row, c]]
            start = 0
            while start < len(columns):
                dark, end = matrix[row, columns[start]], start
                while end + 1 < len(columns) and matrix[row, columns[end + 1]] == dark:
                    end += 1
                length, middle = end - start + 1, columns[(start + end) // 2]
                if not dark and length >= 2:
                    fault[row, middle] = length - 1  # hole
                if dark and length == 1 and 0 < start < len(columns) - 1:
                    fault[row, columns[start + rng.choice((-1, 1))]] = 1.2  # crumb
                if dark and length > 8:
                    fault[row, middle] = -0.5 * (length - 8)  # endless word
                start = end + 1
    return fault


def unevenness(matrix):
    """How much darker or lighter than the average the text is around every point."""
    text = (ZONE == "text").astype(float)

    def soften(values):
        return cv2.GaussianBlur(values, (0, 0), 1.4, sigmaY=1.2, borderType=cv2.BORDER_CONSTANT)

    local = np.where(text > 0, soften(matrix * text) / (soften(text) + 1e-9), 0)
    return np.where(text > 0, local - local.sum() / text.sum(), 0)


def search(solver, dark_share, rounds, seed):
    """Solve again and again, each time wishing a little harder where the text looks wrong."""
    rng = np.random.default_rng(seed)
    empty, gap = line_ends(rng)
    target, weight = first_wishes(dark_share, empty, gap, solver.layout)
    firm = weight >= FIRM

    def attempt(target, weight, seed):
        solution = solver.solve(target, weight, MASK, seed)
        matrix = solution.matrix
        fault, grey = text_faults(matrix, empty, rng), unevenness(matrix)
        cost = ((fault ** 2).sum() + 3 * (matrix & empty).sum() + 8 * (grey ** 2).sum()
                + 20 * (solution.missed & firm).sum())
        return cost, matrix, target, weight, fault, grey

    current = best = attempt(target, weight, 0)
    for i in range(rounds):
        cost, _, target, weight, fault, grey = current
        target, weight = target.copy(), weight.copy()
        push = rng.choice((0.15, 0.3, 0.6))
        chosen = (fault != 0) & (rng.random((N, N)) < push)
        target[chosen] = fault[chosen] > 0
        weight[chosen] = np.minimum(np.maximum(weight[chosen], 5)
                                    + 2 * rng.random(chosen.sum()) * abs(fault[chosen]), 19)
        relax = (rng.random((N, N)) < 100 / N ** 2) & (weight > 0) & ~firm & ~empty & (fault == 0)
        weight[relax] = np.maximum(1, weight[relax] - 2 * rng.random(relax.sum()))
        balance = (abs(grey) > 0.1) & ~empty & (fault == 0) & (rng.random((N, N)) < 0.08 * push)
        target[balance] = grey[balance] < 0
        weight[balance] = np.minimum(np.maximum(weight[balance], 4) + 3 * rng.random(balance.sum()), 15)
        new = attempt(target, weight, int(rng.integers(10000)))
        if new[0] < cost * (1 + 0.02 * (1 - i / rounds)):  # accept slightly worse ones early on
            current = new
        if new[0] < best[0]:
            best = new
    return best[0], best[1]


def build(url, rounds=300, tries=3):
    """The best page of several searches: few wrong bytes first, good text second."""
    layout, upright = Layout(VERSION, "L", turns=3), Layout(VERSION, "L")
    solver = Solver(url, layout)
    front_picture = f'<g transform="translate(0 {PICTURE_TOP})">{picture()}</g>'
    drawing = lettering() + front_picture + markers() + rules()
    nothing = np.zeros((N, N), bool)
    dark_share = misread(page(nothing, drawing), nothing, upright)
    results = []
    for seed in range(tries):
        cost, matrix = search(solver, dark_share, rounds, seed)
        svg = page(matrix, drawing)
        per_block = layout.wrong_bytes(misread(svg, matrix, upright) >= WEAK)
        print(f"try {seed + 1}: text cost {cost:.0f}, wrong bytes per block {per_block}, "
              f"each can repair {layout.repairable}", flush=True)
        results.append((per_block.max() + cost / 200, svg))
    return min(results)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", help="an .svg or .png file")
    parser.add_argument("--url", default="https://github.com/DerGenaue/creative_qr_bending")
    parser.add_argument("--rounds", type=int, default=300, help="more rounds, better text")
    options = parser.parse_args()
    svg = build(options.url, options.rounds)
    if options.output.endswith(".png"):
        save_picture(options.output, svg_to_picture(svg, 2200))
    else:
        with open(options.output, "w", encoding="utf-8") as file:
            file.write(svg)


if __name__ == "__main__":
    main()
