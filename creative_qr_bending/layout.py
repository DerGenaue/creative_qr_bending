"""Where everything sits in a QR code: fixed marks, data points, bytes and error-correction blocks.

All arrays are indexed [row, column] and True means dark. "Point" means one square of the grid.
"""
import numpy as np

LEVELS = "LMQH"
LEVEL_CODE = {"L": 1, "M": 0, "Q": 3, "H": 2}

# Facts from the QR standard (ISO/IEC 18004), one number per version 1 to 40.
CHECK_BYTES = {
    "L": [7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28,
          28, 28, 30, 30, 26, 28] + [30] * 14,
    "M": [10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26,
          26] + [28] * 19,
    "Q": [13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30,
          28, 30, 30, 30, 30, 28] + [30] * 14,
    "H": [17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28,
          30, 24] + [30] * 18,
}
BLOCK_COUNT = {
    "L": [1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8,
          8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25],
    "M": [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16,
          17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49],
    "Q": [1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20,
          23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68],
    "H": [1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25,
          25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81],
}

MASKS = [
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
]


def _with_check_bits(value, generator, count):
    """Append `count` BCH check bits to the format or version number."""
    remainder = value << count
    while remainder.bit_length() > count:
        remainder ^= generator << (remainder.bit_length() - count - 1)
    return value << count | remainder


