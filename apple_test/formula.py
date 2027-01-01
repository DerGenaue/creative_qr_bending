"""After the run: a check for new pictures, without a Mac.

    python apple_test/formula.py LOG.jsonl ... [--ask DETECTOR]

Redraws the mixtures and single freedoms of a log, measures each picture, and learns from the answers what a
picture must look like to be read. Checked on pictures it hasn't seen and on the gallery. The answers for the gallery
come from data/apple_mac_artworks.csv, or from a detector here (to rehearse with the known libraries)."""
import argparse
import csv
import json
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import freedoms
import pictures
from codes_ab import code
from creative_qr_bending.layout import Layout

PX = 8  # every code is straightened to this many pixels per point
# all 0 when perfect, and larger when worse
MEASURES = ("misread", "misread_by_area", "dark_width", "light_width", "contrast", "tones_overlap", "calm", "strip",
            "markers", "small_markers", "lines", "grey", "unlike_a_plain_code", "grid", "few_pixels")


def measure(picture, corners, matrix):
    """Numbers for a picture whose code is known. corners: top left, top right, bottom right, bottom left."""
    n = len(matrix)
    layout = Layout((n - 17) // 4)
    grey = (cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY) if picture.ndim == 3 else picture).astype(np.float32)
    px = np.linalg.norm(corners[1] - corners[0]) / n
    if px > PX: grey = cv2.GaussianBlur(grey, (0, 0), .3 * px / PX)
    a, b = 0, n * PX
    flat = cv2.warpPerspective(grey, cv2.getPerspectiveTransform(np.float32(corners), np.float32([[a, a], [b, a], [b, b], [a, b]])), (b, b),
                               flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    near = np.ones((5 * PX,) * 2, np.uint8)
    low, high = cv2.erode(flat, near), cv2.dilate(flat, near)
    middle = (low + high) / 2
    cut = lambda p: p.reshape(n, PX, n, PX).transpose(0, 2, 1, 3)
    cells, mid, span = cut(flat), cut(middle).mean((2, 3)), cut(high - low).mean((2, 3))
    core, mean, kind = cells[:, :, 3:5, 3:5].mean((2, 3)), cells.mean((2, 3)), layout.kind
    data = kind == ""
    wrong = lambda dark: layout.wrong_bytes(dark != matrix).max() / layout.repairable
    right = np.sqrt(((cells < mid[..., None, None]) == matrix[..., None, None]).mean((2, 3)))
    ideal = np.where(matrix, 0., 1.)
    k = np.ones((7, 7), np.uint8)
    calm = (cv2.dilate(mean, k) - cv2.erode(mean, k))[3:-3, 3:-3] < 25
    bad = (core < mid) != matrix
    share = lambda name: float(bad[kind == name].mean()) if (kind == name).any() else 0.
    plain = ideal.repeat(PX, 0).repeat(PX, 1)
    light, dark = np.percentile(core[data & ~matrix], 10), np.percentile(core[data & matrix], 90)
    return [min(wrong(core < mid), 2), min(wrong(mean < mid), 2), 1 - float(np.percentile(right[matrix & data], 25)),
            1 - float(np.percentile(right[~matrix & data], 25)), float(np.clip(1 - np.percentile(span[data], 10) / 128, 0, 1)),
            float(np.clip(dark - light, 0, 128)) / 128, float(calm.mean()), float(((cells < mid[..., None, None])[kind == "border"]).mean()),
            1 - float(right[kind == "finder"].mean()), share("alignment"), share("timing"),
            float((abs(flat - middle) < .25 * (high - low)).mean()), 1 - float(np.nan_to_num(np.corrcoef(flat.ravel() + 1e-3 * plain.ravel(), plain.ravel())[0, 1])),
            (n - 45) / 52, float(np.clip(1 - np.log2(px / 1.5) / 2, 0, 1))]


def place(size, params):
    """Corners of the code in a picture of bent(), which always puts it in the middle."""
    n, px = 17 + 4 * params["version"], params["px"]
    wide = n * px * (params["small"] / px if "small" in params else 1)
    a, b = (size - wide) / 2, (size + wide) / 2
    return np.float32([[a, a], [b, a], [b, b], [a, b]])


def from_log(row):
    p = row["params"]
    if row["maker"] == "art":  # an artwork with changes
        a, view = pictures.load(p["name"]), p.get("view") or {}
        scale = view["px"] / a.px if view.get("px") else 1
        edge = round(view.get("page", 0) * round(len(a.pic) * scale))
        return measure(pictures.art(**p), a.corners * scale + edge, a.m)
    picture = freedoms.bent(**p)
    n = 17 + 4 * p["version"]
    matrix = code(p["version"], p["seed"], round(p.get("calm", 0) * n), False)[0]
    return measure(picture, place(len(picture), p), matrix)


def gallery(name):
    """[(view, picture, measures)] of one artwork at the three sizes of run.py."""
    a = pictures.load(name)
    out = []
    for width in (1000, 500, 300):
        f = width / a.pic.shape[1]
        shown = cv2.resize(a.pic, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f != 1 else a.pic
        out.append((f"file, {width} px wide", shown, measure(shown, a.corners * f, a.m)))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("logs", nargs="+")
    parser.add_argument("--ask")
    args = parser.parse_args()
    rows = [json.loads(line) for log in args.logs for line in open(log, encoding="utf-8") if line.startswith('{"t"')]
    rows = [r for r in rows if r["kind"] == "ask" and r["read"] is not None and (
        r["maker"] == "bent" and r["experiment"] in ("mixtures", "limits", "together") and "only" not in r["params"] or
        r["maker"] == "art" and not {"turn", "tilt", "shift"} & set(r["params"].get("view") or {}))]
    with ProcessPoolExecutor(6) as pool:
        x = np.array(list(pool.map(from_log, rows, chunksize=16)), float)
        art = dict(zip(pictures.NAMES, pool.map(gallery, pictures.NAMES)))
    y, mixed = np.array([r["read"] for r in rows], float), np.array([r["experiment"] == "mixtures" for r in rows])
    # variants of one picture must not be on both sides, so the split goes by what was drawn
    group = np.array([zlib.crc32(json.dumps(r["params"], sort_keys=True).encode()) % 3 for r in rows])
    of = np.array([r["params"]["name"] if r["maker"] == "art" else "" for r in rows])
    test = mixed & (group == 2)
    w, c = freedoms.fit(x[group != 2], y[group != 2])
    print(f"{len(rows)} pictures, {y.mean():.0%} read, {(of != '').sum()} of them changed artworks")
    print("budget 100, costs:", {k: round(float(v / max(c, .1) * 100)) for k, v in sorted(zip(MEASURES, w), key=lambda p: -p[1]) if v})
    print("mixtures it hasn't seen:", test.sum(), freedoms.judge(c - x[test] @ w, y[test]))
    # for each artwork: learned from everything except that artwork
    without = {k: freedoms.fit(x[of != k], y[of != k]) for k in art}
    changed = np.flatnonzero(of != "")
    if len(changed):
        s = np.array([without[of[i]][1] - x[i] @ without[of[i]][0] for i in changed])
        print("changed artworks, each unknown to the formula:", len(changed), freedoms.judge(s, y[changed]))
    if args.ask:
        from detectors import SERVE
        look = SERVE[args.ask]()[0]
        known = {(k, v): any(a.get("text") for a in look(p)) for k, views in art.items() for v, p, _ in views}
    else:
        known = {}
        for r in csv.DictReader(open(Path(__file__).parent.parent / "data" / "apple_mac_artworks.csv")):
            for k, v in pictures.NAMES.items():
                if r["artwork"] == v: known[k, r["condition"]] = r["vision_r4"] == "yes"
    keys = [(k, v) for k, views in art.items() for v, _, _ in views if (k, v) in known]
    ay = np.array([known[q] for q in keys], float)
    score = np.array([without[k][1] - np.dot(m, without[k][0]) for k, views in art.items() for v, _, m in views if (k, v) in known])
    print("gallery:", len(keys), freedoms.judge(score, ay))
    for k in art:
        print(f"  {k:12}", *(f"{'read' if known[q] else 'no':4} said {s:5.1f} |" for q, s in zip(keys, score) if q[0] == k))


if __name__ == "__main__":
    main()
