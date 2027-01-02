"""Daniel's idea: black and white specks that look like a QR code from afar, but lie where nothing is read, between the points.
Does Apple find the artworks then, and still read the picture underneath?"""
import cv2
import numpy as np

import paste  # noqa: F401, its maker
import pictures
from lab import Ask, experiment, maker
from small import GOOD, HARD, small

STYLES = {"nothing": {}, "even, 0.3 wide": {"wide": .3}, "even, 0.45 wide": {"wide": .45}, "even, 0.6 wide": {"wide": .6},
          "random, 0.45 wide": {"wide": .45, "order": "random"}, "random, half of them": {"wide": .45, "order": "random", "some": .5},
          "only black, 0.45 wide": {"wide": .45, "order": "black"}, "only white, 0.45 wide": {"wide": .45, "order": "white"}}


@maker
def decoy(name, wide=0, order="even", some=1, markers=False, data=0, share=1, colours="pure", seed=5, tiles=None, area=None, single=None):
    """Squares `wide` points wide on the corners where four points meet; "even": black and white in turn, so they cancel out.
    some: share of the corners. share: how opaque the specks are. colours: "pure" or the picture's "own" light and dark. tiles: only in these of the 8 x 8 parts.
    single: exactly these corners, as packed bits in hex (see singles.py).
    area: only where the picture is "empty" (one tone for 3 points all around) or "busy". markers: clean small markers. data: how opaque the plain code lies under it."""
    a = pictures.load(name)
    out = small(name, which=None if markers else [], data=data)
    if not wide:
        return out
    r, c = np.rint(a.v).astype(int), np.rint(a.u).astype(int)
    here = a.data & (np.maximum(abs(a.v - r), abs(a.u - c)) < wide / 2)
    rng = np.random.default_rng(seed)
    shape = (a.n + 1, a.n + 1)
    white = {"even": np.indices(shape).sum(0) % 2 > 0, "random": rng.random(shape) < .5,
             "black": np.zeros(shape, bool), "white": np.ones(shape, bool)}[order]
    chosen = rng.random(shape) < some
    if tiles is not None:
        row, column = (np.arange(a.n + 1) * 8 // (a.n + 1) for _ in range(2))
        chosen &= np.isin(row[:, None] * 8 + column, tiles)
    if single:
        chosen = np.unpackbits(np.frombuffer(bytes.fromhex(single), np.uint8))[:chosen.size].reshape(shape) > 0
    if area:
        m = np.pad(np.array(a.m, bool), 1, mode="edge").astype(np.float32)  # the four points around every corner and 3 more
        dark = cv2.blur(m, (8, 8), borderType=cv2.BORDER_REPLICATE)[1:, 1:]
        empty = cv2.dilate(((dark < .001) | (dark > .999)).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        chosen &= empty if area == "empty" else ~empty
    here[here] = chosen[r[here], c[here]]
    light = white[r[here], c[here]][:, None]
    new = np.where(light, 255., 0.) if colours == "pure" else np.where(light, a.own[False][here], a.own[True][here])
    out[here] = ((1 - share) * out[here] + share * new).clip(0, 255) + .5
    return out


@experiment(order=.5, most=700)
def decoys(lab):
    jobs = [(n, m, s, k) for n in GOOD + HARD for m in (False, True) for s in STYLES for k in range(3)]
    got = yield [Ask("decoy", {"name": n, "markers": m, **STYLES[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, m, s, k in jobs]
    for n in GOOD + HARD:
        for m in (False, True):
            lab.finding("decoys", f"{n}, small markers {'clean' if m else 'untouched'}: specks between the points, of 3 views read",
                        {s: sum(bool(g.read) for (a, b, t, _), g in zip(jobs, got) if (a, b, t) == (n, m, s)) for s in STYLES})


@experiment(order=.6, most=80)
def harmless(lab):
    """Do the specks disturb a code that reads anyway?"""
    jobs = [(n, s) for n in ("sheep", "bolt", "ocean") for s in STYLES for _ in range(2)]
    got = yield [Ask("decoy", {"name": n, "markers": True, "data": 1, **STYLES[s]}, pictures.TEXT, jitter=10 * lab.seed + i % 2) for i, (n, s) in enumerate(jobs)]
    for n in ("sheep", "bolt", "ocean"):
        lab.finding("harmless", f"{n} as a plain code: with specks, of 2 views read", {s: sum(bool(g.read) for j, g in zip(jobs, got) if j == (n, s)) for s in STYLES})


@experiment(order=.4, most=150)
def frame(lab):
    """Plain data and clean small markers, and still not read: what else has to be clean?"""
    series = {"nothing else": {}, "corner markers": {"big": 1}, "lines": {"lines": True}, "outline": {"page": True}, "outline 4 wide": {"page": True, "quiet": 4},
              "corners, lines": {"big": 1, "lines": True}, "corners, outline": {"big": 1, "page": True}, "lines, outline": {"lines": True, "page": True},
              "all": {"big": 1, "lines": True, "page": True}, "all, outline 4 wide": {"big": 1, "lines": True, "page": True, "quiet": 4}}
    names = ("ocean", "newspaper", "night")
    jobs = [(n, s, k) for n in names for s in series for k in range(3)]
    got = yield [Ask("pasted", {"name": n, "small": True, "data": 1, **series[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in names:
        lab.finding("frame", f"{n}: plain data, small markers and ... clean, of 3 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series})
