"""Image Preview page: original vs. converted, side by side."""
from __future__ import annotations

import threading
import tkinter as tk
from io import BytesIO
from tkinter import ttk
from typing import Optional

from PIL import Image, ImageOps, ImageTk

from core.file_manager import ImageItem
from core.image_processor import render_preview
from ui.widgets import Card, Page, RoundedButton, checkbox, fnt, label
from utils.constants import Colors
from utils.helpers import format_size, friendly_error, percent_change

MAX_PREVIEW = 1200


def _checkerboard(size: tuple[int, int]) -> Image.Image:
    w, h = size
    cw, ch = w // 12 + 1, h // 12 + 1
    tile = Image.new("L", (cw, ch))
    tile.putdata([205 if (x + y) % 2 == 0 else 160 for y in range(ch) for x in range(cw)])
    return tile.resize((cw * 12, ch * 12), Image.Resampling.NEAREST).crop((0, 0, w, h)).convert("RGBA")


def prepare_display(im: Image.Image, transpose: bool) -> Image.Image:
    """Reduce to a displayable RGB image; transparency is shown over a checkerboard."""
    if im.format == "JPEG":
        im.draft("RGB", (MAX_PREVIEW, MAX_PREVIEW))
    im.seek(0)
    if transpose:
        im = ImageOps.exif_transpose(im)
    im = im.copy()
    im.thumbnail((MAX_PREVIEW, MAX_PREVIEW), Image.Resampling.LANCZOS)
    rgba = im.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] < 255:
        board = _checkerboard(rgba.size)
        board.alpha_composite(rgba)
        return board.convert("RGB")
    return rgba.convert("RGB")


class _Panel(Card):
    def __init__(self, master: tk.Misc, title: str, color: str) -> None:
        super().__init__(master, padding=12)
        head = tk.Frame(self.body, bg=Colors.CARD)
        head.pack(fill="x")
        tk.Label(head, text=f" {title} ", font=fnt(9, "bold"), bg=color, fg="#FFFFFF").pack(side="left")
        self.stats = label(head, "", 9, fg=Colors.TEXT2, bg=Colors.CARD)
        self.stats.pack(side="right")
        self.holder = tk.Frame(self.body, bg=Colors.SECONDARY)
        self.holder.pack(fill="both", expand=True, pady=(10, 0))
        self.image_lbl = tk.Label(self.holder, bg=Colors.SECONDARY, fg=Colors.TEXT2, font=fnt(10))
        self.image_lbl.place(relx=0.5, rely=0.5, anchor="center")
        self.photo: Optional[ImageTk.PhotoImage] = None
        self.source: Optional[Image.Image] = None

    def show(self, text: str = "") -> None:
        self.image_lbl.configure(text=text, image="")
        self.photo = None
        if self.source is not None:
            w = max(60, self.holder.winfo_width() - 16)
            h = max(60, self.holder.winfo_height() - 16)
            fitted = ImageOps.contain(self.source, (w, h), Image.Resampling.BILINEAR)
            self.photo = ImageTk.PhotoImage(fitted)
            self.image_lbl.configure(image=self.photo, text="")


