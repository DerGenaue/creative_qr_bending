"""How does the decoder read a point, and what counts as dark? Few pictures, by halving.

The rules that turn answers into conclusions are the functions called judge_...: written before any run,
they see only numbers, never the detector's name, and may say "can't tell".
"""
import numpy as np

from codes_ab import REGIONS, ab_answer, ab_code, code_text
from lab import Ask, confirm, experiment, jittered

DARK, LIGHT = 50, 180  # leaves room for ADD without touching white
ADD = 50
CANT = "can't tell"


def middle(values):
    values = sorted(v for v in values if v is not None)
    return values[len(values) // 2] if values else None


def ab(lab, spare, version=13, places=None, **params):
    params = {"version": version, "seed": lab.seed, "spare": spare, "places": places, **params}
    return Ask("ab", params)


def said(lab, got, spare, version=13, places=None):
    """One letter for every block, "?" for everything that isn't a clear answer."""
    return ab_answer(got.text, version, lab.seed, spare, places) or "?" * len(ab_code(version, lab.seed, spare, places).switches)


def find_spare(lab, **params):
    """The fewest spare bytes with which dark and light switches are told apart; None if never."""
    for spare in (0, 1, 2):
        got = yield [ab(lab, spare, tone=[tone] * 4, **params) for tone in (params["dark"], params["light"])]
        if [said(lab, g, spare) for g in got] == ["DDDD", "LLLL"]:
            return spare
    return None


def halve(lab, spare, series, low, high, rounds, places=None):
    """Halving for several series at once, in every block on its own.

    series: {key: function(list with one value per block) -> Ask}. Values near `low` must read as dark.
    No answer usually means a block right at its limit, so the next try is a bit beside the middle.
    Returns {key: [limit per block]}; None where the limit stayed wide open.
    """
    ends = {key: [[low, high] for _ in range(4)] for key in series}
    misses = dict.fromkeys(series, 0)
    for _ in range(rounds):
        tried = {key: [a + (b - a) * (0.5, 0.3, 0.7, 0.15, 0.85)[misses[key] % 5] for a, b in ends[key]] for key in series}
        got = yield [make(tried[key]) for key, make in series.items()]
        for key, g in zip(series, got):
            letters = said(lab, g, spare, places=places)
            misses[key] = misses[key] + 1 if "?" in letters else 0
            for b, letter in enumerate(letters):
                if letter != "?":
                    ends[key][b][letter == "L"] = tried[key][b]
    return {key: [None if b - a > 0.2 * (high - low) else (a + b) / 2 for a, b in ends[key]] for key in series}


def border(lab, series, good, extreme, rounds, between):
    """Halves several series of whole codes at once: both ends first, then between the last yes and the
    last no, then both sides of the limit are confirmed with slightly changed pictures.

    series: {key: function(value) -> Ask}; good and extreme give the ends for a key. Returns {key: dict}:
    valid (the harmless end was read), yes and no (the last value that surely reads and the first that
    surely doesn't, None if there is none), votes {value: "4 of 5"}, lines.
    """
    tried, sure, lines = {k: {} for k in series}, {k: {} for k in series}, {k: [] for k in series}

    def latest(key, read):
        return [v for v, r in tried[key].items() if r is read][::-1]

    def surely(key, read):
        return next((v for v in latest(key, read) if v in sure[key] and sure[key][v].word == ("sure yes" if read else "sure no")), None)
    for step in range(rounds + 2):
        if step == 0:
            values = {k: good(k) for k in series}
        elif step == 1:
            values = {k: extreme(k) for k in series if latest(k, True)}
        else:
            values = {k: between(latest(k, True)[0], latest(k, False)[0]) for k in series if latest(k, True) and latest(k, False)}
        values = {k: v for k, v in values.items() if v not in tried[k]}
        got = yield [series[k](v) for k, v in values.items()]
        for (k, v), g in zip(values.items(), got):
            lines[k].append(g.line)
            if g.read is not None:
                tried[k][v] = g.read
        if step == 1 and (free := [k for k in values if tried[k].get(values[k])]):  # by luck?
            for k, one in zip(free, (yield from confirm(lab, [series[k](values[k]) for k in free]))):
                sure[k][values[k]] = one
                lines[k] += one.lines
                tried[k][values[k]] = one.word == "sure yes"
    valid = {k: tried[k].get(good(k)) is True for k in series}
    for back in range(3):  # the last step, and where that one isn't sure, the ones before
        open_ = [(k, latest(k, r)[back]) for k in series for r in (True, False)
                 if valid[k] and len(latest(k, r)) > back and surely(k, r) is None and latest(k, r)[back] not in sure[k]]
        for (k, v), one in zip(open_, (yield from confirm(lab, [series[k](v) for k, v in open_]))):
            sure[k][v] = one
            lines[k] += one.lines
    return {k: {"valid": valid[k], "yes": surely(k, True), "no": surely(k, False), "votes": {v: s.votes for v, s in sure[k].items()},
                "free": tried[k].get(extreme(k)) is True, "lines": lines[k]} for k in series}


# ---- the rules -----------------------------------------------------------------------------------

def judge_area(limits):
    """limits: {px per point: smallest width (in points) of a contradicting square that wins}."""
    if len(limits) < 2 or None in limits.values():
        return CANT
    pixels = [wide * px for px, wide in limits.items()]
    if max(pixels) <= 2:
        return "one pixel in the middle"
    if max(limits.values()) - min(limits.values()) <= 0.12 and min(limits.values()) > 0.2:
        wide = middle(limits.values())
        return "area, the whole point" if wide > 0.6 else f"area, about {wide / 0.71:.1f} points wide"
    if max(pixels) - min(pixels) <= 1.5:
        return f"area, about {middle(pixels) / 0.71:.0f} pixels wide"
    return CANT


def judge_reach(far, near):
    """far: share of a change beyond 12 points that the threshold follows; near: the same within 12 points."""
    if far is None or near is None:
        return CANT
    if near >= 0.7 and far <= 0.15:
        return "local threshold"
    if far >= 0.6 and near <= 0.3:
        return "one threshold for the whole picture"
    return CANT


def judge_window(reach):
    """reach: how far away a change still moves the threshold, in points: [at 7 px per point, at 13 px,
    at 7 px in a picture as large as the second one]."""
    if None in reach:
        return CANT
    small, large, wide = np.log(reach)
    off = {"pixels": max(abs(small - large - np.log(13 / 7)), abs(small - wide)),
           "points": max(abs(small - large), abs(small - wide), abs(large - wide)),
           "% of the picture": max(abs(small - large), abs(wide - small - np.log(13 / 7)))}
    best, second = sorted(off, key=off.get)[:2]
    if off[best] > 0.3 or off[second] < 1.5 * off[best]:
        return f"{2 * min(reach):.0f} to {2 * max(reach):.0f} points wide; fixed in pixels, points or by the picture: {CANT}"
    across = {"pixels": 7 * reach[0] + 13 * reach[1], "points": reach[0] + reach[1], "% of the picture": 200 * reach[0] / 77}[best]
    return f"about {across:.0f} {best} wide"


def judge_mean(drop, possible):
    """drop: how far the threshold falls when there is more dark ink nearby but the same darkest and
    lightest tone. possible: the fall expected of a mean."""
    if drop is None:
        return CANT
    return "mean of the tones nearby" if drop > 0.5 * possible else "middle between darkest and lightest" if drop < 0.3 * possible else CANT


def judge_grid(offsets):
    """offsets: {place: (across, down)} in points, where the decoder looks minus the middle of the point."""
    known = {k: max(map(abs, v)) for k, v in offsets.items() if None not in v}
    if len(known) < 3 or "bottom right" not in known:
        return CANT
    others = max(v for k, v in known.items() if k != "bottom right")
    if max(known.values()) <= 0.12:
        return "on the middle of the points everywhere"
    if known["bottom right"] > 0.15 and known["bottom right"] > 2 * others:
        return "off at the bottom right"
    return "off in several places" if others > 0.15 else CANT


def judge_contrast(centred, shifted):
    """{contrast of the picture: smallest contrast in its middle part that surely reads}, with that part's
    tones around the picture's middle tone, or at its light end."""
    whole = [g for g in centred if centred[g] and shifted[g] and g >= 100]
    if len(whole) < 2:
        return CANT
    if all(shifted[g] >= 0.4 * g and centred[g] < 0.5 * shifted[g] for g in whole):
        return "one threshold for the picture: both tones must lie on their side of it"
    if all(shifted[g] <= 0.3 * g for g in whole):
        return "the contrast nearby counts"
    return CANT


def judge_stage(single):
    """single: were the points read as they are when only the switch points had that look? None = no answer."""
    return CANT if single is None else ("not found, or the grid is off: a single such point is read correctly" if single
                                        else "a single such point is misread")


def judge_direction(bands):
    """bands: {"across", "down", "both": (last that surely reads, first that surely doesn't)}, how far a marker
    is changed, as share of the way to the extreme. Only bands that are clearly apart count as different."""
    if any(yes is None for yes, _ in bands.values()):
        return CANT
    bands = {way: (yes, 2 if no is None else no) for way, (yes, no) in bands.items()}

    def stricter(one, other):
        return 1.2 * bands[one][1] <= bands[other][0]
    if stricter("across", "down") or stricter("down", "across"):
        return "widths along a row count more" if stricter("across", "down") else "widths along a column count more"
    if stricter("both", "across") and stricter("both", "down"):
        return "both directions together are allowed less than each alone"
    return "about the same in every direction" if max(no for _, no in bands.values()) <= 2 * min(yes for yes, _ in bands.values()) else CANT


def judge_grey(turned, grey, repairable):
    """Most wrong bytes that surely read: turned over, and grey. repairable: what the standard allows."""
    if not turned or not grey:
        return CANT
    used = "all of the repair bytes" if turned >= 0.9 * repairable else f"{100 * turned / repairable:.0f}% of the repair bytes"
    kind = ("grey counts as unknown, which is cheaper than wrong" if grey > 1.3 * repairable else
            "grey counts as wrong" if grey <= 1.15 * turned else CANT)
    return f"{used}; {kind}"


# ---- experiments ---------------------------------------------------------------------------------

PLACES = {"top left": (0.28, 0.28), "middle": (0.5, 0.5), "right": (0.45, 0.93), "bottom right": (0.95, 0.95)}


@experiment(order=8, most=230)
def reading(lab):
    """How a point is read."""
    spare = yield from find_spare(lab, px=9, dark=0, light=255)
    if spare is None:
        return lab.finding("reading", "Can single points be tested with A/B codes?", "no", finished=False)

    def confirm_ab(make, limit, step):
        """How many blocks are read as expected a step below and above the limit, in slightly changed pictures."""
        if None in limit:
            return None
        got = yield [jittered(make([x + side * step for x in limit]), i + 1) for side in (-1, 1) for i in range(5)]
        letters = [said(lab, g, spare) for g in got]
        return [f"{''.join(part).count(right)} right, {''.join(part).count(wrong)} wrong, of 20"
                for part, right, wrong in ((letters[:5], "D", "L"), (letters[5:], "L", "D"))]

    # which part of a point counts: a square of the other tone in the middle, halved
    sizes = (9, 21)
    parts = {(px, is_dark): lambda v, px=px, is_dark=is_dark: ab(lab, spare, px=px, patch=[[1 - x if is_dark else x, is_dark] for x in v])
             for px in sizes for is_dark in (True, False)}
    limits = yield from halve(lab, spare, parts, 0, 1, 7)
    for is_dark in (True, False):
        votes = yield from confirm_ab(parts[21, is_dark], limits[21, is_dark], 0.07)
        wide = {px: middle([None if x is None else 1 - x if is_dark else x for x in limits[px, is_dark]]) for px in sizes}
        lab.finding("reading", f"Which part of a {'light' if is_dark else 'dark'} point is read?", judge_area(wide), votes=votes, width_that_wins=wide)

    # the grey at which a switch point turns from dark to light, and what moves it
    tones, sizes = {"dark": DARK, "light": LIGHT}, ((7, 4), (13, 4), (7, 37))  # the last two pictures are equally large
    looks = {"base": {}, "near": {"near": [12, ADD]}, "far": {"far": [12, ADD]}, "ink": {"ink": [0.5, 8]}}
    asked = {(size, look): lambda v, size=size, look=look: ab(lab, spare, px=size[0], margin=size[1], tone=v, **tones, **looks[look])
             for size in sizes for look in looks if size == sizes[0] or look == "base"}
    turns = yield from halve(lab, spare, asked, 30, 240, 7)

    def moved(look):
        return middle([None if None in (a, b) else a - b for a, b in zip(turns[sizes[0], look], turns[sizes[0], "base"])])
    near, far, ink = moved("near"), moved("far"), moved("ink")
    votes = {}
    for look in ("base", "near", "far"):
        votes[look] = yield from confirm_ab(asked[sizes[0], look], turns[sizes[0], look], 12)
    reach = judge_reach(far if far is None else far / ADD, near if near is None else near / ADD)
    lab.finding("reading", "Is dark judged by the neighbourhood or by the whole picture?", reach, votes=votes,
                turns_at=turns[sizes[0], "base"], moved_by={"near": near, "far": far}, brighter_by=ADD)
    if reach == "local threshold":
        # light points 0.5 wide lose 3/4 of their light, and about half of the points are light
        lab.finding("reading", "What is the threshold made of?", judge_mean(None if ink is None else -ink, 0.37 * (LIGHT - DARK)),
                    fell_by=None if ink is None else -ink)
        radius = []
        for size in sizes:  # how far away must a change begin to move the threshold by less than a quarter?
            if None in turns[size, "base"]:
                radius.append(None)
                continue
            tone, low, high, silent = [turn + 0.25 * near for turn in turns[size, "base"]], 0.5, 12, 0
            for _ in range(6):
                at = (low * high) ** 0.5 * (1, 0.9, 1.1)[silent % 3]
                got = yield [ab(lab, spare, px=size[0], margin=size[1], tone=tone, **tones, far=[at, ADD])]
                letters = said(lab, got[0], spare)
                if "?" in letters:
                    silent += 1
                elif letters.count("D") >= 2:
                    low = at
                else:
                    high = at
            radius.append(round((low * high) ** 0.5 / 0.87, 2) if high < 1.5 * low else None)  # 0.87² = 3/4 of a square
        lab.finding("reading", "How large is the neighbourhood?", judge_window(radius), radius_in_points=radius)

    # where the decoder looks: switch points that are dark on one side and light on the other
    offsets, places = {}, list(PLACES.values())
    if spare == 0:  # otherwise the switch points of a block are spread over the code
        at = yield from halve(lab, 0, {way: lambda v, way=way: ab(lab, 0, places=places, px=13, split=[[1 - x, way] for x in v])
                                       for way in ("across", "down")}, 0, 1, 6, places)
        offsets = {name: [None if at[w][b] is None else round(0.5 - at[w][b], 3) for w in ("across", "down")]
                   for b, name in enumerate(PLACES)}
    lab.finding("reading", "Does the decoder look at the middle of the points?", judge_grid(offsets), looks_beside_it_by=offsets)

    variants = [(2, []), (2, ["corner"]), (7, []), (13, []), (20, [])]
    got = yield [plain_ask(lab, version=v, without=w) for v, w in variants]
    beside = {}
    for (v, w), g in zip(variants, got):
        corners, end = g.more.get("corners"), 9 * (4 + 17 + 4 * v)
        if corners and len(corners) == 4:  # some detectors report the markers' middles instead
            beside[f"version {v}{', no small marker' if w else ''}"] = [round((c - end) / 9, 2) for c in corners[2]]
    lab.finding("reading", "How far is the reported bottom right corner from the real one, in points?", beside, lines=[g.line for g in got])


def plain_ask(lab, **params):
    return Ask("plain", {"seed": lab.seed, "px": 9, **params}, code_text(lab.seed))


def halfway(yes, no):
    return round((yes + no) / 2, 3)


def told(one):
    """A border in words."""
    if not one["valid"]:
        return "invalid: even the harmless end fails"
    if one["free"] and one["yes"] is not None:
        return "no limit up to the extreme"
    if one["yes"] is not None and one["no"] is None:
        return f"surely reads up to {one['yes']}, varies beyond that"
    if one["yes"] is None:
        return "unclear: the answers change with tiny changes of the picture"
    return f"between {one['yes']} and {one['no']}"


def report(lab, name, question, one, **more):
    lab.finding(name, question, told(one), last_yes=one["yes"], last_no=one["no"], votes=one["votes"], lines=one["lines"], **more)


def read_alone(lab, dots):
    """Found or read? The dots that make a whole code fail, but only as switch points of a plain code.
    dots: [(px, width, is dark, ground)]. True: read correctly, False: misread, None: can't tell."""
    asks = [ab(lab, 1, px=px, dot=[[wide, is_dark, ground]] * 4) for px, wide, is_dark, ground in dots]
    got, out = (yield [jittered(a, k) for a in asks for k in range(1, 6)]), []
    for i, (_, _, is_dark, _) in enumerate(dots):
        letters = "".join(said(lab, g, 1) for g in got[5 * i:5 * i + 5]).replace("?", "")
        right = letters.count("D" if is_dark else "L") / max(1, len(letters))
        out.append(None if len(letters) < 12 or 0.75 < right < 0.95 else right >= 0.95)
    return out


@experiment(order=7, most=330)
def dot_size(lab):
    """The smallest dot that reads, on four grounds, dark and light."""
    keys = [(is_dark, ground, 9) for is_dark in (True, False) for ground in ((255, 190, 130, 70) if is_dark else (0, 65, 125, 185))]
    keys += [(True, 255, 5), (False, 0, 5)]

    def whole(is_dark, ground, px):
        word = "dark" if is_dark else "light"
        return lambda wide: plain_ask(lab, px=px, **{f"{word}_dot": wide, f"{word}_ground": ground})
    state = yield from border(lab, {k: whole(*k) for k in keys}, lambda k: 1, lambda k: 0.1, 4, halfway)
    failed = [k for k in keys if state[k]["no"] is not None]
    single = dict(zip(failed, (yield from read_alone(lab, [(k[2], state[k]["no"], k[0], k[1]) for k in failed]))))
    for k in keys:
        report(lab, "dot_size", f"Smallest {'dark' if k[0] else 'light'} dot on grey {k[1]}, {k[2]} px per point", state[k],
               why=judge_stage(single[k]) if k in failed else None)


@experiment(order=7, most=240)
def contrast(lab):
    """Contrast in the middle part of the code against the contrast of the rest."""
    whole = (200, 120, 60, 30)

    def series(way, g):
        dark, light = 128 - g // 2, 128 + g // 2

        def ask(c):
            inner = [128 - c // 2, 128 - c // 2 + c] if way == "centred" else [light - c, light]
            return plain_ask(lab, dark=dark, light=light, middle=[25, 25, *inner], soft=12)
        return ask
    keys = [(way, g) for way in ("centred", "shifted") for g in whole]
    state = yield from border(lab, {k: series(*k) for k in keys}, lambda k: k[1], lambda k: 6, 4, lambda yes, no: round((yes * no) ** 0.5))
    table = {side: {way: {g: state[way, g][side] for g in whole} for way in ("centred", "shifted")} for side in ("yes", "no")}
    lab.finding("contrast", "Which contrast counts, near a point or in the whole picture?", judge_contrast(**table["yes"]), last_yes=table["yes"],
                last_no=table["no"], votes={f"{way} {g}": state[way, g]["votes"] for way, g in keys}, lines=[n for s in state.values() for n in s["lines"]])


@experiment(order=14, most=400)
def dots_on_large_codes(lab):
    """Why do small dark dots fail on large codes only?"""
    me = "dots_on_large_codes"
    keys = [(version, px) for version in (7, 13, 20) for px in (7, 13)]
    state = yield from border(lab, {k: lambda wide, k=k: plain_ask(lab, version=k[0], px=k[1], dark_dot=wide) for k in keys},
                              lambda k: 1, lambda k: 0.2, 4, halfway)
    for k in keys:
        report(lab, me, f"Smallest dark dot, version {k[0]}, {k[1]} px per point", state[k])
    halves = {"left": "right", "right": "left", "top": "bottom", "bottom": "top", "middle": "edge", "edge": "middle"}
    looks = {**{f"whole points: {name}": {"keep": [name]} for name in REGIONS}, "no small markers": {"without": ["small"]},
             "no lines": {"without": ["lines"]}, "wide margin": {"margin": 12}, "light points smaller too": {"light_dot": None},
             "dots at half contrast": {"dark": 120}}
    for version, px in [k for k in keys if state[k]["no"] is not None][-2:]:
        wide = state[version, px]["no"]
        base = {"version": version, "px": px, "dark_dot": wide}
        where = f"Dots {wide} wide, version {version}, {px} px per point: "
        alone = (yield from read_alone(lab, [(px, wide, True, 255)]))[0]
        lab.finding(me, where + "found or read?", judge_stage(alone))
        asks = {name: plain_ask(lab, **{**base, **{k: wide if v is None else v for k, v in look.items()}}) for name, look in looks.items()}
        got = dict(zip(asks, (yield list(asks.values()))))
        good = [name for name in asks if got[name].read]
        votes = dict(zip(good, (yield from confirm(lab, [asks[name] for name in good])))) if good else {}
        helps = [name for name, one in votes.items() if one.word == "sure yes"]
        lab.finding(me, where + "what makes them read?", helps or "none of these", votes={n: one.votes for n, one in votes.items()},
                    dots_fail_in=[halves[n] for n in halves if f"whole points: {n}" not in good], tried=list(looks), lines=[g.line for g in got.values()])
        one = yield from border(lab, {0: lambda v: plain_ask(lab, **base, dotted=v)}, lambda k: 0, lambda k: 1, 4, halfway)
        report(lab, me, where + "which share of the points may look like this?", one[0])
        blurs = (0.25, 0.35, 0.5)
        got = yield [plain_ask(lab, **base, blur=b) for b in blurs]
        enough = next((b for b, g in zip(blurs, got) if g.read), None)
        if enough is None:
            lab.finding(me, where + "how much blur makes them read?", f"none of {blurs}", lines=[g.line for g in got])
        else:
            one = yield from border(lab, {0: lambda v: plain_ask(lab, **base, blur=v)}, lambda k: enough, lambda k: 0, 4, halfway)
            report(lab, me, where + "how much blur makes them read?", one[0])


@experiment(order=15, most=560)
def corner_markers(lab):
    """How far may all three corner markers be off, across, down and both?"""
    right, kinds = [7, 5, 3], {"a smaller centre": [7, 5, 0.5], "a larger centre": [7, 5, 5], "a thinner ring": [7, 6.9, 3], "a thicker ring": [7, 3, 3],
                               "no light strip around": [9, 5, 3], "a smaller size": [3.5, 2.5, 1.5]}
    ways = ("across", "down", "both")

    def at(kind, far):
        return None if far is None else [round(a + far * (b - a), 2) for a, b in zip(right, kinds[kind])]

    def series(kind, way):
        return lambda far: plain_ask(lab, version=7, markers=[at(kind, far) if way != "down" else right, at(kind, far) if way != "across" else right])
    state = yield from border(lab, {(k, w): series(k, w) for k in kinds for w in ways}, lambda k: 0, lambda k: 1, 4, halfway)
    for kind in kinds:
        one = {way: state[kind, way] for way in ways}
        free = all(s["free"] and s["yes"] == 1 for s in one.values())
        lab.finding("corner_markers", f"Corner markers with {kind}: in which direction does it count?",
                    "free" if free else judge_direction({way: (s["yes"], s["no"]) for way, s in one.items()}),
                    last_yes={way: at(kind, s["yes"]) for way, s in one.items()}, last_no={way: at(kind, s["no"]) for way, s in one.items()},
                    votes={way: s["votes"] for way, s in one.items()}, lines=[n for s in one.values() for n in s["lines"]],
                    numbers="width of the outer square, the hole, the centre, in points")


@experiment(order=16, most=130)
def wrong_bytes(lab):
    """How many wrong bytes per block are repaired, and does grey count as wrong?"""
    versions = {7: 20, 13: 26}  # check bytes in every block
    keys = [(v, grey) for v in versions for grey in (False, True)]
    state = yield from border(lab, {k: lambda many, k=k: plain_ask(lab, version=k[0], wrong=[many, 128 if k[1] else None]) for k in keys},
                              lambda k: 0, lambda k: versions[k[0]], 5, lambda yes, no: (yes + no) // 2)
    for v, check in versions.items():
        both = {"turned over": state[v, False], "grey": state[v, True]}
        lab.finding("wrong_bytes", f"How many wrong bytes are repaired, and does grey count as wrong? Version {v}, {check // 2} allowed",
                    judge_grey(both["turned over"]["yes"], both["grey"]["yes"], check // 2), last_yes={k: s["yes"] for k, s in both.items()},
                    last_no={k: s["no"] for k, s in both.items()}, votes={k: s["votes"] for k, s in both.items()},
                    lines=[n for s in both.values() for n in s["lines"]])
