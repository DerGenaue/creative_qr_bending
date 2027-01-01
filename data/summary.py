"""Recomputes the summary and the tables in README.md from the CSV files. Needs only Python.

    python data/summary.py            prints the tables
    python data/summary.py --write    puts them into README.md
"""
import csv
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The tables of changes follow the parts of a code, in the same order as docs/elements.md
ORDER = (
    "corner markers round", "corner markers square with round centre", "corner markers round with square centre",
    "corner markers with soft corners", "corner markers leaf-shaped", "corner markers octagonal", "corner markers diamond-shaped",
    "corner markers in three different shapes", "corner markers hexagonal", "corner markers flower-shaped",
    "corner markers star-shaped", "corner markers turned by 15 degrees", "corner marker width", "corner marker centre width",
    "round corner markers, centre", "corner marker centre a heart", "corner marker centre a star",
    "light hole in the corner marker centre", "corner marker ring of 16", "corner marker ring of 12", "corner marker ring of 24",
    "gap in the corner marker ring",
    "strip around the corner markers", "quiet zone", "small markers missing except", "small markers solid dark except",
    "bottom-right small marker missing", "small marker dot width", "dotted lines", "format information", "size information",
    "always-dark point", "damaged bytes", "inverted",
    "dark points as dots", "light points as dots", "points 0.5 wide on mid grey", "points 0.8 wide, pushed off centre",
    "contrast", "red on green of equal brightness",
    "code turned 45 degrees", "code tilted back", "code shown smaller", "points per side", "mirror image")
PARTS = ("", "Corner markers", "Strip around the corner markers", "Quiet zone", "Small markers", "Dotted lines", "Format information",
         "Size information", "Damaged bytes", "Inverted", "Points", "Contrast")
APPS = ("Android quick settings scanner", "Google Lens", "Binary Eye", "Sony camera app", "QR Scanner (PFA)")


