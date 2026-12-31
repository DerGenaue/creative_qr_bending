"""Loading and drawing pictures. Pictures are OpenCV arrays (blue, green, red; 8 bit)."""
import cv2
import numpy as np


def svg_to_picture(svg, width):
    """Render SVG text on white."""
    import cairosvg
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
