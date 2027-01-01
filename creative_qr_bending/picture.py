"""Loading and drawing pictures. Pictures are OpenCV arrays (blue, green, red; 8 bit)."""
import cv2
import numpy as np


def svg_to_picture(svg, width):
    """Render SVG text on white."""
    try:
        import cairosvg
    except OSError:
        raise SystemExit("SVG files need the Cairo library, see https://www.cairographics.org")
    data = cairosvg.svg2png(bytestring=svg.encode(), output_width=width, background_color="white")
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def load_picture(path):
    """Any still picture or SVG; transparent parts become white."""
    path = str(path)
    if path.lower().endswith(".svg"):
        with open(path, encoding="utf-8") as file:
            return svg_to_picture(file.read(), 1400)
    picture = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if picture is None:
        raise SystemExit(f"cannot open {path}")
    if picture.dtype != np.uint8:
        picture = (picture / 256).astype(np.uint8)
    if picture.ndim == 2:
        return cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)
    if picture.shape[2] == 4:
        opacity = picture[..., 3:] / 255
        picture = (picture[..., :3] * opacity + 255 * (1 - opacity)).astype(np.uint8)
    return picture


def save_picture(path, picture):
    """Write a picture file, and stop with a clear message if that doesn't work."""
    try:
        saved = cv2.imwrite(str(path), picture)
    except cv2.error:
        raise SystemExit(f"cannot save {path}: the name must end in .png, .jpg or similar")
    if not saved:
        raise SystemExit(f"cannot save {path}: does the folder exist?")


def on_square(picture):
    """The whole picture in the middle of a white square."""
    height, width = picture.shape[:2]
    side = max(height, width)
    top, left = (side - height) // 2, (side - width) // 2
    return cv2.copyMakeBorder(picture, top, side - height - top, left, side - width - left,
                              cv2.BORDER_CONSTANT, value=(255, 255, 255))


def load_frames(path, count):
    """`count` evenly spaced frames of a GIF or video, or the one still picture."""
    kind = str(path).lower().rsplit(".", 1)[-1]
    if kind == "gif":
        from PIL import Image
        with Image.open(path) as animation:
            total, frames = animation.n_frames, []
            for i in sorted({i * total // count for i in range(count)}):
                animation.seek(i)
                frames.append(cv2.cvtColor(np.array(animation.convert("RGB")), cv2.COLOR_RGB2BGR))
        return frames
    if kind in ("mp4", "webm", "mov"):
        video = cv2.VideoCapture(str(path))
        total, frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT)), []
        for i in range(count):
            video.set(cv2.CAP_PROP_POS_FRAMES, i * total // count)
            good, frame = video.read()
            if good:
                frames.append(frame)
        if not frames:
            raise SystemExit(f"cannot read any frame of {path}")
        return frames
    return [load_picture(path)]


def draw_plain(matrix, scale=8, border=4):
    """The code as plain black and white squares."""
    points = np.where(np.pad(np.asarray(matrix, bool), border), 0, 255).astype(np.uint8)
    return cv2.cvtColor(points.repeat(scale, 0).repeat(scale, 1), cv2.COLOR_GRAY2BGR)
