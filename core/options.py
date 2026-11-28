"""Single options object shared by every page, preset and the processing engine."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields
from typing import Any

from utils.constants import (CASE_MODES, CONFLICT_POLICIES, OUTPUT_FORMATS,
                             RESAMPLE_NAMES, RESIZE_MODES)

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_DIMENSION = 30000


@dataclass
class JobOptions:
    """Everything the engine needs to know to process a batch."""

    # --- format & compression ------------------------------------------------
    output_format: str = "JPEG"          # one of OUTPUT_FORMATS or "ORIGINAL"
    jpeg_quality: int = 85
    jpeg_optimize: bool = True
    jpeg_progressive: bool = False
    webp_quality: int = 80
    webp_lossless: bool = False
    png_optimize: bool = True
    png_compress_level: int = 6
    bg_color: str = "#FFFFFF"            # used when flattening transparency

    # --- resizing -------------------------------------------------------------
    resize_mode: str = "none"            # none | percentage | custom | fit | exact
    width: int = 1920
    height: int = 1080
    percent: int = 50
    keep_aspect: bool = True
    resample: str = "LANCZOS"

    # --- naming ---------------------------------------------------------------
    prefix: str = ""
    suffix: str = ""
    use_numbering: bool = False
    keep_original_name: bool = False     # numbering appended to the original name
    start_number: int = 1
    digits: int = 3
    find_text: str = ""
    replace_text: str = ""
    remove_spaces: bool = False
    case_mode: str = "keep"              # keep | lower | upper

    # --- output ---------------------------------------------------------------
    output_dir: str = ""
    save_in_original: bool = False
    conflict: str = "unique"             # unique | overwrite | skip
    workers: int = 4

    # ------------------------------------------------------------------ helpers
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "JobOptions":
        """Build options from a dict, ignoring unknown keys and bad types."""
        base = cls()
        for f in fields(cls):
            if not data or f.name not in data:
                continue
            default = getattr(base, f.name)
            value = data[f.name]
            try:
                if isinstance(default, bool):
                    value = bool(value)
                elif isinstance(default, int):
                    value = int(value)
                else:
                    value = str(value)
            except (TypeError, ValueError):
                continue
            setattr(base, f.name, value)
        return base

    def validate(self) -> None:
        """Raise ``ValueError`` with a user-friendly message if anything is invalid."""
        if self.output_format != "ORIGINAL" and self.output_format not in OUTPUT_FORMATS:
            raise ValueError(f"Unknown output format '{self.output_format}'.")
        if not 1 <= self.jpeg_quality <= 100:
            raise ValueError("JPEG quality must be between 1 and 100.")
        if not 1 <= self.webp_quality <= 100:
            raise ValueError("WebP quality must be between 1 and 100.")
        if not 0 <= self.png_compress_level <= 9:
            raise ValueError("PNG compression level must be between 0 and 9.")
        if not _HEX_RE.match(self.bg_color):
            raise ValueError("Background colour must look like #RRGGBB.")
        if self.resize_mode not in dict(RESIZE_MODES):
            raise ValueError(f"Unknown resize mode '{self.resize_mode}'.")
        if self.resample not in RESAMPLE_NAMES:
            raise ValueError(f"Unknown resampling filter '{self.resample}'.")
        if self.resize_mode == "percentage" and not 1 <= self.percent <= 1000:
            raise ValueError("Scale percentage must be between 1 and 1000.")
        if self.resize_mode in ("custom", "fit", "exact"):
            for label, value in (("width", self.width), ("height", self.height)):
                if value < 0 or value > MAX_DIMENSION:
                    raise ValueError(f"Invalid {label}: use a value between 1 and {MAX_DIMENSION}.")
            if self.resize_mode == "exact" and (self.width < 1 or self.height < 1):
                raise ValueError("Exact resizing needs both a width and a height.")
            if self.width < 1 and self.height < 1:
                raise ValueError("Enter a width, a height, or both.")
            if self.resize_mode == "custom" and not self.keep_aspect and (self.width < 1 or self.height < 1):
                raise ValueError("Without 'Maintain aspect ratio' both width and height are required.")
        if self.case_mode not in dict(CASE_MODES):
            raise ValueError("Unknown filename case option.")
        if self.use_numbering:
            if not 1 <= self.digits <= 10:
                raise ValueError("Number of digits must be between 1 and 10.")
            if self.start_number < 0:
                raise ValueError("Starting number cannot be negative.")
        if self.conflict not in dict(CONFLICT_POLICIES):
            raise ValueError("Unknown file-conflict policy.")
        if not 1 <= self.workers <= 16:
            raise ValueError("Worker threads must be between 1 and 16.")


# Fields stored inside presets (everything except where the files are written).
PRESET_FIELDS = tuple(
    f.name for f in fields(JobOptions)
    if f.name not in ("output_dir", "save_in_original", "conflict", "workers")
)
