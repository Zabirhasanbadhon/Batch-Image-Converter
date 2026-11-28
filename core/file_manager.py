"""File discovery, image probing and output-path planning."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from PIL import Image

from core.options import JobOptions
from core.renamer import build_stem
from utils.constants import FORMAT_ALIASES, FORMAT_EXT, OUTPUT_DIR, OUTPUT_FORMATS
from utils.helpers import path_key

_EXT_CACHE: Optional[set[str]] = None


def supported_input_extensions() -> set[str]:
    """All extensions Pillow can *read* (PNG, JPG, BMP, GIF, TIFF, WebP, ICO, ...)."""
    global _EXT_CACHE
    if _EXT_CACHE is None:
        Image.init()
        _EXT_CACHE = {ext.lower() for ext, fmt in Image.registered_extensions().items() if fmt in Image.OPEN}
    return _EXT_CACHE


def normalize_format(name: str) -> str:
    name = (name or "").upper()
    return FORMAT_ALIASES.get(name, name)


# --------------------------------------------------------------------------- #
# Image items
# --------------------------------------------------------------------------- #
@dataclass
class ImageItem:
    """One image in the work list plus the outcome of the last run."""
    path: Path
    format: str
    width: int
    height: int
    size: int
    mode: str = "RGB"
    frames: int = 1
    status: str = "pending"          # pending | success | failed | skipped
    message: str = ""
    output_path: Optional[Path] = None
    out_size: int = 0
    out_dims: tuple[int, int] = (0, 0)
    notes: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return path_key(self.path)

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def animated(self) -> bool:
        return self.frames > 1


def probe_image(path: Path) -> ImageItem:
    """Read only the header of an image (fast) and describe it. Raises on bad files."""
    path = Path(path)
    size = path.stat().st_size
    with Image.open(path) as im:
        fmt = normalize_format(im.format or path.suffix.lstrip("."))
        return ImageItem(path=path, format=fmt, width=im.width, height=im.height, size=size,
                         mode=im.mode, frames=getattr(im, "n_frames", 1))


def collect_files(paths: Iterable[Path], recursive: bool = True) -> list[Path]:
    """Expand files and folders into a flat, de-duplicated list of candidate image files."""
    exts = supported_input_extensions()
    found: list[Path] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        k = path_key(p)
        if k not in seen:
            seen.add(k)
            found.append(p)

    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            walker = os.walk(p) if recursive else [(str(p), [], [f.name for f in p.iterdir() if f.is_file()])]
            for root, dirs, files in walker:
                dirs.sort()
                for name in sorted(files):
                    if Path(name).suffix.lower() in exts:
                        add(Path(root) / name)
        elif p.is_file():
            add(p)                       # explicitly chosen files are always attempted
    return found


# --------------------------------------------------------------------------- #
# Output planning
# --------------------------------------------------------------------------- #
@dataclass
class PlannedTask:
    item: ImageItem
    dest: Path
    fmt: str
    skip: bool = False
    note: str = ""


def resolve_format(item: ImageItem, opts: JobOptions) -> str:
    """Output format for one image ('Same as original' falls back to PNG if unwritable)."""
    if opts.output_format != "ORIGINAL":
        return opts.output_format
    fmt = normalize_format(item.format)
    return fmt if fmt in OUTPUT_FORMATS else "PNG"


def resolve_output_dir(item: ImageItem, opts: JobOptions) -> Path:
    if opts.save_in_original:
        return item.path.parent
    return Path(opts.output_dir) if opts.output_dir.strip() else OUTPUT_DIR


def _unique(dest: Path, taken: set[str]) -> Path:
    n = 1
    while True:
        candidate = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
        if path_key(candidate) not in taken and not candidate.exists():
            return candidate
        n += 1


def build_plan(items: list[ImageItem], opts: JobOptions, mode: str = "convert") -> list[PlannedTask]:
    """Decide the destination of every image *before* any work starts.

    ``mode`` is ``convert`` (re-encode), ``rename_copy`` or ``rename_move``.
    Guarantees: no two tasks share a destination, and original files are never
    overwritten (a clashing name always gets a ' (n)' suffix instead).
    """
    sources = {it.key for it in items}
    claimed: set[str] = set()
    plan: list[PlannedTask] = []

    for index, item in enumerate(items):
        if mode == "convert":
            fmt = resolve_format(item, opts)
            ext = FORMAT_EXT[fmt]
        else:
            fmt = item.format
            ext = item.path.suffix
        stem = build_stem(item.path.stem, index, opts)
        dest = resolve_output_dir(item, opts) / f"{stem}{ext}"
        key = path_key(dest)
        note = ""
        skip = False

        if mode != "convert" and key == item.key:
            skip, note = True, "Name unchanged"
        elif key in claimed or key in sources:
            if opts.conflict == "skip":
                skip, note = True, "Skipped - a file with this name already exists in the batch"
            else:
                dest = _unique(dest, claimed | sources)
                note = "Renamed to avoid overwriting an existing file"
        elif dest.exists():
            if opts.conflict == "skip":
                skip, note = True, "Skipped - file already exists"
            elif opts.conflict == "unique":
                dest = _unique(dest, claimed | sources)
                note = "Renamed to avoid overwriting an existing file"
            else:
                note = "Existing file will be overwritten"
        claimed.add(path_key(dest))
        plan.append(PlannedTask(item=item, dest=dest, fmt=fmt, skip=skip, note=note))
    return plan
