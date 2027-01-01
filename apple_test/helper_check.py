"""A short check of this Mac before the big run: does the richer helper (detector.swift) compile, do
Apple's detectors answer, how fast, and what do they say about a code they can find but not decode?

    python apple_test/helper_check.py FOLDER_WITH_BUILDS        prints GitHub annotations

Annotations can be read without a login, unlike logs and summaries.
"""
import csv
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from detectors import APPLE, Detector

ROOT = Path(__file__).resolve().parent.parent
TEXT = "https://k47.example.com"
SECONDS = 100  # for everything after the first questions


def note(title, text, kind="notice"):
    text = str(text).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::{kind} title={title}::{text[:3500]}", flush=True)


def plain(broken=False):
    """A plain code, 10 pixels per point with a white border. Broken: corner markers fine, the rest noise."""
    code = cv2.QRCodeEncoder.create().encode(TEXT)
    dark = np.argwhere(code < 128)
    (top, left), (bottom, right) = dark.min(0), dark.max(0) + 1
    code = code[top:bottom, left:right].copy()
    if broken:
        n = len(code)
        noise = np.random.default_rng(1).integers(0, 2, (n, n), np.uint8) * 255
        keep = np.zeros((n, n), bool)
        keep[:9, :9] = keep[:9, n - 8:] = keep[n - 8:, :9] = keep[6] = keep[:, 6] = True
        code = np.where(keep, code, noise).astype(np.uint8)
    code = np.pad(code, 4, constant_values=255)
    return cv2.resize(code, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)


def short(answer, text=TEXT):
    said = answer.error or ("right" if answer.text == text else repr(answer.text))
    more = {k: (f"{len(v)} characters" if k in ("codewords", "payload") else v) for k, v in answer.more.items()}
    return f"{said}, {answer.ms:.0f} ms, {more}"


def artworks(ask):
    """This Mac and the contributor's about the 1000 px files of the gallery."""
    with open(ROOT / "data" / "apple_mac_artworks.csv", newline="", encoding="utf-8") as file:
        before = {r["artwork"]: r for r in csv.DictReader(file) if r["condition"] == "file, 1000 px wide"}
    same, lines = 0, []
    for path in sorted((ROOT / "gallery").glob("*.png")):
        name = path.stem.replace("depotcharge_qr_", "")
        answer = ask(cv2.imread(str(path)))
        now = answer.error or ("yes" if answer.text == "https://depotcharge.com" else "no")
        then = before[name]["vision_r4"] if name in before else "?"
        same += now == then
        lines.append(f"{name}: {then} -> {now}" + (", found without text" if now == "no" and answer.more else ""))
    return f"{same} of {len(lines)} the same (their Mac -> here)\n" + "\n".join(lines)


def main(builds, commands=None):
    start = time.time()
    if not commands:
        binary = next((p for p in (builds / "rich", builds / "basic") if p.exists()), None)
        for name in ("rich", "basic"):
            log = builds / f"{name}.log"
            said = log.read_text(errors="replace").strip() if log.exists() else "no log"
            note(f"Build {name}", ("compiled. " if (builds / name).exists() else "FAILED. ") + said[:3000])
        if not binary:
            return
        commands = {name: [str(binary)] for name in APPLE}
        commands |= {"apple-r4 cpu": [str(binary), "cpu"], "apple-r4 gpu": [str(binary), "gpu"]}
    good, bad, lines, fine = plain(), plain(broken=True), [], []
    for title, command in commands.items():
        detector = Detector(title.split()[0], command, limit=10, first_limit=40)
        first = detector.ask(good)
        if title == "apple-r4":
            note("This Mac", detector.hello)
        lines.append(f"{title}: first {short(first)}")
        if first.text == TEXT:
            fine.append(title)
            times = [detector.ask(good).ms for _ in range(20)]
            lines.append(f"    then {statistics.median(times):.1f} ms (middle of 20). Broken code: {short(detector.ask(bad))}")
        detector.close()
    note("Detectors: " + (", ".join(fine) or "NONE") + " read a plain code", "\n".join(lines))
    newest = next((t for t in ("apple-r4", "zxing-cpp") if t in fine), None)
    if newest and time.time() - start < SECONDS:
        detector = Detector(newest, commands[newest])
        note("Gallery, newest detector", artworks(detector.ask))
        detector.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
