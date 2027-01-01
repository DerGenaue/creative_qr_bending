"""Recomputes the tables in docs/apple.md from the CSV files. Needs only Python.

    python apple_test/summary.py            prints the tables
    python apple_test/summary.py --write    puts them into docs/apple.md
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD, NEW = "vision_r1", "vision_r4"


def load(name):
    with open(ROOT / "data" / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def group(rows, *keys):
    out = {}
    for row in rows:
        out.setdefault(tuple(row[k] for k in keys), []).append(row)
    return out


def table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    return "\n".join(lines + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def tables():
    changes = group(load("apple_mac.csv"), "part", "change")
    plain = changes["control", "plain code"]

    def score(rows, engine):  # reads compared with the plain code
        of_plain = sum(r[engine] == "yes" for r in plain)
        return min(100, round(100 * sum(r[engine] == "yes" for r in rows) / of_plain))

    def cell(n):
        return f"{'✅' if n >= 90 else '⚠️' if n >= 30 else '❌'} {n}%"

    out = {}
    for part in dict.fromkeys(p for p, _ in changes):
        if part == "control":
            continue
        rows = [(c, cell(score(r, OLD)), cell(score(r, NEW))) for (p, c), r in changes.items() if p == part]
        out[part] = table(["Change", "Old decoder", "New decoder"], rows)
    art = group(load("apple_mac_artworks.csv"), "artwork")
    phone = load("apple_iphone.csv")
    out["iphone"] = table(["Code", "Grid", "iPhone", "Old decoder", "New decoder"], [
        (r["change"], r["points_per_side"] or "artwork",
         "❌ no" if r["read"] == "no" else f"✅ {r['speed']}", r["mac_classic"], r["mac_new"]) for r in phone])
    out["artworks"] = table(["Artwork", "Old decoder", "New decoder"], [
        (name, *(f"{sum(r[e] == 'yes' for r in rows)} of {len(rows)}" for e in (OLD, NEW)))
        for (name,), rows in art.items()])
    return out


def main():
    made = tables()
    if "--write" not in sys.argv:
        print("\n\n".join(f"{name}\n{text}" for name, text in made.items()))
        return
    path = ROOT / "docs" / "apple.md"
    page = path.read_text(encoding="utf-8")
    for name, text in made.items():
        page, count = re.subn(rf"(<!-- {re.escape(name)} -->\n).*?(<!-- end -->)",
                              lambda m: m[1] + text + "\n" + m[2], page, flags=re.S)
        assert count == 1, name
    path.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
