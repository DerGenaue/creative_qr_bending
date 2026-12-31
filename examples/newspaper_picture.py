"""The picture on the front page: a strongman bends a QR code, printed with dots.

One unit is one point of the real code, y runs down from the top edge of the picture.
"""
import cv2
import numpy as np

from creative_qr_bending.picture import svg_to_picture

INK, PAPER, WHITE, RED = "#15120F", "#F8F6EF", "#FFFFFF", "#C4161C"
WIDTH, HEIGHT = 33, 30
RASTER = 20  # pixels per unit when the drawing is measured
EDGE = f'stroke="{INK}" stroke-width=".5" stroke-linejoin="round"'

# The bent code is only a drawing. It has too few points to be a real one, so no scanner reads it.
SMALL_CODE = """
#####.##..#####
#...#.###.#...#
#.#.#...#.#.#.#
#...#.##..#...#
#####..##.#####
......#........
...#.##.##.#..#
##.###.##.#.#..
..#.###...#...#
..#.#####..#.#.
#####..###..#.#
#...#.#..#.###.
#.#.#.#...##..#
#...#..##...#.#
#####....#.##..
""".split()
BEND = 1.32  # angle between the two ends of the code
CENTRE, OUTER, INNER = (16.5, 22.9), 20.75, 7.3  # the circle it is bent around

# The man's left half; the right one is its mirror image.
ARM = ("M11.4 23.4Q11.2 21.1 8.8 21Q7.6 19.2 9.2 16.3L5.9 15.4Q2.1 18.2 1.9 21.9"
       "Q2.6 24.9 4.8 26.7Q7.3 28.4 10.7 28.6Z")
MUSCLES = "M8.3 20.5Q7.5 20.8 5.8 22.8M6 17.9Q5.5 19.3 6.3 21M11 24.3Q10.1 24 10.1 26.9"
FIST = "M6.1 14.7Q5.7 12.2 6.7 11.3L10.7 10.9Q11.2 11.8 11.7 12.9L10.8 14.9Q9.8 17.4 7.1 16.9Z"
FINGERS = "M8.1 13H11M7.9 14H11M7.7 15H10.7"
CHEST = "M16.6 22.8H13.1L11.2 23.5Q9.4 26 10.1 28.3Q10.6 29.6 10.5 30H16.6Z"
SHIRT = "M16.6 28C14.2 28 13 26.2 13.2 23.1L10.9 23.3Q11.2 26.8 9.6 28.6Q10.6 29.2 10.2 30H16.6Z"
HEAD = "M16.6 16.6Q13.8 16.6 13.8 19.1V20.9Q14.1 23.9 16.6 23.9Z"
EAR = "M13.7 19.3Q12.4 19.1 12.9 20.2T13.8 21.1Z"
BROW = "M14 18.1L16.1 19.1L15.8 19.4L13.9 18.6Z"
EYE = "M14.5 19.8H15.6V20.2H14.5Z"
MOUSTACHE = "M16.6 20.8Q15.2 20.3 14.7 21.4Q13.4 21.4 12.9 20.6Q12.8 23 14.9 22.6Q16.1 22.9 16.6 21.9Z"


def path(d, fill=INK, extra=""):
    return f'<path d="{d}" fill="{fill}" {extra}/>'


def polygon(points):
    return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in points) + "Z"


def both_sides(half):
    return half + f'<g transform="matrix(-1 0 0 1 {WIDTH} 0)">{half}</g>'


def bend(x, y):
    """Where a place on the flat code ends up; x and y run from 0 to 1."""
    angle, radius = BEND * (x - 0.5), OUTER + (INNER - OUTER) * y
    return CENTRE[0] + radius * np.sin(angle), CENTRE[1] - radius * np.cos(angle)


def bent_box(left, top, right, bottom):
    """A rectangle of the flat code after bending, as path data."""
    across = np.linspace(left, right, 2 + int(20 * (right - left)))
    return polygon([bend(x, top) for x in across] + [bend(x, bottom) for x in across[::-1]])


def bent_code():
    n = len(SMALL_CODE)
    points = "".join(bent_box(column / n, row / n, (column + 1) / n, (row + 1) / n)
                     for row, line in enumerate(SMALL_CODE)
                     for column, point in enumerate(line) if point == "#")
    return path(bent_box(-0.06, -0.06, 1.06, 1.06), WHITE, EDGE) + path(points)


def rays():
    """Beams of light behind the man."""
    beams = ""
    for angle in np.arange(24) * np.pi / 12 + 0.065:
        ends = [(CENTRE[0] + 40 * np.sin(a), CENTRE[1] - 40 * np.cos(a)) for a in (angle, angle + 0.13)]
        beams += polygon([CENTRE] + ends)
    return path(beams)


def halftone(shape, radius, fill):
    """Fill a black shape with printing dots.

    The dots sit between the middles of the real code's points, and they stay small enough to
    leave each point as light or dark as it should be.
    """
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}">{shape}</svg>'
    inside = (svg_to_picture(svg, WIDTH * RASTER).min(axis=2) < 128).astype(np.uint8)
    room = cv2.distanceTransform(inside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) / RASTER
    dots = ""
    for i in range(1, 2 * WIDTH):
        for j in range(1, 2 * HEIGHT):
            if (i + j) % 2 and room[j * RASTER // 2, i * RASTER // 2] > radius:
                dots += (f"M{i / 2 - radius:g} {j / 2:g}a{radius} {radius} 0 1 0 {2 * radius:g} 0"
                         f"a{radius} {radius} 0 1 0 {-2 * radius:g} 0Z")
    return path(dots, fill)


def man():
    lines = f'stroke="{INK}" stroke-width=".35" stroke-linecap="round"'
    body = path(ARM, WHITE, EDGE) + path(CHEST, WHITE) + path(MUSCLES, "none", lines) + path(SHIRT, RED)
    head = path(EAR, WHITE, EDGE) + path(HEAD, WHITE, EDGE)
    face = path(HEAD, WHITE) + path(BROW) + path(EYE) + path(MOUSTACHE)
    fist = path(FIST, WHITE, EDGE) + path(FINGERS, "none", lines)
    return both_sides(body) + both_sides(head) + both_sides(face) + bent_code() + both_sides(fist)


def picture():
    """The whole picture as SVG."""
    strongman = man()
    free_rays = rays() + strongman.replace(INK, WHITE).replace(RED, WHITE)
    frame = f'<rect width="{WIDTH}" height="{HEIGHT}" fill='
    return f'{frame}"{INK}"/>' + halftone(free_rays, 0.17, WHITE) + strongman
