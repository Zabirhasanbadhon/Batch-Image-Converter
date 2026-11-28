"""Per-format Pillow encoder parameters (the 'compression' part of the pipeline)."""
from __future__ import annotations

from typing import Any

from core.options import JobOptions


def build_save_kwargs(fmt: str, opts: JobOptions) -> dict[str, Any]:
    """Return the keyword arguments passed to ``Image.save`` for ``fmt``."""
    if fmt == "JPEG":
        return {
            "quality": opts.jpeg_quality,
            "optimize": opts.jpeg_optimize,
            "progressive": opts.jpeg_progressive,
        }
    if fmt == "PNG":
        return {"optimize": opts.png_optimize, "compress_level": opts.png_compress_level}
    if fmt == "WEBP":
        kwargs: dict[str, Any] = {"lossless": opts.webp_lossless, "method": 4}
        # In lossless mode "quality" means compression effort, so use the maximum.
        kwargs["quality"] = 100 if opts.webp_lossless else opts.webp_quality
        return kwargs
    if fmt == "TIFF":
        return {"compression": "tiff_lzw"}
    if fmt == "GIF":
        return {"optimize": True}
    return {}                                # BMP, ICO


def describe(fmt: str, opts: JobOptions) -> str:
    """Human-readable summary of the compression settings (used in reports)."""
    if fmt == "JPEG":
        extras = [x for x, on in (("optimized", opts.jpeg_optimize), ("progressive", opts.jpeg_progressive)) if on]
        return f"JPEG quality {opts.jpeg_quality}" + (f" ({', '.join(extras)})" if extras else "")
    if fmt == "WEBP":
        return "WebP lossless" if opts.webp_lossless else f"WebP quality {opts.webp_quality}"
    if fmt == "PNG":
        return f"PNG level {opts.png_compress_level}" + (" (optimized)" if opts.png_optimize else "")
    return fmt
