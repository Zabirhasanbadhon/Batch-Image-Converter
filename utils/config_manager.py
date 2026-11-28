"""JSON persistence for application settings and conversion presets."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from core.options import PRESET_FIELDS, JobOptions
from utils.constants import DATA_DIR, IS_WINDOWS, PRESETS_FILE, SETTINGS_FILE

log = logging.getLogger(__name__)


def read_json(path: Path, fallback: Any) -> Any:
    """Read JSON; on a missing or corrupted file return ``fallback`` (and back up bad files)."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return fallback
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        log.warning("Could not read %s (%s) - using defaults", path, exc)
        try:
            path.replace(path.with_suffix(path.suffix + ".bak"))
        except OSError:
            pass
        return fallback


def write_json(path: Path, data: Any) -> None:
    """Atomic write so a crash can never leave a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "Dark",
    "custom_titlebar": IS_WINDOWS,
    "confirm_before_convert": True,
    "notify_on_complete": True,
    "play_sound": False,
    "auto_save_settings": True,
    "include_subfolders": True,
    "window": {"width": 1400, "height": 900},
    "defaults": JobOptions().to_dict(),
    "last_options": {},
}


class ConfigManager:
    """Loads/saves ``data/settings.json``."""

    def __init__(self, path: Path = SETTINGS_FILE) -> None:
        self.path = path
        self.data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        stored = read_json(self.path, {})
        merged = json.loads(json.dumps(DEFAULT_SETTINGS))          # deep copy
        if isinstance(stored, dict):
            for key, value in stored.items():
                if isinstance(value, dict) and isinstance(merged.get(key), dict):
                    merged[key].update(value)
                else:
                    merged[key] = value
        self.data = merged

    def save(self) -> bool:
        try:
            write_json(self.path, self.data)
            return True
        except OSError as exc:
            log.error("Could not save settings: %s", exc)
            return False

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def startup_options(self) -> JobOptions:
        """Defaults, overlaid with the last-used options when auto-save is on."""
        merged = dict(self.data.get("defaults", {}))
        if self.data.get("auto_save_settings") and self.data.get("last_options"):
            merged.update(self.data["last_options"])
        return JobOptions.from_dict(merged)


# --------------------------------------------------------------------------- #
# Presets
# --------------------------------------------------------------------------- #
def _preset(**kwargs: Any) -> dict[str, Any]:
    """Build a preset dict: defaults overlaid with ``kwargs``, limited to preset fields."""
    full = JobOptions.from_dict(kwargs).to_dict()
    return {k: v for k, v in full.items() if k in PRESET_FIELDS}


BUILTIN_PRESETS: dict[str, dict[str, Any]] = {
    "High Quality PNG": _preset(output_format="PNG", png_optimize=True, png_compress_level=9),
    "Web Optimized JPEG": _preset(output_format="JPEG", jpeg_quality=80, jpeg_optimize=True,
                                  jpeg_progressive=True, resize_mode="fit", width=1920, height=1920),
    "Small WebP": _preset(output_format="WEBP", webp_quality=70, resize_mode="fit", width=1600, height=1600),
    "Social Media Images": _preset(output_format="JPEG", jpeg_quality=90, resize_mode="exact",
                                   width=1080, height=1080, keep_aspect=False, prefix="social_"),
    "HD Images": _preset(output_format="JPEG", jpeg_quality=92, resize_mode="fit", width=1920, height=1080),
    "Compressed Images": _preset(output_format="JPEG", jpeg_quality=55, jpeg_optimize=True,
                                 jpeg_progressive=True, resize_mode="percentage", percent=70, suffix="_small"),
}


class PresetManager:
    """Loads/saves ``data/presets.json``. Built-in presets can be applied but not deleted."""

    def __init__(self, path: Path = PRESETS_FILE) -> None:
        self.path = path
        self.user: dict[str, dict[str, Any]] = {}
        self.load()

    # -- persistence ----------------------------------------------------------
    def load(self) -> None:
        stored = read_json(self.path, {})
        presets = stored.get("presets", {}) if isinstance(stored, dict) else {}
        self.user = {}
        for name, entry in presets.items():
            if name in BUILTIN_PRESETS or not isinstance(entry, dict):
                continue
            options = entry.get("options", entry)
            if isinstance(options, dict):
                self.user[str(name)] = {k: v for k, v in JobOptions.from_dict(options).to_dict().items()
                                        if k in PRESET_FIELDS}
        if not self.path.exists():
            self.save()                         # create the file with the built-ins listed

    def save(self) -> bool:
        payload = {"presets": {}}
        for name, opts in BUILTIN_PRESETS.items():
            payload["presets"][name] = {"builtin": True, "options": opts}
        for name, opts in self.user.items():
            payload["presets"][name] = {"builtin": False, "options": opts}
        try:
            write_json(self.path, payload)
            return True
        except OSError as exc:
            log.error("Could not save presets: %s", exc)
            return False

    # -- queries ----------------------------------------------------------------
    def names(self) -> list[str]:
        return list(BUILTIN_PRESETS) + sorted(self.user, key=str.lower)

    def is_builtin(self, name: str) -> bool:
        return name in BUILTIN_PRESETS

    def get(self, name: str) -> Optional[dict[str, Any]]:
        return BUILTIN_PRESETS.get(name) or self.user.get(name)

    # -- modification -----------------------------------------------------------
    def snapshot(self, opts: JobOptions) -> dict[str, Any]:
        return {k: v for k, v in opts.to_dict().items() if k in PRESET_FIELDS}

    def add(self, name: str, opts: JobOptions, overwrite: bool = False) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Preset name cannot be empty.")
        if name in BUILTIN_PRESETS:
            raise ValueError("That name belongs to a built-in preset. Choose another name.")
        if name in self.user and not overwrite:
            raise ValueError(f"A preset named '{name}' already exists.")
        self.user[name] = self.snapshot(opts)
        self.save()

    def rename(self, old: str, new: str) -> None:
        new = new.strip()
        if old in BUILTIN_PRESETS:
            raise ValueError("Built-in presets cannot be renamed. Save a copy instead.")
        if not new:
            raise ValueError("Preset name cannot be empty.")
        if new in self.user or new in BUILTIN_PRESETS:
            raise ValueError(f"A preset named '{new}' already exists.")
        self.user[new] = self.user.pop(old)
        self.save()

    def delete(self, name: str) -> None:
        if name in BUILTIN_PRESETS:
            raise ValueError("Built-in presets cannot be deleted.")
        self.user.pop(name, None)
        self.save()
