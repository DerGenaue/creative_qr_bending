"""Reed-Solomon error correction over GF(256), as used by QR codes (polynomial 0x11D)."""
import numpy as np

EXP = np.zeros(512, np.int64)
LOG = np.zeros(256, np.int64)
_value = 1
for _power in range(255):
    EXP[_power] = EXP[_power + 255] = _value
    LOG[_value] = _power
    _value <<= 1
    if _value & 0x100:
        _value ^= 0x11D


class TooManyErrors(ValueError):
    """The block has more wrong bytes than its check bytes can repair."""


def multiply(a, b):
    """Product of two field elements, or of two arrays of them."""
    a, b = np.asarray(a), np.asarray(b)
    return np.where((a == 0) | (b == 0), 0, EXP[LOG[a] + LOG[b]])


def inverse(a):
    return int(EXP[255 - LOG[a]])


def polynomial_product(p, q):
    """Product of two polynomials (coefficient lists, either order)."""
    result = np.zeros(len(p) + len(q) - 1, np.int64)
    for i, factor in enumerate(p):
        result[i:i + len(q)] ^= multiply(factor, q)
    return result


def evaluate(p, x):
    """Value at x of a polynomial with the lowest power first."""
    result = 0
    for coefficient in reversed(list(p)):
        result = int(multiply(result, x)) ^ int(coefficient)
    return result


def check_bytes(data, count):
    """Check bytes for every row of `data` (rows x bytes)."""
    generator = np.array([1])
    for power in range(count):
        generator = polynomial_product(generator, [1, EXP[power]])
    data = np.asarray(data, np.int64)
    remainder = np.zeros((len(data), count + 1), np.int64)
    for column in data.T:
        remainder[:, 0] ^= column
        remainder ^= multiply(remainder[:, :1], generator[None])
        remainder = np.roll(remainder, -1, axis=1)
    return remainder[:, :count].astype(np.uint8)


def _error_locator(syndromes):
    """Berlekamp-Massey: the shortest recurrence that produces the syndromes."""
    locator, previous = [1], [1]
    length, gap, previous_discrepancy = 0, 1, 1
    for i in range(len(syndromes)):
        discrepancy = 0
        for j in range(min(length + 1, len(locator))):
            discrepancy ^= int(multiply(locator[j], syndromes[i - j]))
        if discrepancy == 0:
            gap += 1
            continue
        scale = int(multiply(discrepancy, inverse(previous_discrepancy)))
        shifted = [0] * gap + [int(v) for v in multiply(scale, previous)]
        size = max(len(locator), len(shifted))
        updated = [a ^ b for a, b in zip(locator + [0] * (size - len(locator)),
                                         shifted + [0] * (size - len(shifted)))]
        if 2 * length <= i:
            length, previous, previous_discrepancy, gap = i + 1 - length, locator, discrepancy, 1
        else:
            gap += 1
        locator = updated
    return locator[:length + 1], length


def repair(block, check_count):
    """The corrected block (data and check bytes). Raises TooManyErrors if that is impossible."""
    block = np.array(block, np.int64)
    syndromes = [evaluate(block[::-1], int(EXP[i])) for i in range(check_count)]
    if not any(syndromes):
        return block.astype(np.uint8)
    locator, count = _error_locator(syndromes)
    if count > check_count // 2:
        raise TooManyErrors(f"more than {check_count // 2} wrong bytes")
    powers = [p for p in range(len(block)) if evaluate(locator, int(EXP[(255 - p) % 255])) == 0]
    if len(powers) != count:
        raise TooManyErrors("error positions not found")
    evaluator = polynomial_product(syndromes, locator)[:check_count]
    derivative = [c if i % 2 == 0 else 0 for i, c in enumerate(locator[1:])]
    for p in powers:
        x_inverse = int(EXP[(255 - p) % 255])
        size = multiply(evaluate(evaluator, x_inverse), inverse(evaluate(derivative, x_inverse)))
        block[len(block) - 1 - p] ^= int(multiply(EXP[p], size))
    if any(evaluate(block[::-1], int(EXP[i])) for i in range(check_count)):
        raise TooManyErrors("repair did not work")
    return block.astype(np.uint8)
