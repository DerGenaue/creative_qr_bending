"""What must a code look like to be found? Codes whose points are all easy to read (the middle is always right), with fine
detail only around the middles. The answers are the data for a simple rule that recreates Apple's detector."""
import cv2
import numpy as np

import pictures
from codes_ab import code, code_text
from lab import Ask, experiment, jittered, maker, tweak

KINDS = ("noise", "stripes", "spots", "rings", "waves")
NEW_KIND = "waves"  # the rule is made without this kind, and without every fourth mixture, and then checked on them
GRAINS, AMOUNTS = (.06, .12, .25, .4), (.1, .2, .35, .5, .8)


@maker
def detail(version, seed, px, kind, grain, amount, strength=1., share=1., middle=.55, dark=0, light=255):
    """grain: size of the detail in points. amount: share of the area around the middles with the wrong tone.
    strength: 1 = fully the other tone. share: of the points that have any. middle: width that stays right.

    noise    small squares at random      stripes  slanted lines across the whole code
    spots    round dots at random         rings    a line around every middle (as wide as amount says)
    waves    the edges of the points wobble"""
    m = code(version, seed)[0]
    n, rng = len(m), np.random.default_rng(seed + 7)
    side = n * px
    at = (np.arange(side) + .5) / px
    u, v = np.meshgrid(at, at)
    off = np.maximum(abs(u % 1 - .5), abs(v % 1 - .5)) * 2  # 0 in the middle of a point, 1 at its edge
    r, c = v.astype(int), u.astype(int)
    if kind == "noise":
        cells = rng.random((int(n / grain) + 2,) * 2)
        wrong = cells[(v / grain).astype(int), (u / grain).astype(int)] < amount
    elif kind == "stripes":
        wrong = ((u + .6 * v) / (2 * grain)) % 1 < amount
    elif kind == "spots":
        # one dot per cell, moved at random; the cell is as large as the amount asks for
        cell = grain * (np.pi / 4 / min(amount, .7)) ** .5
        k = int(n / cell) + 2
        free = max(cell - grain, 0) / 2
        x, y = (rng.uniform(-free, free, (k, k)) for _ in range(2))
        i, j = (v / cell).astype(int), (u / cell).astype(int)
        wrong = np.hypot(u - (j + .5) * cell - x[i, j], v - (i + .5) * cell - y[i, j]) < grain / 2
    elif kind == "rings":
        first = middle + (1 - middle) * .1
        wrong = (off > first) & (off < first + (1 - middle) * .9 * amount)
    else:
        push = amount * .45
        wave = lambda a, b: push * np.sin(2 * np.pi * a / (4 * grain) + 9 * np.sin(b))
        r2, c2 = ((x + w).astype(int).clip(0, n - 1) for x, w in ((v, wave(u, r)), (u, wave(v, c))))
        wrong = m[r2, c2] != m[r, c]
    layout = code(version, seed)[1]
    bent = (layout.kind == "") & (rng.random((n, n)) < share)
    wrong &= bent[r, c] & (off > middle)
    ink = m[r, c].astype(float)
    ink = np.where(wrong, ink + (1 - 2 * ink) * strength, ink)
    picture = np.pad(light + (dark - light) * ink, 4 * px, constant_values=light)
    return (picture + .5).clip(0, 255).astype(np.uint8)


def ask(seed, kind, **how):
    return Ask("detail", {"seed": seed, "kind": kind, **how}, code_text(seed))


@experiment(order=5, most=700)
def detail_steps(lab):
    """One kind of detail at a time: how much is allowed, and does its size matter?"""
    keys = [(version, k, g, a) for version in (13, 20) for k in KINDS for g in GRAINS for a in AMOUNTS if k != "rings" or g == .12]
    asks = [jittered(ask(10 * lab.seed + i, k, version=version, px=16, grain=g, amount=a), i) for version, k, g, a in keys for i in (1, 2)]
    got = yield asks
    table = {}
    for i, (version, k, g, a) in enumerate(keys):
        table.setdefault((version, k), {}).setdefault(g, []).append(sum(bool(x.read) for x in got[2 * i:2 * i + 2]))
    for (version, k), rows in table.items():
        lab.finding("detail steps", f"version {version}, {k}: of 2 codes read, by size of the detail (points), for {AMOUNTS} wrong around the middles", rows)


