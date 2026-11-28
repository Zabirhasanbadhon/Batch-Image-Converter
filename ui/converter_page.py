"""Image Converter page: gallery + conversion settings."""
from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser

from ui.compressor_page import FORMAT_OPTIONS, QualityPanel
from ui.gallery import ImageGallery
from ui.widgets import (Card, Dropdown, Field, Page, RoundedButton, ScrollFrame, Segmented, checkbox,
                        field_label, label, watch)
from utils.constants import CONFLICT_POLICIES, Colors
from utils.helpers import format_size


class ConverterPage(Page):
    title = "Image Converter"
    subtitle = "Import images, choose a format and convert hundreds at once"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        v = app.vars
        # ---- left: toolbar + gallery ------------------------------------------------
        left = Card(self.content, padding=12)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        bar = tk.Frame(left.body, bg=Colors.CARD)
        bar.pack(fill="x", pady=(0, 10))
        RoundedButton(bar, "Add Images", app.add_images_dialog, icon="＋").pack(side="left")
        RoundedButton(bar, "Add Folder", app.add_folder_dialog, style="secondary", icon="▤").pack(side="left", padx=8)
        RoundedButton(bar, "Remove Selected", app.remove_selected, style="secondary").pack(side="left")
        RoundedButton(bar, "Clear All", app.clear_images, style="ghost").pack(side="left", padx=8)
        self.sub_var = tk.BooleanVar(value=bool(app.cfg.get("include_subfolders", True)))
        self.sub_var.trace_add("write", lambda *_: app.cfg.set("include_subfolders", self.sub_var.get()))
        checkbox(bar, "Include subfolders", self.sub_var, bg=Colors.CARD).pack(side="right")
        self.gallery = ImageGallery(left.body, app, app.thumbs)
        self.gallery.pack(fill="both", expand=True)
        self.count = label(left.body, "", 9, fg=Colors.TEXT2, bg=Colors.CARD)
        self.count.pack(anchor="w", pady=(8, 0))

        # ---- right: settings ----------------------------------------------------------
        scroll = ScrollFrame(self.content, bg=Colors.BG, width=350)
        scroll.pack(side="left", fill="y")
        panel = Card(scroll.inner, padding=18)
        panel.pack(fill="both", expand=True, padx=(0, 10))
        b = panel.body
        label(b, "Conversion settings", 13, "bold", bg=Colors.CARD).pack(anchor="w", pady=(0, 10))
        field_label(b, "OUTPUT FORMAT").pack(anchor="w")
        Dropdown(b, v["output_format"], FORMAT_OPTIONS, width=32).pack(anchor="w", pady=(4, 10))
        self.quality = QualityPanel(b, app, v["output_format"].get())
        self.quality.pack(fill="x")
        watch(self, v["output_format"], self._format_changed)

        field_label(b, "BACKGROUND FOR TRANSPARENT IMAGES").pack(anchor="w", pady=(14, 0))
        row = tk.Frame(b, bg=Colors.CARD)
        row.pack(fill="x", pady=(4, 0))
        self.swatch = tk.Label(row, width=3, bg=v["bg_color"].get(), highlightthickness=1,
                               highlightbackground=Colors.BORDER)
        self.swatch.pack(side="left", padx=(0, 8), ipady=4)
        Field(row, v["bg_color"], width=10).pack(side="left")
        RoundedButton(row, "Pick…", self._pick_color, style="secondary", height=32, width=64).pack(side="left", padx=8)
        watch(self, v["bg_color"], self._update_swatch)
        label(b, "Used when transparency must be removed (JPEG, BMP).", 8, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w")

        field_label(b, "OUTPUT FOLDER").pack(anchor="w", pady=(14, 0))
        self.out_field = Field(b, v["output_dir"], width=28)
        self.out_field.pack(fill="x", pady=(4, 6))
        row2 = tk.Frame(b, bg=Colors.CARD)
        row2.pack(fill="x")
        RoundedButton(row2, "Browse…", app.browse_output_dir, style="secondary", height=32).pack(side="left")
        RoundedButton(row2, "New folder…", app.new_output_folder, style="secondary", height=32).pack(side="left", padx=6)
        label(b, "Empty = the app's “output” folder.", 8, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w")
        checkbox(b, "Save next to the original images", v["save_in_original"], bg=Colors.CARD).pack(anchor="w", pady=(8, 0))
        field_label(b, "IF A FILE ALREADY EXISTS").pack(anchor="w", pady=(12, 4))
        Segmented(b, v["conflict"], CONFLICT_POLICIES).pack(anchor="w")

        self.warning = label(b, "", 9, fg=Colors.WARNING, bg=Colors.CARD, wraplength=300)
        self.warning.pack(anchor="w", pady=(12, 0))
        self.start = RoundedButton(b, "Convert images", lambda: app.start_batch("convert"), height=42, icon="▶")
        self.start.pack(fill="x", pady=(14, 0))
        self._update_warning()

    def _format_changed(self) -> None:
        self.quality.show(self.app.vars["output_format"].get())
        self._update_warning()

    def _update_swatch(self) -> None:
        try:
            self.swatch.configure(bg=self.app.vars["bg_color"].get())
        except tk.TclError:
            pass                                           # half-typed colour

    def _pick_color(self) -> None:
        current = self.app.vars["bg_color"].get()
        try:
            rgb, hex_ = colorchooser.askcolor(color=current, parent=self, title="Background colour")
        except tk.TclError:
            rgb, hex_ = colorchooser.askcolor(parent=self, title="Background colour")
        if hex_:
            self.app.vars["bg_color"].set(hex_.upper())

    def _update_warning(self) -> None:
        fmt = self.app.vars["output_format"].get()
        items = self.app.store.items
        msgs = []
        anim = sum(1 for i in items if i.animated)
        if anim and fmt not in ("GIF", "WEBP", "PNG", "ORIGINAL"):
            msgs.append(f"{anim} animated image(s): {fmt} cannot store animation, only the first frame is saved.")
        alpha = sum(1 for i in items if i.mode in ("RGBA", "LA", "PA") or i.mode == "P")
        if alpha and fmt in ("JPEG", "BMP"):
            msgs.append(f"Transparent images will be placed on the background colour above.")
        self.warning.configure(text="\n".join(msgs))

    def on_show(self) -> None:
        self.gallery.refresh_selection()
        self.on_store_changed()

    def on_store_changed(self) -> None:
        n = len(self.app.store.items)
        self.count.configure(text=f"{n} image(s) · {format_size(self.app.store.total_size())}" if n else "")
        self.start.set_text(f"Convert {n} image{'s' if n != 1 else ''}" if n else "Convert images", "▶")
        self._update_warning()
