"""Does another Mac read the same as the contributor's Mac? Asks Apple's detectors about the artworks
and some of the test codes, and compares with data/apple_mac*.csv. Writes only into the output folder.

    python apple_test/trial.py OUT [--picture FILE TEXT]...      needs the same things as run.py
"""
import argparse
import csv
import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import cv2

from creative_qr_bending.picture import load_frames, on_square

from cases import GRIDS, cases
from run import ENGINES, HERE, TEXTS, artworks, conditions, render, scanner

EVERY = 23  # every 23rd test drawing: 33 of 738, all grids and both texts
PROBE_SECONDS, RUN_SECONDS = 60, 90  # the longest time one detector gets


def codes(folder):
    """(key, path, text) for every view of the sample; the key finds the row in data/apple_mac.csv."""
    todo = [(part, change, grid, i, {"code": {**code, **GRIDS[grid]}, "extra": extra, "text": text})
            for part, change, code, extra in cases() for grid in GRIDS
            for i, text in enumerate(TEXTS, 1)][::EVERY]
    svgs = json.loads(subprocess.run(["node", str(HERE / "draw.js")], check=True, capture_output=True, text=True,
                                     input=json.dumps([t[4] for t in todo])).stdout)
    with ProcessPoolExecutor() as pool:
        for i, shown in pool.map(render, [(i, svg, int(todo[i][2]), folder) for i, svg in enumerate(svgs)]):
            part, change, grid, text, drawing = todo[i]
            for view, path in shown:
                yield (part, change, grid, str(text), view), path, drawing["text"]


def extras(pictures, folder):
    """The same for the picture files named on the command line, which have no earlier result."""
    for number, (file, text) in enumerate(pictures):
        for i, (view, shown) in enumerate(conditions(on_square(load_frames(file, 1)[0]), None)):
            path = f"{folder}/extra{number:02d}_{i:02d}.png"
            cv2.imwrite(path, shown)
            yield ("extra", Path(file).name, view), path, text


