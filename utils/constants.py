"""Application-wide constants, paths and the colour theme."""
from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "ZaBir Batch Image Converter"
APP_VERSION = "1.0.0"
DEVELOPER = "ZaBir"
APP_DESCRIPTION = (
    "A modern and powerful batch image processing utility designed to make "
    "image conversion, resizing, compression, and file management simple and efficient."
)

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"
SETTINGS_FILE = DATA_DIR / "settings.json"
PRESETS_FILE = DATA_DIR / "presets.json"
LOG_FILE = DATA_DIR / "app.log"

IS_WINDOWS = sys.platform == "win32"

# --------------------------------------------------------------------------- #
# Window
# --------------------------------------------------------------------------- #
DEFAULT_WIDTH, DEFAULT_HEIGHT = 1400, 900
MIN_WIDTH, MIN_HEIGHT = 1050, 700
FONT = "Segoe UI"
ICON_FONT = "Segoe UI Symbol"

# --------------------------------------------------------------------------- #
# Image formats
# --------------------------------------------------------------------------- #
OUTPUT_FORMATS = ["PNG", "JPEG", "WEBP", "BMP", "TIFF", "GIF", "ICO"]
FORMAT_EXT = {
    "PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "BMP": ".bmp",
    "TIFF": ".tiff", "GIF": ".gif", "ICO": ".ico",
}
FORMAT_LABELS = {
    "ORIGINAL": "Same as original",
    "PNG": "PNG  (lossless, transparency)",
    "JPEG": "JPEG  (small, no transparency)",
    "WEBP": "WebP  (modern, small)",
    "BMP": "BMP  (uncompressed)",
    "TIFF": "TIFF  (lossless, archival)",
    "GIF": "GIF  (256 colours, animation)",
    "ICO": "ICO  (Windows icon)",
}
# Pillow format names that map onto one of our output formats.
FORMAT_ALIASES = {"MPO": "JPEG", "JPG": "JPEG", "DIB": "BMP", "TIF": "TIFF"}
ANIMATION_FORMATS = {"GIF", "WEBP", "PNG"}   # outputs that can store animation

RESIZE_MODES = [
    ("none", "Do not resize"),
    ("percentage", "Percentage scaling"),
    ("custom", "Custom width / height"),
    ("fit", "Fit within maximum dimensions"),
    ("exact", "Exact dimensions (may stretch)"),
]
RESIZE_PRESETS = [
    ("1920 × 1080", 1920, 1080), ("1280 × 720", 1280, 720),
    ("1080 × 1080", 1080, 1080), ("1080 × 1350", 1080, 1350),
    ("800 × 600", 800, 600), ("640 × 480", 640, 480),
]
RESAMPLE_NAMES = ["LANCZOS", "BICUBIC", "BILINEAR", "NEAREST"]
CONFLICT_POLICIES = [("unique", "Unique name"), ("overwrite", "Overwrite"), ("skip", "Skip existing")]
CASE_MODES = [("keep", "Keep"), ("lower", "lowercase"), ("upper", "UPPERCASE")]
THEME_NAMES = ["Dark", "Midnight", "Light"]

# Sidebar pages: (key, label, icon)
NAV_ITEMS = [
    ("dashboard", "Dashboard", "▦"),
    ("converter", "Image Converter", "⇄"),
    ("resizer", "Batch Resizer", "↔"),
    ("compressor", "Image Compressor", "⇊"),
    ("renamer", "Batch Renamer", "✎"),
    ("preview", "Image Preview", "◐"),
    ("presets", "Presets", "★"),
    ("settings", "Settings", "⚙"),
    ("about", "About", "ℹ"),
]

# --------------------------------------------------------------------------- #
# Colour themes
# --------------------------------------------------------------------------- #
THEMES = {
    "Dark": dict(
        BG="#101827", SIDEBAR="#141F30", CARD="#1B293D", SECONDARY="#223249",
        ACCENT="#5B9BFF", ACCENT2="#8B7CFF", TEXT="#FFFFFF", TEXT2="#AAB8CC",
        SUCCESS="#36C98F", WARNING="#F5B942", ERROR="#FF626D", BORDER="#304158",
        HOVER="#2A3D58", ACCENT_HOVER="#7AB0FF",
    ),
    "Midnight": dict(
        BG="#0A0E17", SIDEBAR="#0E1420", CARD="#141C2B", SECONDARY="#1B2538",
        ACCENT="#6AA5FF", ACCENT2="#9A8CFF", TEXT="#FFFFFF", TEXT2="#9AA9BF",
        SUCCESS="#36C98F", WARNING="#F5B942", ERROR="#FF626D", BORDER="#26334A",
        HOVER="#222E45", ACCENT_HOVER="#88B8FF",
    ),
    "Light": dict(
        BG="#F1F5FB", SIDEBAR="#FFFFFF", CARD="#FFFFFF", SECONDARY="#E7EDF6",
        ACCENT="#2F7BF5", ACCENT2="#7B68EE", TEXT="#111827", TEXT2="#5A6B82",
        SUCCESS="#1FA971", WARNING="#D9930D", ERROR="#E0434F", BORDER="#D3DCE9",
        HOVER="#DCE5F2", ACCENT_HOVER="#5A9AFF",
    ),
}


class Colors:
    """Active palette. Call ``Colors.apply(name)`` once before building any widget."""
    BG = SIDEBAR = CARD = SECONDARY = ACCENT = ACCENT2 = TEXT = TEXT2 = ""
    SUCCESS = WARNING = ERROR = BORDER = HOVER = ACCENT_HOVER = ""
    name = "Dark"

    @classmethod
    def apply(cls, name: str) -> None:
        palette = THEMES.get(name, THEMES["Dark"])
        cls.name = name if name in THEMES else "Dark"
        for key, value in palette.items():
            setattr(cls, key, value)


Colors.apply("Dark")
