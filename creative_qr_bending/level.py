"""How much can a code take, and which presets does it pass? Used by check.py.

The code goes through simulated camera pictures with exactly the size, blur, tilt and light that a
preset asks for, and its readers have to read them. The camera itself comes from sim.py, the
readers from readers.py and zxing.py. The few rules about the drawing are checked in the clean
picture.
"""
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from . import zxing
from .check import WEAK, Code, _grey, dark_map, look_up, sample
from .presets import READERS
from .readers import Readers
from .sim import App, Scene

PICTURES = 24  # camera pictures per question
ENOUGH = 0.2  # share of them that has to read: a live scanner needs one good picture out of many
WIDTHS = (600, 500, 400, 350, 300, 250, 220, 200, 180, 160, 140, 120, 100, 80)  # camera pixels
BLURS = (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.25, 1.5)  # % of the code width


# --- the clean picture

@dataclass
class Drawing:
    """A picture with its code, and what the rules want to know about it."""
    picture: np.ndarray  # square, as the camera sees it
    code: object  # check.Code, its places fit `picture`
    inverted: bool
    dark: np.ndarray = field(init=False)  # dark or light per pixel, after undoing an inversion
    grey: np.ndarray = field(init=False)

    def __post_init__(self):
        upright = 255 - self.picture if self.inverted else self.picture
        self.grey = _grey(upright, 1400)
        self.dark = dark_map(self.grey, self.code)
        self._align()

    def _align(self):
        """zxing-cpp can be half a point off on unusual corner markers. In a flat picture, the
        middles of the three marker centres are more exact, so use them if they fit no worse."""
        code, n, side = self.code, self.code.layout.size, len(self.dark)
        points = np.float32([[3.5, 3.5], [n - 3.5, 3.5], [3.5, n - 3.5]])
        size = side * np.linalg.norm(code.corners[1] - code.corners[0]) / n  # pixels per point
        _, parts, facts, middles = cv2.connectedComponentsWithStats(self.dark.astype(np.uint8))
        found = []
        for x, y in code.to_picture(points, side, side):
            part = parts[int(np.clip(y, 0, side - 1)), int(np.clip(x, 0, side - 1))]
            right_size = 4 < facts[part, cv2.CC_STAT_AREA] / size ** 2 < 14  # 9 is normal
            if not part or not right_size or np.hypot(*(middles[part] + 0.5 - (x, y))) > size:
                return
            found.append(middles[part] + 0.5)
        change = cv2.getAffineTransform(points, np.float32(found))
        corners = cv2.transform(np.float32([[[0, 0], [n, 0], [n, n], [0, n]]]), change)[0] / side
        aligned = replace(code, corners=corners)
        wrong = [np.sum(look_up(self.dark, c) != code.matrix) for c in (code, aligned)]
        if wrong[1] <= wrong[0]:
            self.code = aligned

    @classmethod
    def of(cls, picture, code, inverted=False):
        height, width = picture.shape[:2]
        side = max(height, width)
        if height != width:  # the simulated page only takes squares
            background = (0, 0, 0) if inverted else (255, 255, 255)
            picture = cv2.copyMakeBorder(picture, 0, side - height, 0, side - width,
                                         cv2.BORDER_CONSTANT, value=background)
            code = replace(code, corners=code.corners * [width / side, height / side])
        return cls(picture, code, inverted)

    def darkness(self, across, down):
        """Dark or light at places given in points; outside the picture there is nothing (None)."""
        side = len(self.dark)
        places = self.code.to_picture(np.stack([across, down], -1), side, side)
        if (places < 0).any() or (places >= side).any():
            return None
        return self.dark[places[:, 1].astype(int), places[:, 0].astype(int)]

    def round_corners(self):
        """How many of the 12 outer corners of the corner markers are not sharp: dark just inside
        the corner, light just outside."""
        n, count = self.code.layout.size, 0
        for x, y in ((3.5, 3.5), (n - 3.5, 3.5), (3.5, n - 3.5)):
            for a, b in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                inside = self.darkness(np.array([x + 3.3 * a]), np.array([y + 3.3 * b]))
                outside = self.darkness(np.array([x + 3.8 * a]), np.array([y + 3.8 * b]))
                sharp = inside is not None and inside[0]
                if outside is not None:  # beyond the edge of the file there is nothing dark
                    sharp = sharp and not outside[0]
                count += not sharp
        return count

    def wrong_dotted_lines(self):
        """Share of the dotted lines that is drawn over."""
        lines = self.code.layout.kind == "timing"
        return float((look_up(self.dark, self.code) != self.code.matrix)[lines].mean())

    def quiet_zone(self, own):
        """Light points around the outer sides of the corner markers, at most 4. `own` is the strict
        way: in the file, along the whole side. Otherwise everything outside the file counts as
        light, and only the middle of each side matters, where the readers lay their lines."""
        n, free = self.code.layout.size, 4.0
        along = np.linspace(0.1, 6.9, 35) if own else np.linspace(2.5, 4.5, 11)
        full = np.ones(len(along))
        for left, top in ((0, 0), (n - 7, 0), (0, n - 7)):
            for beside in (True, False):
                for step in np.arange(0.45, free, 0.1):  # the marker may be a bit too wide
                    if beside:
                        seen = self.darkness(full * (n + step if left else -step), top + along)
                    else:
                        seen = self.darkness(left + along, full * (n + step if top else -step))
                    if seen is None and not own:
                        break
                    if seen is None or seen.mean() > 0.1:
                        free = float(step) - 0.05 if step > 0.5 else 0.0
                        break
        return round(free, 1)

    def reading_offset(self):
        """How far beside the middle of the points a reader may look, in points, until one block
        has more wrong bytes than it can repair."""
        layout, reached = self.code.layout, 0.0
        ways = _distortions(layout.size)
        for offset in np.arange(0, 0.5, 0.01):
            for x, y in ways:
                wrong = look_up(self.dark, self.code, (offset * x, offset * y)) != self.code.matrix
                if layout.wrong_bytes(wrong).max() > layout.repairable:
                    return reached
            reached = float(offset)
        return reached


