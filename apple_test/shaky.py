"""Searches the patches of specks that help most when a hand-held phone looks (patches.py), as few as possible."""
import numpy as np

import patches  # noqa: F401, its maker
import pictures
from lab import Ask, experiment
from places import BIG, ROWS

HERE = ("sheep", "bolt", "night", "ocean", "europe")
PRICE = .04  # a part with specks has to bring so many views


def look(rng, i):
    view = {"px": round(float(rng.uniform(5, 11)), 2), "turn": round(float(rng.uniform(-12, 12)), 1), "tilt": round(float(rng.uniform(0, 20)), 1),
            "focus": round(float(rng.uniform(0, .2)), 3), "noise": int(rng.integers(0, 6)), "seed": int(rng.integers(1000))}
    return {**view, "motion": round(float(rng.uniform(.2, .7)), 2), "way": int(rng.integers(0, 180))} if i % 2 else view


def ask(name, how, view):
    return Ask("phone", {"how": {"name": name, **BIG, **how}, **view}, pictures.TEXT)


@experiment(order=.4, most=3600)
def shaky(lab):
    rng = lab.rng("shaky")
    best = {n: {"tiles": sorted({*patches.FOUND[n][0], *patches.FOUND[n][1]}), "colours": "own", "seed": 5} for n in HERE}
    for turn in range(7):
        views, tries = [look(rng, i) for i in range(8)], {}
        for n in HERE:
            tries[n] = [best[n]]  # again in every round, because the views are new
            for i in range(9):
                new, flips = dict(best[n]), rng.permutation(64)[:(12, 6, 3)[i % 3]].tolist()
                new["tiles"] = sorted(set(new["tiles"]) ^ set(flips)) or [27]
                if i >= 6:
                    new["seed"] = int(rng.integers(1000))
                if turn == 0 and i % 3 == 0:
                    new["tiles"] = sorted(rng.permutation(64)[:32].tolist())
                tries[n].append(new)
        got = iter((yield [ask(n, t, v) for n in HERE for t in tries[n] for v in views]))
        for n in HERE:
            points = [sum(bool(next(got).read) for _ in views) - PRICE * len(t["tiles"]) for t in tries[n]]
            best[n] = tries[n][int(np.argmax(points))]
    views = [look(rng, i) for i in range(24)]
    series = {"untouched": lambda n: {"wide": 0}, "everywhere, own colours": lambda n: {"colours": "own"}, "found": lambda n: best[n],
              "found, black and white": lambda n: {**best[n], "colours": "pure"}}
    got = iter((yield [ask(n, series[s](n), v) for n in HERE for s in series for v in views]))
    for n in HERE:
        lab.finding("shaky", f"{n}: hand-held phone, of 24 new views read", {s: sum(bool(next(got).read) for _ in views) for s in series})
        lab.finding("shaky map", f"{n}: where the found specks are", ["".join("#" if i in best[n]["tiles"] else "." for i in row) for row in ROWS.tolist()], how=best[n])
