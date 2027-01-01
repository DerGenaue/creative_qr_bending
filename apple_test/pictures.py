"""The finished artworks, and everything between them and the same code drawn plainly. One maker, `art`, draws it all,
so a line of the log is enough to draw a picture again. The artworks are read from gallery/ at run time.

    python apple_test/pictures.py      finds the codes in the artworks and writes artworks.json
"""
import json
import threading
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from creative_qr_bending.layout import Layout
from creative_qr_bending.picture import load_frames
from lab import maker

ROOT = Path(__file__).resolve().parent.parent
PLACES = Path(__file__).with_name("artworks.json")
TEXT = "https://depotcharge.com"
NAMES = {"sheep": "they_didnt_hear_it_coming_sheep", "bolt": "nothing_but_the_bolt", "static": "magnet_iron_filings_static",
         "ocean": "ocean_dusk", "europe": "europe_at_night", "newspaper": "newspaper", "night": "night_shift_truck",
         "ripple": "ripple_water", "snow": "first_snow_at_the_shared_depot", "sand": "raked_sand", "circuit": "circuit",
         "liquid": "liquid", "moonlit": "moonlit_pass_mountains", "wiper": "windscreen_wiper",
         "thick": "magnet_iron_filings_thick_lines"}
# What a picture is made of. middles: the inner half of every data point, between: the rest of it.
# tones: plain means the picture's own shapes in pure black and white
UNITS = ("marker", "strip", "outside", "small", "lines", "middles", "between", "tones")
TILES = 8  # tiles per side of the code
_lock = threading.Lock()


def grey(picture):
    return cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY) if picture.ndim == 3 else picture


def file_of(name):
    return next((ROOT / "gallery").glob(f"depotcharge_qr_{NAMES[name]}.*"))


class Art:
    """A finished picture whose pixels know their place in the code. It is never resampled."""

    def __init__(self, name):
        self.pic = pic = load_frames(file_of(name), 1)[0]
        place = json.loads(PLACES.read_text())[name]
        layout = Layout(place["version"], place["level"])
        self.n, (h, w) = layout.size, pic.shape[:2]
        n = self.n
        self.m = m = np.unpackbits(np.frombuffer(bytes.fromhex(place["matrix"]), np.uint8))[:n * n].reshape(n, n).astype(bool)
        self.corners = np.float32(np.array(place["corners"]) * [w, h])
        self.square = np.float32([[0, 0], [n, 0], [n, n], [0, n]])
        self.px = float(np.linalg.norm(self.corners[1] - self.corners[0]) / n)  # pixels per point
        places = np.stack(np.meshgrid(np.arange(w) + .5, np.arange(h) + .5), -1).astype(np.float32)
        u, v = np.moveaxis(cv2.perspectiveTransform(places, cv2.getPerspectiveTransform(self.corners, self.square)), -1, 0)
        self.u, self.v = u, v  # across and down, in points
        inside = (u >= 0) & (u < n) & (v >= 0) & (v < n)
        self.c, self.r = (np.clip(a.astype(int), 0, n - 1) for a in (u, v))
        self.off = np.maximum(abs(u - self.c - .5), abs(v - self.r - .5)) * 2  # 0 middle .. 1 edge of the square
        self.want = m[self.r, self.c] & inside
        self.tile = self.r * TILES // n * TILES + self.c * TILES // n
        kind = np.where(inside, layout.kind[self.r, self.c], "outside")
        near = np.zeros((h, w), bool)
        for y, x in ((3.5, 3.5), (3.5, n - 3.5), (n - 3.5, 3.5)):
            near |= np.maximum(abs(u - x), abs(v - y)) < 4.5
        self.data = data = kind == ""
        self.values = data | np.isin(kind, ["format", "version"])  # every point that has to be read
        self.where = {"marker": kind == "finder", "strip": near & (kind != "finder"), "small": kind == "alignment",
                      "lines": np.isin(kind, ["timing", "format", "version"]) & ~near, "outside": ~inside & ~near,
                      "middles": data & (self.off <= .5), "between": data & (self.off > .5)}
        # dark or light per pixel: the middle between the extremes within 5 points
        g = grey(pic)
        soft, k = cv2.GaussianBlur(g, (0, 0), .12 * self.px), np.ones((int(5 * self.px) | 1,) * 2, np.uint8)
        low, high = cv2.erode(soft, k).astype(np.float32), cv2.dilate(soft, k).astype(np.float32)
        overall = (np.percentile(g, 5) + np.percentile(g, 95)) / 2
        self.g, self.mid = g.astype(np.float32), np.where(high - low > 60, (low + high) / 2, overall).astype(np.float32)
        self.dark = self.g < self.mid
        self.levels = [float(np.median(g[side & inside])) for side in (self.dark, ~self.dark)]
        core = inside & (self.off < .35)
        self.middle, self.mean = self._tones(core), self._tones(inside)  # colour of every point: middle, whole square
        self.bad = ((self._average(self.dark.astype(np.float32), core) > .5) != m)[self.r, self.c]  # misread points
        # how far the average of every point is on its right side, as a share of the distance between dark and light
        far = (self._average(self.mid - self.g, inside) * np.where(m, 1, -1)) / max(1, self.levels[1] - self.levels[0])
        self.weak = (far < .1)[self.r, self.c]
        # the picture's own dark and light colour around every place
        self.own = {}
        for side in (True, False):
            sure = cv2.erode((self.dark == side).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)[..., None]
            usual = np.median(pic[self.dark == side], 0).astype(np.float32)
            blur = lambda a: cv2.GaussianBlur(a, (0, 0), 1.2 * self.px).reshape(h, w, -1)
            self.own[side] = (blur(pic * sure) + 1e-3 * usual) / (blur(sure) + 1e-3)
        # finished layers (8 bit), so that most pictures are only copied together
        solid = lambda dark: np.where(dark, 0, 255).astype(np.uint8)[..., None].repeat(3, 2)
        eight = lambda p: (p.clip(0, 255) + .5).astype(np.uint8)
        self.ideal, self.two_tones = solid(self.want), solid(self.dark)
        self.own_plain = eight(np.where(self.want[..., None], self.own[True], self.own[False]))
        self.points = {"look": np.where(self.where["between"][..., None], pic, self.ideal)}
        for how in ("middle", "mean"):
            self.points[how] = eight(np.where(data[..., None], getattr(self, how)[self.r, self.c], self.ideal))

    def _average(self, values, where):
        i, total = self.r[where] * self.n + self.c[where], self.n ** 2
        return (np.bincount(i, values[where], total) / np.maximum(np.bincount(i, minlength=total), 1)).reshape(self.n, self.n)

    def _tones(self, where):
        return np.stack([self._average(self.pic[..., j].astype(np.float32), where) for j in range(3)], -1).astype(np.float32)


