"""Settings page."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox

from core.options import JobOptions
from ui.compressor_page import FORMAT_OPTIONS
from ui.widgets import (Card, Dropdown, Field, LabeledSlider, Page, RoundedButton, ScrollFrame, Segmented,
                        checkbox, field_label, label)
from utils.config_manager import DEFAULT_SETTINGS
from utils.constants import CONFLICT_POLICIES, DATA_DIR, IS_WINDOWS, RESIZE_MODES, THEME_NAMES, Colors
from utils.helpers import friendly_error, open_in_file_manager

BOOL_KEYS = ("custom_titlebar", "confirm_before_convert", "notify_on_complete", "play_sound",
             "auto_save_settings", "include_subfolders")
DEFAULT_KEYS = ("output_format", "output_dir", "jpeg_quality", "webp_quality", "resize_mode", "width", "height",
                "conflict", "workers")


class SettingsPage(Page):
    title = "Settings"
    subtitle = "Defaults and preferences are stored in data/settings.json"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        self.sv: dict[str, tk.Variable] = {"theme": tk.StringVar()}
        for k in BOOL_KEYS:
            self.sv[k] = tk.BooleanVar()
        for k in DEFAULT_KEYS:
            self.sv[k] = tk.StringVar()
        scroll = ScrollFrame(self.content, bg=Colors.BG)
        scroll.pack(fill="both", expand=True)
        host = scroll.inner

        def card(title: str) -> tk.Frame:
            c = Card(host, padding=18)
            c.pack(fill="x", padx=(0, 12), pady=(0, 12))
            label(c.body, title, 12, "bold", bg=Colors.CARD).pack(anchor="w", pady=(0, 8))
            return c.body

        sv = self.sv
        b = card("Appearance")
        field_label(b, "APPLICATION THEME  (applied after restart)").pack(anchor="w")
        Dropdown(b, sv["theme"], [(n, n) for n in THEME_NAMES], width=20).pack(anchor="w", pady=(4, 8))
        if IS_WINDOWS:
            checkbox(b, "Use custom title bar  (applied after restart)", sv["custom_titlebar"], bg=Colors.CARD).pack(anchor="w")

        b = card("Defaults for new sessions")
        field_label(b, "DEFAULT OUTPUT FORMAT").pack(anchor="w")
        Dropdown(b, sv["output_format"], FORMAT_OPTIONS, width=32).pack(anchor="w", pady=(4, 10))
        field_label(b, "DEFAULT OUTPUT FOLDER  (empty = app “output” folder)").pack(anchor="w")
        row = tk.Frame(b, bg=Colors.CARD)
        row.pack(fill="x", pady=(4, 10))
        Field(row, sv["output_dir"], width=44).pack(side="left")
        RoundedButton(row, "Browse…", self._browse, style="secondary", height=32).pack(side="left", padx=8)
        LabeledSlider(b, "Default JPEG quality", sv["jpeg_quality"], 1, 100).pack(fill="x", pady=4)
        LabeledSlider(b, "Default WebP quality", sv["webp_quality"], 1, 100).pack(fill="x", pady=4)
        field_label(b, "DEFAULT RESIZE").pack(anchor="w", pady=(10, 0))
        Dropdown(b, sv["resize_mode"], RESIZE_MODES, width=32).pack(anchor="w", pady=(4, 6))
        wrow = tk.Frame(b, bg=Colors.CARD)
        wrow.pack(anchor="w")
        Field(wrow, sv["width"], width=8, justify="center").pack(side="left")
        label(wrow, "  ×  ", 11, bg=Colors.CARD).pack(side="left")
        Field(wrow, sv["height"], width=8, justify="center").pack(side="left")
        field_label(b, "IF A FILE ALREADY EXISTS").pack(anchor="w", pady=(12, 4))
        Segmented(b, sv["conflict"], CONFLICT_POLICIES).pack(anchor="w")
        field_label(b, "WORKER THREADS (1-16)").pack(anchor="w", pady=(12, 0))
        Field(b, sv["workers"], width=6, justify="center").pack(anchor="w", pady=(4, 0))

        b = card("Behaviour & notifications")
        for text, key in (("Ask for confirmation before converting", "confirm_before_convert"),
                          ("Show the summary report when a batch finishes", "notify_on_complete"),
                          ("Play a sound when a batch finishes", "play_sound"),
                          ("Include subfolders when adding a folder", "include_subfolders"),
                          ("Automatically remember my last-used settings", "auto_save_settings")):
            checkbox(b, text, sv[key], bg=Colors.CARD).pack(anchor="w", pady=4)

        bar = tk.Frame(host, bg=Colors.BG)
        bar.pack(fill="x", pady=(0, 20))
        RoundedButton(bar, "Save settings", self.save, icon="✔").pack(side="left")
        RoundedButton(bar, "Reset to factory defaults", self.reset, style="secondary").pack(side="left", padx=8)
        RoundedButton(bar, "Open data folder", self._open_data, style="ghost").pack(side="left")
        self.load()

    def load(self) -> None:
        cfg = self.app.cfg
        self.sv["theme"].set(cfg.get("theme", "Dark"))
        for k in BOOL_KEYS:
            self.sv[k].set(bool(cfg.get(k, DEFAULT_SETTINGS[k])))
        defaults = cfg.get("defaults", {})
        for k in DEFAULT_KEYS:
            self.sv[k].set(str(defaults.get(k, JobOptions().to_dict()[k])))

    def reset(self) -> None:
        self.sv["theme"].set(DEFAULT_SETTINGS["theme"])
        for k in BOOL_KEYS:
            self.sv[k].set(DEFAULT_SETTINGS[k])
        for k in DEFAULT_KEYS:
            self.sv[k].set(str(DEFAULT_SETTINGS["defaults"][k]))
        self.app.set_status("Factory defaults loaded - press “Save settings” to keep them", "warn")

    def _browse(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="Default output folder")
        if folder:
            self.sv["output_dir"].set(folder)

    def _open_data(self) -> None:
        try:
            open_in_file_manager(DATA_DIR)
        except Exception as exc:                                     # noqa: BLE001
            messagebox.showerror("Cannot open folder", friendly_error(exc), parent=self)

    def save(self) -> None:
        cfg = self.app.cfg
        try:
            values: dict = {}
            for k in DEFAULT_KEYS:
                raw = str(self.sv[k].get()).strip()
                values[k] = raw if k in ("output_format", "output_dir", "resize_mode", "conflict") else int(float(raw or 0))
            candidate = {**JobOptions().to_dict(), **values}
            JobOptions.from_dict(candidate).validate()
        except ValueError as exc:
            messagebox.showerror("Invalid settings", f"Please check the numeric fields.\n\n{exc}", parent=self)
            return
        restart = (cfg.get("theme") != self.sv["theme"].get()
                   or (IS_WINDOWS and cfg.get("custom_titlebar") != self.sv["custom_titlebar"].get()))
        cfg.set("theme", self.sv["theme"].get())
        for k in BOOL_KEYS:
            cfg.set(k, bool(self.sv[k].get()))
        cfg.data["defaults"].update(values)
        self.app.apply_options(values)                              # use the new defaults right away
        if cfg.save():
            self.app.set_status("Settings saved", "success")
        else:
            messagebox.showerror("Could not save", "The settings file could not be written (is the folder read-only?).",
                                 parent=self)
        if restart:
            messagebox.showinfo("Restart required", "Restart the application to apply the theme / title-bar change.",
                                parent=self)
