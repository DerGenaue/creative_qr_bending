"""Simulate scanner apps: would a phone read this code from a screen?

How far to trust it. The simulation was tuned to one phone and one monitor and compared with
codes that a person scanned there (see data/phone_live_artworks.csv).
- Codes at normal size: fast / unreliable / fails is usually right. In the first test round
  the share of successful tries was within a third of the real one for 93% of the codes, in a
  second round that was not used for tuning for 81%.
- Inverted codes (light on dark): the real apps read them, but the simulation was never compared.
- Small codes: unreliable, in both directions. Try them on a real phone.
- Camera app: closed source. Plain ZXing stands in for it, an approximation only (87% and 50%).
- Binary Eye: simulated with the current zxing-cpp and the app's settings. There was no
  independent check, only the remark that five codes "all scan fast". Four of them do here,
  a small one is unreliable.
- Bloom: 1 is what one phone with a clean lens showed. How strong it gets on other or smudged
  lenses is an assumption, so look at how far up a code still reads, not at one value.
- The seconds are too short; real scans take longer. Print, other phones and other monitors
  were not tested.
"""
import argparse
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path

import cv2
import numpy as np

from . import zxing
from .check import WEAK, draw_map, find_code
from .picture import load_frames, on_square, save_picture
from .sim import APPS, PHONES, Scene, scan


def _reader(app="f"):
    """ZXing where an app needs it; Binary Eye does without."""
    cv2.setNumThreads(1)
    return nullcontext() if app == "b" else zxing.Reader()


def _tries(job):
    picture, size, app, url, count, lens = job
    with _reader(app) as reader:
        scene = Scene(picture, size, APPS[app], **lens)
        return [scan(scene, reader, url) for _ in range(count)]


def _single_frames(job):
    """Single camera pictures as QR Scanner sees them: share read, stages, misread maps."""
    picture, size, code, inverted, count, texture, lens = job
    reads, estimates, maps = 0, [], []
    stages = {"corners": 0, "gridsize": 0, "grid": 0}
    with _reader() as reader:
        scene = Scene(picture, size, APPS["f"], texture, **lens)
        for i in range(count):
            if i % 2 == 0:
                scene.start()
            grey = scene.frame(1 + 2.5 * (i % 2))
            grey = 255 - grey if inverted else grey
            good = ("QR_CODE", zxing.one_line(code.text)) in reader.read(grey)
            stage, estimate, grid = reader.detect(grey)
            if stage == "grid" and grid.shape != code.matrix.shape:
                stage = "gridsize"
            reads += good
            stages[stage] += not good
            if estimate:
                estimates.append(estimate)
            if stage == "grid":
                wrong = min((grid != code.matrix, grid.T != code.matrix), key=np.sum)
                maps.append(wrong)
    return reads / count, stages, maps, float(np.median(estimates)) if estimates else None


def verdict(share, seconds):
    if share >= 0.9 and seconds <= 3.5:
        return "reads fast"
    if share >= 0.85:
        return "reads slowly"
    return "unreliable" if share >= 0.3 else "fails"


def _print_tries(size, app, results):
    """One line per app; returns whether it counts as reading."""
    times = np.array([99 if t is None else t for t, _ in results])
    typical, share = float(np.median(times)), float(np.mean(times < 99))
    result = verdict(share, typical)
    wrong = [text for _, texts in results for text in texts]
    print(f"  {size:5}  {APPS[app].name:16}  within 5 s {np.mean(times <= 5):4.0%}, "
          f"within 15 s {share:4.0%}, typical "
          + (f"{typical:4.1f} s" if typical < 99 else "over 15 s") + f"  -> {result}"
          + (f"  (also wrong texts, e.g. {wrong[0]})" if wrong else ""))
    return result.startswith("reads")


def _print_reasons(size, picture, code, frames, on_paper, out, name):
    """Where single camera pictures fail, and a map of the points behind it."""
    share, stages, maps, estimate = frames
    total, limit = sum(stages.values()) or 1, code.layout.repairable
    print(f"  {size:5}  QR Scanner, single camera pictures: {share:.0%} read "
          f"({on_paper:.0%} without the screen's pixel texture, closer to print)")
    if share < 1:
        print(f"         the others stop at: corner markers {stages['corners'] / total:.0%}, "
              f"grid size {stages['gridsize'] / total:.0%}, wrong bytes {stages['grid'] / total:.0%}")
    if maps:
        per_block = np.median([code.layout.wrong_bytes(m) for m in maps], axis=0)
        print("         wrong bytes per block, typical: "
              + " ".join(f"{n:.0f}" for n in per_block) + f"  (each block can repair {limit})")
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{name}_{size}_why.png"
        weakness = np.mean(maps, axis=0)
        save_picture(path, draw_map(picture, code, weakness, per_block,
                                     f"Misread in {WEAK:.0%} or more of the pictures"))
        print(f"         map: {path}")
    # the simulated estimate runs high, so only a clearly low one is worth a warning
    if estimate and estimate < code.layout.size - 0.3:
        print(f"         warning: corner markers look too wide, ZXing takes the grid for "
              f"{estimate:.1f} points (right: {code.layout.size}, it tolerates about 1.5)")


