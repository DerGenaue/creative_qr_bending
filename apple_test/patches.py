"""Do a few patches of specks (found by places.py with only two views per step) really make the artworks readable?"""
import cv2
import numpy as np

import decoy
import pictures
from lab import Ask, experiment, maker, tweak
from places import BIG, ask
from subtle import NAMES

FOUND = {  # parts with specks, as two Macs found them
    'sheep': [[1, 3, 20, 26, 27, 29, 35, 43, 49], [3, 10, 17, 28]],
    'ripple': [[27], [27]],
    'static': [[26, 55], [3, 26, 53]],
    'ocean': [[0, 2, 3, 6, 8, 11, 12, 17, 18, 20, 31, 33, 35, 40, 50, 51], [1, 8, 17, 20, 24, 34, 40, 58, 59]],
    'snow': [[7, 8, 58, 61], [15, 45, 55, 61]],
    'newspaper': [[6, 8, 9, 11, 12, 14, 16, 18, 20, 21, 32, 34, 36, 37, 38, 48, 49, 54, 55, 58, 60], [1, 12, 15, 16, 18, 20, 22, 24, 25, 28, 34, 35, 38, 40, 48, 49, 51, 52, 55, 56, 60]],
    'europe': [[1, 5, 16, 19, 31, 53, 57], [0, 2, 3, 4, 11, 17, 22, 31, 33, 44, 45, 46, 54, 61]],
    'bolt': [[25, 38], [5, 14, 19, 23, 25, 27, 39, 46, 51, 55]],
    'night': [[24, 27, 33, 42], [10, 25, 27, 42]],
}


@maker
def phone(how, px, turn=0, tilt=0, focus=0, motion=0, way=0, noise=0, seed=0):
    """decoy(**how) on a white page as a hand-held phone sees it. px: pixels per point, turn and tilt in degrees,
    focus and motion: blur in points, way: direction of the motion in degrees."""
    picture = decoy.decoy(**how)
    a, side = pictures.load(how["name"]), max(picture.shape[:2])
    scale = px / a.px
    n = int(side * scale * 1.5)
    t, lean = np.radians(turn), np.radians(tilt)
    corners = []
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = x * np.cos(t) - y * np.sin(t), x * np.sin(t) + y * np.cos(t)
        near = 1 / (1 + .25 * y * np.sin(lean))  # seen from four half sides away
        corners.append([n / 2 + x * near * side * scale / 2, n / 2 + y * np.cos(lean) * near * side * scale / 2])
    if scale < 1:  # so that nothing flickers when it gets smaller
        picture = cv2.GaussianBlur(picture, (0, 0), .45 / scale)
    h, w = picture.shape[:2]
    move = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(corners))
    out = cv2.warpPerspective(picture, move, (n, n), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    if focus * px > .3:
        out = cv2.GaussianBlur(out, (0, 0), focus * px)
    long = int(motion * px) | 1
    if long > 1:
        k = np.zeros((long, long), np.float32)
        k[long // 2] = 1
        k = cv2.warpAffine(k, cv2.getRotationMatrix2D((long // 2, long // 2), way, 1), (long, long))
        out = cv2.filter2D(out, -1, k / k.sum(), borderType=cv2.BORDER_REPLICATE)
    return tweak(out, noise, seed=seed)


def variants(name):
    one, two = FOUND[name]
    return {"first find": {"tiles": one}, "second find": {"tiles": two}, "both": {"tiles": sorted({*one, *two})},
            "both, own colours": {"tiles": sorted({*one, *two}), "colours": "own"}, "both, 0.7 opaque": {"tiles": sorted({*one, *two}), "share": .7}}


@experiment(order=.4, most=700)
def patches(lab):
    jobs = [(n, s, k) for n in NAMES for s in variants(n) for k in range(9)]
    got = yield [ask(lab, n, k, **variants(n)[s]) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("patches", f"{n}: specks only in the found patches, of 9 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in variants(n)})


@experiment(order=.5, most=900)
def phones(lab):
    rng, views = lab.rng("phones"), []
    for i in range(20):
        v = {"px": round(float(rng.uniform(4, 11)), 2), "turn": round(float(rng.uniform(-12, 12)), 1), "tilt": round(float(rng.uniform(0, 20)), 1),
             "focus": round(float(rng.uniform(0, .3)), 3), "noise": int(rng.integers(0, 6)), "seed": i}
        views.append({**v, "motion": round(float(rng.uniform(.2, 1)), 2), "way": int(rng.integers(0, 180))} if i % 2 else v)
    series = {"untouched": lambda n: {"wide": 0}, "specks everywhere": lambda n: {}, "both finds": lambda n: variants(n)["both"],
              "both finds, own colours": lambda n: variants(n)["both, own colours"]}
    jobs = [(n, s, i) for n in NAMES for s in series for i in range(20)]
    got = yield [Ask("phone", {"how": {"name": n, **BIG, **series[s](n)}, **views[i]}, pictures.TEXT) for n, s, i in jobs]
    for n in NAMES:
        lab.finding("phones", f"{n}: a hand-held phone, of 20 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series})
