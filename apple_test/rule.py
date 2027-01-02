"""The exact rule by which Apple reads a point, measured on blocky codes that are easy to find.

1. probes: an A/B code tells for one point per block whether it was read dark or light. Halving finds the grey at which that
   turns. Then something nearby is made brighter: how far the turning point moves is the weight of that place.
2. counter: a block that already has as many wrong bytes as it can repair fails with one more. So the number of bytes that
   have to be filled up until the code fails tells how many bytes of a swapped-in piece of the sheep were misread, and which."""
from functools import lru_cache

import numpy as np

import pictures
from codes_ab import ab_code, code, code_text, finish, squares
from creative_qr_bending.layout import Layout
from decoder import halve, said
from lab import Ask, experiment, maker

PLACES = ((.29, .29), (.29, .69), (.69, .29), (.69, .69))
DARK, LIGHT, ADD = 60, 180, 40
LIMIT = 13  # wrong bytes that a block of a 13-L code can repair


# --- 1. probes

@maker
def probe(seed, px, tone, area=None, strip=None, shift=0, dark=DARK, light=LIGHT):
    """tone: grey of the four probe points. shift: pixels added left and above.
    area: {"add", "to", "from", "shape": "square" | "disk", "side": "left" | "right" | "up" | "down", "some": share of the light points}
    strip: ["across" | "down", from, to, add]: a strip through the probe point, in points from its middle."""
    found = ab_code(13, seed, 0, PLACES)
    picture = squares(np.pad(np.where(found.matrix, float(dark), float(light)), 4, constant_values=light), px)
    at = (np.arange(len(picture)) + .5) / px - 4
    points = [group[0] for group in found.switches]
    for (r, c), grey in zip(points, tone):
        y, x = np.meshgrid(at - r - .5, at - c - .5, indexing="ij")
        own = np.maximum(abs(x), abs(y)) < .5
        picture[own] = grey
        if area:
            far = np.hypot(x, y) if area.get("shape") == "disk" else np.maximum(abs(x), abs(y))
            here = (far < area["to"]) & (far >= area.get("from", 0)) & ~own
            if area.get("side"):
                here &= {"left": x < -.5, "right": x > .5, "up": y < -.5, "down": y > .5}[area["side"]]
            if area.get("some"):
                chosen = np.pad(~found.matrix & (np.random.default_rng(seed).random(found.matrix.shape) < area["some"]), 4)
                here &= chosen.repeat(px, 0).repeat(px, 1)
            picture[here] += area["add"]
        if strip:
            way, a, b, add = strip
            along, beside = (x, y) if way == "across" else (y, x)
            picture[(along >= a) & (along < b) & (abs(beside) < .5)] += add
    picture = finish(picture)
    return np.pad(picture, ((shift, 0), (shift, 0)), constant_values=light) if shift else picture


def turning(lab, series, rounds=7):
    """{key: turning grey at the four probes} for {key: parameters of probe()}"""
    makers = {k: lambda v, p=p: Ask("probe", {"seed": lab.seed, "tone": [round(t, 2) for t in v], **p}) for k, p in series.items()}
    return (yield from halve(lab, 0, makers, DARK, LIGHT, rounds, PLACES))


def moved(lab, name, what, series, base):
    """Reports how far the turning point moves against `base`, for every key, as the middle of the probes and each probe."""
    out = yield from turning(lab, {"base": base, **series})
    table = {}
    for k in series:
        each = [None if None in (a, b) else round(a - b, 1) for a, b in zip(out[k], out["base"])]
        known = [e for e in each if e is not None]
        table[str(k)] = [round(float(np.mean(known)), 1) if known else None, each]
    lab.finding(name, what, table, base=out["base"])


def reach(px):
    @experiment(order=2, most=400, name=f"reach {px}")
    def run(lab):
        """How much does the surrounding area count, and up to where?"""
        ends = (1, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 10, 12, 14)
        yield from moved(lab, "reach", f"{px} px per point: everything within this many points is {ADD} brighter. By how much does the threshold rise?",
                         {end: {"px": px, "area": {"add": ADD, "to": end}} for end in ends}, {"px": px})
    return run


for size in (6, 9, 14):
    reach(size)


