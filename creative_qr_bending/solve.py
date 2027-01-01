"""Choose the filler data of a QR code so that its points match a picture.

After the address, a QR code is filled up with bytes that no reader looks at. Every bit of
them can be chosen freely, and every free bit lets us fix one more point of the code. The
check bytes are linear in the data bits, so points among them can be fixed the same way:
each wish is one linear equation over GF(2), solved greedily, the most important wish first.
The result is a valid code without a single error. Its error correction stays unused and is
left for the artwork and the camera.
"""
from dataclasses import dataclass

import numpy as np

from .layout import Layout, message_bits
from .reedsolomon import check_bytes


@dataclass
class Solution:
    matrix: np.ndarray  # the finished code, True = dark
    missed: np.ndarray  # wished points that came out the other way
    mask: int
    layout: Layout


def _free_directions(layout, message):
    """For every block: its bytes with all filler bits 0, and what each filler bit changes."""
    free = np.arange(layout.data_bits) >= len(message)
    message = np.pad(message, (0, layout.data_bits - len(message)))
    start = 0
    for count in layout.data_counts:
        here = slice(start, start + 8 * count)
        unit = np.packbits(np.eye(8 * count, dtype=bool), axis=1)
        rows = np.hstack([unit, check_bytes(unit, layout.check_count)])
        base = np.bitwise_xor.reduce(rows[message[here]], axis=0, initial=0)
        yield base, rows[free[here]]
        start += 8 * count


def _to_words(rows):
    """Pack bytes into 64-bit words, which makes the elimination several times faster."""
    rows = np.atleast_2d(rows)
    return np.pad(rows, ((0, 0), (0, -rows.shape[1] % 8))).view(">u8").astype(np.uint64)


def _fulfil(base, rows, wishes, rng):
    """Fix one wished bit after the other as long as free directions are left."""
    length = len(base)
    rows, current = _to_words(np.ascontiguousarray(rows)), _to_words(base)[0]
    if len(rows):
        current = current ^ np.bitwise_xor.reduce(rows[rng.random(len(rows)) < 0.5], axis=0, initial=0)
    left = len(rows)
    for position, value in wishes:
        if left == 0:
            break
        word, shift = position // 64, np.uint64(63 - position % 64)
        able = np.flatnonzero(rows[:left, word] >> shift & np.uint64(1))
        if len(able) == 0:
            continue  # already decided by more important wishes
        pivot = rows[able[0]].copy()
        rows[able[1:]] ^= pivot
        left -= 1
        rows[able[0]] = rows[left]
        if bool(current[word] >> shift & np.uint64(1)) != value:
            current = current ^ pivot
    return np.frombuffer(current.astype(">u8").tobytes(), np.uint8)[:length]


class Solver:
    """Prepares one address on one layout; `solve` can then be called many times."""

    def __init__(self, url, layout):
        message = message_bits(url, layout.version)
        if len(message) > layout.data_bits:
            raise ValueError(f"the address doesn't fit into version {layout.version}-{layout.level}, "
                             "try a higher version")
        self.layout = layout
        self.free_bits = layout.data_bits - len(message)
        self._blocks = list(_free_directions(layout, message))

    def _solve_mask(self, target, weight, mask, seed):
        layout, rng = self.layout, np.random.default_rng(seed)
        rows, columns = np.nonzero((weight > 0) & (layout.bit >= 0))
        order = np.lexsort((rng.random(len(rows)), -weight[rows, columns]))
        rows, columns = rows[order], columns[order]
        bits = layout.bit[rows, columns]
        values = target[rows, columns] ^ layout.seen(layout.mask(mask))[rows, columns]
        blocks = layout.block_of[bits // 8]
        positions = 8 * layout.slot_of[bits // 8] + bits % 8
        done = [_fulfil(base, free, list(zip(positions[blocks == b].tolist(),
                                             values[blocks == b].tolist())), rng)
                for b, (base, free) in enumerate(self._blocks)]
        matrix = layout.assemble(done, mask)
        return Solution(matrix, (weight > 0) & ~layout.fixed & (matrix != target), mask, layout)

    def solve(self, target, weight=None, mask=None, seed=1):
        """See `solve` below."""
        target = np.asarray(target, bool)
        weight = np.ones(target.shape) if weight is None else np.asarray(weight, float)
        if target.shape != self.layout.bit.shape or weight.shape != target.shape:
            raise ValueError(f"target and weight must be {self.layout.size} x {self.layout.size}")
        masks = range(8) if mask is None else [mask]
        return min((self._solve_mask(target, weight, m, seed) for m in masks),
                   key=lambda s: float((weight[s.missed] ** 2).sum()))


def solve(url, target, weight=None, level="L", turns=0, mask=None, seed=1):
    """A QR code for `url` that looks as much like `target` as possible.

    target  n x n, True = dark; n must be a QR size: 21, 25, 29 ... 177
    weight  n x n, how important each point is; 0 = doesn't matter
    turns   quarter turns counterclockwise (moves the corner without a big marker)
    mask    0 to 7, or None to try all eight and keep the best
    """
    size = len(target)
    if (size - 17) % 4:
        raise ValueError("the target must have 21, 25, 29 ... 177 points per side")
    return Solver(url, Layout((size - 17) // 4, level, turns)).solve(target, weight, mask, seed)