class PreviewPage(Page):
    title = "Image Preview"
    subtitle = "Compare the original with the converted result using your current settings"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        bar = Card(self.content, padding=10)
        bar.pack(fill="x", pady=(0, 12))
        row = tk.Frame(bar.body, bg=Colors.CARD)
        row.pack(fill="x")
        RoundedButton(row, "◀ Previous", lambda: self._step(-1), style="secondary", height=32).pack(side="left")
        RoundedButton(row, "Next ▶", lambda: self._step(1), style="secondary", height=32).pack(side="left", padx=8)
        self.combo_var = tk.StringVar()
        self.combo = ttk.Combobox(row, textvariable=self.combo_var, state="readonly", width=48,
                                  style="Modern.TCombobox", font=fnt(10))
        self.combo.pack(side="left", padx=8)
        self.combo.bind("<<ComboboxSelected>>", self._combo_selected)
        self.auto = tk.BooleanVar(value=True)
        RoundedButton(row, "Refresh", self.refresh_preview, height=32).pack(side="right")
        checkbox(row, "Auto-update", self.auto, bg=Colors.CARD).pack(side="right", padx=14)

        panels = tk.Frame(self.content, bg=Colors.BG)
        panels.pack(fill="both", expand=True)
        panels.grid_columnconfigure((0, 1), weight=1, uniform="p")
        panels.grid_rowconfigure(0, weight=1)
        self.left = _Panel(panels, "ORIGINAL", Colors.ACCENT2)
        self.right = _Panel(panels, "CONVERTED", Colors.SUCCESS)
        self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.summary = label(self.content, "", 11, "bold", fg=Colors.ACCENT, bg=Colors.BG)
        self.summary.pack(anchor="w", pady=(10, 0))
        self.notes = label(self.content, "", 9, fg=Colors.WARNING, bg=Colors.BG, wraplength=1000)
        self.notes.pack(anchor="w")
        self._token = 0
        self._shown_key = ""
        self._names_key: tuple = ()
        self._resize_job: Optional[str] = None
        for panel in (self.left, self.right):
            panel.holder.bind("<Configure>", self._on_resize)
        self.left.show("Add images, then select one on the Converter page.")

    # -- navigation ----------------------------------------------------------------
    def _item(self) -> Optional[ImageItem]:
        store = self.app.store
        return store.primary() or (store.items[0] if store.items else None)

    def _step(self, delta: int) -> None:
        items = self.app.store.items
        cur = self._item()
        if not items or cur is None:
            return
        idx = items.index(cur)
        self.app.select_item(items[(idx + delta) % len(items)].key)

    def _combo_selected(self, _e: object = None) -> None:
        idx = self.combo.current()
        if 0 <= idx < len(self.app.store.items):
            self.app.select_item(self.app.store.items[idx].key)

    def _sync_combo(self) -> None:
        items = self.app.store.items
        names = tuple(i.key for i in items)
        if names != self._names_key:
            self._names_key = names
            self.combo.configure(values=[f"{n + 1}. {i.name}" for n, i in enumerate(items)])
        cur = self._item()
        if cur is not None and cur in items:
            self.combo.current(items.index(cur))
        else:
            self.combo_var.set("")

    # -- events ------------------------------------------------------------------------
    def on_show(self) -> None:
        self._sync_combo()
        self.refresh_preview()

    def on_store_changed(self) -> None:
        if not self.is_current():
            return
        self._sync_combo()
        cur = self._item()
        if (cur.key if cur else "") != self._shown_key:
            self.refresh_preview()

    def on_options_changed(self) -> None:
        if self.is_current() and self.auto.get():
            self.refresh_preview()

    def _on_resize(self, _e: object) -> None:
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(120, lambda: (self.left.show(), self.right.show()))

    # -- rendering -----------------------------------------------------------------------
    def refresh_preview(self) -> None:
        item = self._item()
        self._shown_key = item.key if item else ""
        if item is None:
            self.left.source = self.right.source = None
            self.left.show("No images loaded.")
            self.right.show("")
            self.summary.configure(text="")
            self.notes.configure(text="")
            return
        opts, err = self.app.try_get_options()
        if opts is None:
            self.right.source = None
            self.right.show(err)
            return
        self._token += 1
        token = self._token
        self.right.stats.configure(text="rendering…")

        def work() -> None:
            orig = conv = None
            error = ""
            data_len, dims, notes, fmt = 0, (0, 0), [], ""
            try:
                with Image.open(item.path) as im:
                    orig = prepare_display(im, True)
            except Exception as exc:                                   # noqa: BLE001
                error = friendly_error(exc)
            if orig is not None:
                try:
                    data, dims, notes = render_preview(item, opts)
                    data_len = len(data)
                    with Image.open(BytesIO(data)) as im:
                        fmt = im.format or ""
                        conv = prepare_display(im, False)
                except Exception as exc:                               # noqa: BLE001
                    error = friendly_error(exc)
            self.app.post(self._loaded, token, item, orig, conv, data_len, dims, notes, fmt, error)

        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, token: int, item: ImageItem, orig, conv, size: int, dims: tuple, notes: list, fmt: str,
                error: str) -> None:
        if token != self._token or not self.winfo_exists():
            return
        self.left.source, self.right.source = orig, conv
        self.left.show("Could not load image" if orig is None else "")
        self.right.show("" if conv is not None else (error or "-"))
        self.left.stats.configure(text=f"{item.format} · {item.width}×{item.height} · {format_size(item.size)} · {item.mode}")
        if conv is None:
            self.right.stats.configure(text="")
            self.summary.configure(text=error, fg=Colors.ERROR)
            self.notes.configure(text="")
            return
        self.right.stats.configure(text=f"{fmt} · {dims[0]}×{dims[1]} · {format_size(size)}")
        change = percent_change(item.size, size)
        if change >= 0:
            text = f"File size: {format_size(item.size)} → {format_size(size)}   ({change:.1f}% smaller)"
        else:
            text = f"File size: {format_size(item.size)} → {format_size(size)}   ({-change:.1f}% larger)"
        text += f"     Dimensions: {item.width}×{item.height} → {dims[0]}×{dims[1]}"
        self.summary.configure(text=text, fg=Colors.SUCCESS if change >= 0 else Colors.WARNING)
        self.notes.configure(text="\n".join(f"• {n}" for n in notes))
