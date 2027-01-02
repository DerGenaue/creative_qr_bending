"""Finds out how far a QR code can be bent until the detector gives up: controls, then all experiments
once. report.py turns the log into something readable.

On a Mac:   python apple_test/limits.py OUT --builds FOLDER --start "$(date +%s)" --end 1120
Anywhere:   python apple_test/limits.py OUT --detector zxing-cpp --old opencv --seconds 60 --files decoder --only NAME
"""
import argparse
import csv
import importlib
import os
import platform
import statistics
import sys
import time
import traceback
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from detectors import APPLE, Detector
from lab import Ask, Lab, experiment, maker, tweak
from run import conditions  # the contributor's views, the same as in data/apple_mac_artworks.csv

from creative_qr_bending.picture import load_frames

ROOT = Path(__file__).resolve().parent.parent
FILES = ("artworks", "freedoms", "decoder")
CONTROLS = 60
TEXT, GALLERY_TEXT = "https://k47.example.com", "https://depotcharge.com"


@maker
def control_code(kind="plain", seed=0):
    """1000 px wide. noise: good markers and lines, nonsense inside. blank: a white page."""
    code = cv2.QRCodeEncoder.create().encode(TEXT)
    dark = np.argwhere(code < 128)
    (top, left), (bottom, right) = dark.min(0), dark.max(0) + 1
    code = code[top:bottom, left:right].copy()
    if kind == "blank":
        code[:] = 255 - seed
    if kind == "noise":
        n, keep = len(code), np.zeros(code.shape, bool)
        keep[:9, :9] = keep[:9, n - 8:] = keep[n - 8:, :9] = keep[6] = keep[:, 6] = True
        code = np.where(keep, code, np.random.default_rng(seed).integers(0, 2, code.shape, np.uint8) * 255)
    px = 27 + seed  # pixels per point
    code = np.pad(code.astype(np.uint8), 4, constant_values=255).repeat(px, 0).repeat(px, 1)
    return cv2.resize(code, (1000, 1000), interpolation=cv2.INTER_AREA)


@lru_cache(None)
def artwork(name):
    return load_frames(next((ROOT / "gallery").glob(f"depotcharge_qr_{name}.*")), 1)[0]


@maker
def gallery_view(name, view):
    return next(picture for title, picture in conditions(artwork(name), None) if title == view)


@maker
def tweaked(name, jpeg=0, shift=0, **how):
    """A gallery picture, 1000 px wide, with one small disturbance."""
    picture = tweak(gallery_view(name, "file, 1000 px wide"), shift=(shift, shift), **how)
    return cv2.imdecode(cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, jpeg])[1], 1) if jpeg else picture


@experiment(order=1.5, most=100)
def steadiness(lab):
    """What flips an answer: nothing at all, or how small a disturbance?"""
    clear = ["liquid", "circuit", "magnet_iron_filings_static", "nothing_but_the_bolt"]
    near = ["raked_sand", "moonlit_pass_mountains", "ripple_water", "first_snow_at_the_shared_depot"]  # read in some views only
    same = {"again": {"fresh": True}, "in a new process": {"fresh": True, "new process": True}}
    small = {"noise 1": {"noise": 1}, "noise 3": {"noise": 3}, "noise 8": {"noise": 8}, "moved 0.25 px": {"shift": .25},
             "moved 0.5 px": {"shift": .5}, "moved 1 px": {"shift": 1}, "1% larger": {"scale": 1.01},
             "1% smaller": {"scale": .99}, "turned 0.5 degrees": {"turn": .5}, "JPEG 85": {"jpeg": 85}}
    names = clear + near
    first = yield [Ask("tweaked", {"name": name}, GALLERY_TEXT) for name in names]
    asks = [(what, name, Ask("tweaked", {"name": name}, GALLERY_TEXT, note)) for what, note in same.items() for name in names]
    asks += [(what, name, Ask("tweaked", {"name": name, **how}, GALLERY_TEXT)) for what, how in small.items()
             for name in (near if "0.25" in what or "3" in what else names)]
    got = yield [ask for _, _, ask in asks]
    before, flips = {name: g.read for name, g in zip(names, first)}, {what: [] for what, _, _ in asks}
    for (what, name, _), g in zip(asks, got):
        if None not in (g.read, before[name]) and g.read != before[name]:
            flips[what].append(name)
    lab.finding("steadiness", "pictures whose answer flips, of 4 clear ones and 4 near a limit",
                {what: f"{sum(n in clear for n in hit)} + {sum(n in near for n in hit)}" for what, hit in flips.items()},
                flips=flips, before=before, lines=[g.line for g in first + got])


