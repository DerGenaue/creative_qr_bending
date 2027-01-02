"""Clean markers pasted on top of the untouched artworks: does Apple find the code then?"""
import numpy as np

import pictures
from lab import Ask, experiment, maker

WHAT = {"untouched": {}, "corner markers, no border": {"big": 0}, "corner markers, border 1": {"big": 1}, "corner markers, border 2": {"big": 2},
        "small markers too": {"big": 1, "small": True}, "small markers and lines too": {"big": 1, "small": True, "lines": True},
        "and a white page around": {"big": 1, "small": True, "lines": True, "page": True}, "only small markers": {"small": True},
        "only lines": {"lines": True},
        "only the outline: white from the code's edge on": {"page": True}, "the same, 4 points wide": {"page": True, "quiet": 4},
        "outline and corner markers": {"big": 1, "page": True}}


@maker
def pasted(name, big=None, small=False, lines=False, page=False, quiet=0, data=0):
    """Pure black and white. big: corner markers with this many points of white around them (outside the code, too)."""
    a = pictures.load(name)
    out, n = a.pic.copy(), a.n
    if data:  # so opaque lies the plain code over the data
        out[a.data] = ((1 - data) * a.pic[a.data].astype(float) + data * a.own_plain[a.data] + .5).astype(np.uint8)
    if page:
        out[(a.u < 0) | (a.v < 0) | (a.u > n) | (a.v > n)] = 255
    kind = pictures.Layout((n - 17) // 4).kind[a.r, a.c]
    inside = (a.u >= 0) & (a.u < n) & (a.v >= 0) & (a.v < n)
    for wanted, names in ((small, ["alignment"]), (lines, ["timing"])):
        if wanted:
            here = inside & np.isin(kind, names)
            out[here] = a.ideal[here]
    if big is not None:
        for y, x in ((3.5, 3.5), (3.5, n - 3.5), (n - 3.5, 3.5)):
            far = np.maximum(abs(a.u - x), abs(a.v - y))
            out[far < 3.5 + big] = 255
            out[(far < 3.5) & ((far > 2.5) | (far < 1.5))] = 0
    if quiet:  # at least so many points of white on every side
        out = np.pad(out, ((round(quiet * a.px),) * 2,) * 2 + ((0, 0),), constant_values=255)
    return out


@experiment(order=.5, most=900)
def clean_markers(lab):
    names = ("sheep", "bolt", "static", "ocean", "europe", "newspaper", "night", "ripple", "snow")
    jobs = [(name, what, k) for name in names for what in WHAT for k in range(4)]
    got = yield [Ask("pasted", {"name": name, **WHAT[what]}, pictures.TEXT, jitter=10 * lab.seed + k) for name, what, k in jobs]
    for name in names:
        lab.finding("clean markers", f"{name}: how many of 4 views read with clean markers pasted on?",
                    {w: sum(bool(g.read) for (q, v, _), g in zip(jobs, got) if (q, v) == (name, w)) for w in WHAT})
