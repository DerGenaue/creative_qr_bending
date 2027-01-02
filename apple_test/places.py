"""Where do the specks between the points have to be? (see decoy.py)"""
import numpy as np

import decoy  # noqa: F401, its maker
import pictures
from lab import Ask, experiment
from subtle import FULL, NAMES

BIG = {**FULL, "wide": .7}
ROWS = np.arange(64).reshape(8, 8)


def ask(lab, name, k, **how):
    return Ask("decoy", {"name": name, **BIG, **how}, pictures.TEXT, jitter=10 * lab.seed + k)


@experiment(order=.4, most=600)
def areas(lab):
    ring = np.ones((8, 8), bool)
    ring[2:6, 2:6] = False
    series = {"everywhere": {}, "only empty areas": {"area": "empty"}, "only busy areas": {"area": "busy"}, "only the middle": {"tiles": ROWS[~ring].tolist()},
              "only the edge": {"tiles": ROWS[ring].tolist()}, "top half": {"tiles": ROWS[:4].ravel().tolist()}, "bottom half": {"tiles": ROWS[4:].ravel().tolist()},
              "left half": {"tiles": ROWS[:, :4].ravel().tolist()}, "right half": {"tiles": ROWS[:, 4:].ravel().tolist()}}
    jobs = [(n, s, k) for n in NAMES for s in series for k in range(3)]
    got = yield [ask(lab, n, k, **series[s]) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("areas", f"{n}: specks only here (as the code lies, not the picture), of 3 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series})


@experiment(order=.5, most=2600)
def fewest(lab):
    """Takes parts away at random as long as both views still read."""
    rng, left = lab.rng("fewest"), {n: list(range(64)) for n in NAMES}
    for cut in (.5, .5, .4, .4, .3, .3, .2, .2, .15, .15):
        tries = {n: [sorted(rng.permutation(left[n])[:len(left[n]) - max(1, round(len(left[n]) * c))].tolist()) for c in (cut,) * 5 + (cut / 2,) * 3] for n in NAMES}
        got = iter((yield [ask(lab, n, k, tiles=t) for n in NAMES for t in tries[n] for k in (0, 1)]))
        for n in NAMES:
            good = [t for t in tries[n] if sum(bool(next(got).read) for _ in (0, 1)) == 2]
            left[n] = min([left[n], *good], key=len)
    got = iter((yield [ask(lab, n, k, tiles=left[n]) for n in NAMES for k in range(2, 8)]))
    for n in NAMES:
        reads = sum(bool(next(got).read) for _ in range(6))
        lab.finding("fewest", f"{n}: the fewest parts of 64 that need specks (#), and how many of 6 new views read then",
                    [["".join("#" if i in left[n] else "." for i in row) for row in ROWS.tolist()], len(left[n]), reads], tiles=left[n])
