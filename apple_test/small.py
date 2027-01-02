"""The small markers decide whether Apple reads the artworks (see paste.py). Which of them, and how good do they have to be?"""
import numpy as np

import pictures
from lab import Ask, experiment, maker


def spots(n):
    """Middles of the small markers, [row, column] in points, top left first."""
    kind = pictures.Layout((n - 17) // 4).kind
    size = [(r, c) for r in range(2, n - 2) for c in range(2, n - 2) if (kind[r - 2:r + 3, c - 2:c + 3] == "alignment").all()]
    return [s for s in size if not any(t != s and abs(t[0] - s[0]) < 5 and abs(t[1] - s[1]) < 5 for t in size)]


@maker
def small(name, which=None, style="pure", share=1, parts=(0, 1, 2), data=0):
    """which: numbers of the small markers to replace (None = all). style: "pure" black and white or the artwork's "own" colours.
    share: how opaque. parts: 0 the dark middle, 1 the light ring, 2 the dark ring. data: how opaque the plain code is over the data."""
    a = pictures.load(name)
    out = a.pic.astype(np.float32)
    if data:
        out[a.data] = (1 - data) * out[a.data] + data * a.own_plain.astype(np.float32)[a.data]
    for i, (r, c) in enumerate(spots(a.n)):
        if which is not None and i not in which:
            continue
        ring = np.floor(np.maximum(abs(a.u - c - .5), abs(a.v - r - .5)) + .5)
        for part in parts:
            here = ring == part
            new = (255. if part == 1 else 0.) if style == "pure" else a.own[part != 1][here].astype(np.float32)
            out[here] = (1 - share) * out[here] + share * new
    return (out.clip(0, 255) + .5).astype(np.uint8)


GOOD, HARD = ("sheep", "bolt", "ripple", "snow"), ("static", "europe", "ocean", "newspaper", "night")


def table(lab, name, what, names, series, views=4):
    jobs = [(n, s, k) for n in names for s in series for k in range(views)]
    got = yield [Ask("small", {"name": n, **(series[s](n) if callable(series[s]) else series[s])}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in names:
        lab.finding(name, f"{n}: {what}, of {views} views read", {s: sum(bool(g.read) for (m, t, _), g in zip(jobs, got) if (m, t) == (n, s)) for s in series})


@experiment(order=.5, most=300)
def which_one(lab):
    for n in GOOD:
        every = range(len(spots(pictures.load(n).n)))
        lab.finding("which one", f"{n}: where the small markers are", [list(s) for s in spots(pictures.load(n).n)])
        yield from table(lab, "which one", "only this small marker clean / all but this one", [n],
                         {**{f"only {i}": {"which": [i]} for i in every}, **{f"not {i}": {"which": [j for j in every if j != i]} for i in every}})


@experiment(order=.6, most=300)
def how_good(lab):
    yield from table(lab, "how good", "small markers", GOOD, {
        "pure": {}, "own colours, square": {"style": "own"}, **{f"pure, {s} opaque": {"share": s} for s in (.2, .4, .6, .8)},
        "only middle": {"parts": [0]}, "only light ring": {"parts": [1]}, "only dark ring": {"parts": [2]},
        "middle and light ring": {"parts": [0, 1]}, "both rings": {"parts": [1, 2]}})


@experiment(order=.7, most=300)
def stubborn(lab):
    yield from table(lab, "stubborn", "small markers pure, and the plain code over the data, this opaque", HARD, {
        **{f"{d}": {"data": d} for d in (0, .2, .4, .6, .8, 1)}, "1, but the markers untouched": {"data": 1, "which": []}})
