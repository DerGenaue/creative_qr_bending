"""How little of Daniel's specks between the points (decoy.py) is enough?"""
import decoy  # noqa: F401, its maker
import pictures
from lab import Ask, experiment

FULL = {"wide": .45, "order": "random"}
NAMES = ("sheep", "ripple", "static", "ocean", "snow", "newspaper", "europe", "bolt", "night")


@experiment(order=.4, most=900)
def subtle(lab):
    series = {"full": FULL, **{f"another pattern {s}": {**FULL, "seed": s} for s in (6, 7, 8)}, **{f"opaque {s}": {**FULL, "share": s} for s in (.15, .3, .5, .7)},
              "own colours": {**FULL, "colours": "own"}, **{f"own colours, opaque {s}": {**FULL, "colours": "own", "share": s} for s in (.3, .6)},
              **{f"{s} of them": {**FULL, "some": s} for s in (.6, .8)}, **{f"{w} wide": {**FULL, "wide": w} for w in (.2, .3, .6, .7)}}
    jobs = [(n, s, k) for n in NAMES for s in series for k in range(4)]
    got = yield [Ask("decoy", {"name": n, **series[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("subtle", f"{n}: random specks, of 4 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series})
