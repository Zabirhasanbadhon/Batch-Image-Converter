"""Left navigation sidebar."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from ui.widgets import fnt
from utils.constants import APP_VERSION, DEVELOPER, ICON_FONT, NAV_ITEMS, Colors


class NavButton(tk.Frame):
    def __init__(self, master: tk.Misc, key: str, text: str, icon: str, command: Callable[[str], None]) -> None:
        super().__init__(master, bg=Colors.SIDEBAR, height=44, cursor="hand2")
        self.key, self._command, self._active = key, command, False
        self.pack_propagate(False)
        self.bar = tk.Frame(self, bg=Colors.SIDEBAR, width=4)
        self.bar.pack(side="left", fill="y", pady=8)
        self.icon = tk.Label(self, text=icon, font=(ICON_FONT, 14), width=2, bg=Colors.SIDEBAR, fg=Colors.TEXT2)
        self.icon.pack(side="left", padx=(14, 6))
        self.text = tk.Label(self, text=text, font=fnt(10, "bold"), bg=Colors.SIDEBAR, fg=Colors.TEXT2, anchor="w")
        self.text.pack(side="left", fill="x", expand=True)
        for w in (self, self.bar, self.icon, self.text):
            w.bind("<Button-1>", lambda e: self._command(self.key))
            w.bind("<Enter>", lambda e: self._paint(hover=True))
            w.bind("<Leave>", lambda e: self._paint(hover=False))

    def set_active(self, active: bool) -> None:
        self._active = active
        self._paint()

    def _paint(self, hover: bool = False) -> None:
        if self._active:
            bg, fg, bar = Colors.SECONDARY, Colors.TEXT, Colors.ACCENT
        elif hover:
            bg, fg, bar = Colors.HOVER, Colors.TEXT, Colors.HOVER
        else:
            bg, fg, bar = Colors.SIDEBAR, Colors.TEXT2, Colors.SIDEBAR
        self.configure(bg=bg)
        self.bar.configure(bg=bar)
        self.icon.configure(bg=bg, fg=Colors.ACCENT if self._active else fg)
        self.text.configure(bg=bg, fg=fg)


class Sidebar(tk.Frame):
    def __init__(self, master: tk.Misc, on_select: Callable[[str], None]) -> None:
        super().__init__(master, bg=Colors.SIDEBAR, width=232)
        self.pack_propagate(False)
        tk.Label(self, text="NAVIGATION", font=fnt(8, "bold"), bg=Colors.SIDEBAR, fg=Colors.TEXT2,
                 anchor="w").pack(fill="x", padx=22, pady=(20, 8))
        self.buttons: dict[str, NavButton] = {}
        for key, text, icon in NAV_ITEMS:
            button = NavButton(self, key, text, icon, on_select)
            button.pack(fill="x", padx=10, pady=1)
            self.buttons[key] = button
        footer = tk.Frame(self, bg=Colors.SIDEBAR)
        footer.pack(side="bottom", fill="x", padx=22, pady=16)
        tk.Label(footer, text=f"Version {APP_VERSION}", font=fnt(8), bg=Colors.SIDEBAR, fg=Colors.TEXT2,
                 anchor="w").pack(fill="x")
        tk.Label(footer, text=f"by {DEVELOPER}", font=fnt(8), bg=Colors.SIDEBAR, fg=Colors.TEXT2,
                 anchor="w").pack(fill="x")

    def set_active(self, key: str) -> None:
        for k, button in self.buttons.items():
            button.set_active(k == key)
