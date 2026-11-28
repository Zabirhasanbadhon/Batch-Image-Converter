"""Pure resizing logic (no GUI code)."""
from __future__ import annotations

from PIL import Image

from core.options import JobOptions

RESAMPLE_MAP = {
    "LANCZOS": Image.Resampling.LANCZOS,
    "BICUBIC": Image.Resampling.BICUBIC,
    "BILINEAR": Image.Resampling.BILINEAR,
    "NEAREST": Image.Resampling.NEAREST,
}


def compute_size(width: int, height: int, opts: JobOptions) -> tuple[int, int]:
    """Return the output size for an image of ``width`` x ``height``."""
    mode = opts.resize_mode
    if mode == "none" or width < 1 or height < 1:
        return width, height

    if mode == "percentage":
        factor = opts.percent / 100
        return max(1, round(width * factor)), max(1, round(height * factor))

    tw, th = opts.width, opts.height
    if mode == "exact":
        return max(1, tw), max(1, th)

    if mode == "fit":                       # shrink only, never enlarge
        scales = [1.0]
        if tw > 0:
            scales.append(tw / width)
        if th > 0:
            scales.append(th / height)
        scale = min(scales)
        return max(1, round(width * scale)), max(1, round(height * scale))

    # mode == "custom"
    if opts.keep_aspect:
        if tw > 0 and th > 0:
            scale = min(tw / width, th / height)   # fit inside the box (may enlarge)
        elif tw > 0:
            scale = tw / width
        else:
            scale = th / height
        return max(1, round(width * scale)), max(1, round(height * scale))
    return (tw or width), (th or height)


def resize_image(img: Image.Image, opts: JobOptions) -> Image.Image:
    """Resize ``img`` according to the options (returns ``img`` itself if unchanged)."""
    new_size = compute_size(img.width, img.height, opts)
    if new_size == img.size:
        return img
    return img.resize(new_size, RESAMPLE_MAP.get(opts.resample, Image.Resampling.LANCZOS))
