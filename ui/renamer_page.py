"""Batch Renamer page with a live preview of the resulting file names."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.file_manager import build_plan
from ui.widgets import (Card, Field, Page, RoundedButton, Segmented, checkbox, field_label, label, ScrollFrame)
from utils.constants import CASE_MODES, CONFLICT_POLICIES, Colors


class RenamerPage(Page):
    title = "Batch Renamer"
    subtitle = "Build new file names with prefixes, numbering and text replacement - preview before processing"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        v = app.vars
        self.preview_mode = tk.StringVar(value="rename_copy")
        scroll = ScrollFrame(self.content, bg=Colors.BG, width=370)
        scroll.pack(side="left", fill="y", padx=(0, 4))
        left = Card(scroll.inner, padding=18)
        left.pack(fill="both", expand=True, padx=(0, 10))
        b = left.body

        def pair(parent, text_a, key_a, text_b, key_b, width=14):
            row = tk.Frame(parent, bg=Colors.CARD)
            row.pack(fill="x", pady=(0, 8))
            for text, key in ((text_a, key_a), (text_b, key_b)):
                col = tk.Frame(row, bg=Colors.CARD)
                col.pack(side="left", padx=(0, 10))
                field_label(col, text).pack(anchor="w")
                Field(col, v[key], width=width).pack(pady=(3, 0))

        pair(b, "PREFIX", "prefix", "SUFFIX", "suffix")
        checkbox(b, "Sequential numbering", v["use_numbering"], bg=Colors.CARD).pack(anchor="w", pady=(4, 6))
        pair(b, "START AT", "start_number", "DIGITS", "digits", width=8)
        checkbox(b, "Keep original name (append number)", v["keep_original_name"], bg=Colors.CARD).pack(anchor="w", pady=(0, 10))
        pair(b, "FIND TEXT", "find_text", "REPLACE WITH", "replace_text")
        checkbox(b, "Remove spaces", v["remove_spaces"], bg=Colors.CARD).pack(anchor="w", pady=(0, 10))
        field_label(b, "LETTER CASE").pack(anchor="w", pady=(0, 4))
        Segmented(b, v["case_mode"], CASE_MODES).pack(anchor="w")
        field_label(b, "IF A NAME ALREADY EXISTS").pack(anchor="w", pady=(12, 4))
        Segmented(b, v["conflict"], CONFLICT_POLICIES).pack(anchor="w")
        label(b, "Original files are never overwritten - clashing names get “ (1)”, “ (2)”…", 8, fg=Colors.TEXT2,
              bg=Colors.CARD, wraplength=310).pack(anchor="w", pady=(4, 0))
        self.copy_btn = RoundedButton(b, "Rename & copy to output folder", lambda: app.start_batch("rename_copy"),
                                      height=40, icon="✎")
        self.copy_btn.pack(fill="x", pady=(16, 6))
        RoundedButton(b, "Rename original files in place", lambda: app.start_batch("rename_move"),
                      style="danger", height=36).pack(fill="x")
        label(b, "The Converter, Resizer and Compressor pages apply these naming rules too.", 8, fg=Colors.TEXT2,
              bg=Colors.CARD, wraplength=310).pack(anchor="w", pady=(10, 0))

        right = Card(self.content, padding=18)
        right.pack(side="left", fill="both", expand=True)
        top = tk.Frame(right.body, bg=Colors.CARD)
        top.pack(fill="x", pady=(0, 8))
        label(top, "Preview", 12, "bold", bg=Colors.CARD).pack(side="left")
        Segmented(top, self.preview_mode, [("rename_copy", "Rename only"), ("convert", "With conversion")],
                  command=self.on_options_changed).pack(side="right")
        self.msg = label(right.body, "", 9, fg=Colors.ERROR, bg=Colors.CARD)
        self.msg.pack(anchor="w")
        wrap = tk.Frame(right.body, bg=Colors.CARD)
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=("n", "old", "new", "note"), show="headings", style="Modern.Treeview")
        for col, text, w, stretch in (("n", "#", 50, False), ("old", "Original name", 220, True),
                                      ("new", "New name", 240, True), ("note", "Note", 240, True)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="w", stretch=stretch)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview, style="Modern.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("warn", foreground=Colors.WARNING)
        self.tree.tag_configure("skip", foreground=Colors.TEXT2)

    def on_show(self) -> None:
        self.on_options_changed()

    def on_store_changed(self) -> None:
        self.on_options_changed()

    def on_options_changed(self) -> None:
        if not self.is_current():
            return
        self.tree.delete(*self.tree.get_children())
        opts, err = self.app.try_get_options()
        self.msg.configure(text=err)
        if opts is None:
            return
        items = self.app.store.items[:2000]
        mode = self.preview_mode.get()
        for i, task in enumerate(build_plan(items, opts, mode), start=1):
            tag = ("skip",) if task.skip else (("warn",) if task.note else ())
            self.tree.insert("", "end", values=(i, task.item.name, task.dest.name, task.note), tags=tag)
