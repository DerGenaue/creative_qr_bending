"""Daniel's idea: a tiny QR code that looks fine but can't be read, on or next to the artwork. Does it make Apple look, and read the big one?"""
import cv2
import numpy as np

import pictures
from creative_qr_bending.layout import Layout
from lab import Ask, experiment, maker

AWAY = 34  # points of white page on every side when something lies next to the code


def tiny(kind, seed=0):
    """21 x 21, True = dark. "fake": real markers and dotted lines, random everything else. "real": says TINY. "noise": no markers."""
    real = cv2.QRCodeEncoder.create().encode("TINY") < 128
    real = real[np.ix_(real.any(1), real.any(0))]
    random = np.random.default_rng(seed).random(real.shape) < .5
    if kind == "noise":
        return random
    return real if kind == "real" else np.where(np.isin(Layout((len(real) - 17) // 4).kind, ("", "format")), random, real)


@maker
def sticker(name, kind="fake", wide=10, spots=(), page=False):
    """spots: middles of the stickers in points, row and column of the picture as it lies, from the code's top left corner.
    wide: points of the big code that one sticker covers, without its light border of 2 small points."""
    a = pictures.load(name)
    out, n = a.pic.copy(), a.n
    top, left = (min(c[1] for c in a.corners), min(c[0] for c in a.corners))
    if page:
        edge = round(AWAY * a.px)
        out = cv2.copyMakeBorder(out, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        top, left = top + edge, left + edge
    for i, (r, c) in enumerate(spots):
        m = np.pad(tiny(kind, i), 2)
        side = round(wide * a.px * 25 / 21)
        small = cv2.resize(np.where(m, 0, 255).astype(np.uint8).repeat(16, 0).repeat(16, 1), (side, side), interpolation=cv2.INTER_AREA)
        y, x = round(top + r * a.px - side / 2), round(left + c * a.px - side / 2)
        y, x = np.clip(y, 0, len(out) - side), np.clip(x, 0, out.shape[1] - side)
        out[y:y + side, x:x + side] = small[..., None]
    return out


def series(n):
    """n: points across the big code"""
    h, side = n / 2, n + 17
    return {"nothing": {}, "white page, nothing": {"page": True},
            "fake to the right, 21 wide": {"page": True, "wide": 21, "spots": [[h, side]]}, "fake to the right, 10 wide": {"page": True, "spots": [[h, n + 9]]},
            "fake below, 21 wide": {"page": True, "wide": 21, "spots": [[side, h]]}, "fake off the corner, 21 wide": {"page": True, "wide": 21, "spots": [[side, side]]},
            "fakes on all four sides": {"page": True, "wide": 21, "spots": [[h, side], [h, -17], [side, h], [-17, h]]},
            "real one to the right, 21 wide": {"page": True, "wide": 21, "kind": "real", "spots": [[h, side]]},
            "only noise to the right": {"page": True, "wide": 21, "kind": "noise", "spots": [[h, side]]},
            "on it: middle, 10 wide": {"spots": [[h, h]]}, "on it: middle, 6 wide": {"wide": 6, "spots": [[h, h]]}, "on it: middle, 14 wide": {"wide": 14, "spots": [[h, h]]},
            "on it: right edge, 10 wide": {"spots": [[h, n - 6]]}, "on it: bottom edge, 10 wide": {"spots": [[n - 6, h]]},
            "on it: real one in the middle": {"kind": "real", "spots": [[h, h]]}, "on it: noise in the middle": {"kind": "noise", "spots": [[h, h]]},
            "on it: four, 6 wide": {"wide": 6, "spots": [[n * .3, h], [h, n * .3], [n * .7, h], [h, n * .7]]}}


NAMES = ("sheep", "ripple", "static", "ocean", "snow", "newspaper", "europe", "bolt", "night")


@experiment(order=.3, most=600)
def stickers(lab):
    jobs = [(n, s, k) for n in NAMES for s in series(21) for k in range(3)]
    got = yield [Ask("sticker", {"name": n, **series(pictures.load(n).n)[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("stickers", f"{n}: with a tiny QR code, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series(21)})
    lab.finding("tiny", "how often was the tiny real one read, of 27?", {s: sum("TINY" in g.texts for (_, b, _), g in zip(jobs, got) if b == s) for s in series(21) if "real" in s})