def _distortions(size):
    """Ways to look beside the middle of the points, scaled so that the worst point is off by 1:
    the whole grid shifted in 8 directions, stretched, turned, or pulled at one corner."""
    down, across = np.indices((size, size)) / (size - 1) * 2 - 1
    ways = [(np.cos(a), np.sin(a)) for a in np.arange(8) * np.pi / 4]
    corner = (1 + down) * (1 + across) / 4 / 2 ** 0.5
    for sign in (1, -1):
        ways += [(sign * across, 0), (0, sign * down), (sign * corner, sign * corner),
                 (-sign * down / 2 ** 0.5, sign * across / 2 ** 0.5)]
    return ways


# --- the camera pictures

class Exam(Scene):
    """Camera pictures with exactly the size, blur and light that a preset asks for."""

    page_marks = False

    def __init__(self, drawing, preset, width=None, blur=None):
        corners = drawing.code.corners
        width = width or preset.width
        self.code_width = width / float(np.linalg.norm(corners[1] - corners[0]))  # with its border
        self.sigma = (preset.blur if blur is None else blur) / 100 * width
        self.preset = preset
        app = App("", {"large": self.code_width}, crop=int(self.code_width * 1.3) + 40, looks=1,
                  noise=0.15 * preset.noise, seed="exam", margin=0.3)
        super().__init__(drawing.picture, "large", app, texture=False, bloom=preset.glow)
        self.even_light = self.vignette

    def start(self):
        rng, preset, crop = self.rng, self.preset, self.app.crop
        self.roll = rng.normal(0, preset.turn)
        self.tilt = rng.normal(0, preset.tilt / 100, (4, 2))
        self.exposure = float(np.exp(rng.normal(0, 0.12)))
        self.position = rng.normal(0, 0.03, 2)
        angle = rng.uniform(0, 2 * np.pi)
        rows, columns = np.mgrid[:crop, :crop] / crop - 0.5
        ramp = np.clip(0.5 + columns * np.cos(angle) + rows * np.sin(angle), 0, 1)
        self.vignette = self.even_light * (1 - preset.shadow / 100 * ramp).astype(np.float32)

    def _place(self, width):
        self.corners = super()._place(width)
        return self.corners

    def _shake(self, light):
        """No random shake, but the blur of the preset."""
        return cv2.GaussianBlur(light, (0, 0), self.sigma) if self.sigma > 0.1 else light

    def take(self):
        """The next camera picture; `corners` then holds where the picture is in it."""
        self.start()
        return self.photo(self.code_width, self.app.lens)


