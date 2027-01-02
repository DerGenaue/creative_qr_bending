"""The raw black and white code of the ocean isn't read by Apple, although it has no error. Is it the big empty sky?"""
import cv2
import numpy as np

import decoy  # noqa: F401, its maker
import pictures
from creative_qr_bending.layout import Layout
from decoy import STYLES
from lab import Ask, experiment, maker

PX = 12


@maker
def raw(name, turn=0, edge=4, noise=0, wide=0, order="even", some=1, only_calm=False):
    """The artwork's code as plain black and white squares. turn: quarters. edge: white around it, in points.
    noise: in every block so many bytes of the emptiest area get random points (that many errors). wide, order, some: specks
    between the points, as in decoy.py; only_calm: only where it's empty."""
    a = pictures.load(name)
    m, n = np.array(a.m, bool), a.n
    layout = Layout((n - 17) // 4, "L")
    light = cv2.blur((~m).astype(np.float32), (9, 9), borderType=cv2.BORDER_REPLICATE)  # 1 = nothing dark within 4 points
    calm = cv2.dilate((light > .999).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    if noise:
        byte, rng = np.where(layout.bit >= 0, layout.bit // 8, -1), np.random.default_rng(3)
        empty = np.bincount(byte[byte >= 0], light[byte >= 0], layout.total_bytes)
        for block in range(layout.block_of.max() + 1):
            own = np.flatnonzero(layout.block_of == block)
            m[np.isin(byte, own[np.argsort(-empty[own], kind="stable")][:noise])] ^= rng.random((n, n))[np.isin(byte, own[np.argsort(-empty[own], kind="stable")][:noise])] < .5
    out = np.where(m, 0, 255).astype(np.uint8).repeat(PX, 0).repeat(PX, 1)
    if wide:
        rng, shape = np.random.default_rng(5), (n + 1, n + 1)
        white = {"even": np.indices(shape).sum(0) % 2 > 0, "random": rng.random(shape) < .5,
                 "black": np.zeros(shape, bool), "white": np.ones(shape, bool)}[order]
        show, half = rng.random(shape) < some, round(wide * PX / 2)
        plain = (layout.kind == "") & (calm | (not only_calm))
        for r, c in np.argwhere(show[1:n, 1:n]) + 1:
            if plain[r - 1:r + 1, c - 1:c + 1].all():
                out[r * PX - half:r * PX + half, c * PX - half:c * PX + half] = 255 if white[r, c] else 0
    out = np.rot90(np.pad(out, edge * PX, constant_values=255), -1 - turn)  # the ocean's own way round = 0
    return np.ascontiguousarray(out[..., None].repeat(3, 2))


@experiment(order=.3, most=250)
def raw_codes(lab):
    series = {"raw": {}, **{f"turned {90 * t}": {"turn": t} for t in (1, 2, 3)}, "edge 1": {"edge": 1}, "edge 15": {"edge": 15},
              **{f"{k} noisy bytes per block": {"noise": k} for k in (1, 2, 4, 6, 9)},
              **{f"specks, {s}": dict(v) for s, v in STYLES.items() if v}, "specks only in the empty area": {"wide": .45, "only_calm": True},
              "the same, random": {"wide": .45, "order": "random", "only_calm": True}}
    names = ("ocean", "newspaper", "night", "bolt")
    jobs = [(n, s, k) for n in names for s in series for k in range(3)]
    got = yield [Ask("raw", {"name": n, **series[s]}, pictures.TEXT, jitter=10 * lab.seed + k) for n, s, k in jobs]
    for n in names:
        lab.finding("raw codes", f"{n}, raw black and white code, of 3 views read", {s: sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, s)) for s in series})
