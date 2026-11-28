"""About page."""
from __future__ import annotations

import tkinter as tk

from PIL import ImageTk

from ui.widgets import Card, Page, label, make_logo
from utils.constants import APP_DESCRIPTION, APP_NAME, APP_VERSION, DEVELOPER, Colors


class AboutPage(Page):
    title = "About"
    subtitle = "Information about this application"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        card = Card(self.content, padding=32)
        card.pack(anchor="nw", fill="x")
        self._logo = ImageTk.PhotoImage(make_logo(96))
        top = tk.Frame(card.body, bg=Colors.CARD)
        top.pack(fill="x")
        tk.Label(top, image=self._logo, bg=Colors.CARD).pack(side="left", padx=(0, 24))
        info = tk.Frame(top, bg=Colors.CARD)
        info.pack(side="left")
        label(info, APP_NAME, 22, "bold", bg=Colors.CARD).pack(anchor="w")
        label(info, f"Version {APP_VERSION}", 11, fg=Colors.ACCENT, bg=Colors.CARD).pack(anchor="w", pady=(2, 0))
        label(info, f"Developer: {DEVELOPER}", 11, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w")
        label(card.body, APP_DESCRIPTION, 11, bg=Colors.CARD, wraplength=720, fg=Colors.TEXT).pack(anchor="w", pady=(24, 16))
        label(card.body, "Technology", 12, "bold", bg=Colors.CARD).pack(anchor="w")
        for line in ("Python - application language", "Tkinter - graphical user interface",
                     "Pillow (PIL) - image conversion, resizing, compression and thumbnails"):
            label(card.body, "•  " + line, 10, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w", pady=1)
        label(card.body, "Shortcuts", 12, "bold", bg=Colors.CARD).pack(anchor="w", pady=(18, 0))
        for line in ("Ctrl+O - add images", "Ctrl+Shift+O - add a folder", "Ctrl+A - select all images",
                     "Delete - remove selected images", "Ctrl+click - select several images"):
            label(card.body, "•  " + line, 10, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w", pady=1)
