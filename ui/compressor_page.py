"""Image Compressor page + the reusable per-format quality panel."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from core.image_processor import estimate_batch
from ui.widgets import (Card, Dropdown, LabeledSlider, Page, RoundedButton, checkbox, field_label, label)
from utils.constants import FORMAT_LABELS, OUTPUT_FORMATS, Colors
from utils.helpers import format_size, percent_change, truncate

FORMAT_OPTIONS = [("ORIGINAL", FORMAT_LABELS["ORIGINAL"])] + [(f, FORMAT_LABELS[f]) for f in OUTPUT_FORMATS]


class QualityPanel(tk.Frame):
    """Shows the compression controls that apply to one format (or all of them)."""

    def __init__(self, master: tk.Misc, app: "object", fmt: str = "JPEG") -> None:
        super().__init__(master, bg=Colors.CARD)
        self.app = app
        self.show(fmt)

    def show(self, fmt: str) -> None:
        for child in self.winfo_children():
            child.destroy()
        v = self.app.vars
        if fmt in ("JPEG", "ALL"):
            self._section("JPEG")
            LabeledSlider(self, "Quality", v["jpeg_quality"], 1, 100).pack(fill="x", pady=(0, 6))
            checkbox(self, "Optimize (smaller file, slower)", v["jpeg_optimize"]).pack(anchor="w", pady=3)
            checkbox(self, "Progressive JPEG", v["jpeg_progressive"]).pack(anchor="w", pady=3)
        if fmt in ("WEBP", "ALL"):
            self._section("WebP")
            LabeledSlider(self, "Quality", v["webp_quality"], 1, 100).pack(fill="x", pady=(0, 6))
            checkbox(self, "Lossless", v["webp_lossless"]).pack(anchor="w", pady=3)
        if fmt in ("PNG", "ALL"):
            self._section("PNG")
            LabeledSlider(self, "Compression level (0 fast - 9 smallest)", v["png_compress_level"], 0, 9).pack(
                fill="x", pady=(0, 6))
            checkbox(self, "Optimize", v["png_optimize"]).pack(anchor="w", pady=3)
        if fmt == "ORIGINAL":
            label(self, "Each image keeps its own format. Fine-tune compression on the Image Compressor page.", 9,
                  fg=Colors.TEXT2, bg=Colors.CARD, wraplength=290).pack(anchor="w")
        elif fmt in ("TIFF", "BMP", "GIF", "ICO"):
            label(self, f"{fmt} uses lossless storage - there are no quality settings.", 9, fg=Colors.TEXT2,
                  bg=Colors.CARD, wraplength=290).pack(anchor="w")

    def _section(self, text: str) -> None:
        label(self, text, 10, "bold", fg=Colors.ACCENT, bg=Colors.CARD).pack(anchor="w", pady=(8, 4))


class CompressorPage(Page):
    title = "Image Compressor"
    subtitle = "Reduce file sizes with per-format quality controls and see the estimated savings"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        left = Card(self.content, padding=18)
        left.pack(side="left", fill="y", padx=(0, 14))
        field_label(left.body, "OUTPUT FORMAT").pack(anchor="w")
        Dropdown(left.body, app.vars["output_format"], FORMAT_OPTIONS, width=30).pack(anchor="w", pady=(4, 8))
        QualityPanel(left.body, app, "ALL").pack(fill="x")
        RoundedButton(left.body, "Estimate output size", self.estimate, style="secondary").pack(fill="x", pady=(16, 6))
        self.btn = RoundedButton(left.body, "Compress images", lambda: app.start_batch("convert"), height=40,
                                 icon="⇊")
        self.btn.pack(fill="x")

        right = Card(self.content, padding=18)
        right.pack(side="left", fill="both", expand=True)
        label(right.body, "Estimated vs. actual size", 12, "bold", bg=Colors.CARD).pack(anchor="w")
        self.estimate_lbl = label(right.body, "Press “Estimate output size” to encode a few sample images and "
                                  "extrapolate the total.", 10, fg=Colors.TEXT2, bg=Colors.CARD, wraplength=560)
        self.estimate_lbl.pack(anchor="w", pady=(4, 2))
        self.actual_lbl = label(right.body, "", 10, "bold", fg=Colors.SUCCESS, bg=Colors.CARD)
        self.actual_lbl.pack(anchor="w", pady=(0, 8))
        wrap = tk.Frame(right.body, bg=Colors.CARD)
        wrap.pack(fill="both", expand=True)
        cols = ("name", "orig", "new", "saved")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", style="Modern.Treeview")
        for col, text, w in (("name", "File", 260), ("orig", "Original", 100), ("new", "Compressed", 100),
                             ("saved", "Saved", 80)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="w" if col == "name" else "e")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview, style="Modern.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("bad", foreground=Colors.ERROR)
        self._token = 0

    def on_show(self) -> None:
        self.on_store_changed()

    def estimate(self) -> None:
        items = list(self.app.store.items)
        if not items:
            self.estimate_lbl.configure(text="Add images first.", fg=Colors.WARNING)
            return
        opts, err = self.app.try_get_options()
        if opts is None:
            self.estimate_lbl.configure(text=err, fg=Colors.ERROR)
            return
        self._token += 1
        token = self._token
        self.estimate_lbl.configure(text="Encoding sample images…", fg=Colors.TEXT2)

        def work() -> None:
            result = estimate_batch(items, opts)
            self.app.post(self._show_estimate, token, result)

        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, token: int, r: dict) -> None:
        if token != self._token or not self.winfo_exists():
            return
        if r["sampled"] == 0:
            self.estimate_lbl.configure(text="Could not encode any sample image with these settings.", fg=Colors.ERROR)
            return
        saved = percent_change(r["original"], r["estimated"])
        self.estimate_lbl.configure(
            text=f"Estimated total: {format_size(r['original'])} → {format_size(r['estimated'])}  "
                 f"({saved:.0f}% smaller, based on {r['sampled']} sample image(s))", fg=Colors.ACCENT)

    def on_store_changed(self) -> None:
        if not self.is_current():
            return
        self.tree.delete(*self.tree.get_children())
        done = [i for i in self.app.store.items if i.status == "success" and i.out_size]
        for it in done:
            self.tree.insert("", "end", values=(truncate(it.name, 40), format_size(it.size), format_size(it.out_size),
                                                f"{percent_change(it.size, it.out_size):.0f}%"))
        for it in self.app.store.items:
            if it.status == "failed":
                self.tree.insert("", "end", values=(truncate(it.name, 40), format_size(it.size), "failed", ""),
                                 tags=("bad",))
        if done:
            o, n = sum(i.size for i in done), sum(i.out_size for i in done)
            self.actual_lbl.configure(text=f"Actual: {format_size(o)} → {format_size(n)}  ({percent_change(o, n):.0f}% smaller)")
        else:
            self.actual_lbl.configure(text="")
