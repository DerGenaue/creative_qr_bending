"""Turns log.jsonl into report.md, answers.csv and GitHub annotations (readable without a login).
Works on half a log and needs nothing but Python, so that it can run after a crash.

    python apple_test/report.py OUT             one job
    python apple_test/report.py OUT OUT ...     several jobs side by side: merged.md in the current folder
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOM, MOST = 3300, 8  # characters per annotation, annotations
COLUMNS = ("seed", "t", "experiment", "maker", "params", "jitter", "expected", "read", "texts", "void", "old", "old_void", "ms",
           "old_ms", "corners", "version", "mask", "level", "size", "note", "hash")

LONG = 500  # characters per finding in an annotation, all of it is in report.md


def load(path):
    rows = []
    for number, text in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        try:
            rows.append({**json.loads(text), "number": number})
        except ValueError:  # the last line of a run that was killed
            pass
    return rows


def short(value):
    if isinstance(value, float):
        return f"{value:.3g}"
    if isinstance(value, dict):
        return ", ".join(f"{k} {short(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(map(short, value)) + "]"
    return {True: "yes", False: "no", None: "-"}[value] if value is None or isinstance(value, bool) else str(value)


def overview(rows):
    """How the run went: the first thing to read."""
    kinds = defaultdict(list)
    for row in rows:
        kinds[row["kind"]].append(row)
    asks, control = kinds["ask"], kinds["control"]
    void = Counter(row["void"] for row in asks if row["void"])
    lines = []
    if not asks:
        lines.append("NO ANSWERS AT ALL.")
    for row in kinds["machine"]:
        lines.append(short({k: v for k, v in row.items() if k not in ("t", "seed", "kind", "number")}))
    if control:
        answered = [row for row in control if row["now"] is not None]
        same = [row for row in answered if row["now"] == row["before"]]
        old = [row for row in control if row["old_now"] is not None]
        lines.append(f"Controls: {len(same)} of {len(answered)} answers as on the contributor's Mac, {len(control) - len(answered)} void; "
                     f"older decoder {sum(r['old_now'] == r['old_before'] for r in old)} of {len(old)}")
        lines += [f"    differs: {r['name']}, {r.get('view', 'file')}: {short(r['before'])} -> {short(r['now'])} ({r['device']})"
                  for r in answered if r["now"] != r["before"]][:15]
    lines += [f"{r['processes']} processes on {r['device']}: {r['per_second']} answers per second" for r in kinds["calibration"]]
    rounds = len(kinds["round"])
    share = sum(void.values()) / max(len(asks), 1)
    lines.append(f"{len(asks)} answers in {rows[-1]['t'] if rows else 0:.0f} s, {rounds} rounds, {sum(void.values())} void, "
                 f"{len(kinds['alarm'])} alarms, {len(kinds['bug'])} bugs" + (". TOO MANY VOID" if share > .05 else ""))
    if kinds["sure"]:
        words = Counter(row["word"] for row in kinds["sure"])
        lines.append(f"Confirmed with jitter, {len(kinds['sure'])} results: " + ", ".join(f"{n} {word}" for word, n in words.most_common()))
    lines += [f"    void {n} x: {what[:200]}" for what, n in void.most_common(3)]
    lines += [f"    alarm at {r['t']:.0f} s, line {r['line']}: must be {short(r['must'])}, was {short(r['read'])}" for r in kinds["alarm"][:5]]
    bugs = Counter((r["experiment"], r["error"].strip().splitlines()[-1][:200]) for r in kinds["bug"])
    lines += [f"    bug {n} x in {name}: {what}" for (name, what), n in bugs.most_common(8)]
    ended = {}
    for row in kinds["experiment"]:
        ended.setdefault(row["experiment"], row["ended"])
    started = {name for row in kinds["round"][:1] for name in row["orders"]}
    missing = [f"{name} ({ended.get(name, 'not ended')})" for name in sorted(started) if ended.get(name) != "finished"]
    if missing:
        lines.append("Not complete in the first round: " + ", ".join(missing))
    return lines


def said(row):
    limits = [f"{word} {short(row[key])}" for key, word in
              (("last_yes", "last yes"), ("last_no", "last no"), ("votes", "votes")) if row[key] is not None]
    limits += [] if row["finished"] else ["NOT FINISHED"]
    return short(row["value"]) + (f" ({'; '.join(limits)})" if limits else "")


def questions(rows):
    """{(experiment, question): its findings}, in the order of the plan."""
    orders, asked = {}, {}
    for row in rows:
        if row["kind"] == "round":
            orders.update(row["orders"])
        if row["kind"] == "finding":
            found = asked.setdefault((row["experiment"], row["question"]), [])
            if not (row["lines"] and any(set(row["lines"]) == set(old["lines"]) for old in found)):
                found.append(row)  # answers from memory are no second opinion
    # more than three: the same number again and again with more answers behind it, the last one counts
    asked = {key: found if len(found) <= 3 else found[-1:] for key, found in asked.items()}
    return dict(sorted(asked.items(), key=lambda item: item[1][0].get("order", orders.get(item[0][0], 0))))


def findings(rows):
    """One line per question, with all its answers side by side."""
    lines = []
    for (name, question), found in questions(rows).items():
        texts = Counter(map(said, found))
        steady = f" [{len(found)} times: {agree([row['value'] for row in found])}]" if len(found) > 1 else ""
        lines.append(f"{name}{steady}: {question}: " + " | ".join(text + (f" x{n}" if n > 1 else "") for text, n in texts.items()))
    return lines


def agree(values):
    """same, close (numbers within 15%) or DIFFERENT."""
    if all(value == values[0] for value in values):
        return "same"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in values):
        return "close" if max(values) <= 1.15 * min(values) else "DIFFERENT"
    return "DIFFERENT"


def merge(folders):
    """Several jobs: first whether the controls agree, then every question with the answers of all jobs."""
    jobs = {}
    for folder in folders:
        rows = load(folder / "log.jsonl") if (folder / "log.jsonl").exists() else []
        name = next((row["mac"] for row in rows), folder.name)
        jobs[name if name not in jobs else folder.name] = rows
    controls = defaultdict(dict)
    for job, rows in jobs.items():
        for row in rows:
            if row["kind"] == "control" and row["now"] is not None:
                controls[row["name"], row.get("view", "file")][job] = row["now"]
    shared = {key: now for key, now in controls.items() if len(now) > 1}
    differ = {key: now for key, now in shared.items() if len(set(now.values())) > 1}
    lines = ["# All jobs side by side", "",
             f"**Controls: {len(shared) - len(differ)} of {len(shared)} the same on all Macs that answered.** "
             + ("The answers may be taken together." if shared and not differ else
                "Compare the Macs, but don't add up their answers."), ""]
    lines += [f"- {name}, {view}: {short(now)}" for (name, view), now in differ.items()]
    for job, rows in jobs.items():
        lines += ["", f"## How it went: {job}", "", "```", *(overview(rows) if rows else ["no log"]), "```"]
    found = {job: questions(rows) for job, rows in jobs.items()}
    order = {key: None for asked in sorted(found.values(), key=len, reverse=True) for key in asked}
    lines += ["", "## Findings", "", "Every job used other codes, so numbers may differ a little.", ""]
    for key in order:
        firsts = {job: asked[key][-1] for job, asked in found.items() if key in asked}
        verdict = agree([row["value"] for row in firsts.values()]) if len(firsts) > 1 else "one job only"
        lines += [f"### {key[0]}: {key[1]}", "", f"**{verdict}**", ""]
        for job in firsts:
            texts = Counter(map(said, found[job][key]))
            lines.append(f"- {job}: " + " | ".join(text + (f" x{n}" if n > 1 else "") for text, n in texts.items()))
        lines.append("")
    Path("merged.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("merged.md:", len(order), "questions,", len(differ), "controls differ")


def annotate(title, lines):
    """Prints as many annotations as the text needs, never more than there is room for."""
    parts, part = [], ""
    for line in lines:
        line = line if len(line) < LONG else line[:LONG] + "..."
        if len(part) + len(line) > ROOM:
            parts.append(part)
            part = ""
        part += line + "\n"
    for i, part in enumerate(filter(None, parts + [part]), 1):
        yield f"{title} {i}", part


def main(out):
    log = out / "log.jsonl"
    rows = load(log) if log.exists() else []
    head, found = overview(rows), findings(rows)
    notes = list(annotate("How it went", head))[:2]
    parts = list(annotate("Findings", found))
    notes += parts[:MOST - len(notes)]
    if len(parts) > MOST - 2:
        notes[-1] = notes[-1][0] + ", more in report.md", notes[-1][1]
    for title, text in notes:
        text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        print(f"::notice title={title}::{text}", flush=True)
    report = "# Limits of the detector\n\n```\n" + "\n".join(head) + "\n```\n\n## Findings\n\n" + "".join(f"- {line}\n" for line in found)
    (out / "report.md").write_text(report, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(report[:900_000])
    with open(out / "answers.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("line", *COLUMNS))
        for row in rows:
            if row["kind"] == "ask":
                values = [row.get(k) for k in COLUMNS]
                writer.writerow([row["number"], *(json.dumps(v) if isinstance(v, (dict, list)) else v for v in values)])


if __name__ == "__main__":
    if len(sys.argv) > 2:
        merge([Path(name) for name in sys.argv[1:]])
    else:
        Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
        main(Path(sys.argv[1]))
