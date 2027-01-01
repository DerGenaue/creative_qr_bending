"""The scanner test page must work from disk, without the internet."""
import re
from pathlib import Path

PAGE = Path(__file__).parent.parent / "scanner_test"
FILES = [PAGE / "index.html", *sorted(PAGE.glob("*.js"))]


def test_all_scripts_are_there():
    scripts = re.findall(r'<script src="([^"]+)"', (PAGE / "index.html").read_text(encoding="utf-8"))
    assert sorted(scripts) == [path.name for path in FILES[1:]]


def test_no_outside_links():
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        # the address of a test code, and the name of the SVG format, are not requests
        text = re.sub(r"https://(' \+ shown\.id \+ '|k47)\.example\.com|http://www\.w3\.org/2000/svg", "", text)
        assert not re.search(r"https?://|fetch\(|XMLHttpRequest|sendBeacon|WebSocket|@import|userAgent", text), path.name
