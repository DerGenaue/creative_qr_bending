"""Why are the artworks not read? Found or read (#2), what kills them (#3), the smallest fix (#4), and how often a camera
would get it (#9), fine detail or big shapes (#10), the animations (#17).
Every artwork has two ends: the picture, which fails, and the same code drawn plainly, which reads. In between we halve.
Searches use single answers, and what they lead to is confirmed with five slightly disturbed pictures."""
import numpy as np

from lab import Ask, confirm, experiment
from pictures import TEXT, TILES, UNITS, difference

FAILING = ("sheep", "bolt", "static", "ocean", "europe", "newspaper", "night", "ripple", "snow", "sand")
CHANGES = ("size", "local", "global", "dot", "blur", "texture", "br_in")
OTHERS = ({"px": 7}, {"px": 11}, {"px": 9, "turn": 8}, {"px": 13}, {"px": 8.6, "shift": .5}, {"px": 9.5, "tilt": 15})
UNSEEN = ({"px": 6.3}, {"px": 9, "shift": .5}, {"px": 12}, {"px": 10, "turn": 12}, {"px": 9, "turn": 45}, {"px": 11, "turn": 90},
          {"px": 10, "tilt": 25}, {"px": 9, "blur": .25}, {"px": 9, "page": .3}, {"px": 5.5, "page": .5})


class Stop(Exception):
    """No answer, or no answers left for this picture."""


STOPS = (Stop, GeneratorExit)  # the lab ends an experiment with GeneratorExit when the time is up


def vary(lab, name, views):
    """The same views, a little different for every seed."""
    rng = lab.rng(f"views {name}")
    return [{**view, "px": round(view["px"] * rng.uniform(.96, 1.04), 2)} for view in views]


class Trial:
    """Questions about one artwork in one view. most: answers it may use."""

    def __init__(self, lab, name, view, most):
        self.lab, self.name, self.view, self.left, self.known, self.lines = lab, name, view, most, {}, []

    def _pay(self, count):
        if count > self.left:
            raise Stop("no answers left")
        self.left -= count

    def _one(self, spec, view, **more):
        return Ask("art", {"name": self.name, **spec, "view": view}, TEXT, **more)

    def ask(self, *specs):
        """True or False for every spec; what is known isn't asked again."""
        new = {repr(sorted(spec.items())): spec for spec in specs}
        new = {key: spec for key, spec in new.items() if key not in self.known}
        if new:
            self._pay(len(new))
            got = yield [self._one(spec, self.view) for spec in new.values()]
            self.known.update(zip(new, got))
            self.lines += [g.line for g in got]
        got = [self.known[repr(sorted(spec.items()))].read for spec in specs]
        if None in got:
            raise Stop("no answer")
        return got

    def views(self, spec, views, keep=None):
        """In how many of these views it reads. A missing answer counts as not read."""
        self._pay(len(views))
        got = yield [self._one(spec, view, note={"keep": keep} if keep and not i else {}) for i, view in enumerate(views)]
        self.lines += [g.line for g in got]
        return sum(g.read is True for g in got)

    def sure(self, *specs):
        """Five slightly disturbed pictures each: [(word, votes)]"""
        self._pay(5 * len(specs))
        out = yield from confirm(self.lab, [self._one(spec, self.view) for spec in specs])
        self.lines += [line for one in out for line in one.lines]
        return [(one.word, one.votes) for one in out]


def smallest(test, base, parts, new=False):
    """The smallest set of parts that (together with base) passes, by halving (QuickXplain). Parts may need each other.
    Right if more parts never hurt; the caller checks the result."""
    if new and (yield from test(base)):
        return []
    if len(parts) == 1:
        return parts
    half = (len(parts) + 1) // 2
    one, two = parts[:half], parts[half:]
    from_two = yield from smallest(test, base + one, two, True)
    from_one = yield from smallest(test, base + from_two, one, bool(from_two))
    return from_one + from_two


def each(order, most, after=None, names=FAILING):
    """One experiment per artwork, so that they run side by side."""
    def register(function):
        for i, name in enumerate(names):
            waits = [one.format(name) for one in after] if after else None
            experiment(order + i / 100, most, f"{function.__name__} {name}", waits)(lambda lab, name=name: function(lab, name))
        return function
    return register


# --- #2 found or read?

