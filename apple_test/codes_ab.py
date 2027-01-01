"""Test codes as makers: plain codes with freedoms, and A/B codes that tell how single points are read.

An A/B code lies half way between two valid codes. A few switch points decide which of the two texts
comes back, so the answer says how exactly these points were read, one letter for every block of bytes.
"""
from functools import lru_cache

import cv2
import numpy as np

from creative_qr_bending.layout import Layout
from creative_qr_bending.reedsolomon import check_bytes
from creative_qr_bending.solve import Solver

from lab import maker

FINE = 16  # parts of a pixel that round shapes are measured with


# ---- drawing -------------------------------------------------------------------------------------

@lru_cache(4096)
def cover(px, wide, across=0.0, down=0.0, round_=True):
    """Share of every pixel of a point that a dot `wide` points wide covers, moved by (across, down)."""
    if not round_:  # exact
        edges = np.arange(px + 1) / px
        row, column = (np.diff(np.clip(edges, 0.5 + by - wide / 2, 0.5 + by + wide / 2)) * px for by in (down, across))
        return np.outer(row, column)
    at = (np.arange(px * FINE) + 0.5) / (px * FINE) - 0.5
    inside = (at[:, None] - down) ** 2 + (at[None] - across) ** 2 <= wide * wide / 4
    return inside.reshape(px, FINE, px, FINE).mean((1, 3))


def squares(tones, px):
    """A grey value for every point -> float picture."""
    return np.asarray(tones, np.float32).repeat(px, 0).repeat(px, 1)


def put(picture, point, share, tone, px, margin):
    """Paint `tone` on one point, as far as `share` says."""
    y, x = ((v + margin) * px for v in point)
    here = picture[y:y + px, x:x + px]
    here += share * (tone - here)


def finish(picture):
    return np.clip(np.rint(picture), 0, 255).astype(np.uint8)


# ---- plain codes ---------------------------------------------------------------------------------

def code_text(seed=1):
    """The address in the plain codes of this seed."""
    return "https://" + "".join(np.random.default_rng(seed).choice(list("bcdfghjkmnpqrstvwxz"), 6)) + ".example.com"


@lru_cache(64)
def code(version=13, seed=1, calm=0, calm_dark=False):
    """(matrix, layout) of a valid code with random filler. calm: side in points of a one-tone
    square in the middle, made by choosing the filler, so without wrong points."""
    solver, n = Solver(code_text(seed), Layout(version, "L")), 17 + 4 * version
    weight = np.zeros((n, n))
    a = (n - calm) // 2
    weight[a:a + calm, a:a + calm] = 1
    solution = solver.solve(np.full((n, n), calm_dark), weight, mask=seed % 8, seed=seed)
    return solution.matrix, solution.layout


REGIONS = ("lines", "format", "around big markers", "around small markers", "left", "right", "top", "bottom", "middle", "edge")