class Panel:
    """The readers of the presets, as far as they are installed. Use it in a `with` block."""

    PACKAGE = {"zxing-cpp": "zxing-cpp", "zbar": "zbar", "quirc": "quirc", "OpenCV": "opencv"}

    def __init__(self):
        reason = zxing.missing()
        self.missing = {"ZXing": reason} if reason else {}
        self.java = nullcontext() if reason else zxing.Reader()
        self.others = Readers(tuple(self.PACKAGE.values()))
        self.missing |= {name: self.others.skipped[package] for name, package in self.PACKAGE.items()
                         if package in self.others.skipped}
        self.ready = [name for name in READERS if name not in self.missing]

    def __enter__(self):
        self.java = self.java.__enter__()
        return self

    def __exit__(self, *problem):
        self.java and self.java.__exit__(*problem)

    def read(self, grey, text, names):
        """Which of these readers find exactly this text? ZXing also looks at the inverted picture."""
        packages = {name: self.PACKAGE[name] for name in names if name != "ZXing"}
        answers = self.others.read(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR), packages.values())
        found = {name: answers[package] == text for name, package in packages.items()}
        if "ZXing" in names:
            found["ZXing"] = ("QR_CODE", zxing.one_line(text)) in self.java.read(grey, inverted=True)
        return found


def shares(drawing, preset, panel, names, pictures=PICTURES, **conditions):
    """{reader: share of the camera pictures that it reads}, for those that are installed."""
    exam, counts = Exam(drawing, preset, **conditions), Counter()
    names = [name for name in names if name in panel.ready]
    for _ in range(pictures):
        counts.update(panel.read(exam.take(), drawing.code.text, names))
    return {name: counts[name] / pictures for name in names}