def stage(reads):
    """The verdict, from the answers alone. reads: {question: True or False}"""
    wide = next((w for w in (.3, .6, 1) if reads[f"squares {w}"]), None)
    if wide is None:  # perfect points don't help
        return "not found, or the grid is misplaced"
    if wide == 1:  # whole squares also change the look, a few weak points hardly do
        return "not read: points with a weak average" if reads["weak only"] else "not found, or the grid is misplaced: look of the points"
    if reads.get("moved"):
        return "not found, or the grid is misplaced: squares beside the middles help just as much, so it is the look"
    if not reads["values middle"]:
        return "not read: tones or bits of the points"
    if not reads["values mean"]:
        return "not read: the points (their average tones fail in a plain code too)"
    if reads["bad only"]:
        return "not read: misread points"
    return "not read: points in their surroundings"


@each(2, 50)
def found(lab, name):
    """Is the code not found (or its grid misplaced), or are its points not read?"""
    trial, reads, more, value, why = Trial(lab, name, {}, 50), {}, {}, None, None
    try:
        views = vary(lab, name, [{"px": 9.5}, {"px": 11}, {"px": 7}])
        for trial.view in ([{}] if lab.seed == 1 else []) + views:
            trial.known = {}
            picture, plain = yield from trial.ask({}, {"plain": UNITS})
            if plain and not picture and (yield from trial.sure({"plain": UNITS}))[0][0] == "sure yes":
                break
        else:
            value = "no view where the picture fails and the plain code surely reads"
            raise Stop(value)
        lab.share(f"view {name}", trial.view)
        asks = {"squares 0.3": {"squares": [.3, "all"]}, "squares 0.6": {"squares": [.6, "all"]}, "squares 1": {"squares": [1, "all"]},
                "values middle": {"points": "middle"}, "values mean": {"points": "mean"}, "bad only": {"squares": [.6, "bad"]},
                "weak only": {"squares": [1, "weak"]},
                "look": {"points": "look"}}
        reads = dict(zip(asks, (yield from trial.ask(*asks.values()))))
        lab.share(f"look {name}", reads["look"])
        wide = next((w for w in (.3, .6) if reads[f"squares {w}"]), None)
        if wide:
            reads["moved"], = yield from trial.ask({"squares": [wide, "moved"]})
        value = stage(reads)
        more["old_reads"] = trial.known["[]"].old == TEXT
        # near the limit? light noise (in the disturbed pictures) and slight blur
        (word, votes), = yield from trial.sure({})
        soft = yield from trial.views({}, [{**trial.view, "blur": blur} for blur in (.1, .2, .3)])
        more["picture_disturbed"], more["slightly_blurred_of_3"] = votes, soft
        more["steady"] = word == "sure no" and not soft
        decides = [asks[f"squares {wide}"]] if wide else [asks["squares 1"]]  # what the verdict hangs on
        more["confirmed"] = dict(zip(("squares", "look"), (yield from trial.sure(*decides, asks["look"]))))
        if name == "sheep":
            more["plain code with the sheep's surroundings of the markers, of 3"] = yield from trial.views({"only": ["strip", "outside", "tones"]}, OTHERS[:3])
        if name == "bolt":
            more["the bolt's code drawn plainly, of 3"] = yield from trial.views({"plain": UNITS}, OTHERS[:3])
    except STOPS as stop:
        why = str(stop) or "out of time"
    lab.finding(f"found {name}", "not found, or found but not read?", value, finished=why is None, why=why, reads=reads,
                view=trial.view, lines=trial.lines, **more)


# --- #3 what kills it?

def places(how, rng):
    """All tiles in the order in which they turn plain."""
    y, x = np.divmod(np.arange(TILES ** 2), TILES)
    key = {"left": x + y / 99, "right": -x + y / 99, "middle": np.hypot(x - 3.5, y - 3.5), "scattered": rng.permutation(TILES ** 2)}
    return np.argsort(key[how], kind="stable").tolist()


