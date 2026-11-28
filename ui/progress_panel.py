"""Global progress panel (shown under every page) and the end-of-run report dialog."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, Optional

from core.report import build_report
from ui.widgets import Card, ProgressBar, RoundedButton, ThemedDialog, fnt, label
from utils.constants import Colors
from utils.helpers import format_size, percent_change


class ProgressPanel(Card):
    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, padding=12)
        self.app = app
        top = tk.Frame(self.body, bg=Colors.CARD)
        top.pack(fill="x")
        self.title = label(top, "Ready", 11, "bold", bg=Colors.CARD)
        self.title.pack(side="left")
        self.percent = label(top, "", 11, "bold", fg=Colors.ACCENT, bg=Colors.CARD)
        self.percent.pack(side="right")
        self.bar = ProgressBar(self.body, height=10)
        self.bar.pack(fill="x", pady=8)
        bottom = tk.Frame(self.body, bg=Colors.CARD)
        bottom.pack(fill="x")
        self.current = label(bottom, "Add images, choose your settings and press Convert.", 9,
                             fg=Colors.TEXT2, bg=Colors.CARD)
        self.current.pack(side="left")
        self.cancel_btn = RoundedButton(bottom, "Cancel", app.cancel_batch, style="danger", height=30, width=90)
        self.open_btn = RoundedButton(bottom, "Open output folder", app.open_output_folder, style="secondary",
                                      height=30)
        self.report_btn = RoundedButton(bottom, "Show report", app.show_last_report, style="secondary", height=30)
        self.counts = label(bottom, "", 9, "bold", fg=Colors.TEXT2, bg=Colors.CARD)
        self.counts.pack(side="right", padx=(0, 12))

    def start(self, total: int) -> None:
        self.open_btn.pack_forget()
        self.report_btn.pack_forget()
        self.cancel_btn.pack(side="right")
        self.bar.set(0)
        self.title.configure(text=f"Processing: 0 / {total} Images")
        self.percent.configure(text="Progress: 0%")
        self.current.configure(text="Starting…")
        self.counts.configure(text="")

    def set_current(self, name: str) -> None:
        self.current.configure(text=f"Processing: {name}")

    def update_progress(self, done: int, total: int, ok: int, failed: int, skipped: int) -> None:
        frac = done / total if total else 1
        self.bar.set(frac, Colors.ERROR if failed and failed == done else Colors.ACCENT)
        self.title.configure(text=f"Processing: {done} / {total} Images")
        self.percent.configure(text=f"Progress: {int(frac * 100)}%")
        self.counts.configure(text=f"✔ {ok}   ✖ {failed}   ⏭ {skipped}")

    def finish(self, summary: dict) -> None:
        self.cancel_btn.pack_forget()
        total, ok, failed = summary["total"], summary["success"], summary["failed"]
        done = total - summary["cancelled"]
        if summary["was_cancelled"]:
            self.title.configure(text=f"Cancelled: {done} / {total} Images processed")
            color = Colors.WARNING
        elif failed:
            self.title.configure(text=f"Finished with errors: {ok} succeeded, {failed} failed")
            color = Colors.WARNING
        else:
            self.title.configure(text=f"Completed: {ok} / {total} Images")
            color = Colors.SUCCESS
        self.bar.set(done / total if total else 1, color)
        self.percent.configure(text=f"Progress: {int(100 * done / total) if total else 100}%")
        self.current.configure(text=f"Finished in {summary['elapsed']:.1f} s")
        self.counts.configure(text=f"✔ {ok}   ✖ {failed}   ⏭ {summary['skipped']}")
        self.report_btn.pack(side="right", padx=(0, 8))
        self.open_btn.pack(side="right", padx=(0, 8))


class ReportDialog(ThemedDialog):
    """Summary + full report with 'Save report…' and 'Open output folder'."""

    def __init__(self, parent: tk.Misc, summary: dict, open_folder: Callable[[], None]) -> None:
        super().__init__(parent, "Processing summary")
        self.summary = summary
        self.report_text = build_report(summary)
        ok, failed = summary["success"], summary["failed"]
        icon, color = ("✔", Colors.SUCCESS) if not failed and not summary["was_cancelled"] else ("⚠", Colors.WARNING)
        head = tk.Frame(self.body, bg=Colors.CARD)
        head.pack(fill="x")
        tk.Label(head, text=icon, font=(fnt(24)[0], 26), fg=color, bg=Colors.CARD).pack(side="left", padx=(0, 12))
        text = tk.Frame(head, bg=Colors.CARD)
        text.pack(side="left")
        title = "Operation cancelled" if summary["was_cancelled"] else ("Completed" if not failed else "Completed with errors")
        label(text, title, 14, "bold", bg=Colors.CARD).pack(anchor="w")
        line = f"{ok} succeeded · {failed} failed · {summary['skipped']} skipped · {summary['elapsed']:.1f} s"
        label(text, line, 10, fg=Colors.TEXT2, bg=Colors.CARD).pack(anchor="w")
        if summary["mode"] == "convert" and ok:
            o, n = summary["orig_bytes"], summary["out_bytes"]
            label(self.body, f"{format_size(o)} → {format_size(n)}   ({percent_change(o, n):+.1f}% saved)", 10, "bold",
                  fg=Colors.ACCENT, bg=Colors.CARD).pack(anchor="w", pady=(12, 0))
        frame = tk.Frame(self.body, bg=Colors.CARD)
        frame.pack(fill="both", expand=True, pady=12)
        box = tk.Text(frame, width=92, height=18, bg=Colors.SECONDARY, fg=Colors.TEXT, relief="flat", bd=0,
                      font=("Consolas", 9), wrap="none", padx=10, pady=8, highlightthickness=1,
                      highlightbackground=Colors.BORDER)
        sb = tk.Scrollbar(frame, command=box.yview)
        box.configure(yscrollcommand=sb.set)
        box.insert("1.0", self.report_text)
        box.configure(state="disabled")
        sb.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        row = tk.Frame(self.body, bg=Colors.CARD)
        row.pack(fill="x")
        RoundedButton(row, "Close", self.destroy, width=90).pack(side="right")
        RoundedButton(row, "Save report…", self._save, style="secondary").pack(side="right", padx=8)
        if summary["mode"] != "rename_move":
            RoundedButton(row, "Open output folder", open_folder, style="secondary").pack(side="right")

    def _save(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, title="Save report", defaultextension=".txt",
                                            initialfile="conversion_report.txt",
                                            filetypes=[("Text file", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            Path(path).write_text(self.report_text, encoding="utf-8")
            messagebox.showinfo("Report saved", f"Report saved to:\n{path}", parent=self)
        except OSError as exc:
            messagebox.showerror("Could not save report", str(exc), parent=self)