def earlier():
    """{key: {detector: yes/no}} and the macOS version from the contributor's files."""
    rows = {}
    for name, keys in (("apple_mac.csv", ["part", "change", "points_per_side", "code", "condition"]),
                       ("apple_mac_artworks.csv", ["artwork", "condition"])):
        with open(HERE.parent / "data" / name, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                rows[tuple(row[k] for k in keys)] = row
    return rows, row["macos"]


def ask(binary, engine, pictures, seconds):
    """({path: yes, no or Apple's error}, what stopped it). Every detector gets its own process,
    so that a crash or a hang of one doesn't touch the others."""
    lines, stopped = "".join(f"{path}\t{text}\n" for _, path, text in pictures), ""
    try:
        done = subprocess.run([binary, engine], capture_output=True, input=lines.encode(), timeout=seconds)
        out = done.stdout
        if done.returncode:
            said = done.stderr.decode(errors="replace").split("\n")
            stopped = f"crashed (exit code {done.returncode}): " + " ".join(said)[:400]
    except subprocess.TimeoutExpired as late:
        out, stopped = late.stdout or b"", f"stopped after {seconds} seconds"
    rows = [line.split("\t") for line in out.decode(errors="replace").splitlines()[1:]]
    return {row[0]: {"1": "yes", "0": "no"}.get(row[1], row[1]) for row in rows if len(row) == 2}, stopped


def system(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True).stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def cell(text):
    return " ".join(text.split()).replace("|", "/")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--picture", nargs=2, action="append", default=[], metavar=("FILE", "TEXT"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    before, their_macos = earlier()
    start = time.time()
    with tempfile.TemporaryDirectory() as folder:
        binary = scanner(folder)
        sample = list(codes(folder))
        art = [((name, view), path, text) for name, text, shown in artworks(folder) for view, path in shown]
        more = list(extras(args.picture, folder))
        drawn = time.time() - start
        probe, here, stops, seconds = {}, {}, {}, {}
        for engine in ENGINES:
            answers, stop = ask(binary, engine, sample[:1], PROBE_SECONDS)
            answer = next(iter(answers.values()), "no answer")
            probe[engine] = stop or {"yes": "works", "no": "**reads nothing**"}.get(answer, f"**error:** {answer}")
            start = time.time()
            here[engine], stops[engine] = ({}, stop) if stop else ask(binary, engine, art + sample + more, RUN_SECONDS)
            seconds[engine] = time.time() - start
            print(engine, probe[engine], stops[engine], f"{seconds[engine]:.0f} s", flush=True)

        # compare; an error or a missing answer is not a "no"
        table, differ, errors = [], {}, {engine: Counter() for engine in ENGINES}
        with open(args.out / "results.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["picture", "view", "detector", "contributors_mac", "this_mac"])
            for what, pictures in (("artworks", art), ("test codes", sample), ("extra pictures", more)):
                for engine in ENGINES if pictures else []:
                    count = Counter()
                    for key, path, _ in pictures:
                        old = before[key][engine] if key in before else ""
                        new = here[engine].get(path, "no answer")
                        writer.writerow([", ".join(key[:-1]), key[-1], engine, old, new])
                        count["old"] += old == "yes"
                        count["new"] += new == "yes"
                        if new not in ("yes", "no"):
                            count["none"] += 1
                            errors[engine][new] += 1
                        elif old:
                            count["same"] += old == new
                            if old != new:
                                differ.setdefault(key, {})[engine] = f"{old} → {new}"
                                shutil.copy(path, args.out)
                                differ[key]["file"] = Path(path).name
                    table.append((what, engine, len(pictures), count))

    def line(what, engine, total, count):
        same = f"{count['same']} of {total}" if what != "extra pictures" else "-"
        return f"| {what} | {engine} | {count['old'] if same != '-' else '-'} | {count['new']} | {same} | {count['none']} |"

    newest = [row for row in table if row[1] == "vision_r4" and row[0] != "extra pictures"]
    total, same = sum(row[2] for row in newest), sum(row[3]["same"] for row in newest)
    none, reads = (sum(row[3][k] for row in newest) for k in ("none", "new"))
    if none == total:
        verdict = "gave no answer at all here, so this machine can't replace a real Mac"
    elif not reads:
        verdict = "read nothing at all here, so this machine can't replace a real Mac"
    elif same == total:
        verdict = f"gave the same answer as on the contributor's Mac in all {total} views"
    else:
        verdict = (f"agrees with the contributor's Mac in {same} of {total} views ({total - same - none} differ, "
                   f"{none} without an answer)")
    macos = platform.mac_ver()[0] or "unknown"
    text = ["# Apple's QR detectors on this machine", "",
            f"**Revision 4, the one that behaves like an iPhone, {verdict}.**", "",
            f"- This machine: macOS {macos} ({system('sw_vers', '-buildVersion')}), {system('sysctl', '-n', 'hw.model')}, "
            f"{system('sysctl', '-n', 'machdep.cpu.brand_string')}, virtual machine: "
            f"{ {'1': 'yes', '0': 'no'}.get(system('sysctl', '-n', 'kern.hv_vmm_present'), 'unknown') }",
            f"- The contributor's Mac: macOS {their_macos}"
            + ("" if macos == their_macos else ". **Another version, which can also explain differences.**"),
            f"- Drawn with Python {platform.python_version()}, OpenCV {cv2.__version__}, CairoSVG {version('cairosvg')}, "
            f"NumPy {version('numpy')}", f"- Compiling and drawing took {drawn:.0f} s", "",
            "## One plain code", "", "| Detector | Result |", "|---|---|",
            *(f"| {engine} | {cell(probe[engine])} |" for engine in ENGINES), "",
            "## All views", "", "| Pictures | Detector | Read on their Mac | Read here | Same answer | No answer |",
            "|---|---|---|---|---|---|", *(line(*row) for row in table), "",
            "Time: " + ", ".join(f"{engine} {seconds[engine]:.0f} s" for engine in ENGINES), ""]
    for engine in ENGINES:
        text += [f"- {engine}, {n} x: {cell(what)}" for what, n in errors[engine].most_common(5)]
        text += [f"- {engine} {cell(stops[engine])}"] if stops[engine] else []
    text += ["", f"## Differences: {len(differ)} views", ""]
    if differ:
        text += ["Their Mac → here. A few differences can also come from small differences in the drawn pictures "
                 "(other library versions). The pictures are in the run's artifact.", "",
                 "<details><summary>Every difference</summary>", "",
                 "| Picture | View | File | " + " | ".join(ENGINES) + " |", "|---" * (3 + len(ENGINES)) + "|",
                 *(f"| {', '.join(key[:-1])} | {key[-1]} | {row['file']} | "
                   + " | ".join(row.get(engine, "") for engine in ENGINES) + " |" for key, row in differ.items()),
                 "", "</details>"]
    text = "\n".join(text) + "\n"
    (args.out / "summary.md").write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(text)


if __name__ == "__main__":
    main()