# Plain codes at a limit: GitHub's Macs answered differently from the contributor's (whose revision 4, revision 1)
AT_A_LIMIT = {"hexagon_97": (True, False), "centre_2.2_97": (True, False), "dots_0.5_grey_45": (False, True)}


@maker
def control_file(name):
    return cv2.imread(str(Path(__file__).parent / "controls" / f"{name}.png"))


def controls():
    """[(Ask, {"new": yes/no, "old": yes/no} on the contributor's Mac)]: gallery pictures without simulated
    photos, first those that are read in some of these views and not in others, and three plain codes.
    One gallery view differed between GitHub's two Macs: magnet_iron_filings_thick_lines, blurred."""
    with open(ROOT / "data" / "apple_mac_artworks.csv", newline="", encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file) if not r["condition"].startswith("photo") and "example" not in r["artwork"]]
    share = {}
    for r in rows:
        share.setdefault(r["artwork"], []).append(r["vision_r4"] == "yes")
    rows.sort(key=lambda r: len(set(share[r["artwork"]])) == 1)  # mixed ones first, otherwise as in the file
    out = [(Ask("gallery_view", {"name": r["artwork"], "view": r["condition"]}, GALLERY_TEXT),
             {"new": r["vision_r4"] == "yes", "old": r["vision_r1"] == "yes"})
           for r in rows[:CONTROLS - len(AT_A_LIMIT)]]
    out += [(Ask("control_file", {"name": name}, TEXT), {"new": new, "old": old}) for name, (new, old) in AT_A_LIMIT.items()]
    return [one for i in range(6) for one in out[i::6]]  # so that every setting of the calibration gets a similar mix


def choose_detectors(args, lab):
    """(name, old name, {device: command}, command of the old one). None = the normal command."""
    if args.detector != "apple":
        return args.detector, args.old, {"normal": None}, None
    for build in ("rich", "trial", "basic"):  # trial: the version that compiled in the trial
        binary = args.builds / build
        if not binary.exists():
            continue
        for name in [args.version] if args.version else ["apple-r4", "apple-r1"]:  # a broken r4 still leaves something to learn
            detector = Detector(name, [str(binary)])
            got = lab.look(Ask("control_code", {}, TEXT, {"fresh": True}), detector, name="first question")
            lab.write(kind="machine", build=build, detector=name, works=got.read, hello=detector.hello)
            detector.close()
            if got.read:
                both = build != "basic" and name in ("apple-r3", "apple-r4")  # the others have no choice
                devices = {"cpu": [str(binary), "cpu"], "gpu": [str(binary), "gpu"]} if both else {"normal": [str(binary)]}
                return name, args.beside or ("apple-r1" if name == "apple-r4" and not args.version else None), devices, [str(binary)]
    raise SystemExit("none of Apple's detectors works here")


def calibrate(args, lab):
    """Asks the controls with 1, 2 and 3 processes on every device; the fastest setting stays."""
    name, old, devices, old_command = choose_detectors(args, lab)
    asks, rates, everyone = controls(), {}, {}
    lab.draw_early([ask for ask, _ in asks])
    parts = args.workers and [args.workers] or [1, 2, 3]
    each = len(asks) // (len(parts) * len(devices))
    warm = Ask("control_code", {}, TEXT, {"fresh": True})
    for device, command in devices.items():
        pairs = [(Detector(name, command), Detector(old, old_command) if old else None) for _ in range(max(parts))]
        everyone[device] = pairs
        lab.start_queue()
        lab.use(pairs)
        lab.ask_all([warm] * (2 * len(pairs)), "warm-up")
        if device == next(iter(devices)):
            time_tells(lab, *pairs[0])
        lab.close()
        for count in parts:
            lab.start_queue()
            lab.use(pairs[:count])
            part, asks = asks[:each], asks[each:]
            start = time.monotonic()
            got = lab.ask_all([ask for ask, _ in part], "controls")
            if got:
                rates[device, count] = len(part) / (time.monotonic() - start)
                lab.write(kind="calibration", device=device, processes=count, per_second=round(rates[device, count], 1))
                for g, (ask, before) in zip(got, part):
                    lab.write(kind="control", device=device, line=g.line, **ask.params, before=before["new"], now=g.read,
                              old_before=before["old"], old_now=None if g.old_void else g.old == ask.text)
            lab.close()
    # drawing needs the CPU as well, so it has to be clearly faster to be chosen
    if not rates:  # no time left
        return
    best = max(rates, key=lambda k: rates[k] * (1 - 0.03 * k[1]) * (.85 if k[0] == "cpu" else 1))
    for device, pairs in everyone.items():
        if device != best[0]:
            for pair in pairs:
                for detector in filter(None, pair):
                    detector.close()
    lab.facts["device"] = best[0]
    lab.write(kind="machine", chosen=f"{best[1]} x {best[0]}", detector=name)
    lab.start_queue()
    lab.use(everyone[best[0]][:best[1]])


