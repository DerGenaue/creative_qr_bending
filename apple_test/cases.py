"""Every change that is tested. A case is (part, change, code, extra).

`code` uses the words of scanner_test/codes.js, `extra` is painted on top by draw.js.
"""
GRIDS = {"45": {}, "69": {"grid": 1}, "97": {"grid": 2}}


def cases():
    out = []

    def add(part, change, code=None, extra=None):
        out.append((part, change, code or {}, extra or {}))

    def levels(part, feature, names):
        for i, name in enumerate(names, 1):
            add(part, name, {feature: i})

    add("control", "plain code")
    add("control", "unreadable on purpose", {"void": 1})

    part = "corner markers"
    for feature, name in [("cm_circle", "round"), ("cm_soft", "soft corners"), ("cm_leaf", "leaf"),
                          ("cm_octagon", "octagon"), ("cm_diamond", "diamond"), ("cm_hexagon", "hexagon"),
                          ("cm_turned", "turned 15 degrees"), ("cm_star", "star"), ("cm_flower", "flower"),
                          ("cm_mix", "three different shapes"), ("cm_roundcore", "square ring, round centre"),
                          ("cm_squarecore", "round ring, square centre"), ("cm_heart", "heart centre"),
                          ("cm_starcore", "star centre"), ("cm_hole", "hole in the centre"),
                          ("cm_dots", "ring of 16 dots (round)"), ("cm_dots24", "ring of 24 dots (square)"),
                          ("cm_gap", "gap in ring facing next marker"), ("cm_gapcorner", "gap in ring at a corner")]:
        add(part, name, {feature: 1})
    levels(part, "cm_thin", [f"whole marker {w} wide" for w in (6.8, 6.6, 6.3, 5.9)])
    levels(part, "cm_bold", [f"whole marker {w} wide" for w in (7.2, 7.4, 7.7, 8.2)])
    levels(part, "cm_small", [f"centre {w} wide" for w in (2.6, 2.2, 1.8)])
    levels(part, "cm_large", [f"centre {w} wide" for w in (3.4, 3.8, 4.2)])
    for ring in (0.3, 0.5, 0.7, 1.3, 1.6):
        add(part, f"ring {ring} thick, centre 3", extra={"finder": {"ring": ring, "core": 3}})
    add(part, "centre only, no ring", extra={"finder": {"ring": 0}})
    add(part, "ring only, no centre", extra={"finder": {"core": 0}})
    add(part, "solid dark square", extra={"finder": {"core": 5}})
    for m, where in enumerate(("top left", "top right", "bottom left")):
        add(part, f"{where} marker missing", extra={"finder": {"which": [m], "absent": True}})
        add(part, f"{where} marker has no ring", extra={"finder": {"which": [m], "ring": 0}})
        add(part, f"only {where} marker round", extra={"finder": {"which": [m], "round": True}})

    part = "dotted lines"
    add(part, "random", {"tl_mix": 1})
    add(part, "solid dark", {"tl_solid": 1})
    add(part, "all light", extra={"timing": "blank"})
    add(part, "alternation shifted by one", extra={"timing": "inverted"})

    for which, label in (("others", "except bottom right"), ("bottom-right", "bottom right")):
        part = f"small markers, {label}"
        for as_ in ("blank", "noise", "round", "ring-only", "dot-only"):
            add(part, as_, extra={"align": {"which": which, "as": as_}})
        for by in (0.5, 1, 2):
            add(part, f"moved diagonally by {by}", extra={"align": {"which": which, "as": "moved", "by": by}})
    add("small markers, except bottom right", "left out, filled with data", {"am_others": 1})
    add("small markers, except bottom right", "solid dark", {"am_fill": 1})
    add("small markers, bottom right", "left out, filled with data", {"am_br": 1})
    levels("small markers, all", "am_dotsmall", [f"dot {w} wide" for w in (0.8, 0.6, 0.4)])
    levels("small markers, all", "am_dotbig", [f"dot {w} wide" for w in (1.25, 1.6, 2.2)])

    levels("strip around corner markers", "strip", ["10% dark", "25% dark", "50% dark", "100% dark"])
    levels("quiet zone on a dark page", "quiet", [f"{w} points" for w in (3, 2, 1, 0)])
    part = "format information"
    add(part, "first copy destroyed", {"fmt_a": 1})
    add(part, "second copy destroyed", {"fmt_b": 1})
    add(part, "both copies destroyed", extra={"format": "both destroyed"})
    levels(part, "fmt_wrong", [f"{k} wrong points in both copies" for k in (1, 2, 3)])
    add(part, "one copy names another mask", {"fmt_lie": 1})
    part = "size information"
    add(part, "one copy destroyed", {"size_a": 1})
    add(part, "both copies destroyed", {"size_both": 1})
    add(part, "both copies state a wrong size", {"size_lie": 1})
    add("always-dark point", "light", {"darkpoint": 1})
    levels("damaged bytes", "damage", [f"{k} wrong bytes in every block (limit 10)" for k in (3, 6, 8, 10)])
    levels("points", "pt_dark", [f"dark points as dots {w}" for w in (0.8, 0.6, 0.45, 0.3)])
    levels("points", "pt_light", [f"light points as dots {w}" for w in (0.8, 0.6, 0.45, 0.3)])
    levels("points", "pt_shift", [f"dots 0.8 wide, off centre by {w}" for w in (0.15, 0.25, 0.35)])
    add("points", "0.5 wide on mid grey", {"pt_grey": 1})
    levels("colour", "contrast", [f"contrast {w}:1" for w in (3, 2, 1.5, 1.25)])
    add("colour", "red on green of equal brightness", {"colour": 1})
    add("whole code", "inverted", {"invert": 1})
    add("whole code", "mirror image", {"mirror": 1})
    return out
