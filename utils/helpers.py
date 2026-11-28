"""Small, dependency-free helpers used across the application."""
from __future__ import annotations

import errno
import os
import re
import struct
import subprocess
import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Generic, Optional, TypeVar

from PIL import Image, ImageDraw, ImageOps

K = TypeVar("K")
V = TypeVar("V")

# Pillow's default bomb limit (~89 MP) is a bit low for modern cameras/scans.
Image.MAX_IMAGE_PIXELS = 250_000_000


class ProcessingError(Exception):
    """An error whose message is already written for end users."""


# --------------------------------------------------------------------------- #
# Formatting
# --------------------------------------------------------------------------- #
def format_size(num_bytes: float) -> str:
    """1536 -> '1.5 KB'."""
    num = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024 or unit == "TB":
            return f"{int(num)} B" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


def format_dims(width: int, height: int) -> str:
    return f"{width} × {height}"


def now_str(fmt: str = "%H:%M:%S") -> str:
    return datetime.now().strftime(fmt)


def truncate(text: str, limit: int = 28) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def percent_change(original: float, new: float) -> float:
    """Reduction in percent (positive = smaller)."""
    return 0.0 if original <= 0 else (1 - new / original) * 100


# --------------------------------------------------------------------------- #
# File names
# --------------------------------------------------------------------------- #
_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


def safe_filename(stem: str) -> str:
    """Make *stem* safe on Windows/macOS/Linux."""
    stem = _INVALID_CHARS.sub("_", stem).strip().rstrip(".")
    if not stem:
        stem = "image"
    if stem.upper() in _RESERVED:
        stem = f"_{stem}"
    return stem[:200]


def path_key(path: Path) -> str:
    """Case-normalised key used to compare paths on any OS."""
    return os.path.normcase(os.path.abspath(str(path)))


def open_in_file_manager(path: Path) -> None:
    """Open a folder in Explorer / Finder / the default Linux file manager."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


# --------------------------------------------------------------------------- #
# Error translation
# --------------------------------------------------------------------------- #
def friendly_error(exc: BaseException) -> str:
    """Turn an exception into a short sentence a non-programmer can act on."""
    if isinstance(exc, ProcessingError):
        return str(exc)
    if isinstance(exc, FileNotFoundError):
        return "File not found - it may have been moved, renamed or deleted."
    if isinstance(exc, PermissionError):
        return "Permission denied - the file or folder is read-only or in use by another program."
    if isinstance(exc, Image.UnidentifiedImageError):
        return "Unsupported or unrecognised image format (the file may not be a real image)."
    if isinstance(exc, Image.DecompressionBombError):
        return "The image has too many pixels to process safely."
    if isinstance(exc, MemoryError):
        return "Not enough memory to process this image."
    if isinstance(exc, OSError):
        if exc.errno == errno.ENOSPC:
            return "Not enough free disk space in the output location."
        if exc.errno == errno.ENAMETOOLONG:
            return "The output file name or path is too long."
        text = str(exc).lower()
        if "truncated" in text or "broken data stream" in text or "decoder" in text:
            return "The image file is corrupted or incomplete."
        if "cannot write mode" in text:
            return "This image's colour mode cannot be saved in the selected format."
        if "cannot identify" in text:
            return "Unsupported or unrecognised image format."
        if exc.errno in (errno.EINVAL, errno.ENOENT) and exc.filename:
            return "Invalid output path or file name."
        return f"File error: {exc}"
    if isinstance(exc, ValueError):
        return f"Invalid value: {exc}"
    if isinstance(exc, (KeyError, SyntaxError, struct.error)):
        return "The image data is damaged or uses an unsupported feature."
    return f"{type(exc).__name__}: {exc}"


# --------------------------------------------------------------------------- #
# Thumbnails (pure Pillow - safe to call from worker threads)
# --------------------------------------------------------------------------- #
def make_thumbnail(path: Path, size: int, radius: int, bg: Optional[str] = None) -> Image.Image:
    """Return a square, rounded-corner thumbnail as an RGBA image."""
    with Image.open(path) as im:
        if im.format == "JPEG":
            im.draft("RGB", (size * 2, size * 2))     # fast JPEG down-scaling
        im.seek(0)
        im = ImageOps.exif_transpose(im)
        im.thumbnail((size * 2, size * 2))
        if im.mode not in ("RGB", "RGBA", "L", "LA"):
            im = im.convert("RGBA" if "transparency" in im.info or "A" in im.mode else "RGB")
        im = im.convert("RGBA")
    fitted = ImageOps.contain(im, (size, size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), bg or "#00000000")
    canvas.alpha_composite(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius * 4, fill=255)
    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    canvas.putalpha(Image.composite(canvas.getchannel("A"), Image.new("L", (size, size), 0), mask))
    return canvas


class LRUCache(Generic[K, V]):
    """Tiny bounded cache so thumbnails never grow without limit."""

    def __init__(self, capacity: int = 600) -> None:
        self.capacity = capacity
        self._data: "OrderedDict[K, V]" = OrderedDict()

    def get(self, key: K) -> Optional[V]:
        if key in self._data:
            self._data.move_to_end(key)
            return self._data[key]
        return None

    def put(self, key: K, value: V) -> None:
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def discard(self, key: K) -> None:
        self._data.pop(key, None)

    def clear(self) -> None:
        self._data.clear()
