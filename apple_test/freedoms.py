"""How far can one thing go on an otherwise plain code (#5), and what happens when several come together (#6)?

Every freedom has a harmless and an extreme end. The extreme is asked first: if it reads, the freedom is free.
Otherwise halve. All freedoms of a round go out in one batch."""
import functools

import cv2
import numpy as np

from codes_ab import ab_answer, ab_code, code, code_text
from lab import Ask, experiment, maker

# name: harmless end, extreme end, what the number means, does it change the points one by one?
# The most interesting first: they get the finest halving if answers run short.
FREEDOMS = {
    "dark_dots": (1, .15, "width of dark dots in points", True),
    "light_dots": (1, .15, "width of light dots in points", True),
    "calm": (0, .75, "side of a one-tone square, share of the code", False),
    "blur": (0, 1.2, "blur in points", True),
    "contrast": (255, 6, "grey levels between dark and light", True),
    "ground": (1, .15, "width of all points on a mid grey ground", True),
    "bars": (1, .15, "height of dark points drawn as bars", True),
    "dashes": (1.4, .15, "thickness of dark points drawn as slanted dashes", True),
    "merged": (0, 1, "how strongly points melt together (blur in points, then two tones)", True),
    "outline": (0, .3, "width of a light line inside every dark point", True),
    "object": (0, .85, "side of a dark object with light squares 0.5 wide on it, share of the code", True),
    "local_contrast": (255, 6, "grey levels between dark and light in the middle quarter", True),
    "gradient": (0, 200, "grey levels from left to right, the contrast shrinks with it", True),
    "texture": (0, 200, "grey levels of grain inside the points, never past the middle tone", True),
    "hue": (0, 1, "from black on white to red on green of equal brightness", True),
    "fine_noise": (0, 120, "noise from pixel to pixel, grey levels (standard deviation)", True),
    "coarse_noise": (0, 120, "noise in spots as large as a point, grey levels (standard deviation)", True),
    "strip": (0, 1, "dark share of the strip around the corner markers", False),
    "ring": (1, .15, "thickness of the corner markers' ring", False),
    "centre": (3, 1, "width of the corner markers' centre", False),
    "missing": (0, 1, "0.3: no dotted lines, 0.6: nor small markers, 1: nor the bottom right one", False),
    "page": (4, 0, "light points around the code on a dark page", False),
    "share": (1, .25, "code's share of the picture's width", False),
    "small": (9, 1.2, "pixels per point", False),
}
# The same for the code's place in the picture (#13)
PLACES = {
    "large": (9, 30, "pixels per point", False),
    "turn": (0, 45, "degrees turned", False),
    "tilt": (0, 70, "degrees tilted back", False),
    "aside": (0, 1, "from the middle of a twice as wide page to its corner", False),
    "cut": (4, -1, "light points left around the code, the picture ends there", False),
    "decoys": (0, 12, "extra corner markers on the page around the code", False),
    "second": (0, 1, "above 0.5: a second code next to it", False),
    "busy": (0, 1, "strength of a random pattern of squares on the page around the code", False),
}
ALL = {**FREEDOMS, **PLACES}
STEP = 1 / 16  # finest halving
PARTS = ("block", "rest", "middles", "shifted")  # see bent() and found_or_read()


def value(name, strength):
    a, b = ALL[name][:2]
    return round(a + (b - a) * strength, 4)


def tile(px, inside):
    """Share of every pixel of one point that is inside a shape, given by a test on x and y (-0.5 to 0.5)."""
    u = (np.arange(8 * px) + .5) / (8 * px) - .5
    x, y = np.meshgrid(u, u)
    return inside(x, y).astype(np.float32).reshape(px, 8, px, 8).mean((1, 3))


def square(px, width):
    return tile(px, lambda x, y: np.maximum(abs(x), abs(y)) < width / 2)


def corner_marker(px, ring, centre):
    """Share of light in the 7 x 7 points of a corner marker."""
    u = (np.arange(56 * px) + .5) / (8 * px) - 3.5
    d = np.maximum(*np.meshgrid(abs(u), abs(u)))
    light = (d < 3.5 - ring) & (d > centre / 2)
    return light.astype(np.float32).reshape(7 * px, 8, 7 * px, 8).mean((1, 3))