def load(name):
    with open(HERE / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    return "\n".join(lines + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def short(app):
    return app.replace("Android quick", "Quick")


def unique(items):
    return list(dict.fromkeys(items))


def live_counts():
    """{change: {app: [reads, tries]}}. A read counts for every change in the code. A miss only counts if
    the code had a single change, because otherwise nobody knows which change was to blame."""
    counts = {}
    for row in load("phone_live_codes.csv"):
        changes = row["changes"].split(" + ") if row["changes"] else []
        if row["read"] == "no" and len(changes) > 1:
            continue
        for change in changes:
            cell = counts.setdefault(change, {}).setdefault(row["app"], [0, 0])
            cell[0] += row["read"] == "yes"
            cell[1] += 1
    return counts


def place(change):
    """Where a change stands in the tables: by the part of the code, then by the number behind it."""
    name, _, value = change.partition(" = ")
    words = {"a tenth dark": 0.1, "a quarter dark": 0.25, "half dark": 0.5, "all dark": 1}
    part = next(i for i, start in enumerate(ORDER) if name.startswith(start))
    return part, words.get(value) or float(re.match(r"[\d.]*", value)[0] or 0), name


def live_missed():
    counts = live_counts()
    missed = [c for c in counts if any(reads < tries for reads, tries in counts[c].values())]
    rows = []
    for change in sorted(missed, key=place):
        cells = [counts[change].get(app) for app in APPS]
        rows.append([change] + [f"{c[0]} of {c[1]}" if c else "" for c in cells])
    return table(["Change"] + [short(app) for app in APPS], rows)


def live_read():
    counts, rows = live_counts(), []
    unclear = [r["changes"].split(" + ") for r in load("phone_live_codes.csv")
               if r["read"] == "no" and int(r["number_of_changes"]) > 1]
    for change in sorted(counts, key=place):
        cells = counts[change]
        if len(cells) == len(APPS) and all(reads == tries for reads, tries in cells.values()):
            rows.append([change, sum(tries for _, tries in cells.values()), sum(change in code for code in unclear) or ""])
    return table(("Change", "Reads", "Misses together with another change"), rows)


def live_times():
    codes, rows = [r for r in load("phone_live_codes.csv") if r["ms"] and r["read"] == "yes"], []
    for app in APPS:
        # the first code of a run includes setting up, so it is left out
        own = [r for r in codes if r["app"] == app and r["order"] != "1"]
        cells = []
        for kind in ("plain", "changed"):
            seconds = sorted(int(r["ms"]) / 1000 for r in own if r["code"] == kind)
            cells += [f"{statistics.median(seconds):.1f} s", f"{seconds[0]:.1f} to {seconds[-1]:.1f} s", len(seconds)]
        rows.append([short(app)] + cells)
    return table(("App", "Plain codes, median", "Range", "Reads", "Changed codes, median", "Range", "Reads"), rows)


STILL = {"chrome_on_phone": "Chrome on the phone", "zxing_cpp": "zxing-cpp", "zxing_java": "ZXing", "wechat": "WeChat",
         "jsqr": "jsQR", "zbar": "zbar"}


def still(rows):
    return [len(rows)] + [sum(r[reader] == "yes" for r in rows) for reader in STILL]


def still_parts():
    rows = [r for r in load("phone_still_pictures.csv") if r["kind"] != "artwork"]
    assert {r["part"] for r in rows} == set(PARTS)
    return table(("Part that was changed", "Pictures", *STILL.values()),
                 [[part or "nothing (plain code)"] + still([r for r in rows if r["part"] == part]) for part in PARTS])


def still_artwork_rows():
    rows = [r for r in load("phone_still_pictures.csv") if r["kind"] == "artwork"]
    names = sorted({(r["artwork"] == "plain code", r["artwork"], r["version"]) for r in rows})
    return [[name, version] + still([r for r in rows if (r["artwork"], r["version"]) == (name, version)]) for _, name, version in names]


def still_artworks():
    return table(("Artwork", "Version", "Pictures", *STILL.values()), still_artwork_rows())


def live_artworks():
    rows, out = [r for r in load("phone_live_artworks.csv") if r["round"].startswith("round")], []

    def cell(row):
        if not row:
            return ""
        closer = f", +{row['reads_closer']} closer" if row["reads_closer"] not in ("", "0") else ""
        return f"{row['reads']} of {row['tries']}{closer}" + (f" ({row['median_seconds']} s)" if row["median_seconds"] else "")
    for key in unique((r["artwork"], r["version"], r["size"], r["round"]) for r in rows):
        own = {r["app"]: r for r in rows if (r["artwork"], r["version"], r["size"], r["round"]) == key}
        out.append([key[0], key[1], key[2], key[3][-1], cell(own.get("QR Scanner (PFA)")), cell(own.get("Sony camera app"))])
    return table(("Artwork", "Version", "Shown", "Round", "QR Scanner (PFA)", "Sony camera app"), sorted(out))


LIBRARIES = {"zxing_cpp": "zxing-cpp", "zxing_java": "ZXing", "zxing_js": "zxing-js", "html5_qrcode": "html5-qrcode", "wechat": "WeChat",
             "jsqr": "jsQR", "qr_scanner": "qr-scanner", "paulmillr_qr": "paulmillr/qr", "opencv": "OpenCV, normal reader",
             "opencv_aruco": "OpenCV, Aruco reader"}


def library_artworks():
    rows, out = load("libraries_artworks.csv"), []
    readers = list(rows[0])[5:]
    clean = [r for r in rows if r["condition"] == "clean file"]
    photos = [r for r in rows if r["condition"] != "clean file"]
    for reader in readers:
        read = {(r["artwork"], r["version"]) for r in clean if r[reader] == "yes"}
        out.append([LIBRARIES.get(reader, reader), len(read), sum(r[reader] == "yes" for r in clean), sum(r[reader] == "yes" for r in photos)])
    out.sort(key=lambda r: (-r[1], -r[2], -r[3]))
    total = len({(r["artwork"], r["version"]) for r in rows})
    return table(("Library", f"Pictures read at one size or more (of {total})", f"Clean files read (of {len(clean)})",
                  f"Simulated photos read (of {len(photos)})"), out)


def in_short():
    counts = live_counts()

    def reads(change):
        cells = counts[change].values()
        assert len(cells) == len(APPS) and all(a == b for a, b in cells), change
        return sum(a for a, _ in cells)
    art = [r for r in still_artwork_rows() if r[0] not in ("sheep", "plain code")]
    pictures, chrome, cpp = (sum(r[i] for r in art) for i in (2, 3, 4))
    return "\n".join((
        f"- **No app on the real phone failed because of these alone:** round corner markers ({reads('corner markers round')} reads), "
        f"dark dots only 0.3 points wide ({reads('dark points as dots = 0.3')}), randomly drawn dotted lines "
        f"({reads('dotted lines random')}), inverted codes ({reads('inverted')}).",
        "- **The apps differ most** when the corner markers have gaps, holes or other proportions, when the bottom-right small marker "
        "is missing, and when a dark page has no quiet zone.",
        f"- **Chrome's reader is much weaker on our artworks.** Of {pictures} pictures of four artworks it read {chrome}, zxing-cpp read "
        f"{cpp}. Only the sheep worked about equally well in both."))


TABLES = {"in-short": in_short, "live-missed": live_missed, "live-read": live_read, "live-times": live_times, "still-parts": still_parts,
          "still-artworks": still_artworks, "live-artworks": live_artworks, "library-artworks": library_artworks}

if __name__ == "__main__":
    if "--write" in sys.argv:
        path = HERE / "README.md"
        text = path.read_text(encoding="utf-8")
        for name, make in TABLES.items():
            text, found = re.subn(rf"(<!-- {name} -->\n).*?(<!-- end -->)", lambda m: f"{m[1]}{make()}\n{m[2]}", text, flags=re.S)
            assert found == 1, name
        path.write_text(text, encoding="utf-8")
    else:
        for name, make in TABLES.items():
            print(f"{name}\n\n{make()}\n")
