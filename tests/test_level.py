"""The presets: what has to pass, what must not, and what is said about it."""
import cv2
import numpy as np
import pytest

from creative_qr_bending import Layout, level, zxing
from creative_qr_bending.check import main, read_code
from creative_qr_bending.layout import message_bits
from creative_qr_bending.level import Drawing, Exam, Panel, Verdict, judge, look_at
from creative_qr_bending.picture import draw_plain
from creative_qr_bending.presets import DEFAULT, PRESETS, READERS, with_rules
from creative_qr_bending.reedsolomon import check_bytes

URL = "https://example.com"
STRICT, BALANCED, LOOSE = PRESETS.values()


def standard(size, scale=16, border=4, change=None):
    """A code as any generator makes it, with the standard filler, as a plain picture."""
    layout = Layout((size - 17) // 4, "L")
    data = np.packbits(message_bits(URL, layout.version)).tolist()
    data += [(0xEC, 0x11)[i % 2] for i in range(sum(layout.data_counts) - len(data))]
    blocks, start = [], 0
    for count in layout.data_counts:
        part = np.array(data[start:start + count], np.uint8)
        blocks.append(np.concatenate([part, check_bytes(part[None], layout.check_count)[0]]))
        start += count
    matrix = layout.assemble(blocks, 2)
    if change:
        change(matrix, layout)
    return draw_plain(matrix, scale, border)


def drawing(picture, inverted=False):
    code = read_code(255 - picture if inverted else picture)
    assert code.text == URL
    return Drawing.of(picture, code, inverted)


def round_markers(picture, scale=16, border=4):
    n = len(picture) // scale - 2 * border
    for x, y in ((3.5, 3.5), (n - 3.5, 3.5), (3.5, n - 3.5)):
        middle = (int((x + border) * scale), int((y + border) * scale))
        for radius, colour in ((4.9, 255), (3.5, 0), (2.5, 255), (1.5, 0)):
            if radius == 4.9:
                cv2.rectangle(picture, [int(v - 3.5 * scale) for v in middle],
                              [int(v + 3.5 * scale) for v in middle], (255,) * 3, -1)
            else:
                cv2.circle(picture, middle, int(radius * scale), (colour,) * 3, -1, cv2.LINE_AA)
    return picture


@pytest.fixture(scope="module")
def panel():
    with Panel() as panel:
        yield panel


@pytest.mark.parametrize("size", [25, 37, 45, 53])
def test_a_standard_code_passes_everything(size, panel):
    code = drawing(standard(size))
    facts = look_at(code)
    for preset in PRESETS.values():
        verdict = judge(code, facts, preset, panel)
        assert not verdict.broken and not verdict.failing
        assert verdict.passed is (None if verdict.missing and preset.need == "all" else True)


def test_presets_get_easier():
    for harder, easier in ((STRICT, BALANCED), (BALANCED, LOOSE)):
        assert harder.width < easier.width and harder.max_grid <= easier.max_grid
        for value in ("blur", "offset", "tilt", "turn", "shadow", "noise", "glow", "quiet_zone"):
            assert getattr(harder, value) >= getattr(easier, value)
        assert set(harder.readers) >= set(easier.readers)
    assert DEFAULT == "balanced"


def rules_broken(picture, preset, inverted=False):
    return level.broken_rules(look_at(drawing(picture, inverted)), preset)


def test_rules_of_strict():
    def solid(matrix, layout):
        matrix[layout.kind == "timing"] = True

    for picture, words in ((standard(57), "57 x 57"), (round_markers(standard(45)), "12 of the 12"),
                           (standard(45, change=solid), "dotted lines"),
                           (standard(45, border=2), "file has only 2 points")):
        broken = rules_broken(picture, STRICT)
        assert len(broken) == 1 and words in broken[0]
        assert not rules_broken(picture, BALANCED)


def test_inverted_code(panel):
    picture = 255 - standard(37)
    assert rules_broken(picture, STRICT, True) == ["the code is inverted (light on dark)"]
    code = drawing(picture, inverted=True)
    assert "zxing-cpp" not in judge(code, look_at(code), LOOSE, panel).failing


def test_dark_next_to_a_marker():
    picture = standard(45)
    picture[int(3.4 * 16):4 * 16, 4 * 16:12 * 16] = 0  # 0.6 points of dark on top of a marker
    # still readable for a clean decoder, but no quiet zone is left there
    assert Drawing.of(picture, read_code(standard(45))).quiet_zone(own=False) == 0


def test_reading_offset():
    assert drawing(standard(45)).reading_offset() > 0.4
    small = standard(45)
    # shrink all dark points to dots 0.5 wide: 0.25 points beside the middle, they are gone
    code, picture = read_code(small), np.full_like(small, 255)
    for row, column in np.argwhere(code.matrix):
        cv2.circle(picture, (int((column + 4.5) * 16), int((row + 4.5) * 16)), 4, (0, 0, 0), -1)
    assert 0.1 < Drawing.of(picture, code).reading_offset() < 0.3


def test_exam_has_the_size_it_says():
    code = drawing(standard(45))
    exam = Exam(code, LOOSE, width=300)
    exam.take()
    side = np.linalg.norm(exam.corners[1] - exam.corners[0]) * 45 / 53  # without the quiet zone
    assert abs(side - 300) < 15


def test_missing_reader_never_passes():
    good = dict.fromkeys(READERS, 1.0)
    assert Verdict(STRICT, [], good, {}).passed is True
    del good["quirc"]
    assert Verdict(STRICT, [], good, {"quirc": "not there"}).passed is None
    assert Verdict(STRICT, [], {**good, "zbar": 0.0}, {"quirc": "not there"}).passed is False
    assert Verdict(STRICT, ["a rule"], good, {"quirc": "not there"}).passed is False
    assert Verdict(LOOSE, [], {"zxing-cpp": 1.0}, {"ZXing": "no Java"}).passed is True
    assert Verdict(LOOSE, [], {"zxing-cpp": 0.0}, {"ZXing": "no Java"}).passed is None


def test_rules_can_be_changed():
    changed = with_rules(STRICT, ["width=300", "corners=free", "max-grid=97", "readers=zbar,quirc"])
    assert (changed.width, changed.corners, changed.max_grid) == (300, "free", 97)
    assert changed.readers == ("zbar", "quirc") and changed.blur == STRICT.blur
    for wrong in ("widht=3", "corners=round", "width=big", "width=1", "readers=siri", "blur"):
        with pytest.raises(ValueError):
            with_rules(STRICT, [wrong])


def test_command_line(tmp_path, capsys):
    path = str(tmp_path / "round.png")
    cv2.imwrite(path, round_markers(standard(37)))
    assert main([path, "--quick"]) == 0
    assert "level" not in capsys.readouterr().out
    assert main([path]) == 0  # without --preset it only informs
    assert main([path, "--preset", "strict"]) == 1
    text = capsys.readouterr().out
    assert "12 of the 12 outer corners" in text and "FAIL  strict" in text
    assert main([path, "--preset", "balanced"]) == (2 if zxing.missing() else 0)
    if zxing.missing():
        text = capsys.readouterr().out
        assert "SKIPPED ZXing" in text and "UNKNOWN  balanced" in text