@experiment(order=6, most=1000)
def detail_mixtures(lab):
    """Everything varied at random: the data for the rule and for its check."""
    rng, asks = lab.rng("detail"), []
    for i in range(900):
        kind = str(rng.choice(KINDS))
        version, px = int(rng.choice([7, 10, 13, 16, 20])), int(rng.choice([5, 7, 9, 12]))
        dark, light = sorted(rng.integers(0, 256, 2).tolist())
        if light - dark < 90:
            dark, light = 0, 255
        how = dict(version=version, px=px, grain=round(float(np.exp(rng.uniform(np.log(.06), np.log(.5)))), 3), amount=round(float(rng.uniform(.05, .9)), 3),
                   strength=round(float(rng.uniform(.3, 1)), 3), share=round(float(rng.uniform(.3, 1)), 3), middle=round(float(rng.uniform(.5, .75)), 3),
                   dark=dark, light=light)
        one = ask(100 * lab.seed + i % 12, kind, **how)
        one.note["check"] = kind == NEW_KIND or i % 4 == 0  # never used to make the rule
        asks.append(one)
    reads = []
    for i in range(0, len(asks), 150):
        reads += [g.read for g in (yield asks[i:i + 150])]
    for kind in KINDS:
        here = [bool(r) for a, r in zip(asks, reads) if a.params["kind"] == kind]
        lab.finding("detail mixtures", f"{kind}: how many random mixtures read?", f"{sum(here)} of {len(here)}")


@maker
def handheld(name, px, turn=0, tilt=0, focus=0, motion=0, way=0, noise=0, seed=0):
    """An untouched artwork as a hand-held phone sees it, roughly. px: pixels per point (the distance), focus: blur in points,
    motion: length of the motion blur in points, way: its direction in degrees, noise: grey levels."""
    out = pictures.art(name, view={"px": px, "page": .25, "turn": turn, "tilt": tilt, "blur": focus})
    long = motion * px
    if long > 1:
        k, a = np.zeros((2 * int(long / 2 + 1) + 1,) * 2, np.float32), np.radians(way)
        mid = len(k) // 2
        for t in np.linspace(-long / 2, long / 2, 8 * len(k)):  # a line, drawn softly
            x, y = mid + t * np.cos(a), mid + t * np.sin(a)
            i, j = int(y), int(x)
            for di, dj, w in ((0, 0, (1 - y % 1) * (1 - x % 1)), (0, 1, (1 - y % 1) * (x % 1)), (1, 0, (y % 1) * (1 - x % 1)), (1, 1, (y % 1) * (x % 1))):
                if i + di < len(k) and j + dj < len(k):
                    k[i + di, j + dj] += w
        out = cv2.filter2D(out, -1, k / k.sum(), borderType=cv2.BORDER_REPLICATE)
    return tweak(out, round(noise), seed=seed)


@experiment(order=1.8, most=700)
def moving_phone(lab):
    """A phone that is moved a little looks many times: in how many views does an untouched artwork read, and which help?
    Also the check for the recreated detector, never used to make it."""
    rng, views = lab.rng("moving phone"), []
    for i in range(40):
        how = {"px": round(float(rng.uniform(3.5, 11)), 2), "turn": round(float(rng.uniform(-12, 12)), 1), "tilt": round(float(rng.uniform(0, 20)), 1),
               "focus": round(float(rng.uniform(0, .35)), 3), "motion": 0, "noise": int(rng.integers(0, 7)), "seed": i}
        if i % 2:
            how.update(motion=round(float(rng.uniform(.2, 1.4)), 2), way=int(rng.integers(0, 180)))
        views.append(how)
    for name in pictures.NAMES:
        got = yield [Ask("handheld", {"name": name, **view}, pictures.TEXT, {"check": True}) for view in views]
        still, moved = ([bool(g.read) for g in got[k::2]] for k in (0, 1))
        lab.finding("moving phone", f"{name}: how many of 20 still and 20 motion-blurred views read?", [sum(still), sum(moved)],
                    old=sum(g.old == pictures.TEXT for g in got), reads_at=[v for v, g in zip(views, got) if g.read][:8])