def _worst_frame(frames, code_of, size, pool, lens):
    """Of an animation, the frame that reads worst in single camera pictures."""
    if len(frames) == 1:
        return 0
    if zxing.missing():
        print("  animation: only the first frame is tested, choosing the worst one needs ZXing")
        return 0
    jobs = [(f, size, *c, 6, True, lens) for f, c in zip(frames, code_of)]
    shares = [r[0] for r in pool.map(_single_frames, jobs)]
    print("  sampled frames read: " + " ".join(f"{s:.0%}" for s in shares) + ", testing the worst")
    return int(np.argmin(shares))


def test(path, options, pool):
    """Test one file, print the results, return whether every tested app reads it."""
    print(f"\n{Path(path).name}")
    sizes = ["large", "small"] if options.size == "both" else [options.size]
    frames = [on_square(f) for f in load_frames(path, 3 if options.quick else 6)]
    found = [find_code(f) for f in frames]
    codes = [code for code, _ in found]
    if None in codes:
        print("  FAIL  doesn't read even as a clean picture")
        return False
    url = options.url or codes[0].text
    if any(c.text != url for c in codes):
        print(f"  FAIL  wrong address: {next(c.text for c in codes if c.text != url)}")
        return False
    print(f"  {url}" + "  (inverted)" * any(inverted for _, inverted in found))
    worst = _worst_frame(frames, found, sizes[-1], pool, options.lens)
    picture, (code, inverted) = frames[worst], found[worst]
    jobs = [(picture, size, app, url, 5 if options.quick else 12, options.lens)
            for size in sizes for app in options.app]
    good = [_print_tries(job[1], job[2], result) for job, result in zip(jobs, pool.map(_tries, jobs))]
    if options.why:
        count = 14 if options.quick else 36
        for size in sizes:
            normal, paper = pool.map(_single_frames, [
                (picture, size, code, inverted, count, texture, options.lens) for texture in (True, False)])
            _print_reasons(size, picture, code, normal, paper[0], options.out, Path(path).stem)
    print("  PASS" if all(good) else "  FAIL")
    return all(good)


def main(arguments=None):
    parser = argparse.ArgumentParser(
        prog="python -m creative_qr_bending.phone", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pictures", nargs="+", help="picture, SVG, GIF or video")
    parser.add_argument("--url", help="the exact address the code must give")
    parser.add_argument("--size", choices=["large", "small", "both"], default="large",
                        help="465 or 230 pixels wide on a web page (default large)")
    parser.add_argument("--app", default="fbc", help="letters: f = QR Scanner by PFA (strictest), "
                        "b = Binary Eye, c = camera app (approximation); default all")
    parser.add_argument("--phone", choices=list(PHONES), default="clean",
                        help="clean: one real phone, measured (default). glowing: strong narrow glow "
                        "and overexposed white, set from one person's memory of another phone, "
                        "not measured. smudged: dirty front camera, fitted to four photos")
    parser.add_argument("--bloom", type=float, metavar="X",
                        help="how much bright parts glow into dark ones: 0 none, 1 clean lens, "
                        "8 slight veil, 16 clearly smudged, 32 heavy haze (default: from --phone)")
    parser.add_argument("--why", action="store_true", help="where it fails, with a map")
    parser.add_argument("--quick", action="store_true", help="fewer tries")
    parser.add_argument("--jobs", type=int, default=2, help="parallel processes (default 2)")
    parser.add_argument("--out", type=Path, default=Path("phone_maps"), help="folder for the maps")
    options = parser.parse_args(arguments)
    options.lens = {"phone": options.phone, "bloom": options.bloom}
    if not options.app or set(options.app) - set(APPS):
        parser.error("--app takes the letters f, b and c")

    reason = zxing.missing()
    if reason:
        skipped = [APPS[a].name for a in options.app if a != "b"]
        options.app = "b" * ("b" in options.app)
        if skipped:
            print(f"Skipped: {', '.join(skipped)}{' and --why' * options.why}. {reason}.")
        options.why = False
        if not options.app:
            return 2
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(options.jobs, mp_context=context) as pool:
        results = [test(path, options, pool) for path in options.pictures]
    print("\nA simulation, tuned to one phone and one monitor. "
          + ("Small codes: unreliable, use a real phone. " if options.size != "large" else "")
          + ("Binary Eye: no independent check. " if "b" in options.app else "")
          + ("*Camera app: closed source, an approximation only. " if "c" in options.app else "")
          + ("Not all apps were tested, see above." if reason else ""))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