def alignment_positions(version):
    """Rows (and columns) of the small ring-and-dot marks."""
    if version == 1:
        return []
    count = version // 7 + 2
    last = 4 * version + 10
    step = 26 if version == 32 else 2 * -(-(last - 6) // (2 * (count - 1)))
    return [6] + [last - step * i for i in range(count - 2, -1, -1)]


class Layout:
    """Geometry of one QR code size and level.

    `turns` rotates the finished code by quarter turns counterclockwise. All arrays are
    given as seen, so with turns=1 the corner without a big marker is at the top right.

    fixed     bool, True where a fixed mark sits (not free for data)
    kind      name of the fixed mark, '' for data points
    bit       number of the point's bit in reading order (its byte is bit // 8), -1 if none
    block_of  error-correction block of every byte in reading order
    slot_of   place of that byte inside its block
    """

    def __init__(self, version, level="L", turns=0):
        if not 1 <= version <= 40:
            raise ValueError("version must be 1 to 40")
        if level not in LEVELS:
            raise ValueError("level must be L, M, Q or H")
        self.version, self.level, self.turns = version, level, turns % 4
        self.size = 17 + 4 * version
        self._place_fixed_marks()
        self._number_the_bits()
        self._assign_blocks()
        self.kind = self.seen(self._kind)
        self.fixed = self.kind != ""
        self.bit = self.seen(self._bit)

    def seen(self, array):
        """Turn an array from the code's own orientation into the visible one."""
        return np.rot90(array, self.turns)

    # --- fixed marks

    def _place_fixed_marks(self):
        n = self.size
        self._dark = np.zeros((n, n), bool)
        self._kind = np.full((n, n), "", dtype="<U9")

        def put(row, column, dark, kind):
            if 0 <= row < n and 0 <= column < n:
                self._dark[row, column], self._kind[row, column] = dark, kind

        for i in range(8, n - 8):
            put(6, i, i % 2 == 0, "timing")
            put(i, 6, i % 2 == 0, "timing")
        for top, left in ((0, 0), (0, n - 7), (n - 7, 0)):
            for r in range(-1, 8):
                for c in range(-1, 8):
                    ring = max(abs(r - 3), abs(c - 3))
                    put(top + r, left + c, ring in (0, 1, 3), "finder" if ring < 4 else "border")
        places = alignment_positions(self.version)
        self.alignment = [(a, b) for a in places for b in places
                          if (a, b) not in ((6, 6), (6, places[-1]), (places[-1], 6))]
        for a, b in self.alignment:
            for r in range(-2, 3):
                for c in range(-2, 3):
                    put(a + r, b + c, max(abs(r), abs(c)) != 1, "alignment")
        self._format_places = []
        for i in range(15):
            if i < 8:
                first, second = (i + (i > 5), 8), (8, n - 1 - i)
            else:
                first, second = (8, 7 if i == 8 else 14 - i), (n - 15 + i, 8)
            self._format_places += [(i, first), (i, second)]
            put(*first, False, "format")
            put(*second, False, "format")
        put(n - 8, 8, True, "format")
        if self.version >= 7:
            bits = _with_check_bits(self.version, 0x1F25, 12)
            for i in range(18):
                put(i // 3, n - 11 + i % 3, bool(bits >> i & 1), "version")
                put(n - 11 + i % 3, i // 3, bool(bits >> i & 1), "version")

    # --- data points

    def _number_the_bits(self):
        """Data runs in two-wide columns from right to left, alternately upwards and downwards."""
        n = self.size
        self._bit = np.full((n, n), -1)
        count, upwards = 0, True
        for right in [c for c in range(n - 1, 0, -2) if c > 6] + [5, 3, 1]:
            for row in range(n - 1, -1, -1) if upwards else range(n):
                for column in (right, right - 1):
                    if not self._kind[row, column]:
                        self._bit[row, column] = count
                        count += 1
            upwards = not upwards
        self.total_bytes = count // 8
        self._bit[self._bit >= 8 * self.total_bytes] = -1  # up to 7 left-over points

    def _assign_blocks(self):
        count = BLOCK_COUNT[self.level][self.version - 1]
        self.check_count = CHECK_BYTES[self.level][self.version - 1]
        self.repairable = self.check_count // 2  # wrong bytes that every block can repair
        short, longer = divmod(self.total_bytes, count)
        self.data_counts = [short - self.check_count + (b >= count - longer) for b in range(count)]
        order = [(b, i) for i in range(max(self.data_counts))
                 for b in range(count) if i < self.data_counts[b]]
        order += [(b, self.data_counts[b] + i) for i in range(self.check_count) for b in range(count)]
        self.block_of, self.slot_of = np.array(order).T

    @property
    def data_bits(self):
        return 8 * sum(self.data_counts)

    # --- building and reading

    def mask(self, number):
        """The mask pattern on data points, in the code's own orientation."""
        rows, columns = np.indices((self.size, self.size))
        return MASKS[number](rows, columns) & (self._kind == "")

    def assemble(self, blocks, mask):
        """Finished code (as seen) from the bytes of every block and the mask number."""
        stream = np.array([blocks[b][i] for b, i in zip(self.block_of, self.slot_of)], np.uint8)
        bits = np.pad(np.unpackbits(stream), (0, 1)).astype(bool)  # index -1 reads the extra 0
        matrix = np.where(self._kind == "", bits[self._bit] ^ self.mask(mask), self._dark)
        value = _with_check_bits(LEVEL_CODE[self.level] << 3 | mask, 0x537, 10) ^ 0x5412
        for i, place in self._format_places:
            matrix[place] = bool(value >> i & 1)
        return self.seen(matrix)

    def disassemble(self, matrix, mask):
        """The bytes of every block from a finished code (as seen)."""
        plain = np.rot90(np.asarray(matrix, bool), -self.turns) ^ self.mask(mask)
        bits = np.zeros(8 * self.total_bytes, bool)
        bits[self._bit[self._bit >= 0]] = plain[self._bit >= 0]
        stream = np.packbits(bits)
        blocks = [np.zeros(d + self.check_count, np.uint8) for d in self.data_counts]
        for value, b, i in zip(stream, self.block_of, self.slot_of):
            blocks[b][i] = value
        return blocks

    def wrong_bytes(self, wrong):
        """Wrong bytes per block, from a map of misread points (as seen).

        This number decides whether a code reads: eight misread points in one byte cost as
        much as one, and a single block over `repairable` makes the whole code fail.
        """
        bits = self.bit[np.asarray(wrong, bool) & (self.bit >= 0)]
        return np.bincount(self.block_of[np.unique(bits // 8)], minlength=len(self.data_counts))


def message_bits(url, version):
    """The bits that spell the address, with mode, length and end mark."""
    if not url or not url.isascii():
        raise ValueError("the address must be plain ASCII (use percent-encoding or punycode)")
    data = url.encode("ascii")
    length_bits = 8 if version < 10 else 16
    if len(data) >= 1 << length_bits:
        raise ValueError("the address is too long for this version, try a higher one")
    text = f"0100{len(data):0{length_bits}b}" + "".join(f"{byte:08b}" for byte in data) + "0000"
    return np.array([bit == "1" for bit in text])


def smallest_version(url, level="L"):
    """Smallest version that can hold the address at all (it leaves hardly any freedom)."""
    for version in range(1, 41):
        if len(url) < 256 or version > 9:
            if len(message_bits(url, version)) <= Layout(version, level).data_bits:
                return version
    raise ValueError("the address is too long for a QR code")
