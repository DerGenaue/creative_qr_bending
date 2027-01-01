"""Screen -> phone camera -> scanner app, one camera picture at a time. Used by phone.py.

Measured from real photos and one screen recording: tone, exposure, code size, blur, tilt,
noise, bloom. Assumed: 1920 x 1080 camera pictures, pictures per second, shake. All of it comes from
one phone in front of one monitor.
"""
import zlib

import cv2
import numpy as np
import zxingcpp

from .zxing import one_line

SCREEN_WIDTH = {"large": 698, "small": 345}  # width of the picture in monitor pixels

# how the camera turns light into grey tones
COLOUR_MIX = np.float32([[1.088, -0.123, 0.035], [-0.3, 1.429, -0.129], [-0.151, 0.161, 0.99]]) \
    * np.float32([[1], [0.947], [0.904]])
TONE_POWER, TONE_BEND, STRAY_LIGHT, TARGET_BRIGHTNESS = 0.809, 0.24, 4.0, 0.124
_light = np.linspace(0, 1, 4096)
TONE = (255 * (1 + TONE_BEND) * _light ** TONE_POWER
        / (_light ** TONE_POWER + TONE_BEND)).astype(np.float32)
PLAIN_TONE = (255 * np.where(_light < 0.0031, 12.92 * _light,  # sRGB, for the overexposed phone
                             1.055 * _light ** (1 / 2.4) - 0.055)).astype(np.float32)

ZOOM_SPREAD, FOCUS_SPREAD, SHAKE, FIRST_LOOK_DELAY = 0.12, 0.25, 0.4, 0.8
# Bloom: bright parts glow into their surroundings. This share of the light spreads, over this many
# pixels of a 1080 pixels wide camera picture. Measured on one phone with a clean lens (0.5 to 2.5%).
BLOOM, BLOOM_WIDTH = 0.015, 13

# "clean" is that phone. "glowing" is another one: set by eye from one person's memory, not measured.
# "smudged" is fitted to four photos of one front camera with a dirty lens: a wide veil and soft focus.
# bloom: how many times the clean lens, bloom_width: compared with the clean lens, white: how much
# light white parts get compared with what the camera can show (None = correctly exposed), blur: in
# pixels of a 1080 pixels wide camera picture (None = the app's own value)
PHONES = {
    "clean": {"bloom": 1, "bloom_width": 1, "white": None, "blur": None},
    "glowing": {"bloom": 20, "bloom_width": 0.35, "white": 1.6, "blur": None},
    "smudged": {"bloom": 15, "bloom_width": 6.5, "white": None, "blur": 1.7},
}
FOCUS_RUN = 2.5  # seconds between two focus runs of the camera


class App:
    """How one scanner app looks at the camera picture."""

    def __init__(self, name, width, crop, looks, fineness=1.0, lens=0.42, noise=0.15, seed="",
                 margin=0.4, frame_height=1920, room=0.67):
        self.name = name
        self.width = width            # code width in camera pixels, by size
        self.crop = crop              # side of the square that is looked at
        self.looks = looks            # camera pictures per second
        self.fineness = fineness      # resolution compared with a 1080 pixels wide picture
        self.lens = lens              # softness of the lens
        self.noise = noise
        self.seed = seed
        self.margin = margin          # how much of the page around the code is in view
        self.frame_height = frame_height
        self.room = room              # brightness around the code, for the automatic exposure


APPS = {
    "f": App("QR Scanner (PFA)", {"large": 391, "small": 279}, 765, 5, seed="f", margin=0.55),
    "b": App("Binary Eye", {"large": 815, "small": 581}, 1500, 8, fineness=2.083,
             lens=0.42 * 1.2, noise=0.15 * 1.6, seed="b"),
    "c": App("camera app*", {"large": 391, "small": 279}, 1080, 5, seed="c", frame_height=1440,
             room=0.88),
}


def _page(picture, size, margin, marks):
    """The picture on the web page of the phone test: white, with a dark panel at the right and
    corner brackets (marks). They matter because they influence the exposure and the local
    thresholds."""
    side = size + 2 * margin
    page = np.full((side, side, 3), 255, np.uint8)
    page[margin:margin + size, margin:margin + size] = cv2.resize(
        picture, (size, size), interpolation=cv2.INTER_AREA)
    if not marks:
        return page
    middle = (side - 1) / 2

    def bar(*edges):
        x0, y0, x1, y1 = [int(np.clip(round(middle + v), 0, side)) for v in edges]
        page[y0:y1, x0:x1] = (46, 16, 0)

    bar(385, -side, side, side)
    for x in (-370, 370):
        for y in (-782, 782):
            for wide, high in ((84, 15), (15, 84)):
                x2, y2 = x - np.sign(x) * wide, y - np.sign(y) * high
                bar(min(x, x2), min(y, y2), max(x, x2), max(y, y2))
    return page


