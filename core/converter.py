"""Colour-mode handling and format-specific preparation.

Every function here works on in-memory Pillow images and never touches the disk.
"""
from __future__ import annotations

from PIL import Image

from core.options import JobOptions

ALPHA_MODES = ("RGBA", "LA")


def has_alpha(img: Image.Image) -> bool:
    return img.mode in ALPHA_MODES


def normalize_mode(img: Image.Image) -> Image.Image:
    """Bring any Pillow mode to one of RGB / RGBA / L / LA so later steps are simple."""
    mode = img.mode
    if mode in ("RGB", "RGBA", "L", "LA"):
        return img
    if mode.startswith("I;16") or mode == "I":
        return img.point(lambda v: v * (1 / 256)).convert("L")
    if mode == "P":
        return img.convert("RGBA" if "transparency" in img.info else "RGB")
    if mode == "PA":
        return img.convert("RGBA")
    if mode == "1":
        return img.convert("L")
    if mode in ("RGBa", "La"):
        return img.convert("RGBA" if mode == "RGBa" else "LA")
    return img.convert("RGB")                # CMYK, YCbCr, LAB, HSV, F, ...


def flatten(img: Image.Image, color: str) -> Image.Image:
    """Composite a transparent image over a solid background colour."""
    rgba = img.convert("RGBA")
    background = Image.new("RGB", rgba.size, color)
    background.paste(rgba, (0, 0), rgba)
    return background


def prepare_for_format(img: Image.Image, fmt: str, opts: JobOptions) -> tuple[Image.Image, dict, list[str]]:
    """Convert ``img`` to a mode the encoder accepts.

    Returns ``(image, extra_save_kwargs, notes)``. ``notes`` are user-visible
    remarks (e.g. that transparency was replaced by a background colour).
    """
    notes: list[str] = []
    extra: dict = {}
    alpha = has_alpha(img)

    if fmt in ("JPEG", "BMP"):
        if alpha:
            img = flatten(img, opts.bg_color)
            notes.append(f"{fmt} has no transparency - background filled with {opts.bg_color}")
        elif img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
    elif fmt == "WEBP":
        img = img.convert("RGBA" if alpha else "RGB")
    elif fmt == "GIF":
        if alpha:
            img = img.convert("RGBA")
            notes.append("GIF supports only on/off transparency and 256 colours")
        elif img.mode == "L":
            pass
        else:
            img = img.convert("RGB")
    elif fmt == "ICO":
        img = img.convert("RGBA")
        longest = max(img.size)
        if longest > 256:
            img.thumbnail((256, 256), Image.Resampling.LANCZOS)
            notes.append("ICO is limited to 256 px - image was scaled down")
        if img.width != img.height:
            side = max(img.size)
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
            img = square
            notes.append("Image padded with transparency to a square icon")
        side = img.width
        sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256) if s <= side] or [(side, side)]
        extra["sizes"] = sizes
    # PNG and TIFF accept all four normalised modes unchanged.
    return img, extra, notes


def unify_frames(frames: list[Image.Image]) -> list[Image.Image]:
    """Give every animation frame the same mode (RGBA if any frame has alpha)."""
    if any(has_alpha(f) for f in frames):
        return [f.convert("RGBA") for f in frames]
    return [f.convert("RGB") for f in frames]
