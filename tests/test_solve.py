"""Solver round trips and byte counting."""
import numpy as np
import pytest
import zxingcpp

from creative_qr_bending import Layout, smallest_version, solve
from creative_qr_bending.check import read_code
from creative_qr_bending.picture import draw_plain
from creative_qr_bending.reedsolomon import TooManyErrors, check_bytes, repair

LONG_URL = "https://example.org/a/long/path?with=parameters&and=more#" + "x" * 250


def read(matrix):
    found = zxingcpp.read_barcodes(draw_plain(matrix, 4), zxingcpp.BarcodeFormat.QRCode,
                                   text_mode=zxingcpp.TextMode.Plain)
    return [b.text for b in found]


@pytest.mark.parametrize("url, version, level", [
    ("https://a.io", 1, "L"), ("https://example.com", 2, "M"), ("https://example.com", 6, "H"),
    ("https://example.com/path", 7, "Q"), ("https://depotcharge.com", 9, "L"),
    ("https://depotcharge.com", 10, "M"), ("https://depotcharge.com", 15, "L"),
    (LONG_URL, 20, "Q"), ("https://example.com", 32, "H"), (LONG_URL, 40, "L")])
def test_round_trip(url, version, level):
    size = 17 + 4 * version
    target = np.random.default_rng(version).random((size, size)) < 0.5
    for turns in (0, 3):
        solution = solve(url, target, level=level, turns=turns, mask=version % 8)
        assert url in read(solution.matrix)


def test_every_version_and_level_has_a_valid_layout():
    for version in range(1, 41):
        for level in "LMQH":
            layout = Layout(version, level)
            assert (layout.bit >= 0).sum() == 8 * layout.total_bytes
            assert layout.data_bits // 8 + layout.check_count * len(layout.data_counts) \
                == layout.total_bytes


def test_important_points_win():
    size = 53
    target = np.random.default_rng(1).random((size, size)) < 0.5
    weight = np.ones((size, size))
    weight[15:30, 15:40] = 10
    solution = solve("https://example.com", target, weight)
    assert not solution.missed[15:30, 15:40].any()
    hits = 1 - solution.missed.sum() / (solution.layout.bit >= 0).sum()
    assert hits > 0.75  # 59% chosen freely, about half of the rest by chance


def test_limits():
    with pytest.raises(ValueError):
        solve("https://example.com/too/long/for/this", np.zeros((21, 21)))
    with pytest.raises(ValueError):
        solve("https://example.com", np.zeros((22, 22)))
    assert smallest_version("https://example.com") == 2


def test_repair():
    rng = np.random.default_rng(3)
    data = rng.integers(0, 256, 40).astype(np.uint8)
    block = np.concatenate([data, check_bytes(data[None], 18)[0]])
    for count in range(10):
        damaged = block.copy()
        damaged[rng.choice(len(block), count, replace=False)] ^= 0x5A
        assert (repair(damaged, 18) == block).all()
    damaged[rng.choice(len(block), 14, replace=False)] ^= 0x33
    with pytest.raises(TooManyErrors):
        repair(damaged, 18)


def test_wrong_bytes_and_repair_of_known_damage():
    solution = solve("https://example.com", np.zeros((57, 57)), mask=2)
    layout, damage = solution.layout, np.zeros((57, 57), bool)
    expected = [3, 0, 1, 9]  # wrong bytes per block; version 10-L repairs 9 in each
    for block, count in enumerate(expected):
        for byte in np.flatnonzero(layout.block_of == block)[:count]:
            damage |= layout.bit // 8 == byte  # all eight points of a byte
    damage[layout.kind == "timing"] = True  # never counts
    assert layout.wrong_bytes(damage).tolist() == expected
    code = read_code(draw_plain(solution.matrix ^ damage, 10))
    assert code.text == "https://example.com"
    assert (code.matrix == solution.matrix).all()
