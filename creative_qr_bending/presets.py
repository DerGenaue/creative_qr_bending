"""The three presets: how much a code has to stand to count as strict, balanced or loose.

This table is the only place where they are defined. Few rules are fixed; most of it is a test on
simulated camera pictures (see level.py). All values are chosen, with real phone results as a guide
(see docs/scanning.md). Every single value can be overridden: check --rule width=300
"""
from dataclasses import dataclass, fields, replace

READERS = ("ZXing", "zxing-cpp", "zbar", "quirc", "OpenCV")


@dataclass(frozen=True)
class Preset:
    name: str
    subtitle: str
    # the test pictures
    width: int  # camera pixels across the code
    blur: float  # sigma, in % of the width of the code
    offset: float  # how far beside the middle of a point a reader may look, in points
    tilt: float  # typical shift of each corner, in % of the width of the code
    turn: float  # typical turn in degrees
    shadow: float  # how much darker the picture gets towards one side, in %
    noise: float  # 1 = one phone in good light
    glow: float  # 1 = a clean lens, 8 = a slight veil
    # who has to read them
    readers: tuple  # names from READERS
    need: str  # "all" or "any" of them
    # rules about the drawing
    max_grid: int  # 177 is the largest there is, so no limit
    corners: str  # outer corners of the corner markers: "sharp" or "free"
    dotted_lines: str  # "kept" or "free"
    quiet_zone: float  # light points around the corner markers
    own_border: str  # "yes": the quiet zone is in the file, along the whole side of each marker;
    # "no": a light page may bring it, and only the middle of each side counts
    inverted: str  # "yes" or "no": may the code be light on dark?


PRESETS = {p.name: p for p in (
    Preset("strict", "robust for all readers",
           width=200, blur=0.3, offset=0.25, tilt=2.0, turn=5, shadow=40, noise=3, glow=8,
           readers=READERS, need="all",
           max_grid=53, corners="sharp", dotted_lines="kept", quiet_zone=4,
           own_border="yes", inverted="no"),
    Preset("balanced", "modern phones",
           width=300, blur=0.2, offset=0.1, tilt=1.2, turn=4, shadow=25, noise=2, glow=4,
           readers=("ZXing", "zxing-cpp"), need="all",
           max_grid=177, corners="free", dotted_lines="free", quiet_zone=1,
           own_border="no", inverted="yes"),
    Preset("loose", "showpiece",
           width=400, blur=0.15, offset=0, tilt=0.6, turn=2.5, shadow=10, noise=1, glow=1,
           readers=("ZXing", "zxing-cpp"), need="any",
           max_grid=177, corners="free", dotted_lines="free", quiet_zone=1,
           own_border="no", inverted="yes"),
)}
DEFAULT = "balanced"


def with_rules(preset, rules):
    """The preset with single values changed, given as texts such as "width=300"."""
    kinds = {f.name: f.type for f in fields(Preset) if f.name not in ("name", "subtitle")}
    choices = {"need": ("all", "any"), "corners": ("sharp", "free"),
               "dotted_lines": ("kept", "free"), "own_border": ("yes", "no"),
               "inverted": ("yes", "no")}
    changes = {}
    for rule in rules:
        name, _, value = rule.partition("=")
        name = name.strip().replace("-", "_")
        if name not in kinds:
            raise ValueError(f"unknown rule {name}, choose from {', '.join(kinds)}")
        if name == "readers":
            known = {reader.lower(): reader for reader in READERS}
            value = tuple(known.get(v.strip().lower()) for v in value.split(","))
            if None in value:
                raise ValueError(f"readers are {', '.join(READERS)}")
        elif name in choices:
            if value not in choices[name]:
                raise ValueError(f"{name} is {' or '.join(choices[name])}")
        else:
            try:
                value = kinds[name](value)
            except ValueError:
                raise ValueError(f"{name} needs a number") from None
            low, high = {"width": (40, 2000), "quiet_zone": (0, 4), "offset": (0, 0.4),
                         "shadow": (0, 90)}.get(name, (0, 1000))
            if not low <= value <= high:
                raise ValueError(f"{name} goes from {low} to {high}")
        changes[name] = value
    return replace(preset, **changes)