@lru_cache(None)
def _load(name):
    return Art(name)


def load(name):
    with _lock:
        return _load(name)


def changed_picture(a, k):
    """k: {change: strength from 0 to 1}. size: right points fill their square in the tone they have. local: dark pixels
    darker and light ones lighter until 110 from the local middle, shapes stay. global: one tone curve, the usual dark to
    black and the usual light to white. dot: a black or white square on every point. texture: a faint pattern between the
    middles, up to 60 levels. br_in, br_out: points moved, up to 1 point at the bottom right. blur: up to 0.8 points."""
    out, data = a.pic.astype(np.float32), a.data
    move = k.get("br_out", 0) - k.get("br_in", 0)
    if move:
        to = a.square.copy()
        to[2] += move
        moved = cv2.perspectiveTransform(to[None], cv2.getPerspectiveTransform(a.square, a.corners))[0]
        change = cv2.getPerspectiveTransform(a.corners - .5, moved - .5)
        out[data] = cv2.warpPerspective(a.pic, change, a.pic.shape[1::-1], borderMode=cv2.BORDER_REPLICATE)[data]
    if k.get("local"):
        far = a.g - a.mid
        need = np.maximum(110 * k["local"] - abs(far), 0) * np.clip(abs(far) / 12, 0, 1)
        out += (need * np.where(a.dark, -1, 1) * data)[..., None]
    if k.get("size"):
        paint = data & ~a.bad & (a.dark != a.want) & (a.off <= k["size"])
        out[paint] = a.middle[a.r, a.c][paint]
    if k.get("dot"):
        paint = data & (a.off <= k["dot"])
        out[paint] = a.ideal[paint]
    if k.get("texture"):
        out += (60 * k["texture"] * (a.where["between"] & ((a.r + a.c) % 2 == 0)) * np.where(a.dark, 1, -1))[..., None]
    if k.get("global"):
        (low, high), s = a.levels, k["global"]
        curve = np.interp(np.arange(256), [0, low, high, 255], [0, low * (1 - s), high + (255 - high) * s, 255])
        out = np.take(curve.astype(np.float32), out.clip(0, 255).astype(np.uint8))
    if k.get("blur"):
        out = cv2.GaussianBlur(out, (0, 0), .8 * k["blur"] * a.px)
    return out


def show(picture, own_px, px=None, blur=0, page=0, turn=0, tilt=0, shift=0):
    """px: pixels per point (None: as in the file), blur: in points, page: white border in picture widths (the code
    keeps its size), turn and tilt in degrees, shift: part of a pixel."""
    scale = px / own_px if px else 1
    if scale != 1:
        picture = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    if blur:
        picture = cv2.GaussianBlur(picture, (0, 0), blur * own_px * scale)
    if page:
        picture = cv2.copyMakeBorder(picture, *[round(page * len(picture))] * 4, cv2.BORDER_CONSTANT, value=(255,) * 3)
    if turn or tilt or shift:
        edge = len(picture) // 4 if turn or tilt else 2
        picture = cv2.copyMakeBorder(picture, *[edge] * 4, cv2.BORDER_REPLICATE)
        side = len(picture)
        corners, angle = np.float32([[0, 0], [side, 0], [side, side], [0, side]]), np.radians(turn)
        x, y = ((corners - side / 2) @ np.float32([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])).T
        depth = 1 + y * np.sin(np.radians(tilt)) / (3 * side)
        seen = np.float32(np.stack([x / depth, y * np.cos(np.radians(tilt)) / depth], 1) + side / 2 + shift)
        picture = cv2.warpPerspective(picture, cv2.getPerspectiveTransform(corners, seen), (side, side), borderMode=cv2.BORDER_REPLICATE)
    return picture