def time_tells(lab, detector, old):
    """Does the time per answer tell "not found" from "not read"? One process, nothing else running."""
    kinds, ms, lines = {"blank page": ("control_code", "blank"), "good markers, noise inside": ("control_code", "noise"),
                        "plain code": ("control_code", "plain")}, {}, []
    for i in range(4):  # in turns, so that a slower moment hits all of them
        for kind, (name, word) in kinds.items():
            got = lab.look(Ask(name, {"kind": word, "seed": i}, TEXT), detector, old, name="time")
            ms.setdefault(kind, []).append(round(got.ms, 1))
            lines.append(got.line)
        got = lab.look(Ask("gallery_view", {"name": "they_didnt_hear_it_coming_sheep", "view": "file, 1000 px wide"},
                           GALLERY_TEXT, {"fresh": True}), detector, old, name="time")
        ms.setdefault("sheep", []).append(round(got.ms, 1))
        lines.append(got.line)
    lab.finding("time", "milliseconds per answer, all 1000 px wide (middle of 4)",
                {k: statistics.median(v) for k, v in ms.items()}, lines=lines, all=ms)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--detector", default="apple", help="apple, zxing-cpp, zxing-java, opencv, opencv-aruco or fake")
    parser.add_argument("--old", help="the older decoder for comparison (not with apple)")
    parser.add_argument("--builds", type=Path, default=Path("builds"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--first-extra", type=int, default=9, help="9 to 17: the extra question that comes first")
    parser.add_argument("--workers", type=int, help="instead of trying 1, 2 and 3")
    parser.add_argument("--start", type=float, default=time.time(), help="when the job started, seconds since 1970")
    parser.add_argument("--end", type=float, default=1120, help="seconds after the start at which everything is over")
    parser.add_argument("--seconds", type=float, help="the same, counted from now")
    parser.add_argument("--files", default=",".join(FILES), help="files with experiments")
    parser.add_argument("--only", help="names of experiments; with --detector also skips the controls")
    parser.add_argument("--version", choices=APPLE, help="which of Apple's detectors is asked; default: the newest, with the oldest beside it")
    parser.add_argument("--beside", choices=APPLE, help="a second one that gets the same pictures")
    parser.add_argument("--mac", default=platform.node())
    args = parser.parse_args()
    cv2.setNumThreads(1)
    end = time.monotonic() + (args.seconds or args.end - (time.time() - args.start))
    lab = Lab(args.out, args.seed, {"mac": args.mac})
    lab.until(end)
    lab.first_extra = args.first_extra
    lab.write(kind="machine", system=platform.platform(), python=platform.python_version(), opencv=cv2.__version__,
              numpy=np.__version__, cores=os.cpu_count(), seconds=round(lab.left()))
    for file in args.files.split(","):
        try:
            importlib.import_module(file)
        except Exception:  # the other files still run
            lab.write(kind="bug", experiment=file, error=traceback.format_exc()[-1500:])
    lab.draw_with(["limits", *args.files.split(",")], min(3, os.cpu_count()))
    if args.only and args.detector != "apple":
        lab.start_queue()
        lab.use([(Detector(args.detector), Detector(args.old) if args.old else None) for _ in range(args.workers or 3)])
    else:
        calibrate(args, lab)
        lab.sentinels = [(Ask("control_code", {}, TEXT), True), (Ask("control_code", {"kind": "noise"}, TEXT), False)]
    lab.run(only=args.only and args.only.split(","))
    lab.write(kind="end", left=round(lab.left(), 1), answers=lab.answers)
    print(lab.answers, "answers in", lab.out / "log.jsonl")
    sys.stdout.flush()
    for process in list(lab._pool._processes.values()):
        process.kill()
    os._exit(0)  # without waiting for a process that hangs


if __name__ == "__main__":
    main()