@experiment(order=3, most=500)
def shape(lab):
    """Is the neighbourhood square, centred and a mean, or made of fixed blocks of pixels?"""
    px = 9
    series = {f"only {side}": {"px": px, "area": {"add": ADD, "to": 14, "side": side}} for side in ("left", "right", "up", "down")}
    series |= {f"disk {r}": {"px": px, "area": {"add": ADD, "to": r, "shape": "disk"}} for r in (4.5, 6.5, 8.5)}
    series |= {f"darker {r}": {"px": px, "area": {"add": -ADD, "to": r}} for r in (4.5, 14)}
    series |= {"a fifth of the light points 70 brighter": {"px": px, "area": {"add": 70, "to": 14, "some": .2}}}
    yield from moved(lab, "shape", "what makes the threshold move, in grey levels?", series, {"px": px})
    steps = range(0, 9)
    out = yield from turning(lab, {(s, k): {"px": px, "shift": s, **({"area": {"add": ADD, "to": 14, "side": "left"}} if k else {})} for s in steps for k in (0, 1)})
    lab.finding("shape", "the same with the picture moved by single pixels: does the threshold follow fixed blocks?",
                {s: [None if None in (a, b) else round(b - a, 1) for a, b in zip(out[s, 0], out[s, 1])] for s in steps},
                turns_at={s: out[s, 0] for s in steps})


@experiment(order=4, most=600)
def sampling(lab):
    """Which part of the point itself counts, and do its neighbours spill into it?"""
    px, cuts = 16, [round(-1 + i / 8, 3) for i in range(17)]
    for way in ("across", "down"):
        yield from moved(lab, "sampling", f"{way}: a strip 1/8 point wide is 70 brighter. By how much may the point be darker? Minus = it counts",
                         {a: {"px": px, "strip": [way, a, b, 70]} for a, b in zip(cuts, cuts[1:])}, {"px": px})