def limits(drawing, preset, panel, names):
    """{reader: (smallest width, most blur)} with everything else as in the preset, None where
    nothing reads. The blur is tried on a large code."""
    smallest, most = dict.fromkeys(names), dict.fromkeys(names)
    for result, steps, conditions in ((smallest, WIDTHS, lambda v: {"width": v}),
                                      (most, BLURS, lambda v: {"width": WIDTHS[0], "blur": v})):
        misses = dict.fromkeys(names, 0)
        for step in steps:
            still = [name for name in names if misses[name] < 2]
            found = shares(drawing, preset, panel, still, PICTURES // 2, **conditions(step))
            for name in still:
                if found[name] >= ENOUGH:
                    result[name], misses[name] = step, 0
                elif result[name]:  # one miss can be bad luck, two in a row are the end
                    misses[name] += 1
    return {name: (smallest[name], most[name]) for name in names}


# --- the verdict

@dataclass
class Verdict:
    preset: object
    broken: list  # rules that the drawing breaks, in plain words
    shares: dict  # {reader: share of the camera pictures that it reads}
    missing: dict  # {reader of this preset that is not installed: what it needs}

    @property
    def failing(self):
        """Readers of this preset that read too little."""
        return [n for n in self.preset.readers if n in self.shares and self.shares[n] < ENOUGH]

    @property
    def passed(self):
        """True, False, or None if a missing reader keeps us from knowing."""
        good = [n for n in self.preset.readers if self.shares.get(n, 0) >= ENOUGH]
        if self.broken or (self.failing and self.preset.need == "all"):
            return False
        if self.preset.need == "any" and good:
            return True
        return None if self.missing else not self.failing


def broken_rules(facts, preset):
    """What the drawing itself breaks. `facts` come from `look_at`."""
    broken, near = [], 0.25  # quiet zones are measured to about a quarter of a point
    if facts["grid"] > preset.max_grid:
        broken.append("the grid is {0} x {0} points, at most {1} x {1} are allowed"
                      .format(facts["grid"], preset.max_grid))
    if facts["inverted"] and preset.inverted == "no":
        broken.append("the code is inverted (light on dark)")
    if facts["round corners"] and preset.corners == "sharp":
        broken.append(f"{facts['round corners']} of the 12 outer corners of the corner markers "
                      "are not sharp")
    if facts["dotted lines"] and preset.dotted_lines == "kept":
        broken.append(f"the dotted lines are drawn over ({facts['dotted lines']:.0%} of their "
                      "points are wrong)")
    if facts["quiet zone"] < preset.quiet_zone - near:
        broken.append(f"something dark is close to a corner marker, only {facts['quiet zone']:g} of "
                      f"{preset.quiet_zone:g} points of quiet zone are free")
    elif facts["own border"] < preset.quiet_zone - near and preset.own_border == "yes":
        broken.append(f"the file has only {facts['own border']:g} points of quiet zone at the corner "
                      f"markers, {preset.quiet_zone:g} are needed")
    if facts["reading offset"] < preset.offset:
        broken.append(f"it only reads up to {facts['reading offset']:.2f} points beside the middle "
                      f"of each point, {preset.offset:g} are needed")
    return broken


def look_at(drawing):
    """The facts that the rules need, from the clean picture."""
    return {"grid": drawing.code.layout.size, "inverted": drawing.inverted,
            "round corners": drawing.round_corners(),
            "dotted lines": drawing.wrong_dotted_lines(),
            "quiet zone": drawing.quiet_zone(own=False),
            "own border": drawing.quiet_zone(own=True), "reading offset": drawing.reading_offset()}


def judge(drawing, facts, preset, panel):
    return Verdict(preset, broken_rules(facts, preset), shares(drawing, preset, panel, preset.readers),
                   {n: panel.missing[n] for n in preset.readers if n in panel.missing})


# --- in plain words

def _place_name(places):
    """In which part of the picture most of these places (as shares of it) are."""
    column, row = np.clip((places * 3).astype(int), 0, 2).T
    (down, across), _ = Counter(zip(row.tolist(), column.tolist())).most_common(1)[0]
    if (down, across) == (1, 1):
        return "in the middle"
    names = " ".join(filter(None, (("top", "", "bottom")[down], ("left", "", "right")[across])))
    return f"at the {names}"


def _why_weak(drawing, weak):
    """The most common reason why these points are misread."""
    code, side = drawing.code, len(drawing.grey)
    n, matrix = code.layout.size, code.matrix
    soft = cv2.GaussianBlur(drawing.grey, (0, 0), 1.5)
    reach = int(2.5 * side * np.linalg.norm(code.corners[1] - code.corners[0]) / n)
    steps = (np.arange(7) + 0.5) / 7
    reasons = Counter()
    for row, column in weak:
        across, down = np.meshgrid(column + steps, row + steps)
        places = code.to_picture(np.stack([across, down], -1), side, side).astype(int)
        x, y = places.clip(0, side - 1).T
        right = (drawing.dark[y, x] == matrix[row, column]).reshape(7, 7)
        near = soft[max(0, y[24] - reach):y[24] + reach, max(0, x[24] - reach):x[24] + reach]
        low, high = np.percentile(near, (5, 95))
        if not right[3, 3]:
            reasons["they are drawn wrong"] += 1
        elif low > 0.5 * high:
            reasons["too little contrast"] += 1
        elif right.mean() < 0.6:
            reasons["they are drawn too small"] += 1
        else:
            reasons["single points that run into their neighbours"] += 1
    return reasons.most_common(1)[0][0]


def inspect(drawing, preset, java):
    """What happens in the camera pictures of a preset: a map of the misread points for each, and
    how often ZXing gets how far. `java` is a running ZXing reader or None."""
    code, exam, looks, stages = drawing.code, Exam(drawing, preset), [], Counter()
    for _ in range(PICTURES):
        grey = exam.take()
        grey = 255 - grey if drawing.inverted else grey
        # from places in the picture to places in the camera picture, both as shares
        change = cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]),
                                             np.float32((exam.corners + 0.5) / len(grey)))
        corners = cv2.perspectiveTransform(np.float32(code.corners)[None], change)[0]
        seen = Code(code.text, code.layout, None, corners)
        looks.append(sample(grey, seen) != code.matrix)
        if java:
            stages[_stage(java, grey, seen)] += 1
    return looks, stages


