"""Which fine detail keeps an artwork from being read? Simple changes of the finished bitmap, one at a time and together.
Also: do moved markers move Apple's grid?"""
from functools import lru_cache

import cv2
import numpy as np

import pictures
from lab import Ask, experiment, jittered, maker

# heads to scene: only for the sheep, by colour. The rest works on every artwork.
SHEEP = ("heads", "shades", "shadows", "ground", "scene")
COMMON = ("specks", "outlines", "mistakes")
OTHERS = ("bolt", "static", "europe", "newspaper", "night", "ripple", "snow")

SCENE = ([(515, 30), (860, 30), (860, 100), (625, 370), (500, 340)], [(495, 325), (625, 365), (480, 700), (365, 650)])  # in 1000 px


def ellipse(px, wide):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(wide * px) | 1),) * 2)


def without_specks(picture, mid, most):
    """Takes away light and dark spots smaller than `most` pixels: they get the usual colour around them."""
    grey = pictures.grey(picture).astype(np.float32)
    around, out = cv2.medianBlur(picture, 21), picture.copy()
    for spot in (grey > mid, grey <= mid):
        _, label, stats, _ = cv2.connectedComponentsWithStats(spot.astype(np.uint8), connectivity=8)
        small = stats[:, cv2.CC_STAT_AREA] < most
        small[0] = False
        here = cv2.dilate(small[label].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        out[here] = around[here]
    return out


@lru_cache(64)
def cleaned(name, parts):
    """The artwork without these parts of its detail. Markers and lines stay, apart from that."""
    a = pictures.load(name)
    out, data = a.pic.copy(), a.data
    b, g, r = (out[..., i].astype(int) for i in range(3))
    usual = {side: np.median(a.pic[data & (a.dark == side)], 0) for side in (True, False)}
    if "ground" in parts:  # one tone instead of stripes
        out[data & a.dark & (b > r + 8)] = usual[True]
    if "shades" in parts:  # every sheep in one tone
        out[data & ~a.dark & (abs(r - b) < 40) & (r > 150)] = usual[False]
    if "heads" in parts:  # the reddish dark pixels get the tone the point needs
        head = cv2.dilate((data & (r > b - 2) & (r < 130) & (r > g + 4)).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        out[head & data] = np.where(a.want[head & data][:, None], usual[True], usual[False])
    if "shadows" in parts:  # darker than the ground
        out[data & a.dark & (pictures.grey(a.pic) < np.median(a.g[data & a.dark]) - 6)] = usual[True]
    if "scene" in parts:  # truck and headlights: plain code in the colours nearby
        here = np.zeros(data.shape, np.uint8)
        for shape in SCENE:
            cv2.fillPoly(here, [np.int32(np.array(shape) * len(out) / 1000)], 1)
        out[(here > 0) & data] = a.own_plain[(here > 0) & data]
    if "mistakes" in parts:  # large areas in the picture's own colours, but as plain code
        big = cv2.morphologyEx((a.dark != a.want).astype(np.uint8), cv2.MORPH_OPEN, ellipse(a.px, .6)) > 0
        big = cv2.dilate(big.astype(np.uint8), ellipse(a.px, 1)) > 0
        out[big & data] = a.own_plain[big & data]
    if "specks" in parts:
        out = np.where(data[..., None], without_specks(out, a.mid, .12 * a.px ** 2), out)
    if "outlines" in parts:  # rounder shapes: what is finer than a third of a point goes
        out = np.where(data[..., None], cv2.medianBlur(out, int(.45 * a.px) | 1), out)
    return out.astype(np.uint8)


def moved(picture, a, which, across, down):
    """Moves markers by parts of a point, together with their light strip. which: right, bottom, big, last, small."""
    n, out = a.n, picture.copy()
    last = [(n - 9, n - 9, 5)]
    spots = {"right": [(-1, n - 8, 9)], "bottom": [(n - 8, -1, 9)], "last": last,
             "small": [(y - 2, x - 2, 5) for y, x in pictures.Layout((n - 17) // 4).alignment]}
    spots["big"] = [(-1, -1, 9), *spots["right"], *spots["bottom"]]
    shifted = cv2.warpAffine(picture, np.float32([[1, 0, across * a.px], [0, 1, down * a.px]]), picture.shape[1::-1],
                             flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    for y, x, wide in spots[which]:
        here = (a.v > y + .5) & (a.v < y + wide - .5) & (a.u > x + .5) & (a.u < x + wide - .5)
        out[here] = shifted[here]
    return out


@maker
def part(name, without=(), move=None, plain=False):
    """without: see cleaned(). move: [which markers, across, down] in points. plain: the plain code instead of the picture."""
    a = pictures.load(name)
    out = a.ideal if plain else cleaned(name, tuple(without))
    return moved(out, a, *move) if move else out


def parts_of(name):
    return SHEEP + COMMON if name == "sheep" else COMMON


def ask(name, **how):
    return Ask("part", {"name": name, **how}, pictures.TEXT)


def views(lab, asks, count=10):
    """How many of `count` slightly changed views read, for every picture."""
    got = yield [jittered(a, 20 * lab.seed + k) for a in asks for k in range(count)]
    return [sum(bool(g.read) for g in got[i:i + count]) for i in range(0, len(got), count)]


@experiment(order=2, most=900)
def sheep_parts(lab):
    """Every combination that answers: does one part suffice, and is one part needed?"""
    every = parts_of("sheep")
    sets = [(), every] + [(p,) for p in every] + [tuple(q for q in every if q != p) for p in every]
    sets += [(p, q) for i, p in enumerate(every) for q in every[i + 1:]]
    reads = yield from views(lab, [ask("sheep", without=list(s)) for s in sets])
    for s, n in zip(sets, reads):
        lab.finding("sheep parts", f"sheep without {' + '.join(s) or 'nothing'}: how many of 10 views read?", n)
    lab.finding("sheep parts", "best, smallest first", [[list(s), n] for s, n in sorted(zip(sets, reads), key=lambda t: (-t[1], len(t[0])))][:12])


@experiment(order=3, most=600)
def other_parts(lab):
    """The same for the other artworks that fail, with the changes that work everywhere."""
    sets = [(), COMMON, *[(p,) for p in COMMON], ("specks", "outlines")]
    reads = yield from views(lab, [ask(n, without=list(s)) for n in OTHERS for s in sets], 8)
    for i, name in enumerate(OTHERS):
        lab.finding("other parts", f"{name}: how many of 8 views read without these parts?",
                    {" + ".join(s) or "nothing": r for s, r in zip(sets, reads[i * len(sets):])})


@experiment(order=4, most=700)
def moved_markers(lab):
    """Does a moved marker help the picture, and do the reported corners follow it?"""
    moves = [[w, x, y] for w, x, y in (("right", 1, 0), ("bottom", 0, 1), ("last", 1, 1), ("small", 1, 1), ("big", 1, 1))]
    moves = [[w, round(s * x, 2), round(s * y, 2)] for w, x, y in moves for s in (-.3, -.15, .15, .3)]
    reads = yield from views(lab, [ask("sheep", move=m) for m in moves])
    for m, n in zip(moves, reads):
        lab.finding("moved markers", f"sheep with markers moved {m}: how many of 10 views read?", n)
    a = pictures.load("sheep")
    got = yield [jittered(ask("sheep", plain=True, **({"move": m} if m else {})), 0) for m in [None, *moves]]
    corners = [np.array(g.more["corners"], float) if g.read and np.size(g.more.get("corners")) == 8 else None for g in got]
    for m, c in zip(moves, corners[1:]):
        lab.finding("moved markers", f"plain code with markers moved {m}: how far do the reported corners move, in points?",
                    None if c is None or corners[0] is None else np.round((c - corners[0]) / a.px, 2).tolist())
