"""Dashboard: statistics cards, quick actions and recent activity."""
from __future__ import annotations

import tkinter as tk

from ui.widgets import Card, Page, RoundedButton, fnt, label
from utils.constants import ICON_FONT, Colors
from utils.helpers import format_size, percent_change, truncate


class StatCard(Card):
    def __init__(self, master: tk.Misc, icon: str, caption: str, color: str) -> None:
        super().__init__(master, padding=16)
        row = tk.Frame(self.body, bg=Colors.CARD)
        row.pack(fill="x")
        badge = tk.Label(row, text=icon, font=(ICON_FONT, 18), fg=color, bg=Colors.SECONDARY, width=3, height=1)
        badge.pack(side="left")
        text = tk.Frame(row, bg=Colors.CARD)
        text.pack(side="left", padx=14)
        self.value = label(text, "0", 20, "bold", bg=Colors.CARD)
        self.value.pack(anchor="w")
        label(text, caption, 9, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w")

    def set(self, text: str) -> None:
        self.value.configure(text=text)


class DashboardPage(Page):
    title = "Dashboard"
    subtitle = "Overview of your batch processing activity"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        grid = tk.Frame(self.content, bg=Colors.BG)
        grid.pack(fill="x")
        spec = [("added", "▦", "Total Images Added", Colors.ACCENT),
                ("done", "✔", "Successfully Converted", Colors.SUCCESS),
                ("failed", "✖", "Failed Conversions", Colors.ERROR),
                ("orig", "▤", "Total Original File Size", Colors.ACCENT2),
                ("out", "▣", "Total Converted File Size", Colors.ACCENT),
                ("saved", "⇊", "Space Saved", Colors.WARNING)]
        self.cards: dict[str, StatCard] = {}
        for i, (key, icon, caption, color) in enumerate(spec):
            card = StatCard(grid, icon, caption, color)
            card.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            self.cards[key] = card
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="stat")

        actions = tk.Frame(self.content, bg=Colors.BG)
        actions.pack(fill="x", pady=(8, 4))
        RoundedButton(actions, "Add Images", app.add_images_dialog, icon="＋").pack(side="left", padx=(6, 8))
        RoundedButton(actions, "Add Folder", app.add_folder_dialog, style="secondary", icon="▤").pack(side="left", padx=4)
        RoundedButton(actions, "Go to Converter", lambda: app.show_page("converter"), style="secondary",
                      icon="⇄").pack(side="left", padx=4)
        RoundedButton(actions, "Open output folder", app.open_output_folder, style="ghost").pack(side="left", padx=4)

        self.activity = Card(self.content, padding=16)
        self.activity.pack(fill="both", expand=True, padx=6, pady=(8, 0))
        label(self.activity.body, "Recent Activity", 12, "bold", bg=Colors.CARD).pack(anchor="w")
        self.rows = tk.Frame(self.activity.body, bg=Colors.CARD)
        self.rows.pack(fill="both", expand=True, pady=(8, 0))
        self.on_store_changed()

    def on_show(self) -> None:
        self.on_store_changed()

    def on_store_changed(self) -> None:
        s = self.app.store
        saved = s.orig_bytes - s.out_bytes
        self.cards["added"].set(str(s.added_total))
        self.cards["done"].set(str(s.converted))
        self.cards["failed"].set(str(s.failed))
        self.cards["orig"].set(format_size(s.orig_bytes))
        self.cards["out"].set(format_size(s.out_bytes))
        pct = percent_change(s.orig_bytes, s.out_bytes)
        self.cards["saved"].set(f"{'-' if saved < 0 else ''}{format_size(abs(saved))}  ({pct:.0f}%)" if s.orig_bytes else "0 B")
        if not self.is_current():
            return
        for child in self.rows.winfo_children():
            child.destroy()
        if not s.activity:
            label(self.rows, "No activity yet. Add images and run a conversion - results will appear here.", 10,
                  fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w", pady=20)
            return
        colors = {"success": Colors.SUCCESS, "failed": Colors.ERROR, "skipped": Colors.WARNING}
        for entry in list(s.activity)[:12]:
            row = tk.Frame(self.rows, bg=Colors.CARD)
            row.pack(fill="x", pady=3)
            tk.Label(row, text="●", fg=colors.get(entry["status"], Colors.TEXT2), bg=Colors.CARD,
                     font=fnt(9)).pack(side="left")
            label(row, truncate(entry["name"], 30), 10, "bold", bg=Colors.CARD, width=30).pack(side="left", padx=8)
            label(row, truncate(entry["detail"], 90), 10, fg=Colors.TEXT2, bg=Colors.CARD).pack(side="left")
            label(row, entry["time"], 9, fg=Colors.TEXT2, bg=Colors.CARD).pack(side="right")