def explain(drawing, looks, stages):
    """In plain words, what `inspect` found: weak points first, then what ZXing stumbles on."""
    code, limit, lines = drawing.code, drawing.code.layout.repairable, []
    weak = np.argwhere((np.mean(looks, axis=0) >= WEAK) & (code.layout.bit >= 0))
    worst = np.median([code.layout.wrong_bytes(w) for w in looks], axis=0).max()
    if len(weak) and worst > limit / 2:
        places = code.to_picture(weak[:, ::-1] + 0.5, 1, 1)
        fate = "too many wrong bytes" if worst > limit else "little repair reserve left"
        lines.append(f"{fate}: {worst:.0f} in the worst block, which can repair {limit}. Most weak "
                     f"points are {_place_name(places)}. Main reason: {_why_weak(drawing, weak)}")
    for stage, text in (("corners", "ZXing does not find the corner markers"),
                        ("gridsize", "ZXing miscounts the grid (width of the corner markers)"),
                        ("marker", "ZXing misses the small marker at the bottom right")):
        if stages[stage] >= PICTURES / 4:
            lines.append(f"{text} in {stages[stage]} of {PICTURES} pictures")
    return lines


def _stage(java, grey, seen):
    """Where ZXing gets to: corners, gridsize, marker (small marker not found or mistaken), grid."""
    stage, _, grid, marks = java.detect_marks(grey)
    if stage != "grid":
        return stage
    n = seen.layout.size
    if len(grid) != n:
        return "gridsize"
    if n == 21:  # the smallest code has no small marker
        return "grid"
    true = seen.to_picture([[n - 6.5, n - 6.5]], len(grey), len(grey))[0]
    point = np.linalg.norm(marks[2] - marks[1]) / (n - 7)
    return "grid" if len(marks) > 3 and np.linalg.norm(marks[3] - true) < point else "marker"


def easier(drawing, preset, panel, names):
    """What would have to be easier for these readers, in plain words."""
    ways = (("with half the blur", {"blur": preset.blur / 2}),
            ("at 1.5 times the size", {"width": round(preset.width * 1.5)}),
            ("at 1.5 times the size with half the blur",
             {"blur": preset.blur / 2, "width": round(preset.width * 1.5)}))
    for text, conditions in ways:
        found = shares(drawing, preset, panel, names, **conditions)
        if all(found[name] >= ENOUGH for name in names):
            return f"would read {text}"
    return "not even at 1.5 times the size with half the blur"


