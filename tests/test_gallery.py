"""Every picture in the gallery and the example must give exactly their address."""
from pathlib import Path

import cv2
import pytest

from creative_qr_bending.check import read_code
from creative_qr_bending.picture import load_frames, load_picture

GALLERY_URL = "https://depotcharge.com"
EXAMPLE_URL = "https://github.com/DerGenaue/creative_qr_bending"
ROOT = Path(__file__).parent.parent
KINDS = {".png", ".jpg", ".jpeg", ".svg", ".gif", ".mp4", ".webm"}
PICTURES = sorted(p for p in (ROOT / "gallery").rglob("*") if p.suffix.lower() in KINDS)


@pytest.mark.parametrize("path", PICTURES, ids=lambda p: str(p.relative_to(ROOT)))
def test_gallery(path):
    for frame in load_frames(path, 4):
        code = read_code(frame)
        assert code is not None and code.text == GALLERY_URL


def test_newspaper():
    code = read_code(load_picture(ROOT / "examples" / "newspaper.svg"))
    assert code.text == EXAMPLE_URL


def test_damage_is_noticed():
    picture = load_picture(ROOT / "examples" / "newspaper.svg")
    cv2.circle(picture, (900, 900), 420, (255, 255, 255), -1)
    assert read_code(picture) is None
