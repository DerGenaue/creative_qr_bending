"""Draws the example pictures of docs/apple.md.

    python apple_test/figures.py
"""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from creative_qr_bending.picture import save_picture, svg_to_picture

from cases import cases

HERE = Path(__file__).resolve().parent
FIGURES = {
    "corners": [("round", "fine"), ("ring of 16 dots (round)", "fine"), ("only top left marker round", "fine"),
                ("ring 0.5 thick, centre 3", "risky"), ("gap in ring facing next marker", "fails"),
                ("top left marker has no ring", "fails")],
    "small-markers": [("all light", "fine"), ("except|noise", "fine"), ("markers, bottom right|blank", "fine"),
                      ("except|moved diagonally by 1", "fails on 45 x 45"), ("markers, bottom right|moved diagonally by 1", "often fails")],
}


def tint(code, name):
    """Colours the part that the picture is about red: dark stays darker than light."""
    if name == "all light":
        areas = [(8, 6, 29, 1), (6, 8, 1, 29)]  # column, row, width, height
    else:
        corner = [(38, 38)]
        others = [(6, 22), (22, 6), (22, 22), (22, 38), (38, 22)]
        areas = [(c - 2, r - 2, 5 + ("moved" in name), 5 + ("moved" in name))
                 for r, c in (corner if name.startswith("markers, bottom") else others)]
    red = code.copy()
    for column, row, width, height in areas:
        x, y = 20 + 10 * column, 20 + 10 * row
        part = red[y:y + 10 * height, x:x + 10 * width]
        part[:] = np.where(part < 128, np.uint8([0, 0, 150]), np.uint8([170, 170, 255]))
    return red


def main():
    all_cases = cases()

    def find(name):
        part, _, change = name.rpartition("|")
        found = [c for c in all_cases if c[1] == change and (part in c[0] if part else c[0] in ("corner markers", "dotted lines"))]
        assert len(found) == 1, name
        return found[0]

    for figure, wanted in FIGURES.items():
        jobs = [{"code": find(n)[2], "extra": find(n)[3], "text": "https://k47.example.com"} for n, _ in wanted]
        svgs = json.loads(subprocess.run(["node", str(HERE / "draw.js")], input=json.dumps(jobs), check=True,
                                         capture_output=True, text=True).stdout)
        tiles = []
        for (name, verdict), svg in zip(wanted, svgs):
            code = svg_to_picture(svg, 720)[115:605, 115:605]  # the code at 10 pixels per point
            if figure == "small-markers":
                code = tint(code, name)
            tile = np.full((540, 510, 3), 255, np.uint8)
            tile[:490, 10:500] = code
            label = name.rpartition("|")[2]
            if figure == "small-markers":
                label = {"all light": "dotted lines all light", "noise": "other markers: noise",
                         "blank": "bottom-right marker: blank"}.get(label, ("bottom right" if "bottom right|" in name and "except" not in name else "others") + ": moved by 1")
            for y, text in ((510, label), (532, verdict)):
                cv2.putText(tile, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
            tiles.append(tile)
        save_picture(HERE.parent / "docs" / "images" / f"apple-{figure}.png", np.vstack([np.hstack(tiles[:3]), np.hstack((tiles[3:] + [np.full_like(tiles[0], 255)])[:3])]))


if __name__ == "__main__":
    main()
