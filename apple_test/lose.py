"""When does Apple lose a code that it could read? The blocky sheep code with more and more of the real picture (see rule.py)."""
import numpy as np

import pictures
from lab import Ask, experiment, jittered, maker
from parts import SCENE
from rule import N, pictures, sheep, sheep_ask, swapped

CUTS = [round(i * N / 8) for i in range(9)]
TILES = [(r, c, r2, c2) for r, r2 in zip(CUTS, CUTS[1:]) for c, c2 in zip(CUTS, CUTS[1:])]


def ask(lab, regions, k=0, **how):
    return jittered(sheep_ask(lab, regions, **how), 10 * lab.seed + k)


@experiment(order=1, most=400)
def amount(lab):
    """Is it the amount of real picture, wherever it is?"""
    shares, rng = (.4, .5, .6, .7, .8, .9, 1), lab.rng("amount")
    sets = [(s, [TILES[i] for i in rng.permutation(64)[:round(64 * s)]]) for s in shares for _ in range(16)]
    got = yield [ask(lab, t, i % 4) for i, (s, t) in enumerate(sets)]
    lab.finding("amount", "random eighths of the real picture: how many of 16 read, by share of the picture?",
                {s: sum(bool(g.read) for (q, _), g in zip(sets, got) if q == s) for s in shares})
    got = yield [ask(lab, [box], k) for r in range(36, 70, 3) for k in (0, 1) for box in ((0, 0, r, N), (N - r, 0, N, N), (0, 0, N, r), (0, N - r, N, N))]
    lab.finding("amount", "of 2, real rows/columns from the top, bottom, left, right",
                {r: [sum(bool(got[8 * i + 4 * k + j].read) for k in (0, 1)) for j in range(4)] for i, r in enumerate(range(36, 70, 3))})


@experiment(order=1.2, most=400)
def healed_tiles(lab):
    """Everything real but one eighth: which spot matters? And the other way round: markers and lines are plain anyway."""
    for name, base in (("everything", TILES), ("rows 0 to 52", [(r, c, min(r2, 52), c2) for r, c, r2, c2 in TILES if r < 52])):
        got = yield [ask(lab, [t for t in base if t != gone], k) for gone in base for k in (0, 1, 2)]
        reads = [sum(bool(g.read) for g in got[3 * i:3 * i + 3]) for i in range(len(base))]
        lab.finding("healed tiles", f"{name} real but one eighth: how many of 3 read?", ["".join(map(str, reads[i:i + 8])) for i in range(0, len(reads), 8)])


@maker
def scene(beam=0, truck=0, gain=0, noise=0):
    """The whole real sheep with plain markers. beam, truck: share of the plain code laid over them. gain: how far the beam's
    light parts go to white. noise: nothing but grain in the same place, to compare."""
    import cv2
    a = sheep()[0]
    out, plain = swapped([(0, 0, N, N)]).astype(np.float32), a.own_plain.astype(np.float32)
    for shape, share in zip(SCENE, (beam, truck)):
        here = np.zeros(out.shape[:2], np.uint8)
        cv2.fillPoly(here, [np.int32(np.array(shape) * len(out) / 1000)], 1)
        here = (here > 0) & a.data
        out[here] = (1 - share) * out[here] + share * plain[here]
        if shape is SCENE[0] and gain:
            lit = here & (pictures.grey(out.clip(0, 255).astype(np.uint8)) > 95)
            out[lit] += gain * (250 - out[lit])
    return (out.clip(0, 255) + .5).astype(np.uint8)


@experiment(order=1.4, most=200)
def beam_or_truck(lab):
    series = {"real": {}, **{f"beam plain {s}": {"beam": s} for s in (.25, .5, .75, 1)}, **{f"truck plain {s}": {"truck": s} for s in (.25, .5, .75, 1)},
              **{f"beam brighter {s}": {"gain": s} for s in (.25, .5, .75, 1)}}
    got = yield [Ask("scene", p, pictures.TEXT, jitter=10 * lab.seed + k) for p in series.values() for k in range(6)]
    lab.finding("beam or truck", "real sheep, plain markers: how many of 6 read?", {s: sum(bool(g.read) for g in got[6 * i:6 * i + 6]) for i, s in enumerate(series)})


@experiment(order=2, most=700)
def size_and_page(lab):
    """The untouched artworks: what do size, blur and the page around them change?"""
    sizes, pages, blurs = (4, 5, 6.5, 8, 10, 13), (0, .1, .25, .5), (0, .2, .4)
    for name in ("sheep", "ripple", "circuit", "sand", "bolt", "europe", "static", "snow"):
        keys = [(px, page, blur) for px in sizes for page in pages for blur in (blurs if page in (0, .25) else (0,))]
        got = yield [Ask("art", {"name": name, "view": {"px": px, "page": page, "blur": blur}}, pictures.TEXT, jitter=lab.seed) for px, page, blur in keys]
        reads = {k: int(bool(g.read)) for k, g in zip(keys, got)}
        lab.finding("size and page", f"{name}: read at {sizes} px per point, by (page margin, blur)?",
                    {f"{p}, {b}": "".join(str(reads[s, p, b]) for s in sizes) for p in pages for b in blurs if (sizes[0], p, b) in reads})
