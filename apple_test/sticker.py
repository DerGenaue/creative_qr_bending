"""Daniel's idea: a tiny QR code that looks fine but can't be read, on or next to the artwork. Does it make Apple look, and read the big one?"""
import cv2
import numpy as np

import pictures
from creative_qr_bending.layout import Layout
from lab import Ask, experiment, maker

AWAY = 34  # points of white page on every side when something lies next to the code


def tiny(kind, seed=0):
    """21 x 21, True = dark. "fake": real markers and dotted lines, random everything else. "real": says TINY. "noise": no markers."""
    real = cv2.QRCodeEncoder.create().encode("TINY") < 128
    real = real[np.ix_(real.any(1), real.any(0))]
    random = np.random.default_rng(seed).random(real.shape) < .5
    if kind == "noise":
        return random
    return real if kind == "real" else np.where(np.isin(Layout((len(real) - 17) // 4).kind, ("", "format")), random, real)


@maker
def sticker(name, kind="fake", wide=10, spots=(), page=False):
    """spots: middles of the stickers in points, row and column of the picture as it lies, from the code's top left corner.
    wide: points of the big code that one sticker covers, without its light border of 2 small points."""
    a = pictures.load(name)
    out, n = a.pic.copy(), a.n
    top, left = (min(c[1] for c in a.corners), min(c[0] for c in a.corners))
    if page:
        edge = round(AWAY * a.px)
        out = cv2.copyMakeBorder(out, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        top, left = top + edge, left + edge
    for i, (r, c) in enumerate(spots):
        m = np.pad(tiny(kind, i), 2)
        side = round(wide * a.px * 25 / 21)
        small = cv2.resize(np.where(m, 0, 255).astype(np.uint8).repeat(16, 0).repeat(16, 1), (side, side), interpolation=cv2.INTER_AREA)
        y, x = round(top + r * a.px - side / 2), round(left + c * a.px - side / 2)
        y, x = np.clip(y, 0, len(out) - side), np.clip(x, 0, out.shape[1] - side)
        out[y:y + side, x:x + side] = small[..., None]
    return out


def series(n):
    """n: points across the big code"""
    h, side = n / 2, n + 17
    return {"nothing": {}, "white page, nothing": {"page": True},
            "fake to the right, 21 wide": {"page": True, "wide": 21, "spots": [[h, side]]}, "fake to the right, 10 wide": {"page": True, "spots": [[h, n + 9]]},
            "fake below, 21 wide": {"page": True, "wide": 21, "spots": [[side, h]]}, "fake off the corner, 21 wide": {"page": True, "wide": 21, "spots": [[side, side]]},
            "fakes on all four sides": {"page": True, "wide": 21, "spots": [[h, side], [h, -17], [side, h], [-17, h]]},
            "real one to the right, 21 wide": {"page": True, "wide": 21, "kind": "real", "spots": [[h, side]]},
            "only noise to the right": {"page": True, "wide": 21, "kind": "noise", "spots": [[h, side]]},
            "on it: middle, 10 wide": {"spots": [[h, h]]}, "on it: middle, 6 wide": {"wide": 6, "spots": [[h, h]]}, "on it: middle, 14 wide": {"wide": 14, "spots": [[h, h]]},
            "on it: right edge, 10 wide": {"spots": [[h, n - 6]]}, "on it: bottom edge, 10 wide": {"spots": [[n - 6, h]]},
            "on it: real one in the middle": {"kind": "real", "spots": [[h, h]]}, "on it: noise in the middle": {"kind": "noise", "spots": [[h, h]]},
            "on it: four, 6 wide": {"wide": 6, "spots": [[n * .3, h], [h, n * .3], [n * .7, h], [h, n * .7]]}}


NAMES = ("sheep", "ripple", "static", "ocean", "snow", "newspaper", "europe", "bolt", "night")


@experiment(order=.3, most=600)
def stickers(lab):
    jobs = [(n, s, k) for n in NAMES for s in series(21) for k in range(3)]
    got = yield [Ask("sticker", {"name": n, **series(pictures.load(n).n)[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("stickers", f"{n}: with a tiny QR code, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series(21)})
    lab.finding("tiny", "how often was the tiny real one read, of 27?", {s: sum("TINY" in g.texts for (_, b, _), g in zip(jobs, got) if b == s) for s in series(21) if "real" in s})


# Second round: decoys that share the big code's place instead of lying beside it.

def fake(version, seed=0):
    """A whole code with real markers and lines but random data, True = dark"""
    kind = Layout(version).kind
    n = 17 + 4 * version
    dark = np.random.default_rng(seed).random((n, n)) < .5
    def rings(r, c, half):
        for y in range(-half - 1, half + 2):
            for x in range(-half - 1, half + 2):
                if 0 <= r + y < n and 0 <= c + x < n:
                    d = max(abs(y), abs(x))
                    dark[r + y, c + x] = d in (0, 1, 3) if half == 3 else d in (0, 2)
    line = np.arange(n) % 2 == 0
    dark[6], dark[:, 6] = line, line
    for r in range(n):
        for c in range(n):
            if kind[r, c] == "align" and all(0 <= r + d < n and 0 <= c + d < n and kind[r + d, c + d] == "align" for d in (-2, 2)) \
                    and kind[r - 2, c + 2] == kind[r + 2, c - 2] == "align":
                keep = dark.copy()
                rings(r, c, 2)
                out = np.ones((n, n), bool)
                out[r - 2:r + 3, c - 2:c + 3] = False
                dark[out] = keep[out]
    for r, c in ((3, 3), (3, n - 4), (n - 4, 3)):
        rings(r, c, 3)
    return dark


def draw(out, dark, y, x, side, strength=1., border=2):
    """Blends a code into the picture, its outer edge (with border) at y, x"""
    m = np.pad(dark, border)
    small = cv2.resize(np.where(m, 0, 255).astype(np.uint8).repeat(16, 0).repeat(16, 1), (side, side), interpolation=cv2.INTER_AREA)
    y, x = round(np.clip(y, 0, len(out) - side)), round(np.clip(x, 0, out.shape[1] - side))
    old = out[y:y + side, x:x + side].astype(float)
    out[y:y + side, x:x + side] = np.round(old * (1 - strength) + small[..., None] * strength).astype(np.uint8)


@maker
def lure(name, how="", version=1, strength=1., wide=6, gap=4):
    """how: veil = one faint fake over the whole picture, hole = the picture lies in the middle of a larger fake, twin = a fake of the same kind next to it,
    eyes = a tiny fake in the centre of each corner marker, seats = one on every small marker, ends = one on the bottom right small marker."""
    a = pictures.load(name)
    out, n, px = a.pic.copy(), a.n, a.px
    top, left = min(c[1] for c in a.corners), min(c[0] for c in a.corners)
    if how == "veil":
        draw(out, fake(version), top, left, round(n * px), strength, 0)
    elif how in ("hole", "twin"):
        edge = round((n + gap * 2 + 8) * px) if how == "twin" else round(wide * px) + round(gap * px)
        big = cv2.copyMakeBorder(out, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        if how == "twin":
            draw(big, fake(version), top + edge, left + edge + (n + gap) * px, round(n * px), 1, 0)
            return big[edge:edge + len(out)]
        ring = np.full_like(big, 255)
        draw(ring, fake(version), px, px, len(big) - 2 * round(px), 1, 0)
        ring[edge - round(gap * px) + 0:len(big) - edge + round(gap * px), edge - round(gap * px):big.shape[1] - edge + round(gap * px)] = 255
        ring[edge:edge + len(out), edge:edge + out.shape[1]] = out
        return ring
    elif how:
        ends = [(3.5, 3.5), (3.5, n - 3.5), (n - 3.5, 3.5)]
        from small import spots
        seats = [(r + .5, c + .5) for r, c in spots(n)]
        at = ends if how == "eyes" else seats if how == "seats" else [max(seats)]
        flip = cv2.getPerspectiveTransform(np.float32([[0, 0], [n, 0], [n, n], [0, n]]), np.float32(a.corners))
        for i, (r, c) in enumerate(at):
            x, y = cv2.perspectiveTransform(np.float32([[[c, r]]]), flip)[0, 0]
            side = round(wide * px)
            draw(out, tiny("fake", i), y - side / 2, x - side / 2, side, 1, 1)
    return out


LURES = {"nothing": {}, **{f"veil, {17 + 4 * v} points, {s:.0%}": {"how": "veil", "version": v, "strength": s} for v in (1, 3, 7) for s in (.1, .2, .35)},
         "in a larger fake, rim 12": {"how": "hole", "version": 7, "wide": 12}, "in a larger fake, rim 20": {"how": "hole", "version": 9, "wide": 20},
         "in a larger fake, rim 20, no gap": {"how": "hole", "version": 9, "wide": 20, "gap": 1},
         "twin of 21 points": {"how": "twin", "version": 1}, "twin of 45 points": {"how": "twin", "version": 7},
         "tiny ones in the corner markers": {"how": "eyes", "wide": 3}, "tiny ones on the small markers": {"how": "seats", "wide": 5},
         "larger ones on the small markers": {"how": "seats", "wide": 8}, "on the bottom right small marker": {"how": "ends", "wide": 6}}


@experiment(order=.4, most=700)
def lures(lab):
    jobs = [(n, s, k) for n in NAMES for s in LURES for k in range(3)]
    got = yield [Ask("lure", {"name": n, **LURES[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("lures", f"{n}: with other decoys, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in LURES})


# Third round, Daniel's idea as well: just write "QR code" next to it. BANANA shows whether the meaning matters.

@maker
def label(name, text="", where="below", tall=6, dark=False, frame=False):
    """text next to the artwork on a white (or dark) page, capital letters `tall` points high. frame: a thick rounded frame around both."""
    a = pictures.load(name)
    edge, ink, paper = round(20 * a.px), (255,) * 3 if dark else (0,) * 3, (25,) * 3 if dark else (255,) * 3
    out = cv2.copyMakeBorder(a.pic, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=paper)
    h, w = out.shape[:2]
    if text:
        font, one = cv2.FONT_HERSHEY_DUPLEX, 22  # capitals are about 22 pixels high at scale 1
        size = min(tall * a.px / one, .92 * w / cv2.getTextSize(text, font, 1, 2)[0][0])
        thick = max(1, round(size * 2.5))
        (wide, high), _ = cv2.getTextSize(text, font, size, thick)
        for side in ("below", "above") if where == "both" else (where,):
            y = (h - edge // 2 if side == "below" else edge // 2) + high // 2
            if side == "on it":
                y = h // 2 + high // 2
                cv2.rectangle(out, ((w - wide) // 2 - high // 2, y - high * 3 // 2), ((w + wide) // 2 + high // 2, y + high // 2), paper, -1)
            cv2.putText(out, text, ((w - wide) // 2, y), font, size, ink, thick, cv2.LINE_AA)
    if frame:
        cv2.rectangle(out, (round(a.px * 2),) * 2, (w - round(a.px * 2), h - round(a.px * 2)), ink, round(a.px * 1.5))
    return out


LABELS = {"page, no text": {}, "QR CODE below": {"text": "QR CODE"}, "QR CODE above": {"text": "QR CODE", "where": "above"}, "QR CODE above and below": {"text": "QR CODE", "where": "both"},
          "QR CODE, large": {"text": "QR CODE", "tall": 12}, "QR CODE, small": {"text": "QR CODE", "tall": 3}, "QR CODE on it": {"text": "QR CODE", "where": "on it", "tall": 4},
          "SCAN ME below": {"text": "SCAN ME"}, "SCAN ME in a frame": {"text": "SCAN ME", "frame": True}, "only the frame": {"frame": True},
          "This is a QR code. Please scan it.": {"text": "This is a QR code. Please scan it."}, "the web address": {"text": "https://depotcharge.com", "tall": 4},
          "QR CODE, dark page": {"text": "QR CODE", "dark": True}, "dark page, no text": {"dark": True}, "BANANA below": {"text": "BANANA"}, "NOT A QR CODE": {"text": "NOT A QR CODE"}}


@experiment(order=.5, most=600)
def labels(lab):
    jobs = [(n, s, k) for n in NAMES for s in LABELS for k in range(3)]
    got = yield [Ask("label", {"name": n, **LABELS[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("labels", f"{n}: with words next to it, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in LABELS})


@maker
def close(name, text="QR CODE", sides=("below",), tall=2.5, gap=.5, calm=False):
    """text in the white border, `gap` points from the code's edge. calm: in the picture's largest one-tone area instead."""
    a = pictures.load(name)
    edge = round(8 * a.px)
    out = cv2.copyMakeBorder(a.pic, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    font, x0, y0 = cv2.FONT_HERSHEY_DUPLEX, min(c[0] for c in a.corners) + edge, min(c[1] for c in a.corners) + edge
    side = a.n * a.px

    def word(room, ink):
        size = min(tall * a.px / 22, room / cv2.getTextSize(text, font, 1, 2)[0][0])
        thick = max(1, round(size * 2.5))
        (wide, high), low = cv2.getTextSize(text, font, size, thick)
        mask = np.zeros((high + 2 * thick, wide + 2 * thick), np.uint8)  # no letters below the line in capitals
        cv2.putText(mask, text, (thick, high + thick), font, size, 255, thick, cv2.LINE_AA)
        return mask

    def put(mask, y, x, ink):
        y, x = round(y), round(x)
        part = out[y:y + mask.shape[0], x:x + mask.shape[1]]
        m = mask[:part.shape[0], :part.shape[1], None] / 255.
        part[:] = np.round(part * (1 - m) + ink * m).astype(np.uint8)

    if calm:
        grey = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).astype(np.float32)
        best = None
        for wide in range(40, 8, -2):  # the widest place, 3.5 times as wide as high, with hardly any change
            w, h = round(wide * a.px), round(wide * a.px / 5)
            mean = cv2.boxFilter(grey, -1, (w, h), anchor=(0, 0)); dev = cv2.boxFilter(grey ** 2, -1, (w, h), anchor=(0, 0)) - mean ** 2
            inside = dev[round(y0 + 8 * a.px):round(y0 + side - h - 8 * a.px), round(x0 + 2 * a.px):round(x0 + side - w - 2 * a.px)]
            if inside.size and inside.min() < 150:
                y, x = np.unravel_index(inside.argmin(), inside.shape)
                best = y + round(y0 + 8 * a.px), x + round(x0 + 2 * a.px), w, h
                break
        if best:
            y, x, w, h = best
            ink = 0 if grey[y:y + h, x:x + w].mean() > 128 else 255
            mask = word(w * .95, ink)
            put(mask, y + (h - mask.shape[0]) / 2, x + (w - mask.shape[1]) / 2, ink)
        return out
    for s in sides:
        mask = word(side, 0)
        if s in ("left", "right"):
            mask = np.rot90(mask, 1 if s == "left" else 3)
        h, w = mask.shape
        y = {"below": y0 + side + gap * a.px, "above": y0 - gap * a.px - h}.get(s, y0 + (side - h) / 2)
        x = {"left": x0 - gap * a.px - w, "right": x0 + side + gap * a.px}.get(s, x0 + (side - w) / 2)
        put(mask, y, x, 0)
    return out


ROUND = ("above", "right", "below", "left")
CLOSE = {"no text": {"sides": ()}, "QR CODE in the border, below": {}, "QR CODE in the border, above": {"sides": ("above",)}, "QR CODE in the border, all around": {"sides": ROUND},
         "QR CODE touching the code": {"gap": 0}, "QR CODE touching, all around": {"gap": 0, "sides": ROUND}, "large, touching": {"gap": 0, "tall": 6},
         "a whole line of it, all around": {"text": "QR CODE QR CODE QR CODE QR CODE", "sides": ROUND, "gap": .3}, "SCAN ME, all around": {"text": "SCAN ME", "sides": ROUND},
         "QR CODE in the empty area": {"calm": True}, "the same, large": {"calm": True, "tall": 5}, "BANANA in the border, all around": {"text": "BANANA", "sides": ROUND},
         "BANANA in the empty area": {"text": "BANANA", "calm": True}}


@experiment(order=.6, most=500)
def closer(lab):
    jobs = [(n, s, k) for n in NAMES for s in CLOSE for k in range(3)]
    got = yield [Ask("close", {"name": n, **CLOSE[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("closer", f"{n}: with words in the white space, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in CLOSE})


# Fourth round. A faint fake over the whole picture helps. Because it looks like a QR code, or would any pattern do? And how faint may it be?

def pattern(kind, n, seed=0):
    """True = dark. "fake": a code with random data, "noise": without markers and lines, "markers": only the three corner markers, "chess", "stripes\""""
    if kind in ("fake", "markers"):
        dark = fake((n - 17) // 4, seed)
        if kind == "markers":
            keep = np.zeros((n, n), bool)
            keep[:8, :8] = keep[:8, -8:] = keep[-8:, :8] = True
            dark &= keep
        return dark
    r, c = np.indices((n, n))
    return (r + c) % 2 == 0 if kind == "chess" else r % 2 == 0 if kind == "stripes" else np.random.default_rng(seed).random((n, n)) < .5


@maker
def veil(name, kind="fake", n=21, strength=.1, seed=0, only=""):
    """only: "dark" the veil only darkens, "light" only lightens"""
    a = pictures.load(name)
    out = a.pic.astype(np.float32)
    side, top, left = round(a.n * a.px), round(min(c[1] for c in a.corners)), round(min(c[0] for c in a.corners))
    dark = cv2.resize(pattern(kind, n, seed).astype(np.uint8), (side, side), interpolation=cv2.INTER_NEAREST)[..., None] > 0
    part = out[top:top + side, left:left + side]
    dark = dark[:part.shape[0], :part.shape[1]]
    new = part * (1 - strength) + np.where(dark, 0, 255) * strength
    part[:] = np.where(dark, new, part) if only == "dark" else np.where(dark, part, new) if only == "light" else new
    return np.round(out).astype(np.uint8)


@maker
def seats(name, kind="fake", wide=5, seed=0):
    """a tiny picture on every small marker: fake = QR code, noise, ring = one clean small marker of the same size, grey"""
    from small import spots
    a = pictures.load(name)
    out = a.pic.copy()
    flip = cv2.getPerspectiveTransform(np.float32([[0, 0], [a.n, 0], [a.n, a.n], [0, a.n]]), np.float32(a.corners))
    for i, (r, c) in enumerate(spots(a.n)):
        x, y = cv2.perspectiveTransform(np.float32([[[c + .5, r + .5]]]), flip)[0, 0]
        side = round(wide * a.px)
        if kind == "grey":
            m = np.indices((21, 21)).sum(0) % 2 == 0
        elif kind == "ring":
            d = np.maximum(*np.abs(np.indices((5, 5)) - 2))
            m = (d == 0) | (d == 2)
        else:
            m = tiny(kind, i + 10 * seed)
        draw(out, m, y - side / 2, x - side / 2, side, 1, 0 if kind == "ring" else 1)
    return out


V = lambda **k: ("veil", k)
VEILS = {"nothing": V(strength=0), **{f"fake 21, {s:.0%}": V(strength=s) for s in (.02, .04, .06, .08, .1)},
         "fake 21, 10%, other data": V(seed=1), "fake 21, 10%, third data": V(seed=2), "fake 21, 10%, only darker": V(only="dark"), "fake 21, 10%, only lighter": V(only="light"),
         "noise 21, 10%": V(kind="noise"), "noise 21, 10%, other": V(kind="noise", seed=1), "only 3 markers, 10%": V(kind="markers"), "chessboard 21, 10%": V(kind="chess"), "stripes 21, 10%": V(kind="stripes"),
         "fake 45, 5%": V(n=45, strength=.05), "noise 45, 10%": V(kind="noise", n=45), "noise 9, 10%": V(kind="noise", n=9), "noise 97, 10%": V(kind="noise", n=97), "chessboard 45, 10%": V(kind="chess", n=45),
         "seats: fake": ("seats", {}), "seats: other fakes": ("seats", {"seed": 1}), "seats: noise": ("seats", {"kind": "noise"}), "seats: fine chessboard": ("seats", {"kind": "grey"}), "seats: clean small marker": ("seats", {"kind": "ring"}),
         "seats: fake, 4 wide": ("seats", {"wide": 4}), "seats: fake, 6 wide": ("seats", {"wide": 6})}


@experiment(order=.7, most=900)
def veils(lab):
    jobs = [(n, s, k) for k in range(3) for n in NAMES for s in VEILS]
    got = yield [Ask(VEILS[s][0], {"name": n, **VEILS[s][1]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("veils", f"{n}: under faint patterns, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in VEILS})


# Fifth round, Daniel's question: does the veil need a pattern, or is it enough to darken the code evenly?

@maker
def shade(name, strength=.1, where="code", noise=0., n=45, seed=0, to=0):
    """Mixes in black evenly, or the grey level `to`. where: "code" = the whole code, its border stays white, "data" = without the corner markers, "light" = only its light areas, "page" = everything.
    "calm" = only where nothing happens within 2 points. noise: how opaque a darkening noise of n points across is, on top."""
    a = pictures.load(name)
    out = a.pic.astype(np.float32)
    h, w = out.shape[:2]
    top, left, side = min(c[1] for c in a.corners), min(c[0] for c in a.corners), a.n * a.px
    r, c = np.indices((h, w))
    r, c = (r - top) / a.px, (c - left) / a.px  # in points
    inside = (r >= 0) & (c >= 0) & (r < a.n) & (c < a.n)
    place = np.ones((h, w), bool) if where == "page" else inside
    if where == "data":
        place = inside & ~((r < 8) & (c < 8)) & ~((r < 8) & (c >= a.n - 8)) & ~((r >= a.n - 8) & (c < 8))
    if where == "light":
        place = inside & (cv2.cvtColor(a.pic, cv2.COLOR_BGR2GRAY) > 150)
    if where == "calm":
        grey, k = cv2.cvtColor(a.pic, cv2.COLOR_BGR2GRAY), np.ones((round(4 * a.px),) * 2, np.uint8)
        flat = (cv2.dilate(grey, k).astype(int) - cv2.erode(grey, k) < 40).astype(np.uint8)
        place = inside & (cv2.dilate(flat, np.ones((round(2 * a.px),) * 2, np.uint8)) > 0)
    much = np.where(place, strength, 0.)
    out = out * (1 - much[..., None]) + to * much[..., None]
    much = np.zeros((h, w))
    if noise:
        dark = np.random.default_rng(seed).random((n, n)) < .5
        y, x = np.clip((r / a.n * n).astype(int), 0, n - 1), np.clip((c / a.n * n).astype(int), 0, n - 1)
        much = np.where(inside & dark[y, x], noise, 0)
    return np.round(out * (1 - much[..., None])).astype(np.uint8)


SHADES = {"nothing": {"strength": 0}, **{f"evenly, {s:.0%}": {"strength": s} for s in (.05, .1, .15, .2, .3, .4, .6)},
          **{f"only the data, {s:.0%}": {"strength": s, "where": "data"} for s in (.1, .2, .4)}, **{f"only light areas, {s:.0%}": {"strength": s, "where": "light"} for s in (.1, .2, .4)},
          **{f"to the middle, {s:.0%}": {"strength": s, "to": 128} for s in (.1, .2, .35, .5, .7)}, "the page too, to the middle, 50%": {"strength": .5, "to": 128, "where": "page"},
          **{f"empty areas to the middle, {s:.0%}": {"strength": s, "to": 128, "where": "calm"} for s in (.1, .2, .4, .7)}, **{f"light areas to the middle, {s:.0%}": {"strength": s, "to": 128, "where": "light"} for s in (.2, .4)},
          "the page as well, 10%": {"where": "page"}, "the page as well, 30%": {"where": "page", "strength": .3},
          **{f"only noise, {s:.0%}": {"strength": 0, "noise": s} for s in (.04, .06, .08, .1, .15)}, "evenly 10% and noise 6%": {"noise": .06}, "evenly 20% and noise 6%": {"strength": .2, "noise": .06},
          "other noise, 8%": {"strength": 0, "noise": .08, "seed": 1}, "noise 69, 8%": {"strength": 0, "noise": .08, "n": 69}, "noise 33, 8%": {"strength": 0, "noise": .08, "n": 33}}


@experiment(order=.8, most=1100)
def shades(lab):
    jobs = [(n, s, k) for k in range(3) for n in NAMES for s in SHADES]
    got = yield [Ask("shade", {"name": n, **SHADES[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in NAMES:
        lab.finding("shades", f"{n}: darkened, of 3 views read", {s: sum(pictures.TEXT in g.texts for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in SHADES})
