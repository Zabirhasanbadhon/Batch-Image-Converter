"""Scrollable gallery of rounded image cards with lazily generated thumbnails."""
from __future__ import annotations

import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Optional

from PIL import ImageTk

from core.file_manager import ImageItem
from ui.widgets import ScrollFrame, fnt, label
from utils.constants import ICON_FONT, Colors
from utils.helpers import LRUCache, format_size, make_thumbnail, percent_change, truncate

THUMB = 132
CARD_W = 168
CARD_H = 238
PAD = 8


class ThumbnailService:
    """Builds thumbnails on worker threads; ``ImageTk`` objects are only made on the GUI thread."""

    def __init__(self, post: Callable[..., None], size: int = THUMB, capacity: int = 500) -> None:
        self.size = size
        self._post = post
        self.cache: LRUCache[str, ImageTk.PhotoImage] = LRUCache(capacity)
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="thumbs")

    def request(self, key: str, path: Path, callback: Callable[[Optional[ImageTk.PhotoImage]], None]) -> None:
        cached = self.cache.get(key)
        if cached is not None:
            callback(cached)
            return
        bg = Colors.SECONDARY

        def work() -> None:
            try:
                image = make_thumbnail(path, self.size, 12, bg)
            except Exception:                                  # noqa: BLE001 - unreadable file
                image = None
            self._post(self._finish, key, image, callback)

        self._pool.submit(work)

    def _finish(self, key: str, image, callback: Callable) -> None:   # runs on the GUI thread
        photo = ImageTk.PhotoImage(image) if image is not None else None
        if photo is not None:
            self.cache.put(key, photo)
        callback(photo)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


class ImageCard(tk.Frame):
    """One image: thumbnail, name, details, status and a remove button."""

    def __init__(self, gallery: "ImageGallery", item: ImageItem) -> None:
        super().__init__(gallery.scroll.inner, bg=Colors.CARD, width=CARD_W, height=CARD_H, highlightthickness=2,
                         highlightbackground=Colors.BORDER, highlightcolor=Colors.BORDER, bd=0)
        self.gallery, self.item = gallery, item
        self.thumb = tk.Label(self, image=gallery.blank, bg=Colors.SECONDARY, bd=0)
        self.thumb.pack(padx=8, pady=(8, 4))
        self.name = tk.Label(self, font=fnt(9, "bold"), fg=Colors.TEXT, bg=Colors.CARD, anchor="w")
        self.name.pack(fill="x", padx=10)
        self.info = tk.Label(self, font=fnt(8), fg=Colors.TEXT2, bg=Colors.CARD, anchor="w")
        self.info.pack(fill="x", padx=10)
        self.info2 = tk.Label(self, font=fnt(8), fg=Colors.TEXT2, bg=Colors.CARD, anchor="w")
        self.info2.pack(fill="x", padx=10)
        self.status = tk.Label(self, font=fnt(8, "bold"), bg=Colors.CARD, anchor="w")
        self.status.pack(fill="x", padx=10, pady=(2, 8))
        self.close = tk.Label(self, text="✕", font=(ICON_FONT, 9), fg=Colors.TEXT2, bg=Colors.SECONDARY,
                              cursor="hand2", padx=5, pady=1)
        self.close.place(x=CARD_W - 18, y=14, anchor="ne")
        self.close.bind("<Button-1>", lambda e: gallery.app.remove_images([item.key]))
        self.close.bind("<Enter>", lambda e: self.close.configure(fg="#FFFFFF", bg=Colors.ERROR))
        self.close.bind("<Leave>", lambda e: self.close.configure(fg=Colors.TEXT2, bg=Colors.SECONDARY))
        for widget in (self, self.thumb, self.name, self.info, self.info2, self.status):
            widget.bind("<Button-1>", self._click)
            widget.bind("<Double-Button-1>", lambda e: gallery.app.show_page("preview"))
        self.pack_propagate(False)
        self.refresh()

    def _click(self, event: tk.Event) -> None:
        self.gallery.app.select_item(self.item.key, additive=bool(event.state & 0x4))

    def refresh(self) -> None:
        it = self.item
        self.name.configure(text=truncate(it.name, 21))
        self.info.configure(text=f"{it.format} · {it.width}×{it.height}")
        extra = f" · {it.frames} frames" if it.animated else ""
        self.info2.configure(text=f"{format_size(it.size)}{extra}")
        if it.status == "success" and it.out_size:
            change = percent_change(it.size, it.out_size)
            self.status.configure(text=f"✔ Done  {-change:+.0f}%  → {format_size(it.out_size)}", fg=Colors.SUCCESS)
        elif it.status == "failed":
            self.status.configure(text="✖ Failed - click for details", fg=Colors.ERROR)
        elif it.status == "skipped":
            self.status.configure(text="⏭ Skipped", fg=Colors.WARNING)
        else:
            self.status.configure(text="● Ready", fg=Colors.TEXT2)

    def set_selected(self, selected: bool) -> None:
        self.configure(highlightbackground=Colors.ACCENT if selected else Colors.BORDER)

    def load_thumbnail(self) -> None:
        self.gallery.thumbs.request(self.item.key, self.item.path, self._set_photo)

    def _set_photo(self, photo: Optional[ImageTk.PhotoImage]) -> None:
        if not self.winfo_exists():
            return
        if photo is None:
            self.thumb.configure(text="?", fg=Colors.TEXT2, font=fnt(20), compound="center")
        else:
            self.thumb.configure(image=photo)
            self.thumb.image = photo                             # keep a reference