def region(name, layout):
    """Which points belong to a part of the code. format: also the version."""
    n, kind = layout.size, layout.kind
    down, across = np.mgrid[:n, :n]
    if name == "around big markers":
        return ((down < 11) | (down >= n - 11)) & ((across < 11) | (across >= n - 11)) & ~((down >= n - 11) & (across >= n - 11))
    if name == "around small markers":
        return cv2.dilate((kind == "alignment").astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    inner = (abs(down - n // 2) < 0.35 * n) & (abs(across - n // 2) < 0.35 * n)  # about half of all points
    return {"lines": kind == "timing", "format": np.isin(kind, ("format", "version")), "left": across < n // 2, "right": across >= n // 2,
            "top": down < n // 2, "bottom": down >= n // 2, "middle": inner, "edge": ~inner}[name]


def bar(length, centre, wide):
    """Share of every pixel in a row that a bar covers, all in pixels."""
    edges = np.clip(np.arange(length + 1), centre - wide / 2, centre + wide / 2)
    return np.diff(edges).astype(np.float32)


@maker
def plain(version=13, seed=1, px=9, margin=4, dark=0, light=255, dark_dot=1, light_dot=1, dark_ground=None,
          light_ground=None, round_dots=True, without=(), calm=0, calm_dark=False, middle=None, soft=0,
          keep=(), dotted=1, wrong=None, markers=None, blur=0):
    """A code with its freedoms. Expected text: code_text(seed).

    dark_dot, light_dot      width of the points; markers stay whole
    dark_ground, light_ground  tone of what is left of such a point's square (default: the other tone)
    without                  any of "lines", "small" (all small markers), "corner" (the bottom right one)
    middle                   [width, height in points, dark, light]: other tones in the middle of the code
    soft                     the change to these tones takes this many points
    keep, dotted             REGIONS whose points stay whole; share of the other points that are dots
    wrong                    [bytes in every block, tone]: unreadable bytes; tone None: turned over
    markers                  [across, down], each [outer, hole, centre] width; [7, 5, 3] is right
    blur                     spread in points
    """
    M, layout = code(version, seed, calm, calm_dark)
    M, n, kind = M.copy(), layout.size, layout.kind
    if "lines" in without:
        M[kind == "timing"] = False
    last = np.zeros((n, n), bool)
    last[n - 9:n - 4, n - 9:n - 4] = True
    if "small" in without:
        M[kind == "alignment"] = False
    if "corner" in without:
        M[(kind == "alignment") & last] = False
    low, high = np.full((n, n), float(dark)), np.full((n, n), float(light))
    if middle:
        a, b = ((n - side) // 2 for side in middle[:2])
        here = np.s_[b:n - b, a:n - a]
        inside = np.zeros((n, n))
        inside[here] = 1
        if soft:  # full strength inside, fading outwards
            distance = cv2.distanceTransform((inside == 0).astype(np.uint8), cv2.DIST_L2, 5)
            inside = np.clip(1 - distance / soft, 0, 1)
        low, high = low + inside * (middle[2] - low), high + inside * (middle[3] - high)
    rng = np.random.default_rng([seed, 5])
    if wrong:
        for block in range(len(layout.data_counts)):
            for byte in rng.permutation(np.flatnonzero(layout.block_of == block))[:wrong[0]]:
                here = (layout.bit >= 0) & (layout.bit // 8 == byte)
                if wrong[1] is None:
                    M[here] = ~M[here]
                else:
                    low[here] = high[here] = wrong[1]
    picture = squares(np.pad(np.where(M, low, high), margin, constant_values=light), px)
    whole = np.isin(kind, ("finder", "border", "alignment"))
    for name in keep:
        whole |= region(name, layout)
    whole |= rng.permutation(n * n).reshape(n, n) >= dotted * n * n
    for is_dark, wide, ground in ((True, dark_dot, dark_ground), (False, light_dot, light_ground)):
        if wide == 1:
            continue
        own, other = (low, high) if is_dark else (high, low)
        share = np.tile(cover(px, wide, round_=round_dots), (n, n))
        around = other if ground is None else np.full((n, n), float(ground))
        dots = squares(own, px) * share + squares(around, px) * (1 - share)
        inner = picture[margin * px:(margin + n) * px, margin * px:(margin + n) * px]
        here = ((M == is_dark) & ~whole).repeat(px, 0).repeat(px, 1)
        inner[here] = dots[here]
    if markers:
        size = len(picture)
        for down, across in ((3.5, 3.5), (3.5, n - 3.5), (n - 3.5, 3.5)):
            for (wide, high_), tone in zip([(9, 9), *zip(*markers)], (light, dark, light, dark)):
                share = np.outer(bar(size, (down + margin) * px, high_ * px), bar(size, (across + margin) * px, wide * px))
                picture += share * (tone - picture)
    if blur:
        picture = cv2.GaussianBlur(picture, (0, 0), blur * px)
    return finish(picture)


# ---- A/B codes -----------------------------------------------------------------------------------

def _blocks(text, layout):
    """All bytes of every block, with filler 0."""
    length = 8 if layout.version < 10 else 16
    bits = f"0100{len(text):0{length}b}" + "".join(f"{b:08b}" for b in text.encode())
    data = np.packbits([b == "1" for b in bits.ljust(layout.data_bits, "0")])
    parts = np.split(data, np.cumsum(layout.data_counts)[:-1])
    return [np.concatenate([p, check_bytes(p[None], layout.check_count)[0]]) for p in parts]


class AB:
    """matrix: the code half way. switches[b]: (row, column) of block b's switch points, all dark in
    one text and light in the other. spare: wrong bytes that every block survives on top."""


@lru_cache(64)
def ab_code(version=13, seed=1, spare=0, places=None):
    """places: wanted (row, column) as shares of the size, one for every block; only with spare 0."""
    layout, rng = Layout(version, "L"), np.random.default_rng(seed)
    n, mask, count = layout.size, seed % 8, len(layout.data_counts)
    length = 8 if version < 10 else 16
    letters = (layout.data_bits - 4 - length - 4) // 8
    text = "".join(rng.choice(list("bcdfghjkmnpqrstvwxz"), letters))
    starts = np.cumsum([0, *layout.data_counts])
    byte_of = {(b, s): i for i, (b, s) in enumerate(zip(layout.block_of.tolist(), layout.slot_of.tolist()))}
    place_of = {int(layout.bit[r, c]): (int(r), int(c)) for r, c in np.argwhere(layout.bit >= 0)}
    first = layout.assemble(_blocks(text, layout), mask)
    found = AB()
    found.layout, found.letters, found.switches, other = layout, [], [], list(text)
    for b in range(count):
        choices = []
        for i in range(letters):
            at = 4 + length + 8 * i + 7  # the letter's last bit
            if starts[b] <= at // 8 < starts[b + 1]:
                place = place_of[8 * byte_of[b, at // 8 - starts[b]] + at % 8]
                wanted = places[b] if places else (0.5, 0.5)
                choices.append((max(abs(p + 0.5 - w * n) for p, w in zip(place, wanted)), i, place))
        found.letters.append((b, sorted(choices)))
    chosen, mixed = [], first.copy()
    for b, choices in found.letters:
        for _, i, place in choices:
            changed = text[:i] + chr(ord(text[i]) ^ 1) + text[i + 1:]
            second = layout.assemble(_blocks(changed, layout), mask)
            differ = first != second
            number = np.where(layout.bit >= 0, layout.bit // 8, -1)
            groups = [np.argwhere(differ & (number == y)) for y in np.unique(number[differ])]
            own = next(k for k, g in enumerate(groups) if any(tuple(p) == place for p in g))
            dark = first[place]
            # more switch bytes: only such whose points all turn the same way as the letter's
            same = [k for k, g in enumerate(groups) if k != own and all(first[tuple(p)] == dark for p in g)]
            same = sorted(same, key=lambda k: len(groups[k]))[:2 * spare]
            if len(same) == 2 * spare:
                break
        else:
            raise ValueError("no switch points found, try another seed")
        rest = [k for k in range(len(groups)) if k != own and k not in same]
        for k in rest[::2]:
            for p in groups[k]:
                mixed[tuple(p)] = second[tuple(p)]
        found.switches.append([tuple(int(v) for v in p) for k in [own, *same] for p in groups[k]])
        chosen.append((i, text[i] if dark else changed[i], changed[i] if dark else text[i]))
    found.matrix, found.text, found.letters, found.spare = mixed, text, chosen, spare
    return found


def ab_answer(text, version=13, seed=1, spare=0, places=None):
    """How every block's switch points were read: "D" dark, "L" light, "?" neither. None: no such code came back."""
    found = ab_code(version, seed, spare, tuple(map(tuple, places)) if places else None)
    if not text or len(text) != len(found.text):
        return None
    return "".join("D" if text[i] == d else "L" if text[i] == l else "?" for i, d, l in found.letters)


@maker
def ab(version=13, seed=1, spare=0, places=None, px=9, margin=4, dark=0, light=255, tone=None, patch=None, split=None,
       dot=None, near=None, far=None, ink=None):
    """An A/B code; expected text: None, understand the answer with ab_answer. Lists have one entry for every block.

    tone   grey of the switch points
    patch  [width, is dark]: a square in the middle of a switch point that otherwise has the other tone
    split  [position, "across" | "down"]: dark before the position (0 to 1), light after it
    dot    [width, is dark, ground]: a round dot
    near, far  [radius, add]: everything nearer than / beyond this many points from the switches gets lighter
    ink    [width, radius]: light points around the switches shrink on dark ground
    """
    found = ab_code(version, seed, spare, tuple(map(tuple, places)) if places else None)
    n, points = found.layout.size, [p for group in found.switches for p in group]
    picture = squares(np.pad(np.where(found.matrix, float(dark), float(light)), margin, constant_values=light), px)
    if ink:
        share = cover(px, ink[0], round_=False)
        for r, c in np.argwhere(~found.matrix & ~found.layout.fixed):
            if min(max(abs(r - y), abs(c - x)) for y, x in points) <= ink[1]:
                put(picture, (r, c), 1, dark, px, margin)
                put(picture, (r, c), share, light, px, margin)
    if near or far:
        radius, add = near or far
        at = (np.arange(len(picture)) + 0.5) / px - margin
        close = np.zeros(picture.shape, bool)
        for r, c in points:
            close |= (abs(at - r - 0.5) < radius)[:, None] & (abs(at - c - 0.5) < radius)[None]
        picture[close if near else ~close] += add
    for b, group in enumerate(found.switches):
        for point in group:
            if tone is not None:
                put(picture, point, 1, tone[b], px, margin)
            elif patch:
                wide, is_dark = patch[b]
                put(picture, point, 1, light if is_dark else dark, px, margin)
                put(picture, point, cover(px, wide, round_=False), dark if is_dark else light, px, margin)
            elif split:
                at, way = split[b]
                share = np.clip(at * px - np.arange(px), 0, 1)
                put(picture, point, 1, light, px, margin)
                put(picture, point, share[None] if way == "across" else share[:, None], dark, px, margin)
            elif dot:
                wide, is_dark, ground = dot[b]
                put(picture, point, 1, ground, px, margin)
                put(picture, point, cover(px, wide), dark if is_dark else light, px, margin)
    return finish(picture)
