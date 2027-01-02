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


# Second round: decoys that share the big code's place instead of lying beside it.

def fake(version, seed=0):
    """A whole code with real markers and lines but random data, True = dark"""
    kind = Layout(version).kind
    n = 17 + 4 * version
    dark = np.random.default_rng(seed).random((n, n)) < .5
    def rings(r, c, half):
        for y in range(-half - 1, half + 2):
            for x in range(-half - 1, half + 2):
                if 0 <= r + y < n and 0 <= c + x < n:
                    d = max(abs(y), abs(x))
                    dark[r + y, c + x] = d in (0, 1, 3) if half == 3 else d in (0, 2)
    line = np.arange(n) % 2 == 0
    dark[6], dark[:, 6] = line, line
    for r in range(n):
        for c in range(n):
            if kind[r, c] == "align" and all(0 <= r + d < n and 0 <= c + d < n and kind[r + d, c + d] == "align" for d in (-2, 2)) \
                    and kind[r - 2, c + 2] == kind[r + 2, c - 2] == "align":
                keep = dark.copy()
                rings(r, c, 2)
                out = np.ones((n, n), bool)
                out[r - 2:r + 3, c - 2:c + 3] = False
                dark[out] = keep[out]
    for r, c in ((3, 3), (3, n - 4), (n - 4, 3)):
        rings(r, c, 3)
    return dark


def draw(out, dark, y, x, side, strength=1., border=2):
    """Blends a code into the picture, its outer edge (with border) at y, x"""
    m = np.pad(dark, border)
    small = cv2.resize(np.where(m, 0, 255).astype(np.uint8).repeat(16, 0).repeat(16, 1), (side, side), interpolation=cv2.INTER_AREA)
    y, x = round(np.clip(y, 0, len(out) - side)), round(np.clip(x, 0, out.shape[1] - side))
    old = out[y:y + side, x:x + side].astype(float)
    out[y:y + side, x:x + side] = np.round(old * (1 - strength) + small[..., None] * strength).astype(np.uint8)


@maker
def lure(name, how="", version=1, strength=1., wide=6, gap=4):
    """how: veil = one faint fake over the whole picture, hole = the picture lies in the middle of a larger fake, twin = a fake of the same kind next to it,
    eyes = a tiny fake in the centre of each corner marker, seats = one on every small marker, ends = one on the bottom right small marker."""
    a = pictures.load(name)
    out, n, px = a.pic.copy(), a.n, a.px
    top, left = min(c[1] for c in a.corners), min(c[0] for c in a.corners)
    if how == "veil":
        draw(out, fake(version), top, left, round(n * px), strength, 0)
    elif how in ("hole", "twin"):
        edge = round((n + gap * 2 + 8) * px) if how == "twin" else round(wide * px) + round(gap * px)
        big = cv2.copyMakeBorder(out, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        if how == "twin":
            draw(big, fake(version), top + edge, left + edge + (n + gap) * px, round(n * px), 1, 0)
            return big[edge:edge + len(out)]
        ring = np.full_like(big, 255)
        draw(ring, fake(version), px, px, len(big) - 2 * round(px), 1, 0)
        ring[edge - round(gap * px) + 0:len(big) - edge + round(gap * px), edge - round(gap * px):big.shape[1] - edge + round(gap * px)] = 255
        ring[edge:edge + len(out), edge:edge + out.shape[1]] = out
        return ring
    elif how:
        ends = [(3.5, 3.5), (3.5, n - 3.5), (n - 3.5, 3.5)]
        from small import spots
        seats = [(r + .5, c + .5) for r, c in spots(n)]
        at = ends if how == "eyes" else seats if how == "seats" else [max(seats)]
        flip = cv2.getPerspectiveTransform(np.float32([[0, 0], [n, 0], [n, n], [0, n]]), np.float32(a.corners))
        for i, (r, c) in enumerate(at):
            x, y = cv2.perspectiveTransform(np.float32([[[c, r]]]), flip)[0, 0]
            side = round(wide * px)
            draw(out, tiny("fake", i), y - side / 2, x - side / 2, side, 1, 1)
    return out


LURES = {"nothing": {}, **{f"veil, {17 + 4 * v} points, {s:.0%}": {"how": "veil", "version": v, "strength": s} for v in (1, 3, 7) for s in (.1, .2, .35)},
         "in a larger fake, rim 12": {"how": "hole", "version": 7, "wide": 12}, "in a larger fake, rim 20": {"how": "hole", "version": 9, "wide": 20},
         "in a larger fake, rim 20, no gap": {"how": "hole", "version": 9, "wide": 20, "gap": 1},
         "twin of 21 points": {"how": "twin", "version": 1}, "twin of 45 points": {"how": "twin", "version": 7},
         "tiny ones in the corner markers": {"how": "eyes", "wide": 3}, "tiny ones on the small markers": {"how": "seats", "wide": 5},
         "larger ones on the small markers": {"how": "seats", "wide": 8}, "on the bottom right small marker": {"how": "ends", "wide": 6}}


@experiment(order=.4, most=700)
def lures(lab):
    jobs = [(n, s, k) for n in NAMES for s in LURES for k in range(3)]
    got = yield [Ask("lure", {"name": n, **LURES[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("lures", f"{n}: with other decoys, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in LURES})
