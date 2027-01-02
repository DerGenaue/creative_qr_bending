"""The fewest single specks between the points that make an artwork readable, starting from the patches of patches.py."""
import numpy as np

import decoy  # noqa: F401, its maker
import pictures
from lab import Ask, experiment
from patches import FOUND
from places import BIG
from subtle import NAMES

START = {"ripple": FOUND["ripple"][0], "bolt": FOUND["bolt"][0], "static": FOUND["static"][1], "sheep": FOUND["sheep"][1], "night": FOUND["night"][0]}
CUTS = (.5, .5, .4, .4, .35, .3, .3, .25, .25, .2, .2, .15, .15, .1)
VIEWS = 4


def packed(specks, n):
    bits = np.zeros((n + 1) ** 2, np.uint8)
    bits[list(specks)] = 1
    return np.packbits(bits).tobytes().hex()


def specks_in(name):
    """Corners inside the patches around which all four points are data, so that a whole speck is visible."""
    n = pictures.load(name).n
    free = pictures.Layout((n - 17) // 4).kind == ""
    tiles = set(START.get(name) or sorted({*FOUND[name][0], *FOUND[name][1]}))
    return [r * (n + 1) + c for r in range(1, n) for c in range(1, n)
            if free[r - 1:r + 1, c - 1:c + 1].all() and r * 8 // (n + 1) * 8 + c * 8 // (n + 1) in tiles]


@experiment(order=.4, most=4800)
def singles(lab):
    rng, size = lab.rng("singles"), {n: pictures.load(n).n for n in NAMES}
    ask = lambda n, specks, k, **how: Ask("decoy", {"name": n, **BIG, "single": packed(specks, size[n]), **how}, pictures.TEXT, jitter=100 * lab.seed + k)
    left = {n: specks_in(n) for n in NAMES}
    first = {n: len(left[n]) for n in NAMES}

    def fewer(name, share, near):
        """Without so many specks: random ones, or those next to each other."""
        specks = np.array(left[name])
        count = max(1, round(len(specks) * share))
        if near:
            r, c = divmod(specks, size[name] + 1)
            i = rng.integers(len(specks))
            order = np.argsort(np.hypot(r - r[i], c - c[i]))
        else:
            order = rng.permutation(len(specks))
        return sorted(specks[order[count:]].tolist())

    for turn, cut in enumerate(CUTS):
        tries = {n: [t for i in range(8) if (t := fewer(n, cut * (1, .5)[i // 2 % 2], i % 2))] for n in NAMES}
        got = iter((yield [ask(n, t, VIEWS * turn + k) for n in NAMES for t in tries[n] for k in range(VIEWS)]))  # new views every round
        for n in NAMES:
            good = [t for t in tries[n] if sum(bool(next(got).read) for _ in range(VIEWS)) == VIEWS]
            left[n] = min([left[n], *good], key=len)
    series = {"black and white": {}, "own colours": {"colours": "own"}}
    got = iter((yield [ask(n, left[n], 80 + k, **how) for n in NAMES for how in series.values() for k in range(12)]))
    for n in NAMES:
        reads = {s: sum(bool(next(got).read) for _ in range(12)) for s in series}
        lab.finding("singles", f"{n}: the fewest single specks, and how many of 12 new views read", {"at first": first[n], "specks": len(left[n]), **reads}, single=packed(left[n], size[n]))
