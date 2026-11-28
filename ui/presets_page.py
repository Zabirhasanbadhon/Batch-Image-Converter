"""Presets page: create, load, rename and delete conversion presets."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Any, Optional

from ui.widgets import Card, Page, RoundedButton, ask_text, fnt, label
from utils.constants import FORMAT_LABELS, RESIZE_MODES, Colors


def describe_preset(p: dict[str, Any]) -> list[tuple[str, str]]:
    fmt = p.get("output_format", "JPEG")
    rows = [("Output format", FORMAT_LABELS.get(fmt, fmt))]
    if fmt in ("JPEG", "ORIGINAL"):
        extras = [n for n, k in (("optimized", "jpeg_optimize"), ("progressive", "jpeg_progressive")) if p.get(k)]
        rows.append(("JPEG quality", f"{p.get('jpeg_quality')}" + (f"  ({', '.join(extras)})" if extras else "")))
    if fmt in ("WEBP", "ORIGINAL"):
        rows.append(("WebP", "lossless" if p.get("webp_lossless") else f"quality {p.get('webp_quality')}"))
    if fmt in ("PNG", "ORIGINAL"):
        rows.append(("PNG", f"level {p.get('png_compress_level')}" + (", optimized" if p.get("png_optimize") else "")))
    mode = p.get("resize_mode", "none")
    names = dict(RESIZE_MODES)
    if mode == "none":
        resize = names[mode]
    elif mode == "percentage":
        resize = f"{p.get('percent')}%"
    else:
        resize = f"{names.get(mode, mode)}: {p.get('width')} × {p.get('height')}"
        if mode == "custom":
            resize += "  (keep aspect)" if p.get("keep_aspect") else "  (stretch)"
    rows.append(("Resize", resize))
    rows.append(("Resampling", str(p.get("resample", ""))))
    naming = []
    if p.get("prefix"):
        naming.append(f"prefix “{p['prefix']}”")
    if p.get("suffix"):
        naming.append(f"suffix “{p['suffix']}”")
    if p.get("use_numbering"):
        naming.append(f"numbering from {p.get('start_number')} ({p.get('digits')} digits)")
    if p.get("find_text"):
        naming.append(f"replace “{p['find_text']}” → “{p.get('replace_text', '')}”")
    if p.get("remove_spaces"):
        naming.append("remove spaces")
    if p.get("case_mode") not in (None, "keep"):
        naming.append(f"{p['case_mode']}case")
    rows.append(("File naming", ", ".join(naming) or "unchanged"))
    rows.append(("Transparency background", str(p.get("bg_color", ""))))
    return rows


class PresetsPage(Page):
    title = "Presets"
    subtitle = "Save your favourite settings and reuse them in one click"

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, app)
        self._names: list[str] = []
        left = Card(self.content, padding=14)
        left.pack(side="left", fill="y", padx=(0, 14))
        label(left.body, "Your presets", 12, "bold", bg=Colors.CARD).pack(anchor="w", pady=(0, 8))
        wrap = tk.Frame(left.body, bg=Colors.CARD)
        wrap.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(wrap, width=30, height=16, bg=Colors.SECONDARY, fg=Colors.TEXT, bd=0,
                                  highlightthickness=0, selectbackground=Colors.ACCENT, selectforeground="#FFFFFF",
                                  activestyle="none", font=fnt(11), exportselection=False)
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._show_details())
        self.listbox.bind("<Double-Button-1>", lambda e: self.apply())
        label(left.body, "★ = built-in (cannot be changed)", 8, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w", pady=(8, 0))

        right = Card(self.content, padding=20)
        right.pack(side="left", fill="both", expand=True)
        self.name_lbl = label(right.body, "", 16, "bold", bg=Colors.CARD)
        self.name_lbl.pack(anchor="w")
        self.kind_lbl = label(right.body, "", 9, fg=Colors.TEXT2, bg=Colors.CARD)
        self.kind_lbl.pack(anchor="w", pady=(0, 12))
        self.details = tk.Frame(right.body, bg=Colors.CARD)
        self.details.pack(fill="x")
        btns = tk.Frame(right.body, bg=Colors.CARD)
        btns.pack(fill="x", pady=(22, 0))
        self.apply_btn = RoundedButton(btns, "Apply preset", self.apply, icon="✔")
        self.apply_btn.pack(side="left")
        RoundedButton(btns, "Save current settings as new…", self.save_new, style="secondary").pack(side="left", padx=8)
        btns2 = tk.Frame(right.body, bg=Colors.CARD)
        btns2.pack(fill="x", pady=(10, 0))
        self.update_btn = RoundedButton(btns2, "Update with current settings", self.update_selected, style="secondary")
        self.update_btn.pack(side="left")
        self.rename_btn = RoundedButton(btns2, "Rename…", self.rename, style="secondary")
        self.rename_btn.pack(side="left", padx=8)
        self.delete_btn = RoundedButton(btns2, "Delete", self.delete, style="danger")
        self.delete_btn.pack(side="left")
        self.reload()

    # -- helpers ---------------------------------------------------------------------
    def reload(self, select: Optional[str] = None) -> None:
        pm = self.app.presets
        self._names = pm.names()
        self.listbox.delete(0, "end")
        for name in self._names:
            self.listbox.insert("end", f"{'★  ' if pm.is_builtin(name) else '     '}{name}")
        target = select if select in self._names else (self._names[0] if self._names else None)
        if target:
            idx = self._names.index(target)
            self.listbox.selection_set(idx)
            self.listbox.see(idx)
        self._show_details()

    def _selected(self) -> Optional[str]:
        sel = self.listbox.curselection()
        return self._names[sel[0]] if sel else None

    def _show_details(self) -> None:
        name = self._selected()
        for child in self.details.winfo_children():
            child.destroy()
        if name is None:
            return
        pm = self.app.presets
        builtin = pm.is_builtin(name)
        self.name_lbl.configure(text=name)
        self.kind_lbl.configure(text="Built-in preset" if builtin else "Custom preset")
        for r, (key, value) in enumerate(describe_preset(pm.get(name) or {})):
            label(self.details, key, 10, fg=Colors.TEXT2, bg=Colors.CARD, width=22).grid(row=r, column=0, sticky="w", pady=3)
            label(self.details, value, 10, bg=Colors.CARD).grid(row=r, column=1, sticky="w", pady=3)
        for btn in (self.update_btn, self.rename_btn, self.delete_btn):
            btn.set_enabled(not builtin)

    def on_show(self) -> None:
        self.reload(self._selected())

    # -- actions -------------------------------------------------------------------------
    def apply(self) -> None:
        name = self._selected()
        preset = self.app.presets.get(name) if name else None
        if preset:
            self.app.apply_options(preset)
            self.app.set_status(f"Preset “{name}” applied", "success")

    def save_new(self) -> None:
        opts, err = self.app.try_get_options()
        if opts is None:
            messagebox.showerror("Check your settings", err, parent=self)
            return
        name = ask_text(self, "Save preset", "Name for the new preset:", "My preset", "Save")
        if not name:
            return
        try:
            self.app.presets.add(name, opts)
        except ValueError as exc:
            messagebox.showerror("Cannot save preset", str(exc), parent=self)
            return
        self.reload(name)
        self.app.set_status(f"Preset “{name}” saved", "success")

    def update_selected(self) -> None:
        name = self._selected()
        if not name or self.app.presets.is_builtin(name):
            return
        opts, err = self.app.try_get_options()
        if opts is None:
            messagebox.showerror("Check your settings", err, parent=self)
            return
        if messagebox.askyesno("Update preset", f"Replace “{name}” with the current settings?", parent=self):
            self.app.presets.add(name, opts, overwrite=True)
            self.reload(name)

    def rename(self) -> None:
        name = self._selected()
        if not name or self.app.presets.is_builtin(name):
            return
        new = ask_text(self, "Rename preset", "New name:", name, "Rename")
        if not new:
            return
        try:
            self.app.presets.rename(name, new)
        except ValueError as exc:
            messagebox.showerror("Cannot rename", str(exc), parent=self)
            return
        self.reload(new)

    def delete(self) -> None:
        name = self._selected()
        if name and not self.app.presets.is_builtin(name) and messagebox.askyesno("Delete preset", f"Delete the preset “{name}”?", parent=self):
            try:
                self.app.presets.delete(name)
            except ValueError as exc:
                messagebox.showerror("Cannot delete", str(exc), parent=self)
                return
            self.reload()
