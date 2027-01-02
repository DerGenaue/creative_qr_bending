"""The general questions about a scanner, without any of our pictures: for every version that Apple provides.
Limits of plain codes (decoder.py, freedoms.py) and the rule by which a point is read (rule.py); here only what they leave open."""
import decoder  # noqa: F401, their experiments
import freedoms  # noqa: F401
from lab import experiment
from rule import moved


def width_of_blur(px):
    @experiment(order=3.5, most=260, name=f"blur {px}")
    def run(lab):
        """Is the soft average around the middle of a point always as wide in points, or in pixels?"""
        cuts = [round(-1.5 + i / 4, 3) for i in range(13)]
        yield from moved(lab, "blur", f"{px} px per point: a strip 1/4 point wide is 70 brighter. By how much may the point be darker? Minus = it counts",
                         {a: {"px": px, "strip": ["across", a, b, 70]} for a, b in zip(cuts, cuts[1:])}, {"px": px})
    return run


for size in (4, 8, 12, 20):
    width_of_blur(size)