class ImageGallery(tk.Frame):
    """Responsive grid of ImageCards."""

    def __init__(self, master: tk.Misc, app: "object", thumbs: ThumbnailService) -> None:
        super().__init__(master, bg=Colors.CARD)
        self.app, self.thumbs = app, thumbs
        self.scroll = ScrollFrame(self, bg=Colors.CARD)
        self.scroll.pack(fill="both", expand=True)
        self.blank = tk.PhotoImage(width=THUMB, height=THUMB)
        self.cards: dict[str, ImageCard] = {}
        self._order: list[str] = []
        self._cols = 0
        self._resize_job: Optional[str] = None

        self.empty = tk.Frame(self, bg=Colors.CARD)
        tk.Label(self.empty, text="▦", font=(ICON_FONT, 40), fg=Colors.BORDER, bg=Colors.CARD).pack()
        label(self.empty, "No images yet", 14, "bold", bg=Colors.CARD, anchor="center").pack(pady=(6, 2))
        self.hint = label(self.empty, "Use “Add Images” or “Add Folder”.", 10, fg=Colors.TEXT2, bg=Colors.CARD,
                          anchor="center")
        self.hint.pack()
        self.scroll.canvas.bind("<Configure>", self._on_resize, add="+")
        self._update_empty()

    # -- drag & drop (optional dependency) ------------------------------------------
    def enable_drop(self, handler: Callable[[list[str]], None]) -> bool:
        try:
            from tkinterdnd2 import DND_FILES          # type: ignore[import-not-found]
            for widget in (self, self.scroll.canvas, self.empty):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", lambda e: handler(list(self.tk.splitlist(e.data))))
        except Exception:                              # noqa: BLE001 - package missing / unsupported
            return False
        self.hint.configure(text="Drag & drop images or folders here, or use “Add Images”.")
        return True

    # -- content ----------------------------------------------------------------------
    def add_items(self, items: list[ImageItem]) -> None:
        cols = self._calc_cols()
        for item in items:
            if item.key in self.cards:
                continue
            card = ImageCard(self, item)
            self.cards[item.key] = card
            self._order.append(item.key)
            card.load_thumbnail()
            if cols == self._cols:
                self._place(card, len(self._order) - 1)
        if cols != self._cols:
            self._relayout(force=True)
        self._update_empty()
        self.refresh_selection()

    def remove_items(self, keys: list[str]) -> None:
        for key in keys:
            card = self.cards.pop(key, None)
            if card is not None:
                card.destroy()
            self.thumbs.cache.discard(key)
        gone = set(keys)
        self._order = [k for k in self._order if k not in gone]
        self._relayout(force=True)
        self._update_empty()

    def clear(self) -> None:
        self.remove_items(list(self.cards))
        self.thumbs.cache.clear()

    def refresh_item(self, key: str) -> None:
        card = self.cards.get(key)
        if card is not None:
            card.refresh()

    def refresh_all(self) -> None:
        for card in self.cards.values():
            card.refresh()

    def refresh_selection(self) -> None:
        selected = set(self.app.store.selected)
        for key, card in self.cards.items():
            card.set_selected(key in selected)

    # -- layout ----------------------------------------------------------------------------
    def _calc_cols(self) -> int:
        width = self.scroll.canvas.winfo_width()
        return max(1, width // (CARD_W + 2 * PAD + 4))

    def _place(self, card: ImageCard, index: int) -> None:
        cols = max(1, self._cols)
        card.grid(row=index // cols, column=index % cols, padx=PAD, pady=PAD, sticky="n")

    def _relayout(self, force: bool = False) -> None:
        cols = self._calc_cols()
        if cols == self._cols and not force:
            return
        self._cols = cols
        for index, key in enumerate(self._order):
            card = self.cards.get(key)
            if card is not None:
                self._place(card, index)

    def _on_resize(self, _event: object) -> None:
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(80, self._relayout)

    def _update_empty(self) -> None:
        if self.cards:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
            self.empty.lift()
