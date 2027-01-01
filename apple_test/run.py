"""Tests Apple's QR detectors on a Mac and writes data/apple_mac.csv
(plain codes with changes) and data/apple_mac_artworks.csv (the gallery and the newspaper).

    python apple_test/run.py            needs macOS, Node.js and: pip install .
"""
import csv
import json
import os
import platform
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from creative_qr_bending.picture import load_frames, load_picture, svg_to_picture
from creative_qr_bending.sim import APPS, Scene

from cases import GRIDS, cases

HERE = Path(__file__).resolve().parent
TEXTS = ("https://k47.example.com", "https://m82.example.com")  # two carriers: other data, other mask
ENGINES = ["vision_r1", "vision_r2", "vision_r3", "vision_r4", "coreimage"]
PHOTOS = 3  # simulated photos per size


def place(picture, side, turn=0, tilt=0):
    """The picture scaled to `side` pixels, turned in the plane and tipped backwards."""
    small = cv2.resize(picture, (side, side), interpolation=cv2.INTER_AREA)
    if not turn and not tilt:
        return small
    pad = side // 4
    big = cv2.copyMakeBorder(small, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    size = big.shape[0]
    corners = np.float32([[0, 0], [size, 0], [size, size], [0, size]])
    middle = size / 2
    angle = np.radians(turn)
    rotate = np.float32([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    moved = (corners - middle) @ rotate.T
    depth = 1 + moved[:, 1] * np.sin(np.radians(tilt)) / (3 * size)
    moved[:, 0] /= depth
    moved[:, 1] *= np.cos(np.radians(tilt)) / depth
    change = cv2.getPerspectiveTransform(corners, np.float32(moved + middle))
    return cv2.warpPerspective(big, change, (size, size), borderMode=cv2.BORDER_REPLICATE)


def conditions(picture, points):
    """(name, picture) for every way one drawing is shown. The drawing is 72 units of the
    45-point grid wide, and the code fills 45 of them whatever its grid is."""
    def side(per_point):  # picture side that gives this many pixels per point of the code
        return round(per_point * points * 72 / 45)

    if points:
        for per_point in (8, 4, 2.5):
            yield f"file, {per_point} px per point", place(picture, side(per_point))
    else:  # an artwork: the grid differs, so sizes are in pixels
        for width in (1000, 500, 300):
            yield f"file, {width} px wide", place(picture, width)
        side = lambda per_point: per_point * 110
    for turn in (20, 45):
        yield f"turned {turn} degrees", place(picture, side(5), turn=turn)
    yield "tilted 30 degrees", place(picture, side(5), tilt=30)
    yield "blur 0.35 points", cv2.GaussianBlur(place(picture, side(5)), (0, 0), 0.35 * 5)
    for size in ("large", "small"):
        scene = Scene(picture, size, APPS["c"], seed=1)
        for i in range(PHOTOS):
            scene.start()
            yield f"photo, {size}, {i + 1}", scene.frame(0.5 + i)


def render(job):
    number, svg, points, folder = job
    picture = svg_to_picture(svg, 720)
    out = []
    for i, (name, shown) in enumerate(conditions(picture, points)):
        path = f"{folder}/{number:05d}_{i:02d}.png"
        cv2.imwrite(path, shown)
        out.append((name, path))
    return number, out


def artworks(folder):
    """(name, text, [(condition, path)]) for every finished picture in the repo."""
    root = HERE.parent
    files = [(p, "https://depotcharge.com") for p in sorted((root / "gallery").iterdir())]
    files.append((root / "examples" / "newspaper.svg", "https://github.com/DerGenaue/creative_qr_bending"))
    for number, (path, text) in enumerate(files):
        picture = load_frames(path, 1)[0] if path.suffix != ".svg" else load_picture(path)
        shown = []
        for i, (name, variant) in enumerate(conditions(picture, None)):
            shown.append((name, f"{folder}/art{number:02d}_{i:02d}.png"))
            cv2.imwrite(shown[-1][1], variant)
        yield "newspaper example" if path.suffix == ".svg" else path.stem.replace("depotcharge_qr_", ""), text, shown


def scanner(folder):
    binary = f"{folder}/scan"
    sdk = os.environ.get("SDKROOT")
    subprocess.run(["swiftc", "-O", *(["-sdk", sdk] if sdk else []), str(HERE / "scan.swift"), "-o", binary],
                   check=True)
    return binary


def main():
    todo = [(part, change, grid, text, {**code, **GRIDS[grid]}, extra)
            for part, change, code, extra in cases() for grid in GRIDS for text in TEXTS]
    svgs = json.loads(subprocess.run(
        ["node", str(HERE / "draw.js")], check=True, capture_output=True, text=True,
        input=json.dumps([{"code": t[4], "extra": t[5], "text": t[3]} for t in todo])).stdout)
    with tempfile.TemporaryDirectory() as folder:
        binary = scanner(folder)
        with ProcessPoolExecutor() as pool:
            shown = dict(pool.map(render, [(i, svg, int(todo[i][2]), folder) for i, svg in enumerate(svgs)],
                                  chunksize=4))
        art = list(artworks(folder))
        paths = [(path, todo[i][3]) for i in sorted(shown) for _, path in shown[i]]
        paths += [(path, text) for _, text, pictures in art for _, path in pictures]
        print(len(todo), "drawings,", len(paths), "pictures", file=sys.stderr)
        result = subprocess.run([binary], check=True, capture_output=True, text=True,
                                input="".join(f"{p}\t{t}\n" for p, t in paths))
    rows = [line.split("\t") for line in result.stdout.splitlines()]
    assert rows[0][1:] == ENGINES and len(rows) == len(paths) + 1
    read = {row[0]: ["yes" if v == "1" else "no" for v in row[1:]] for row in rows[1:]}
    with open(HERE.parent / "data" / "apple_mac.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["part", "change", "points_per_side", "code", "condition", "macos", *ENGINES])
        for i, (part, change, grid, text, _, _) in enumerate(todo):
            for name, path in shown[i]:
                writer.writerow([part, change, grid, TEXTS.index(text) + 1, name, platform.mac_ver()[0],
                                 *read[path]])
    with open(HERE.parent / "data" / "apple_mac_artworks.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["artwork", "condition", "macos", *ENGINES])
        for artwork, _, pictures in art:
            for name, path in pictures:
                writer.writerow([artwork, name, platform.mac_ver()[0], *read[path]])


if __name__ == "__main__":
    main()