def blocks():
    """16 areas of 2 x 2 tiles, neighbours together, so that halves of the list are halves of the picture."""
    order = sorted(range(16), key=lambda i: (i // 8, i % 4 // 2, i // 4 % 2, i % 2))
    return [[2 * (i // 4) * TILES + 2 * (i % 4) + d for d in (0, 1, TILES, TILES + 1)] for i in order]


def amount(trial, rng):
    """Does it count how much is plain, or where? The markers stay as they are."""
    units, hows = [u for u in UNITS if u not in ("marker", "strip")], ("left", "right", "middle", "scattered")
    order = {how: places(how, rng) for how in hows}

    def spec(how, share):
        return {"plain": units, "tiles": sorted(order[how][:round(share * TILES ** 2)])}
    if not (yield from trial.ask(spec("scattered", 1)))[0]:
        return {"verdict": "fails with everything plain but the markers"}
    no, yes = 0, 1
    for _ in range(4):
        share = (no + yes) / 2
        no, yes = (no, share) if (yield from trial.ask(spec("scattered", share)))[0] else (share, yes)
    enough = dict(zip(hows, (yield from trial.ask(*[spec(how, min(1, yes + .1)) for how in hows]))))
    half = dict(zip(hows, (yield from trial.ask(*[spec(how, yes / 2) for how in hows]))))
    verdict = ("nearly everything has to be plain, can't tell" if yes > .8 else
               "amount" if all(enough.values()) and not any(half.values()) else
               "place" if sum(enough.values()) < 3 or any(half.values()) else "unclear")
    return {"verdict": verdict, "share": yes, "reads_with_share": enough, "reads_with_half": half}


@each(3, 100, after=["found {}"])
def cause(lab, name):
    """The smallest part of the picture that breaks the plain code, and the smallest plain part that heals the picture."""
    view = lab.known(f"view {name}")
    if view is None:
        return
    trial, out, value, why, votes = Trial(lab, name, view, 100), {}, None, None, None
    views = vary(lab, name, OTHERS)

    def heals(units):
        return (yield from trial.ask({"plain": sorted(units)}))[0]

    def breaks(units):
        return not (yield from trial.ask({"only": sorted(units)}))[0]

    def heals_here(areas):
        return (yield from trial.ask({"plain": heal, "tiles": sorted(sum(areas, []))}))[0]
    try:
        # from both ends of the list: there can be two ways
        sets = {"heals": [], "breaks": []}
        for units in (UNITS, UNITS[::-1]):
            for what, test in (("heals", heals), ("breaks", breaks)):
                found = sorted((yield from smallest(test, [], list(units))))
                if found not in sets[what]:
                    sets[what].append(found)
        asks = [(what, units) for what in sets for units in sets[what]]
        sure = yield from trial.sure(*[{"plain" if what == "heals" else "only": units} for what, units in asks])
        out |= {"all": [[what, units, n] for (what, units), (_, n) in zip(asks, sure)]}
        best = {}  # the smallest sure one, or else the first
        for (what, units), (word, n) in zip(asks, sure):
            good = word == ("sure yes" if what == "heals" else "sure no")
            if what not in best or (not good, len(units)) < (not best[what][1], len(best[what][0])):
                best[what] = units, good, n
        (heal, healed, votes_heal), (kill, broken, votes_kill) = best["heals"], best["breaks"]
        out |= {"heals": heal, "breaks": kill}
        votes = {"heals": votes_heal, "still reads with what breaks": votes_kill}
        out["healed_views"] = yield from trial.views({"plain": heal}, views)
        out["broken_views"] = len(views) - (yield from trial.views({"only": kill}, views))
        out["of"] = len(views)
        value = " + ".join(heal) if heal == kill else f"needs {' + '.join(heal)} plain; {' + '.join(kill)} alone break the plain code"
        if not (healed and broken):
            value = "unclear: " + value
        elif min(out["healed_views"], out["broken_views"]) < len(views) * 2 / 3:
            value = "only in this view: " + value
        lab.share(f"heal {name}", {"plain": heal})
        out["amount"] = yield from amount(trial, lab.rng(f"places {name}"))
        lab.share(f"amount {name}", out["amount"]["verdict"])
        if (out["amount"].get("share") or 0) <= .5:  # else nearly all places count
            where = yield from smallest(heals_here, [], blocks())
            out["where"] = sorted(sum(where, []))
            if (yield from heals_here(where)):
                lab.share(f"heal {name}", {"plain": heal, "tiles": out["where"]})
    except STOPS as stop:
        why = str(stop) or "out of time"
    lab.finding(f"cause {name}", "what kills it?", value, votes=votes, finished=why is None, why=why, view=view, lines=trial.lines, **out)


# --- #4 the smallest fix

def strength(spec, s):
    return {"change": {k: s for k in spec["change"]}} if "change" in spec else {**spec, "opacity": s}


def weakest(trial, spec, rounds=4):
    """(smallest strength that reads, largest that doesn't)"""
    no, yes = 0, 1
    for _ in range(rounds):
        s = (no + yes) / 2
        no, yes = (no, s) if (yield from trial.ask(strength(spec, s)))[0] else (s, yes)
    return yes, no


@each(4, 190, after=["cause {}"], names=("sheep", "bolt"))
def fix(lab, name):
    """The smallest change that makes it read, and the strength at which it surely does, also in views never used before."""
    view = lab.known(f"view {name}")
    if view is None:
        return
    trial, rows, before, works, why = Trial(lab, name, view, 190), [], {}, [], None
    views, heal = vary(lab, name, UNSEEN), lab.known(f"heal {name}")
    todo = {**({"cause made plain": heal} if heal else {}), "faint plain code": {"plain": UNITS},
            **{change: {"change": {change: 1}} for change in CHANGES}}
    try:
        reads = yield from trial.ask(*[strength(spec, 1) for spec in todo.values()])
        works = [k for k, read in zip(todo, reads) if read]
        for k in works:
            yes, no = yield from weakest(trial, todo[k])
            rows.append({"fix": k, "smallest": yes, "last_no": no, "changed": difference(name, strength(todo[k], yes))})
        rows.sort(key=lambda row: row["changed"])
        before = {"picture": (yield from trial.views({}, views)), "plain": (yield from trial.views({"plain": UNITS}, views)), "of": len(views)}
        for row in rows[:4]:  # the least visible ones: how strong until it is sure?
            for more in (0, .2, .5):
                if trial.left < 6 + len(views):
                    break
                s = min(1, row["smallest"] + more)
                spec = strength(todo[row["fix"]], s)
                (word, votes), = yield from trial.sure(spec)
                row.setdefault("votes", votes)  # of the smallest strength
                unseen = (yield from trial.views(spec, views)) if word == "sure yes" else None
                if unseen is not None:
                    row["unseen"] = unseen
                if unseen is not None and unseen >= .8 * before["plain"]:
                    row["file_reads"] = yield from trial.views(spec, [{}], keep=f"{name} {row['fix']} {s:.2f} seed {lab.seed}")
                    row |= {"sure": s, "changed_sure": difference(name, spec), "spec": spec}
                    if not lab.known(f"fix {name}"):
                        lab.share(f"fix {name}", spec)
                    break
                if s == 1:
                    break
    except STOPS as stop:
        why = str(stop) or "out of time"
    if rows and not lab.known(f"fix {name}"):  # not sure, but the best there is for the experiments that follow
        lab.share(f"fix {name}", strength(todo[rows[0]["fix"]], rows[0]["smallest"]))
    sure = [row for row in rows if "sure" in row]
    lab.finding(f"fix {name}", "what is the smallest change that makes it read?",
                min(sure, key=lambda row: row["changed_sure"])["fix"] if sure else None, finished=why is None, why=why,
                works_at_full_strength=works, tried=rows, unseen_before=before, lines=trial.lines)


@each(4.1, 20, after=["found {}", "fix sheep", "fix bolt"], names=FAILING[2:])
def travel(lab, name):
    """Do the fixes of the sheep and the bolt help this one, and how faint may a plain code over it be?"""
    view = lab.known(f"view {name}")
    if view is None:
        return
    trial, out, why = Trial(lab, name, view, 20), {}, None
    try:
        for other in ("sheep", "bolt"):
            if spec := lab.known(f"fix {other}"):
                spec = {k: v for k, v in spec.items() if k != "tiles"}  # places differ from picture to picture
                out[f"fix of the {other}"], = yield from trial.ask(spec)
        yes, no = yield from weakest(trial, {"plain": UNITS})
        spec = {"plain": UNITS, "opacity": yes}
        out["faint plain code"] = faint = {"smallest": yes, "last_no": no, "changed": difference(name, spec)}
        (_, faint["votes"]), = yield from trial.sure(spec)
        faint["unseen"], faint["of"] = (yield from trial.views(spec, vary(lab, name, UNSEEN[::2]))), 5
    except STOPS as stop:
        why = str(stop) or "out of time"
    lab.finding(f"travel {name}", "do the fixes help other pictures?", out, finished=why is None, why=why, lines=trial.lines)


@experiment(4.2, 1, after=[f"cause {name}" for name in FAILING])
def looks_like_a_code(lab):
    """The user's idea: the finder wants something that looks like a usual code. Two signs, both needed:
    it counts how much is plain and not where, and a code with perfect marks and middles fails for its look."""
    amounts = {n: lab.known(f"amount {n}") for n in FAILING if lab.known(f"amount {n}")}
    looks = {n: lab.known(f"look {n}") for n in FAILING if lab.known(f"look {n}") is not None}
    amounts = {n: verdict for n, verdict in amounts.items() if "can't tell" not in verdict}
    many, fail = sum(v == "amount" for v in amounts.values()), sum(not v for v in looks.values())
    value = ("can't tell" if min(len(amounts), len(looks)) < 2 else
             "yes" if 2 * many >= len(amounts) and 2 * fail >= len(looks) else
             "no" if 4 * many <= len(amounts) or 4 * fail <= len(looks) else "unclear")
    lab.finding("looks like a code", "does the overall look decide whether it is found?", value, amounts=amounts, reads_with_the_look=looks)
    yield []


# --- extra questions

def chance(lab, name, what):
    """30 tiny variations, as the frames of a camera would show it."""
    spec = {} if what == "as it is" else lab.known(f"fix {name}")
    if spec is None:
        return
    rng, trial = lab.rng(f"frames {name}"), Trial(lab, name, {}, 30)
    views = [{"px": round(9 * rng.uniform(.97, 1.03), 3), "turn": round(rng.uniform(-3, 3), 2), "shift": round(rng.uniform(0, 1), 2),
              "blur": round(rng.uniform(0, .2), 2)} for _ in range(30)]
    reads = yield from trial.views(spec, views)
    lab.finding(f"chance {name} {what}", "in how many of 30 slightly different frames is it read?", reads, of=30, lines=trial.lines)


for number, (picture, state, after) in enumerate((("sheep", "as it is", None), ("sheep", "fixed", "fix sheep"), ("bolt", "as it is", None),
                                                  ("bolt", "fixed", "fix bolt"), ("static", "as it is", None), ("ocean", "as it is", None))):
    experiment(9 + number / 100, 30, f"chance {picture} {state}", after)(lambda lab, name=picture, what=state: chance(lab, name, what))


CUTS = (.25, .35, .5, .7, 1, 1.4, 2, 2.8, 4, 5.6, 8)  # points


@each(10, 35, after=["found {}"])
def detail(lab, name):
    """Fine detail or big shapes? One half of the detail from the picture, the other from the plain code."""
    view = lab.known(f"view {name}")
    if view is None:
        return
    trial, out, value, why = Trial(lab, name, view, 35), {}, None, None
    enough = {}  # does this half alone break the plain code, when it is cut at 1 point?
    try:
        for half in ("coarse", "fine"):
            # coarse: nearly the whole picture at the smallest cut. fine: at the largest one
            first, last = yield from trial.ask({"split": [CUTS[0], half]}, {"split": [CUTS[-1], half]})
            enough[half] = not first and not last
            if first == last:
                out[half] = "always reads" if first else "never reads"
                continue
            low, high = 0, len(CUTS) - 1
            while high - low > 1:
                at = (low + high) // 2
                low, high = (at, high) if (yield from trial.ask({"split": [CUTS[at], half]}))[0] == first else (low, at)
            sides = yield from trial.sure({"split": [CUTS[low], half]}, {"split": [CUTS[high], half]})
            fails, reads = (low, high) if half == "coarse" else (high, low)
            out[half] = {"fails_at": CUTS[fails], "reads_at": CUTS[reads], "votes": [votes for _, votes in sides]}
            enough[half] = CUTS[fails] >= 1 if half == "coarse" else CUTS[fails] <= 1
        value = {(1, 1): "each is enough", (1, 0): "big shapes", (0, 1): "fine detail", (0, 0): "only both together"}[enough["coarse"], enough["fine"]]
    except STOPS as stop:
        why = str(stop) or "out of time"
    lab.finding(f"detail {name}", "is it the fine detail or the big shapes?", value, finished=why is None, why=why, lines=trial.lines, **out)


@each(17, 15, names=("wiper", "thick"))
def frames(lab, name):
    """Does the animation pass through frames that read?"""
    width = int(lab.rng(f"width {name}").integers(500, 800))
    got = yield [Ask("frame", {"name": name, "number": i, "count": 15, "width": width}, TEXT) for i in range(15)]
    lab.finding(f"frames {name}", "how many of 15 frames are read?", sum(g.read is True for g in got), of=15, lines=[g.line for g in got])
