"""Batch Resizer page."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.resizer import compute_size
from ui.compressor_page import FORMAT_OPTIONS
from ui.widgets import (Card, Dropdown, Field, LabeledSlider, Page, RoundedButton, checkbox, field_label, label)
from utils.constants import RESAMPLE_NAMES, RESIZE_MODES, RESIZE_PRESETS, Colors
from utils.helpers import truncate

PRESET_OPTIONS = [("custom", "Custom")] + [(f"{w}x{h}", name) for name, w, h in RESIZE_PRESETS]


class ResizerPage(Page):
    title = "Batch Resizer"
    subtitle = "Resize every image by percentage, exact size, or to fit within maximum dimensions"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        v = app.vars
        self.preset_var = tk.StringVar(value="custom")
        left = Card(self.content, padding=18)
        left.pack(side="left", fill="y", padx=(0, 14))
        b = left.body
        field_label(b, "RESIZE MODE").pack(anchor="w")
        Dropdown(b, v["resize_mode"], RESIZE_MODES, width=32).pack(anchor="w", pady=(4, 10))
        self.mode_host = tk.Frame(b, bg=Colors.CARD)
        self.mode_host.pack(fill="x")
        self.percent_box = tk.Frame(self.mode_host, bg=Colors.CARD)
        LabeledSlider(self.percent_box, "Scale", v["percent"], 1, 400, suffix="%").pack(fill="x")
        self.size_box = tk.Frame(self.mode_host, bg=Colors.CARD)
        field_label(self.size_box, "PRESET RESOLUTION").pack(anchor="w")
        Dropdown(self.size_box, self.preset_var, PRESET_OPTIONS, width=32, command=self._preset_chosen).pack(
            anchor="w", pady=(4, 8))
        row = tk.Frame(self.size_box, bg=Colors.CARD)
        row.pack(fill="x")
        for text, key in (("WIDTH (px)", "width"), ("HEIGHT (px)", "height")):
            col = tk.Frame(row, bg=Colors.CARD)
            col.pack(side="left", padx=(0, 10))
            field_label(col, text).pack(anchor="w")
            Field(col, v[key], width=9, justify="center").pack(pady=(3, 0))
        self.aspect = checkbox(self.size_box, "Maintain aspect ratio", v["keep_aspect"], bg=Colors.CARD)
        self.aspect.pack(anchor="w", pady=(10, 0))
        self.hint = label(self.size_box, "", 9, fg=Colors.TEXT2, bg=Colors.CARD, wraplength=300)
        self.hint.pack(anchor="w", pady=(6, 0))
        field_label(b, "RESAMPLING FILTER").pack(anchor="w", pady=(12, 0))
        Dropdown(b, v["resample"], [(n, n) for n in RESAMPLE_NAMES], width=32).pack(anchor="w", pady=(4, 8))
        field_label(b, "OUTPUT FORMAT").pack(anchor="w", pady=(4, 0))
        Dropdown(b, v["output_format"], FORMAT_OPTIONS, width=32).pack(anchor="w", pady=(4, 10))
        self.selected_lbl = label(b, "", 10, "bold", fg=Colors.ACCENT, bg=Colors.CARD, wraplength=300)
        self.selected_lbl.pack(anchor="w", pady=(4, 8))
        self.btn = RoundedButton(b, "Resize & save images", lambda: app.start_batch("convert"), height=40, icon="↔")
        self.btn.pack(fill="x")

        right = Card(self.content, padding=18)
        right.pack(side="left", fill="both", expand=True)
        label(right.body, "Original → resulting dimensions", 12, "bold", bg=Colors.CARD).pack(anchor="w", pady=(0, 8))
        wrap = tk.Frame(right.body, bg=Colors.CARD)
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=("name", "orig", "new"), show="headings", style="Modern.Treeview")
        for col, text, w in (("name", "File", 260), ("orig", "Original", 120), ("new", "Result", 120)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview, style="Modern.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self._visibility()

    def _preset_chosen(self) -> None:
        key = self.preset_var.get()
        if key == "custom":
            return
        w, h = key.split("x")
        self.app.vars["width"].set(w)
        self.app.vars["height"].set(h)
        if self.app.vars["resize_mode"].get() in ("none", "percentage"):
            self.app.vars["resize_mode"].set("fit")

    def _visibility(self) -> None:
        mode = self.app.vars["resize_mode"].get()
        self.percent_box.pack_forget()
        self.size_box.pack_forget()
        if mode == "percentage":
            self.percent_box.pack(fill="x")
        elif mode != "none":
            self.size_box.pack(fill="x")
        self.aspect.pack_forget()
        if mode == "custom":
            self.aspect.pack(anchor="w", pady=(10, 0))
        self.hint.configure(text={"fit": "Images are only shrunk, never enlarged. Aspect ratio is kept.",
                                  "exact": "Every image is stretched to exactly this size.",
                                  "custom": "Leave width or height at 0 to calculate it automatically."}.get(mode, ""))

    def on_show(self) -> None:
        self.on_options_changed()

    def on_store_changed(self) -> None:
        self.on_options_changed()

    def on_options_changed(self) -> None:
        if not self.is_current():
            return
        self._visibility()
        n = len(self.app.store.items)
        self.btn.set_text(f"Resize & save {n} image{'s' if n != 1 else ''}" if n else "Resize & save images", "↔")
        opts, err = self.app.try_get_options()
        self.tree.delete(*self.tree.get_children())
        if opts is None:
            self.selected_lbl.configure(text=err, fg=Colors.ERROR)
            return
        self.selected_lbl.configure(fg=Colors.ACCENT, text="")
        primary = self.app.store.primary()
        if primary is not None:
            nw, nh = compute_size(primary.width, primary.height, opts)
            self.selected_lbl.configure(text=f"{truncate(primary.name, 24)}: {primary.width}×{primary.height} → {nw}×{nh}")
        for it in self.app.store.items[:1500]:
            nw, nh = compute_size(it.width, it.height, opts)
            self.tree.insert("", "end", values=(truncate(it.name, 44), f"{it.width} × {it.height}", f"{nw} × {nh}"))