class Scene:
    """One picture on the screen, seen by one app at one size. Same seed, same pictures.

    Call `start` for every new try, then `frame` with rising times."""

    page_marks = True

    def __init__(self, picture, size, app, texture=True, seed=1, phone="clean", bloom=None):
        self.app, self.texture = app, texture
        lens = PHONES[phone]
        self.bloom = min(BLOOM * (lens["bloom"] if bloom is None else bloom), 0.9)
        self.bloom_width = BLOOM_WIDTH * lens["bloom_width"]
        self.white = lens["white"]
        self.lens_blur = app.lens if lens["blur"] is None else lens["blur"] * app.fineness
        self.size = SCREEN_WIDTH[size]
        self.margin = int(self.size * app.margin)
        self.rng = np.random.default_rng([seed, zlib.crc32((size + app.seed).encode())])
        page = _page(picture, self.size, self.margin, self.page_marks)
        self.light = (page[..., ::-1] / 255.0).astype(np.float32) ** 2.2
        inner = slice(self.margin, self.margin + self.size)
        self.brightness = float((self.light[inner, inner]
                                 @ np.float32([0.2126, 0.7152, 0.0722])).mean())
        self.base_width = app.width[size]
        rows, columns = np.mgrid[:app.crop, :app.crop] / app.crop - 0.5
        self.vignette = (1 - 0.2 * (columns ** 2 + rows ** 2)).astype(np.float32)
        self.noise = self.rng.normal(0, 1, (app.crop + 80, app.crop + 80)).astype(np.float32)
        self._screens = {}

    def start(self):
        """A new try: the phone is raised again."""
        rng = self.rng
        self.zoom = float(np.exp(rng.normal(0, ZOOM_SPREAD)))
        self.roll = rng.normal(0, 2.5)
        self.tilt = rng.normal(0, 0.012, (4, 2))
        self.exposure = float(np.exp(rng.normal(0, 0.12)))
        self.position = rng.normal(0, 0.03, 2)
        self.drift, self.focus_run = 0, None
        self.zoom = min(self.zoom, self.app.crop * 0.97 / self.base_width)  # code stays in view

    def _screen(self, blur):
        """The lit screen through the lens (blur in monitor pixels), and its scale.

        The red, green and blue stripes with their dark gaps are only drawn while the lens can
        still see them; they cause the specks (moire) that disturb light areas."""
        step = round(np.log2(max(blur, 0.2)) * 4)
        blur = 2 ** (step / 4)
        stripes = blur < 0.6 and self.texture
        if step not in self._screens:
            if len(self._screens) > 6:
                self._screens.pop(next(iter(self._screens)))
            if stripes:
                screen = self.light.repeat(3, 0).repeat(3, 1)
                screen *= np.eye(3, dtype=np.float32)[np.arange(screen.shape[1]) % 3][None] * 3
                screen *= np.float32([1.15, 1.15, 0.7])[np.arange(len(screen)) % 3][:, None, None]
                screen = cv2.GaussianBlur(screen, (0, 0), 3 * blur)
            else:
                rest = np.sqrt(max(blur * blur - 0.08, 0.01))
                screen = cv2.GaussianBlur(self.light, (0, 0), rest) if rest > 0.2 else self.light
            self._screens[step] = screen, 3 if stripes else 1
        return self._screens[step]

    def _place(self, width):
        """Corners of the code in the camera picture for the current hand position."""
        rng, crop = self.rng, self.app.crop
        angle = np.radians(self.roll + rng.normal(0, 0.4))
        turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
        square = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) / 2
        square = (square + self.tilt + rng.normal(0, 0.002, (4, 2))) @ turn * width
        free = max(0, 1 - width / crop)
        return square + crop / 2 + self.position * crop * free * 3 + rng.normal(0, 2, 2)

    def _sensor(self, light, finer):
        """Every sensor pixel sees one colour; the camera fills in the other two."""
        crop = self.app.crop
        mosaic = np.empty(light.shape[:2], np.float32)
        for row, column, colour in ((0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 2)):
            mosaic[row::2, column::2] = light[row::2, column::2, colour]
        mosaic = (np.clip(mosaic, 0, 3.2) * 20000).astype(np.uint16)
        full = cv2.cvtColor(mosaic, cv2.COLOR_BayerRGGB2RGB)
        if finer > 1:
            full = cv2.resize(full, (crop, crop), interpolation=cv2.INTER_AREA)
        return full.astype(np.float32) / 20000

    def _glow(self, light):
        if not self.bloom:
            return light
        side = self.app.crop // 4  # the glow is soft, so a small picture is enough
        spread = cv2.GaussianBlur(cv2.resize(light, (side, side), interpolation=cv2.INTER_AREA),
                                  (0, 0), self.bloom_width * self.app.fineness / 4,
                                  borderType=cv2.BORDER_REPLICATE)
        spread = cv2.resize(spread, light.shape[1::-1], interpolation=cv2.INTER_LINEAR)
        return (1 - self.bloom) * light + self.bloom * spread

    def _shake(self, light):
        length = self.rng.exponential(SHAKE * self.app.fineness)
        if length <= 0.4:
            return light
        size = int(length) * 2 + 3
        direction = self.rng.uniform(0, np.pi)
        dx, dy = np.cos(direction) * length * 4, np.sin(direction) * length * 4
        path = np.zeros((size * 8, size * 8), np.float32)
        middle = size * 4
        cv2.line(path, (int(middle + dx), int(middle + dy)), (int(middle - dx), int(middle - dy)), 1, 8)
        path = cv2.resize(path, (size, size), interpolation=cv2.INTER_AREA)
        return cv2.filter2D(light, -1, path / path.sum())

    def _develop(self, light, width):
        """Exposure, noise, colour and tone: light -> grey values."""
        app, rng = self.app, self.rng
        view = 1080 * app.frame_height * app.fineness ** 2
        share = min(0.8, 2 * width * width / view)
        around = share * self.brightness + (1 - share) * app.room
        gain = (self.white or TARGET_BRIGHTNESS / around ** 2) * self.exposure
        y, x = rng.integers(0, 80, 2)
        grain = self.noise[y:y + app.crop, x:x + app.crop]
        strength = np.sqrt(np.maximum(light[..., 1], 0) * 0.0006 / gain + 0.00001 / gain ** 2,
                           dtype=np.float32)
        light = light + (grain * strength * np.float32(app.noise))[..., None]
        mixed = np.clip(cv2.transform(light, COLOUR_MIX * np.float32(gain)), 0, 1)
        level = (mixed * 4095).astype(np.uint16)
        tone = PLAIN_TONE if self.white else TONE
        grey = (np.take(tone * 0.299, level[..., 0]) + np.take(tone * 0.587, level[..., 1])
                + np.take(tone * 0.114, level[..., 2]))
        grey = (STRAY_LIGHT + grey * (1 - STRAY_LIGHT / 255)) * self.vignette
        return np.clip(grey + 0.5, 0, 255).astype(np.uint8)

    def frame(self, seconds):
        """The grey camera picture at this moment of the try."""
        rng, app = self.rng, self.app
        run = int(seconds / FOCUS_RUN)
        if run != self.focus_run:
            self.focus_run, self.defocus = run, abs(rng.normal(0, FOCUS_SPREAD))
        hunting = rng.uniform(1, 4) if seconds % FOCUS_RUN < 0.4 else 0
        self.drift = 0.8 * self.drift + rng.normal(0, 0.02)
        width = self.base_width * self.zoom * np.exp(self.drift)
        return self.photo(width, np.hypot(self.lens_blur, (self.defocus + hunting) * app.fineness))

    def photo(self, width, blur):
        """The grey camera picture with the code this wide; both in camera pixels."""
        app = self.app
        screen, scale = self._screen(blur * self.size / width)
        finer = 2 if scale == 3 and app.fineness == 1 else 1
        corners = self._place(width)
        start = scale * self.margin - (3 - scale) / 4
        end = scale * (self.margin + self.size) - (3 - scale) / 4
        change = cv2.getPerspectiveTransform(
            np.float32([[start, start], [end, start], [end, end], [start, end]]),
            np.float32(corners * finer))
        light = cv2.warpPerspective(screen, change, (app.crop * finer, app.crop * finer),
                                    flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if scale == 3:
            light = self._sensor(light, finer)
        return self._develop(self._shake(self._glow(light)), width)


def _whole_view(grey):
    """Binary Eye reads the whole camera picture: the screen in the middle of a dark room."""
    crop = len(grey)
    width = max(1990, crop)
    view = np.full((3600, width), 12, np.uint8)
    view[700:2900] = int(np.median(grey[:20]))
    top, left = 1800 - crop // 2, (width - crop) // 2
    view[top:top + crop, left:left + crop] = grey
    return view


def read_frame(app, grey, reader, number):
    """All texts the app would find in camera picture `number` of a try."""
    if app is APPS["b"]:  # the app switches between two threshold methods
        method = (zxingcpp.Binarizer.LocalAverage if number % 2 == 0
                  else zxingcpp.Binarizer.GlobalHistogram)
        found = zxingcpp.read_barcodes(_whole_view(grey), binarizer=method,
                                       text_mode=zxingcpp.TextMode.Plain)
        return [b.text for b in found[:1]]
    if app is APPS["f"]:  # reads all barcode formats, and alternately normal and inverted
        return [text for _, text in reader.read(grey, inverted=True)]
    # the one camera app that we tested on a phone reads inverted codes too
    return [text for kind, text in reader.read(grey, inverted=True) if kind == "QR_CODE"]


def scan(scene, reader, url, limit=15):
    """One try: (seconds until the address is read or None, wrong texts seen before)."""
    scene.start()
    wrong = []
    for i in range(limit * scene.app.looks):
        seconds = (i + 0.5) / scene.app.looks
        for text in read_frame(scene.app, scene.frame(seconds), reader, i):
            if one_line(text) == one_line(url):
                return seconds + FIRST_LOOK_DELAY, wrong
            wrong.append(text)
    return None, wrong