@maker
def calm(side, is_dark, tone, seed=1, px=9, dark=DARK, light=LIGHT):
    """A one-tone square of `side` points in the middle; the point in its middle has its own tone, and its block is filled up
    with wrong bytes, so the code only reads if that point is still read like the square around it."""
    m, layout = code(13, seed, side, is_dark)
    n, middle = layout.size, layout.size // 2
    spots = np.argwhere((layout.bit >= 0) & (m == is_dark))
    r, c = min(spots.tolist(), key=lambda p: max(abs(p[0] - middle), abs(p[1] - middle)))
    byte = layout.bit[r, c] // 8
    outside = np.ones((n, n), bool)
    a = (n - side) // 2
    outside[a - 1:a + side + 1, a - 1:a + side + 1] = False
    here = np.where(layout.bit >= 0, layout.bit // 8, -1)
    same = [b for b in np.flatnonzero(layout.block_of == layout.block_of[byte]) if b != byte and outside[here == b].all()]
    wrong = np.random.default_rng(seed).permutation(same)[:layout.repairable]
    m = m ^ np.isin(here, wrong)
    grey = np.where(m, float(dark), float(light))
    grey[r, c] = tone
    return finish(squares(np.pad(grey, 4, constant_values=light), px))


@experiment(order=5, most=300)
def calm_areas(lab):
    """In a large one-tone area: how different may a single point be and still count as part of it?"""
    keys = [(side, is_dark) for side in (5, 9, 13, 17, 21, 27, 35) for is_dark in (True, False)]
    ends = {k: [DARK, LIGHT] if k[1] else [LIGHT, DARK] for k in keys}  # [reads, doesn't]
    for _ in range(7):
        tried = {k: sum(ends[k]) / 2 for k in keys}
        got = yield [Ask("calm", {"side": s, "is_dark": d, "tone": tried[s, d], "seed": lab.seed}, code_text(lab.seed)) for s, d in keys]
        for k, g in zip(keys, got):
            ends[k][not g.read] = tried[k]
    for is_dark in (True, False):
        lab.finding("calm areas", f"{'dark' if is_dark else 'light'} square ({DARK if is_dark else LIGHT}), by its side in points: at which grey does a point in its middle stop belonging to it?",
                    {s: round(sum(ends[s, d]) / 2, 1) for s, d in keys if d == is_dark})


# --- 2. the counter

@lru_cache(None)
def sheep():
    a = pictures.load("sheep")
    layout = Layout((a.n - 17) // 4, "L")
    byte = np.where(layout.bit >= 0, layout.bit // 8, -1)
    return a, layout, byte


def inside(regions, n, edge=0):
    here = np.zeros((n, n), bool)
    for r0, c0, r1, c1 in regions:
        here[max(r0 - edge, 0):r1 + edge, max(c0 - edge, 0):c1 + edge] = True
    return here


@maker
def swapped(regions, wrong=(0, 0, 0, 0), heal=(), name="sheep"):
    """The sheep's code as plain squares in the sheep's own colours. regions: [row, column, to row, to column] in points: here the real
    picture. wrong: so many bytes of every block are turned over, away from the regions. heal: these bytes are plain everywhere."""
    a, layout, byte = sheep()
    here = inside(regions, a.n)
    touched = np.bincount(byte[(byte >= 0) & inside(regions, a.n, 2)], minlength=layout.total_bytes)
    turned = []
    for block, count in enumerate(wrong):
        own = np.random.default_rng(block).permutation(np.flatnonzero(layout.block_of == block))
        turned += own[np.argsort(touched[own], kind="stable")][:count].tolist()
    turned = np.isin(byte, turned)
    real = here & ~turned & ~np.isin(byte, list(heal)) & ~np.isin(layout.kind, ("finder", "border"))
    square = (a.u >= 0) & (a.u < a.n) & (a.v >= 0) & (a.v < a.n)
    want = np.where(square, (a.m ^ turned)[a.r, a.c], False)
    out = (np.where(want[..., None], a.own[True], a.own[False]).clip(0, 255) + .5).astype(np.uint8)
    show = square & real[a.r, a.c]
    out[show] = a.pic[show]
    return out


def sheep_ask(lab, regions, **how):
    return Ask("swapped", {"regions": [list(r) for r in regions], **how}, pictures.TEXT, jitter=lab.seed)


def count(lab, regions):
    """Misread bytes in every block, for every region: [[...4], ...]; LIMIT + 1 = more than can be counted."""
    jobs = [(i, b) for i in range(len(regions)) for b in range(4)]
    ends = {job: [-1, LIMIT + 1] for job in jobs}  # most bytes that read, fewest that don't
    while any(b - a > 1 for a, b in ends.values()):
        open_ = [job for job in jobs if ends[job][1] - ends[job][0] > 1]
        tried = {job: (LIMIT if ends[job] == [-1, LIMIT + 1] else sum(ends[job]) // 2) for job in open_}
        got = yield [sheep_ask(lab, regions[i], wrong=[tried[i, b] if k == b else 0 for k in range(4)]) for i, b in open_]
        for job, g in zip(open_, got):
            ends[job][not g.read] = tried[job]
    return [[LIMIT - ends[i, b][0] for b in range(4)] for i in range(len(regions))]


N = 69
QUARTERS = {"top left": [(0, 0, 35, 35)], "top right": [(0, 35, 35, N)], "bottom left": [(35, 0, N, 35)], "bottom right": [(35, 35, N, N)]}


@experiment(order=1, most=500)
def counter(lab):
    """Do the misread bytes of the pieces add up until the whole fails? Then it is the reading, not the finding."""
    steps = {"nothing": [], **QUARTERS}
    steps |= {"top half": [(0, 0, 35, N)], "bottom half": [(35, 0, N, N)], "left half": [(0, 0, N, 35)], "right half": [(0, 35, N, N)]}
    steps |= {f"rows 0 to {r}": [(0, 0, r, N)] for r in (9, 18, 27, 44, 52, 61, N)}
    steps |= {f"all but {k}": [v[0] for q, v in QUARTERS.items() if q != k] for k in QUARTERS}
    found = yield from count(lab, list(steps.values()))
    for k, c in zip(steps, found):
        lab.finding("counter", f"real sheep in: {k}. Misread bytes per block (13 can be repaired, 14 = fails by itself)?", c)
    lab.share("quarters", {k: c for k, c in zip(steps, found) if k in QUARTERS})


@experiment(order=1.5, most=900, after="counter")
def misread(lab):
    """Exactly which bytes? With one wrong byte too many, repairing a misread one makes the code read again."""
    a, layout, byte = sheep()
    for name, counts in (lab.known("quarters") or {}).items():
        here = inside(QUARTERS[name], a.n)
        jobs = [(b, int(y)) for b in range(4) if 0 < counts[b] <= LIMIT for y in np.unique(byte[here & (byte >= 0)]) if layout.block_of[y] == b]
        got = yield [sheep_ask(lab, QUARTERS[name], wrong=[LIMIT + 1 - counts[b] if k == b else 0 for k in range(4)], heal=[y]) for b, y in jobs]
        lab.finding("misread", f"{name}: these bytes are misread", [y for (b, y), g in zip(jobs, got) if g.read], counted=counts)


@experiment(order=1.7, most=200)
def tiles(lab):
    """A map: 8 x 8 pieces of the sheep, each alone in the plain code with every block filled up."""
    cuts = [round(i * N / 8) for i in range(9)]
    pieces = [(r, c, r2, c2) for r, r2 in zip(cuts, cuts[1:]) for c, c2 in zip(cuts, cuts[1:])]
    table = {}
    for left in (0, 1, 2):
        got = yield [sheep_ask(lab, [p], wrong=[LIMIT - left] * 4) for p in pieces]
        table[left] = ["".join(".X"[not g.read] for g in got[i:i + 8]) for i in range(0, 64, 8)]
    lab.finding("tiles", "X: this eighth of the picture has more misread bytes in one block than 0, 1 or 2", table)