@maker
@functools.lru_cache(24)  # the five variants of a question start from two pictures
def bent(version, seed, px, only="", **f):
    """A code with the given freedoms. only="block": just the points of error correction block 0, the rest plain.
    "rest": everything except the points that carry data: markers, lines, margin.
    "middles": with a pure dark or light square 0.6 wide in the middle of every point.
    "shifted": the same squares half a point off, where four points meet (they change the look, not the values).
    "sure": like middles, but 0.4 wide: leaves the look, and a reader that looks at the middle can't go wrong."""
    m, layout = code(version, seed, round(f.get("calm", 0) * (17 + 4 * version)), False)
    n, rng, m = layout.size, np.random.default_rng(seed + 1), m.copy()
    kind, big = layout.kind, lambda a: a.repeat(px, 0).repeat(px, 1)
    missing = f.get("missing", 0)
    last = np.zeros((n, n), bool)
    last[n - 9:n - 4, n - 9:n - 4] = True
    for gone, at in ((.3, kind == "timing"), (.6, (kind == "alignment") & ~last), (1, (kind == "alignment") & last)):
        if missing >= gone:
            m[at] = False
    m[(kind == "border") & (rng.random((n, n)) < f.get("strip", 0))] = True
    plain = big(~m).astype(np.float32)
    free = big(kind == "")  # only points that carry data are bent

    # shapes: lit is the share of light in every pixel, 0 to 1
    dark, light = np.ones((px, px), np.float32), np.ones((px, px), np.float32)
    if "dark_dots" in f: dark = dark * tile(px, lambda x, y: np.hypot(x, y) < f["dark_dots"] / 2)
    if "bars" in f: dark = dark * tile(px, lambda x, y: abs(y) < f["bars"] / 2)
    if "dashes" in f: dark = dark * tile(px, lambda x, y: abs(x + y) / 2**.5 < f["dashes"] / 2)
    if "outline" in f: dark = dark * (1 - square(px, .3 + 2 * f["outline"]) + square(px, .3))
    if "light_dots" in f: light = light * tile(px, lambda x, y: np.hypot(x, y) < f["light_dots"] / 2)
    lit = np.where(big(m), 1 - np.tile(dark, (n, n)), np.tile(light, (n, n)))
    if f.get("merged"):
        soft = cv2.GaussianBlur((~m).astype(np.float32).repeat(4, 0).repeat(4, 1), (0, 0), f["merged"] * 4)
        soft = cv2.resize(soft, (n * px, n * px), interpolation=cv2.INTER_LINEAR)
        blob = ((soft - .5) * 2.5 * f["merged"] * px + .5).clip(0, 1)  # an edge about one pixel wide
        keep = np.tile(square(px, .3), (n, n))  # the middles stay right
        blob = blob * (1 - keep) + plain * keep
        lit = np.where(big(m), np.maximum(blob, lit) if dark.min() < 1 else blob, np.minimum(blob, lit))
    off = abs(np.arange(n * px, dtype=np.float32) / (n * px) - .5)  # distance from the middle, share of the code
    if f.get("object"):
        here = np.maximum.outer(off, off) < f["object"] / 2
        lit = np.where(here & big(~m), np.minimum(lit, np.tile(square(px, .5), (n, n))), lit)
    if "ground" in f:
        part = np.tile(square(px, f["ground"]), (n, n))
        lit = lit * part + .5 * (1 - part)

    # tones
    if f.get("texture"):
        grain = max(round(.4 * px), 1)
        noise = np.random.default_rng(seed + 2).random((n * px // grain + 1,) * 2).repeat(grain, 0).repeat(grain, 1)
        lit = lit + (.5 - lit) * 2 * noise[:n * px, :n * px] * f["texture"] / 510
    if "local_contrast" in f:
        here = np.maximum.outer(off, off) < .25
        lit = np.where(here, .5 + (lit - .5) * f["local_contrast"] / 255, lit)
    lit = np.where(free, lit, plain)

    marker = corner_marker(px, f.get("ring", 1), f.get("centre", 3))
    for p in (lit, plain):
        for y, x in ((0, 0), (0, n - 7), (n - 7, 0)):
            p[y * px:(y + 7) * px, x * px:(x + 7) * px] = marker

    edge = 5 * px
    lit, plain = (np.pad(p, edge, constant_values=1) for p in (lit, plain))
    if "contrast" in f: lit = .5 + (lit - .5) * f["contrast"] / 255
    if f.get("gradient"):
        g = f["gradient"] / 255
        lit = lit * (1 - g) + g * np.linspace(0, 1, len(lit), dtype=np.float32)[None]
    if f.get("blur"): lit = cv2.GaussianBlur(lit.astype(np.float32), (0, 0), f["blur"] * px)
    noise = np.random.default_rng(seed + 3)
    if f.get("fine_noise"): lit = lit + noise.normal(0, f["fine_noise"] / 255, lit.shape)
    if f.get("coarse_noise"):
        spots = noise.normal(0, f["coarse_noise"] / 255, (n + 11,) * 2).repeat(px, 0).repeat(px, 1)
        lit = lit + spots[px // 2:px // 2 + len(lit), px // 2:px // 2 + len(lit)]
    lit = lit.clip(0, 1).astype(np.float32)
    if only:
        if only == "block":
            block = np.where(layout.bit >= 0, layout.block_of[layout.bit // 8], -1)
            here = np.pad(big(block != 0), edge, constant_values=True).astype(np.float32)
        elif only == "rest":
            here = np.pad(free, edge).astype(np.float32)
        else:
            here = np.pad(np.tile(square(px, .4 if only == "sure" else .6), (n, n)) * free, edge)
            if only == "shifted":
                here, plain = (np.roll(a, (px // 2, px // 2), (0, 1)) for a in (here, plain))
        lit = lit * (1 - here) + plain * here

    # surroundings
    if "page" in f:
        cut = edge - round(f["page"] * px)
        lit = np.pad(lit[cut:len(lit) - cut, cut:len(lit) - cut], cut + 4 * px, constant_values=0)
    if "share" in f:
        wide = round(len(lit) * (1 / f["share"] - 1) / 2)
        lit = np.pad(lit, wide, constant_values=float(lit[0, 0]))
    if "small" in f:
        side = round(len(lit) * f["small"] / px)
        lit = cv2.resize(lit.astype(np.float32), (side, side), interpolation=cv2.INTER_AREA)
    lit = placed(lit.astype(np.float32), px, seed, f)
    if f.get("hue"):  # red 255 and green 130 have the same brightness (Rec. 601)
        h = f["hue"]
        lit = np.stack([lit * 255 * (1 - h), lit * (255 - 125 * h), lit * 255 * (1 - h) + (1 - lit) * 255 * h], -1)
    else:
        lit = lit * 255
    return (lit + .5).clip(0, 255).astype(np.uint8)


def placed(lit, px, seed, f):
    """The finished code (light = 1, with 5 points of margin) put into a picture."""
    rng, side = np.random.default_rng(seed + 4), len(lit)
    if "large" in f:
        side = round(side * f["large"] / px)
        lit = cv2.resize(lit, (side, side), interpolation=cv2.INTER_NEAREST)
    if "cut" in f:
        c = round((5 - f["cut"]) * px)
        lit = lit[c:side - c, c:side - c]
    if any(f.get(k) for k in ("aside", "decoys", "second", "busy")):
        wide = 2 * side
        page = np.ones((wide, wide), np.float32)
        if f.get("busy"):
            dark = rng.random((wide // px + 1,) * 2) < .5
            page -= f["busy"] * dark.repeat(px, 0).repeat(px, 1)[:wide, :wide]
        y = x = round((wide - side) / 2 * (1 + f.get("aside", 0)))
        spots = [(a, b) for a in np.linspace(0, wide - 9 * px, 7).astype(int) for b in np.linspace(0, wide - 9 * px, 7).astype(int)
                 if not (y - 9 * px < a < y + side and x - 9 * px < b < x + side)]
        for i in rng.permutation(len(spots))[:round(f.get("decoys", 0))]:
            a, b = spots[i]
            page[a:a + 9 * px, b:b + 9 * px] = np.pad(corner_marker(px, 1, 3), px, constant_values=1)
        if f.get("second", 0) > .5:
            m = code(7, seed + 5)[0]  # 45 points with 2 of margin, above the code on the left
            a = np.pad(1 - m.repeat(px, 0).repeat(px, 1).astype(np.float32), 2 * px, constant_values=1)
            page[:len(a), :len(a)] = a
        page[y:y + side, x:x + side] = lit
        lit = page
    if f.get("turn") or f.get("tilt"):
        side, a, t = len(lit), np.radians(f.get("turn", 0)), np.radians(f.get("tilt", 0))
        wide = round(1.45 * side)
        flat = np.float32([[0, 0], [side, 0], [side, side], [0, side]])
        q = (flat - side / 2) @ np.float32([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
        far = 1 - q[:, 1] * np.sin(t) / (3 * side)  # seen from three widths away
        q = np.stack([q[:, 0] / far, q[:, 1] * np.cos(t) / far], 1) + wide / 2
        lit = cv2.warpPerspective(lit, cv2.getPerspectiveTransform(flat, q.astype(np.float32)), (wide, wide),
                                  flags=cv2.INTER_AREA, borderValue=1)
    return lit


def codes(lab, name):
    """Two codes of one grid size that differ in text, mask, filler and pixels per point, and that surely read when
    drawn plainly (some readers can't read every plain code). None if there aren't any."""
    if not lab.known("codes"):
        version = 13 if (lab.seed + lab.seed // 10) % 2 else 20
        sizes = (9, 11) if version == 13 else (7, 9)
        some = [dict(version=version, seed=10 * lab.seed + i, px=sizes[i % 2]) for i in range(6)]
        got = yield [ask(c, {}, jitter=k) for c in some for k in range(4)]
        good = [c for i, c in enumerate(some) if share(got[4 * i:4 * i + 4]) == 1]
        two = [next((c for c in good if c["px"] == px), None) for px in sizes]
        if None in two: two = good[:2]
        lab.finding(f"{name}: plain codes", "How many of 6 plain codes read, each 4 times?", len(good), votes=4,
                    lines=[g.line for g in got], codes=two)
        if len(two) < 2: return None
        lab.share("codes", two)
    return lab.known("codes")


def ask(which, strengths, only="", jitter=0):
    """A picture with freedoms at strengths from 0 (harmless) to 1 (extreme)."""
    f = {k: value(k, s) for k, s in strengths.items()}
    return Ask("bent", {**which, **f, **({"only": only} if only else {})},
               code_text(which["seed"]), jitter=jitter)


def found_or_read(block, rest, middles, shifted):
    """Why a picture fails. The look on one block only leaves a code that is easy to find, but dies with that block.
    The look on everything but the data leaves points that are easy to read."""
    if None in (block, rest, middles, shifted): return "no answer"
    if not rest: return "not found: markers and margin alone are enough to fail" + ("" if block else ", and the points can't be read either")
    if not block: return "not read"
    if not middles: return "not found, or grid misplaced: the look of the points"
    return "unclear: the look was repaired" if shifted else "unclear: points may need plain neighbours to be read"


def five(two, strengths, only=""):
    """The same question five times: two codes, each a little shifted, resized and noisy."""
    return [ask(two[k % 2], strengths, only, k) for k in range(1, 6)]


def share(got):
    """Share of reads, None without any answer."""
    got = [g.read for g in got if g.read is not None]
    return sum(got) / len(got) if got else None


def rounds(jobs):
    """Runs several generators side by side: their questions go out as one batch. Returns what they return."""
    done, asks = {}, {k: next(j) for k, j in jobs.items()}
    while asks:
        got = yield [a for batch in asks.values() for a in batch]
        new, i = {}, 0
        for k, batch in asks.items():
            try: new[k] = jobs[k].send(got[i:i + len(batch)])
            except StopIteration as end: done[k] = end.value
            i += len(batch)
        asks = new
    return done


def search(lab, two, name, by_points):
    """One freedom: the extreme, then halving with single answers, then five variants on both sides of the limit."""
    lines, old, shares, others = [], {}, {}, [0]

    def once(s):
        got = yield [ask(two[1], {name: s}, jitter=1)]
        lines.append(got[0].line)
        old[value(name, s)] = None if got[0].old_void else bool(got[0].old)
        return got[0].read

    def sure(s):
        got = yield five(two, {name: s})
        lines.extend(g.line for g in got)
        others[0] += sum(bool(g.texts) and not g.read for g in got)
        shares[s] = share(got)
        return shares[s]

    def finish(yes, no, **more):
        band = [value(name, s) for s in (yes, no) if s is not None]
        out = dict(last_yes=value(name, yes) if yes is not None else None, last_no=value(name, no) if no is not None else None,
                   shares={value(name, s): v for s, v in sorted(shares.items())}, old=old, lines=lines, votes=5, **more)
        lab.finding(f"limit {name}", f"How far can it go: {ALL[name][2]}?",
                    "free" if no is None and yes == 1 else band, grid=17 + 4 * two[0]["version"], px=[c["px"] for c in two], **out)
        return yes, no, no is None and yes == 1

    end = yield from once(1.)
    if end:
        s = yield from sure(1.)
        if s is None or s >= .8: return finish(1., None, state="sure" if s else "no answer")
        end = False  # borderline at the extreme: look for the last step that is sure
    if end is None: return finish(None, None, state="no answer", finished=False)
    yes, no = 0., 1.
    while no - yes > STEP:
        s = (yes + no) / 2
        r = yield from once(s)
        if r is None: break
        if r: yes = s
        else: no = s
    # both sides must hold for five variants; where one doesn't, go outwards
    for good in (yes, yes - STEP, yes - 3 * STEP, yes / 2, yes / 4, 0.):
        if good >= 0 and ((yield from sure(good)) or 0) >= .8: break
    for bad in (no, no + STEP, no + 3 * STEP, (1 + no) / 2, 1.):
        if bad > 1: continue
        v = yield from sure(bad)
        if v is not None and v <= .2: break
    clear = (shares[good] or 0) >= .8 and shares[bad] is not None and shares[bad] <= .2
    more = {}
    if by_points and clear:
        parts = []
        for only in PARTS:
            got = yield five(two, {name: bad}, only)[:3]
            lines.extend(g.line for g in got)
            s = share(got)
            parts.append(None if s is None else s > .5)
        more["why"] = found_or_read(*parts)
    elif clear: more["why"] = "open: smaller or squeezed points are harder to find and to read" if name in ("small", "tilt") else \
        "not found, or grid misplaced: no point was changed"
    if others[0]: more["another_text_came_back"] = others[0]
    if bad < 1 and (yield from once((bad + 1) / 2)): more["clean"] = False  # reads again further out
    return finish(good if (shares[good] or 0) >= .8 else None, bad if (1 if shares[bad] is None else shares[bad]) <= .2 else None,
                  state="sure" if clear else "unclear", **more)


def all_limits(lab, table, name):
    two = yield from codes(lab, name)
    if not two: return
    done = yield from rounds({k: search(lab, two, k, v[3]) for k, v in table.items()})
    lab.share(name, {k: v for k, v in done.items() if v[0] is not None})


@experiment(order=5, most=850)
def limits(lab):
    yield from all_limits(lab, FREEDOMS, "freedoms")


@experiment(order=13, most=260)
def sitting(lab):
    yield from all_limits(lab, PLACES, "places")


def shortest(names, reads):
    """Halve to the shortest start of the list that fails. Its last name is one of the culprits."""
    good, bad = 0, len(names)
    while bad - good > 1:
        half = (good + bad) // 2
        if (yield from reads(names[:half])): good = half
        else: bad = half
    return bad


def culprits(names, reads):
    """A smallest set that still fails: every name in it is needed."""
    need, rest = [], list(names)
    while rest and not (need and not (yield from reads(need))):
        k = yield from shortest(rest, lambda part: reads(need + part))
        need.append(rest[k - 1])
        rest = rest[:k - 1]
    return need


@experiment(order=6, most=220, after="limits")
def together(lab):
    known = lab.known("freedoms")
    if not known: return
    two, rng, asked, lines = lab.known("codes"), lab.rng("together"), {}, []
    full = {k: 1. for k, (_, _, free) in known.items() if free}
    near = {k: yes - STEP if yes > 2 * STEP else yes / 2 for k, (yes, _, _) in known.items() if yes > 0}

    def reader(strength, only=""):
        def reads(names):  # one code is enough on the way, conclusions are checked with both
            key = (id(strength), frozenset(names))
            if key not in asked:
                if len(lines) > 190: raise TimeoutError
                got = yield [ask(two[0], {k: strength[k] for k in names}, only)]
                lines.append(got[0].line)
                asked[key] = got[0].read is not False  # no answer: don't blame anybody
            return asked[key]
        return reads

    def check(names, strength, only=""):
        """Five variants. True and False only if they nearly agree, otherwise "borderline"."""
        got = yield five(two, {k: strength[k] for k in names}, only)
        lines.extend(g.line for g in got)
        s = share(got)
        return None if s is None else True if s >= .8 else False if s <= .2 else "borderline"

    # 1. Everything that is free alone, all at its extreme. Does a failure need certain freedoms, or just many?
    names = list(full)
    if len(names) > 1:
        reads, start = reader(full, "sure"), len(lines)
        whole = yield from check(names, full)
        sure = whole if whole is True else (yield from check(names, full, "sure"))  # the same look, but no middle can be misread
        out = dict(free=names, reads=whole, reads_with_sure_middles=sure)
        if None in (whole, sure): verdict = "no answer"
        elif "borderline" in (whole, sure): verdict = "borderline"
        elif whole: verdict = "free things stay free together"
        elif sure: verdict = "found, but not read: the small losses in the points add up"
        else:
            asked[id(full), frozenset(names)] = False
            sizes, last = [], []
            try:
                for _ in range(4):
                    order = [str(k) for k in rng.permutation(names)]
                    k = yield from shortest(order, reads)
                    sizes.append(k)
                    last.append(order[k - 1])
                suspects = sorted(set(last))
                alone = yield from check(suspects, full, "sure")
                others = [k for k in names if k not in suspects]
                without = (yield from check(others, full, "sure")) if others else True
                block = yield from check(names, full, "block")
                why = "no answer" if block is None else found_or_read(block is True, True, False, False)
                out.update(sizes=sizes, last=last, suspects_alone=alone, without_suspects=without, why=why)
                if None in (alone, without): verdict = "no answer"
                elif without is True and alone is False:
                    asked[id(full), frozenset(suspects)] = False
                    out["culprits"] = yield from culprits(suspects, reads)
                    verdict = "certain freedoms don't go together"
                elif without is False and why.startswith("not found") and min(sizes) > 2:
                    verdict = "the number counts, whichever they are: the look as a whole"
                else: verdict = "unclear"
            except TimeoutError:
                verdict = "not finished"
        lab.finding("all free ones together", "Do freedoms that are free alone stay free together?", verdict,
                    votes=5, finished=verdict != "not finished", lines=lines[start:], **out)

    # 2. All freedoms one step inside their own limits. Find a smallest set that fails, take one out, go on.
    names, reads, start, sets = [str(k) for k in rng.permutation(list(near))], reader(near), len(lines), []
    done = False

    def report(safe=None):
        lab.finding("near the limits together", "Which freedoms can't be combined near their limits?", sets,
                    safe_together={k: value(k, near[k]) for k in names} if safe is True else None, still_failing=None if done else names,
                    finished=done, votes=5, lines=lines[start:])

    try:
        while len(names) > 1:
            if (yield from reads(names)):
                done = True
                break
            bad = yield from culprits(names, reads)
            sure = yield from check(bad, near)
            sets.append(dict(names=bad, at={k: value(k, near[k]) for k in bad}, sure=sure is False))
            # take out the one that was in most sets so far, otherwise the one that was found first
            names.remove(max(bad, key=lambda k: sum(k in one["names"] for one in sets)))
    except TimeoutError:
        pass
    except GeneratorExit:
        report()
        raise
    report((yield from check(names, near)) if done else None)


# ---- #11: mild mixtures, and a formula that predicts a read

def fit(x, y, steps=40):
    """Logistic regression with a light pull towards 0, weights that can only harm. Returns (weights, constant)."""
    x, free = np.c_[-x, np.ones(len(x))], np.ones(x.shape[1] + 1, bool)
    for _ in range(4):  # drop what would help a read, then fit again
        w, pull = np.zeros(len(free)), np.r_[np.full(len(free) - 1, .5), 1e-3]
        for _ in range(steps):
            p = 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))
            slope = (x.T @ (y - p) - pull * w) * free
            curve = (x.T * (p * (1 - p))) @ x + np.diag(pull + 1e-6)
            w[free] += np.clip(np.linalg.solve(curve[np.ix_(free, free)], slope[free]), -3, 3)
        if (w[:-1] >= 0).all(): break
        free[:-1] &= w[:-1] > 0
    return np.maximum(w[:-1], 0), w[-1]


def auc(score, y):
    """Chance that a picture that reads has the higher score than one that doesn't. 0.5 is guessing."""
    a, b = score[y == 1][:, None], score[y == 0][None]
    return float((a > b).mean() + (a == b).mean() / 2) if a.size and b.size else None


def judge(score, y):
    """score > 0 means "reads"."""
    return dict(auc=auc(score, y), right=float(((score > 0) == (y == 1)).mean()), always_the_same=float(max(y.mean(), 1 - y.mean())))


@experiment(order=11, most=400, after="limits")
def mixtures(lab):
    """Random mixtures of 2 to 7 freedoms, 40 at a time. Their common strength goes up when more than half read."""
    known = lab.known("freedoms")
    if not known: return
    rng, names, edge = lab.rng("mixtures"), list(known), {}
    for k, (yes, no, _) in known.items():
        edge[k] = max(yes if no is None else (yes + no) / 2, STEP)  # the limit when alone
    grids, strength, x, y, old, lines = {7: 0., 13: .5, 20: 1.}, .6, [], [], [], []

    def report():
        X, Y, O = np.array(x), np.array(y, float), np.array([-1 if o is None else o for o in old])
        test = np.arange(len(Y)) % 3 == 2  # never used for the fit
        if len(Y) < 60 or len(set(Y[test])) < 2 or len(set(Y[~test])) < 2: return
        alone = X[:, :-1] / np.array([edge[k] for k in names])

        def bordered(score):
            edges = np.unique(score[~test])
            best = max(edges, key=lambda e: ((score[~test] >= e) == (Y[~test] == 1)).mean())
            return judge(score[test] - best + 1e-9, Y[test])

        w, c = fit(X[~test], Y[~test])
        again = []
        for _ in range(60):
            pick = rng.choice(np.flatnonzero(~test), (~test).sum())
            v, d = fit(X[pick], Y[pick], 15)
            again.append(v / max(d, .1) * 100)
        low, high = np.percentile(again, [10, 90], 0)
        cost = w / max(c, .1) * 100
        whole = dict(zip([*names, "grid"], zip(cost, low, high)))
        rule = {k: dict(cost=round(float(v[0])), low=round(float(v[1])), high=round(float(v[2])), at=ALL[k][1] if k in ALL else 97)
                for k, v in sorted(whole.items(), key=lambda p: -p[1][0])}
        more = {}
        if (O >= 0).sum() > 60 and len(set(O[(O >= 0) & test])) == 2 and len(set(O[(O >= 0) & ~test])) == 2:
            ok = O >= 0
            v, d = fit(X[ok & ~test], O[ok & ~test].astype(float))
            more["old_decoder"] = judge(d - X[ok & test] @ v, O[ok & test])
        lab.finding("formula", "Can a sum of costs predict a read? Each freedom costs so much at its extreme (half way: half), "
                    "100 is the budget", rule, votes=1, budget=100, checked_on=int(test.sum()), formula=judge(c - X[test] @ w, Y[test]),
                    # without costs: each strength as a share of that freedom's own limit, only the border is learned
                    shares_add_up=bordered(-alone.sum(1)), squares_add_up=bordered(-(alone ** 2).sum(1)),
                    only_the_worst_counts=bordered(-alone.max(1)),
                    reads=float(Y.mean()), lines=[lines[0], lines[-1]], **more)

    while len(x) < 400:
        asks, rows = [], []
        for _ in range(40):
            version = int(rng.choice(list(grids)))
            some = rng.choice(len(names), min(int(rng.integers(2, 8)), len(names)), replace=False)
            row = np.zeros(len(names) + 1)
            # around the common strength, as a share of each freedom's own limit
            for i in some: row[i] = round(min(edge[names[i]] * strength * rng.uniform(.3, 1.7), 1), 3)
            if "calm" in names: row[names.index("calm")] = np.ceil(row[names.index("calm")] * 8) / 8  # each step is a new code to solve
            row[-1] = grids[version]
            which = dict(version=version, seed=int(rng.integers(3)) + 10 * lab.seed, px=int(rng.choice([7, 9, 11])))
            asks.append(ask(which, {names[i]: float(row[i]) for i in some if row[i] > 0}))
            rows.append(row)
        got = yield asks
        good = [i for i, g in enumerate(got) if g.read is not None]
        for i in good:
            x.append(rows[i]); y.append(got[i].read); old.append(None if got[i].old_void else bool(got[i].old)); lines.append(got[i].line)
        if good: strength = float(np.clip(strength * np.exp(1.2 * (np.mean([got[i].read for i in good]) - .5)), .05, 2))
        report()


# ---- #12: colours

COLOURS = {"grey": (255, 255, 255), "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255),
           "mint": (0, 255, 194), "yellow": (255, 200, 60), "orange": (255, 130, 60), "violet": (150, 110, 255)}
PAIRS = (("red", "green"), ("blue", "orange"), ("violet", "yellow"), ("red", "mint"))


@maker
def switched(version, seed, px, tones):
    """An A/B code in black and white whose switch points have a colour, one (red, green, blue) for every block."""
    found = ab_code(version, seed, 1)
    m = np.pad(np.where(found.matrix, 0, 255), 4, constant_values=255)
    m = np.stack([m] * 3, -1)
    for tone, group in zip(tones, found.switches):
        for r, c in group: m[r + 4, c + 4] = tone[::-1]
    return m.repeat(px, 0).repeat(px, 1).astype(np.uint8)


@maker
def coloured(version, seed, px, dark, light):
    """A plain code in two colours."""
    m = np.pad(code(version, seed)[0], 4)[..., None]
    return np.where(m, dark[::-1], light[::-1]).repeat(px, 0).repeat(px, 1).astype(np.uint8)


@experiment(order=12, most=230)
def colours(lab):
    """How does colour become grey? The switch points go from black to a colour and on to white. Where they turn
    from dark to light, the colour counts as much as the grey that turns. Everything else is black and white."""
    def tone(k, t):  # 0 black, 1 the full colour, 2 white
        return [round(v * t if t < 1 else v + (255 - v) * (t - 1)) for v in COLOURS[k]]

    def question(px, seed, at):
        return [Ask("switched", dict(version=13, seed=seed, px=px, tones=[tone(k, at[k]) for k in g])) for g in (names[:4], names[4:])]

    def letters(got, seed):
        return "".join((ab_answer(g.text, 13, seed, 1) if g.read else None) or "????" for g in got)

    names, rng, lines, turns, counts = list(COLOURS), lab.rng("colours"), [], {k: [] for k in COLOURS}, {k: [] for k in COLOURS}
    for px in (7, 9, 11):
        for seed in range(10 * lab.seed, 10 * lab.seed + 5):  # a code that answers at both ends
            got = yield question(px, seed, dict.fromkeys(names, 0)) + question(px, seed, dict.fromkeys(names, 2))
            lines += [g.line for g in got]
            if letters(got[:2], seed) + letters(got[2:], seed) == "D" * 8 + "L" * 8: break
        else: continue
        low, high = dict.fromkeys(names, 0.), dict.fromkeys(names, 2.)
        for _ in range(12):
            if all(high[k] - low[k] < .03 for k in names): break
            # not exactly the middle: one colour right at its turning point silences the other three
            mid = {k: low[k] + (high[k] - low[k]) * rng.uniform(.3, .7) for k in names}
            got = yield question(px, seed, mid)
            lines += [g.line for g in got]
            for k, letter in zip(names, letters(got, seed)):
                if letter == "L": high[k] = mid[k]
                elif letter == "D": low[k] = mid[k]
        lost = [k for k in names if high[k] - low[k] > .15]
        if "grey" in lost: continue
        at = {k: (low[k] + high[k]) / 2 for k in names}
        for k in names:
            if k in lost: continue
            t, grey = at[k], 255 * min(at["grey"], 1)
            turns[k].append(round(t, 2))
            counts[k].append(round(grey / t if t < 1 else (grey - 255 * (t - 1)) / (2 - t)))
    television = {k: round(float(np.dot(v, (.299, .587, .114)))) for k, v in COLOURS.items()}
    lab.finding("brightness of colours", "As which grey (0 to 255) does a full colour count?", counts, votes=3, lines=lines,
                turned_at=turns, television_weights=television, finished=all(counts.values()))
    # two hues of equal brightness: does anything but brightness count? Then: how much brightness is needed?
    bright = {k: max(float(np.median(v)), 1.) if v else television[k] for k, v in counts.items()}
    which = yield from codes(lab, "colours")
    if not which: return

    def pair(a, b):
        """Halves the gap in brightness, then five variants."""
        low = min(bright[a], bright[b]) * .9 - 10
        used = []

        def tones(gap):  # a gets darker than b by this many levels of counted brightness, both keep their hue
            return dict(dark=[round(max(low - gap, 0) / bright[a] * v) for v in COLOURS[a]], light=[round(low / bright[b] * v) for v in COLOURS[b]])

        def question(gap, k):
            w = which[k % 2]
            return Ask("coloured", {**w, **tones(gap)}, code_text(w["seed"]), jitter=k)

        # slightly darker to slightly lighter: whoever sees only brightness must fail somewhere in between
        got = yield [question(gap, k) for k, gap in enumerate((-10, -5, 0, 5, 10), 1)]
        used += [g.line for g in got]
        equal = share(got)
        yes, no = low, 0.
        if equal is not None and equal < 1:
            for _ in range(5):
                mid = (yes + no) / 2
                got = yield [question(mid, 0)]
                used.append(got[0].line)
                if got[0].read: yes = mid
                elif got[0].read is False: no = mid
            for _ in range(3):  # further apart until five variants agree
                got = yield [question(yes, k) for k in range(1, 6)]
                used += [g.line for g in got]
                if (share(got) or 0) >= .8 or yes == low: break
                yes = min(yes * 1.5, low)
        lab.finding(f"hues {a} on {b}", "Do two hues of nearly equal brightness read (5 gaps from -10 to 10)? If not, how many levels darker must the first one be?",
                    "reads at equal brightness" if equal == 1 else round(yes), equal_share=equal,
                    last_no=round(no), last_yes=round(yes), share=share(got), votes=5, lines=used, brightness=round(low), **tones(yes))

    yield from rounds({p: pair(*p) for p in PAIRS})
