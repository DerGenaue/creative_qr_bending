"""The artworks as test cases, for every version that Apple provides: what stops a scanner, and what helps it."""
import detail  # noqa: F401, their experiments
import patches  # noqa: F401
import pictures
import sky  # noqa: F401
from lab import Ask, experiment


@experiment(order=.1, most=200)
def untouched(lab):
    """Every artwork as it is, from small to large."""
    sizes = (4, 6, 9, 12)
    jobs = [(n, px, k) for n in pictures.NAMES for px in sizes for k in (0, 1)]
    got = yield [Ask("art", {"name": n, "view": {"px": px}}, pictures.TEXT, jitter=10 * lab.seed + k) for n, px, k in jobs]
    lab.finding("untouched", f"artworks as they are, at {sizes} px per point, of 2 views read",
                {n: [sum(bool(g.read) for (a, b, _), g in zip(jobs, got) if (a, b) == (n, px)) for px in sizes] for n in pictures.NAMES})