def report(drawing, presets, asked=None):
    """Test and print the level of a code. `presets` go from strict to loose. Returns the verdict
    on the asked preset, or None if there was none."""
    facts = look_at(drawing)
    with Panel() as panel:
        verdicts = [judge(drawing, facts, preset, panel) for preset in presets]
        good = [v for v in verdicts if v.passed]
        print("  level: " + _level(verdicts))
        for verdict in verdicts:
            preset, result = verdict.preset, {True: "yes", False: "no", None: "unknown"}
            title = f"{preset.name} ({preset.subtitle})"
            counts = " ".join(f"{n} {verdict.shares[n] * PICTURES:.0f}/{PICTURES}"
                              for n in preset.readers if n in verdict.shares)
            print(f"    {title:33} {result[verdict.passed]:8} camera pictures read: {counts or '-'}")
            for name, reason in verdict.missing.items():
                print(f"      SKIPPED {name}: {reason}")
        print(f"  reads up to {facts['reading offset']:.2f} points beside the middle of each point "
              "(real readers are often off by about 0.1)")
        _print_limits(drawing, presets[-1], panel)
        _print_small_marker(drawing, presets[-1], panel.java)
        # explain the next stricter preset, and the one that was asked for
        position = verdicts.index(good[0]) if good else len(verdicts)
        wanted = verdicts[max(position - 1, 0):position]
        wanted += [v for v in verdicts if v.preset.name == asked and v not in wanted]
        for verdict in wanted:
            if verdict.passed is False:
                _print_missing(drawing, verdict, panel)
    return next((v for v in verdicts if v.preset.name == asked), None)


def _level(verdicts):
    """The level in one line. Presets that a missing reader leaves open are named, because the code
    may be better than what could be tested."""
    passed = next((i for i, v in enumerate(verdicts) if v.passed), len(verdicts))
    best = verdicts[passed].preset if passed < len(verdicts) else None
    unknown = [v for v in verdicts[:passed] if v.passed is None]
    if not unknown:
        return f"{best.name} ({best.subtitle})" if best else \
            "none, it doesn't even pass the loosest preset"
    names = " and ".join(v.preset.name for v in unknown)
    readers = ", ".join(dict.fromkeys(name for v in unknown for name in v.missing))
    return (f"at least {best.name} ({best.subtitle}). " if best else "unknown. ") + \
        f"Not tested for {names}, missing: {readers}"


def _print_limits(drawing, preset, panel):
    print(f"  what each reader can take, in easy light (as in {preset.name}):")
    for name, (width, blur) in limits(drawing, preset, panel, panel.ready).items():
        if width is None and blur is None:
            print(f"    {name:10} doesn't read it")
            continue
        size = f"code down to {width} px wide" if width else "no size"
        print(f"    {name:10} {size:26} blur up to {blur or 0:g}% of the code width")


def _print_small_marker(drawing, preset, java):
    """Separate from the reading offset: without this marker the grid is off by whole points."""
    if not java or drawing.code.layout.size == 21:  # the smallest code has none
        return
    stages = inspect(drawing, preset, java)[1]
    tries = stages["grid"] + stages["marker"]
    print("  small marker at the bottom right: " + (
        f"ZXing finds it in {stages['grid']} of {tries} pictures" if tries else
        "unknown, ZXing never gets that far"))


def _print_missing(drawing, verdict, panel):
    preset = verdict.preset
    print(f"  missing for {preset.name} ({preset.subtitle}):")
    for line in verdict.broken:
        print(f"    - {line}")
    # with "any", one reader is enough, so there is only something to explain if none reads
    if verdict.failing and (preset.need == "all" or
                            not any(verdict.shares.get(n, 0) >= ENOUGH for n in preset.readers)):
        print(f"    - {', '.join(verdict.failing)}: too few camera pictures read ({preset.width} px "
              f"wide, blur {preset.blur:g}%), "
              f"{easier(drawing, preset, panel, verdict.failing)}")
        for line in explain(drawing, *inspect(drawing, preset, panel.java)):
            print(f"      {line}")
