"""Builds apple_test/iphone.html: a short test of the iPhone camera, on the cases where it matters.

    python apple_test/page.py        after run.py, which gives the Mac results stored in the page
"""
import csv
import json
import random
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = "https://k47.example.com"
GRID = {"45": {}, "69": {"grid": 1}, "97": {"grid": 2}}

# (part, change, grid): the two Mac decoders disagree, or the result is surprising
CODES = [
    ("control", "plain code", "45"), ("control", "plain code", "97"), ("control", "unreadable on purpose", "45"),
    ("colour", "contrast 1.25:1", "45"), ("points", "dark points as dots 0.3", "69"),
    ("points", "0.5 wide on mid grey", "97"), ("corner markers", "turned 15 degrees", "45"),
    ("corner markers", "heart centre", "69"), ("corner markers", "ring 0.5 thick, centre 3", "45"),
    ("corner markers", "round", "45"), ("corner markers", "gap in ring facing next marker", "45"),
    ("dotted lines", "all light", "97"), ("small markers, except bottom right", "noise", "97"),
    ("small markers, except bottom right", "moved diagonally by 1", "45"),
    ("small markers, bottom right", "blank", "97"), ("small markers, bottom right", "moved diagonally by 1", "45"),
    ("strip around corner markers", "25% dark", "45"), ("quiet zone on a dark page", "0 points", "45"),
    ("whole code", "inverted", "45"),
]
ARTWORKS = ["ocean_dusk", "europe_at_night", "night_shift_truck", "nothing_but_the_bolt",
            "magnet_iron_filings_static", "windscreen_wiper", "liquid"]


def share(rows, engine):
    return f"{sum(r[engine] == 'yes' for r in rows)}/{len(rows)}"


def main():
    import sys
    sys.path.insert(0, str(HERE))
    from cases import cases
    known = {(part, change): (code, extra) for part, change, code, extra in cases()}
    with open(HERE.parent / "data" / "apple_mac.csv", encoding="utf-8") as file:
        mac = list(csv.DictReader(file))
    with open(HERE.parent / "data" / "apple_mac_artworks.csv", encoding="utf-8") as file:
        art = list(csv.DictReader(file))
    jobs = [{"code": {**known[p, c][0], **GRID[g]}, "extra": known[p, c][1], "text": TEXT} for p, c, g in CODES]
    svgs = json.loads(subprocess.run(["node", str(HERE / "draw.js")], input=json.dumps(jobs), check=True,
                                     capture_output=True, text=True).stdout)
    items = []
    for (part, change, grid), svg in zip(CODES, svgs):
        rows = [r for r in mac if (r["part"], r["change"], r["points_per_side"]) == (part, change, grid)]
        items.append({"part": part, "change": change, "grid": grid, "html": svg,
                      "classic": share(rows, "vision_r1"), "new": share(rows, "vision_r4")})
    for name in ARTWORKS:
        path = next((HERE.parent / "gallery").glob(f"depotcharge_qr_{name}.*"))
        rows = [r for r in art if r["artwork"] == name]
        items.append({"part": "artwork", "change": name, "grid": "",
                      "html": f'<img src="../gallery/{path.name}" alt="">',
                      "classic": share(rows, "vision_r1"), "new": share(rows, "vision_r4")})
    random.Random(1).shuffle(items)
    page = (HERE / "page.html").read_text(encoding="utf-8")
    (HERE / "iphone.html").write_text(page.replace("/*ITEMS*/[]", json.dumps(items)), encoding="utf-8")
    print(len(items), "codes in", HERE / "iphone.html")


if __name__ == "__main__":
    main()