def coarse(picture, wide):
    """Everything coarser than `wide` pixels. Strong blur is done on a smaller copy, which looks the same."""
    picture, less = picture.astype(np.float32), max(1, int(wide / 4))
    small = cv2.resize(picture, None, fx=1 / less, fy=1 / less, interpolation=cv2.INTER_AREA) if less > 1 else picture
    small = cv2.GaussianBlur(small, (0, 0), wide / less)
    return cv2.resize(small, picture.shape[1::-1], interpolation=cv2.INTER_LINEAR) if less > 1 else small


@maker
def art(name, plain=(), only=None, tiles=None, opacity=1, change=None, squares=None, points=None, split=None, view=None):
    """plain: these UNITS are replaced by the plain code. only: these come from the picture, all others are plain.
    Both only inside `tiles` (numbers in the 8 x 8 tiles), if given. opacity: how strongly the plain parts cover.
    squares: [width in points, "all", "bad", "weak" or "moved"], sure black or white squares: on the middle of every
    point, of misread ones, of those whose average is wrong or nearly so, or where four points meet (the same look, but no use for reading).
    points: the plain code, but every data point is a full square in the picture's tone of its "middle" or its "mean"; or
    "look": everything perfect, only the area between the middles is the picture's.
    split: [cut in points, "coarse" or "fine"]: that half of the detail from the picture, the other from the plain code."""
    a = load(name)
    if points:
        out = a.points[points].copy()
    elif split:
        one, two = (a.pic, a.ideal) if split[1] == "coarse" else (a.ideal, a.pic)
        wide = split[0] * a.px
        out = (coarse(one, wide) + two - coarse(two, wide)).clip(0, 255).astype(np.uint8)
    else:
        picture = (changed_picture(a, change).clip(0, 255) + .5).astype(np.uint8) if change else a.pic
        everywhere = np.ones(a.want.shape, bool)
        here = everywhere if tiles is None else np.isin(a.tile, tiles)
        keep = {unit: ~here if unit in plain else everywhere for unit in UNITS} if only is None else \
               {unit: here if unit in only else ~everywhere for unit in UNITS}
        shape = np.zeros(a.want.shape, bool)
        for unit in a.where:
            shape |= a.where[unit] & keep[unit]
        out = picture.copy()
        for layer, where in ((a.two_tones, shape & ~keep["tones"]), (a.own_plain, ~shape & keep["tones"]), (a.ideal, ~shape & ~keep["tones"])):
            cv2.copyTo(layer, where.astype(np.uint8), out)
        if opacity < 1:
            out = cv2.addWeighted(out, opacity, picture, 1 - opacity, 0)
    if squares:
        wide, which = squares
        if which == "moved":  # the square of point (r, c) sits at its bottom right corner
            r, c = (np.clip(np.round(x).astype(int) - 1, 0, a.n - 1) for x in (a.v, a.u))
            paint, tone = a.data & (np.maximum(abs(a.u - c - 1), abs(a.v - r - 1)) * 2 <= wide), a.m[r, c]
            out[paint] = np.where(tone[paint], 0, 255)[:, None]
        else:
            paint = a.values & (a.off <= wide) & {"all": True, "bad": a.bad, "weak": a.weak}[which]
            cv2.copyTo(a.ideal, paint.astype(np.uint8), out)
    return show(out, a.px, **(view or {}))


@lru_cache(None)
def _frames(name, count):
    return load_frames(file_of(name), count)


@maker
def frame(name, number, count, width=600):
    """One of `count` evenly spaced frames of an animation."""
    with _lock:
        picture = _frames(name, count)[number]
    return cv2.resize(picture, (width, width), interpolation=cv2.INTER_AREA)


def difference(name, spec):
    """How much a fix changes the picture: mean grey difference in % of black to white."""
    return round(float(np.abs(grey(art(name, **spec)).astype(float) - grey(load(name).pic)).mean() / 2.55), 2)


def find_all():
    from creative_qr_bending.check import find_code
    from creative_qr_bending.level import Drawing
    out = {}
    for name in NAMES:
        picture = load_frames(file_of(name), 1)[0]
        code, inverted = find_code(picture)
        code = Drawing.of(picture, code, inverted).code
        assert code.text == TEXT
        out[name] = {"version": code.layout.version, "level": code.layout.level, "corners": np.round(code.corners, 6).tolist(),
                     "matrix": np.packbits(code.matrix).tobytes().hex()}
    PLACES.write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    find_all()
