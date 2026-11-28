"""Reusable themed widgets: buttons, cards, toggles, sliders, dropdowns, dialogs..."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable, Optional, Sequence

from utils.constants import FONT, ICON_FONT, Colors


def fnt(size: int = 10, weight: str = "normal") -> tuple:
    return (FONT, size, weight)


def parent_bg(widget: tk.Misc) -> str:
    try:
        return widget.cget("bg")
    except (tk.TclError, AttributeError):
        return Colors.BG


def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float = 10, **kw) -> int:
    """Draw a rounded rectangle on a canvas."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


def watch(widget: tk.Misc, var: tk.Variable, callback: Callable[[], None]) -> Callable[[], None]:
    """Call ``callback`` whenever ``var`` changes; auto-detaches when ``widget`` is destroyed."""
    def fire(*_: object) -> None:
        try:
            callback()
        except tk.TclError:
            pass                                    # widget already gone

    trace_id = var.trace_add("write", fire)

    def stop() -> None:
        try:
            var.trace_remove("write", trace_id)
        except (tk.TclError, ValueError):
            pass

    widget.bind("<Destroy>", lambda e: stop() if e.widget is widget else None, add="+")
    return stop


# --------------------------------------------------------------------------- #
# ttk styling (combobox, treeview, scrollbars)
# --------------------------------------------------------------------------- #
def configure_styles(root: tk.Misc) -> None:
    c = Colors
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Modern.TCombobox", fieldbackground=c.SECONDARY, background=c.SECONDARY,
                    foreground=c.TEXT, arrowcolor=c.TEXT2, bordercolor=c.BORDER,
                    lightcolor=c.SECONDARY, darkcolor=c.SECONDARY, selectbackground=c.SECONDARY,
                    selectforeground=c.TEXT, padding=6, arrowsize=14)
    style.map("Modern.TCombobox",
              fieldbackground=[("readonly", c.SECONDARY), ("disabled", c.SECONDARY)],
              foreground=[("readonly", c.TEXT), ("disabled", c.TEXT2)],
              background=[("active", c.HOVER), ("readonly", c.SECONDARY)],
              bordercolor=[("focus", c.ACCENT)], arrowcolor=[("active", c.TEXT)],
              selectbackground=[("readonly", c.SECONDARY)], selectforeground=[("readonly", c.TEXT)])
    root.option_add("*TCombobox*Listbox.background", c.SECONDARY)
    root.option_add("*TCombobox*Listbox.foreground", c.TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", c.ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
    root.option_add("*TCombobox*Listbox.font", fnt(10))
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

    style.configure("Modern.Treeview", background=c.CARD, fieldbackground=c.CARD, foreground=c.TEXT,
                    borderwidth=0, rowheight=28, font=fnt(10), relief="flat")
    style.configure("Modern.Treeview.Heading", background=c.SECONDARY, foreground=c.TEXT2,
                    relief="flat", font=fnt(9, "bold"), padding=6, borderwidth=0)
    style.map("Modern.Treeview", background=[("selected", c.ACCENT)], foreground=[("selected", "#FFFFFF")])
    style.map("Modern.Treeview.Heading", background=[("active", c.HOVER)])
    style.layout("Modern.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    for orient in ("Vertical", "Horizontal"):
        name = f"Modern.{orient}.TScrollbar"
        style.configure(name, troughcolor=c.BG, background=c.BORDER, bordercolor=c.BG,
                        lightcolor=c.BORDER, darkcolor=c.BORDER, arrowcolor=c.TEXT2, relief="flat",
                        gripcount=0, arrowsize=12)
        style.map(name, background=[("active", c.HOVER), ("pressed", c.ACCENT)])


# --------------------------------------------------------------------------- #
# Basic building blocks
# --------------------------------------------------------------------------- #
def label(parent: tk.Misc, text: str = "", size: int = 10, weight: str = "normal",
          fg: Optional[str] = None, bg: Optional[str] = None, **kw) -> tk.Label:
    kw.setdefault("anchor", "w")
    kw.setdefault("justify", "left")
    return tk.Label(parent, text=text, font=fnt(size, weight), fg=fg or Colors.TEXT,
                    bg=bg or parent_bg(parent), **kw)


def icon_label(parent: tk.Misc, glyph: str, size: int = 14, fg: Optional[str] = None,
               bg: Optional[str] = None) -> tk.Label:
    return tk.Label(parent, text=glyph, font=(ICON_FONT, size), fg=fg or Colors.TEXT2,
                    bg=bg or parent_bg(parent))


class Card(tk.Frame):
    """A bordered surface. Put children in ``card.body``."""

    def __init__(self, master: tk.Misc, padding: int = 16, bg: Optional[str] = None, **kw) -> None:
        super().__init__(master, bg=bg or Colors.CARD, highlightthickness=1,
                         highlightbackground=Colors.BORDER, highlightcolor=Colors.BORDER, bd=0, **kw)
        self.body = tk.Frame(self, bg=bg or Colors.CARD)
        self.body.pack(fill="both", expand=True, padx=padding, pady=padding)


def card_title(parent: tk.Misc, text: str, subtitle: str = "") -> tk.Frame:
    frame = tk.Frame(parent, bg=parent_bg(parent))
    label(frame, text, 12, "bold").pack(anchor="w")
    if subtitle:
        label(frame, subtitle, 9, fg=Colors.TEXT2, wraplength=520).pack(anchor="w", pady=(2, 0))
    return frame


def field_label(parent: tk.Misc, text: str) -> tk.Label:
    return label(parent, text, 9, "bold", fg=Colors.TEXT2)


class RoundedButton(tk.Canvas):
    """Canvas-drawn rounded button with hover feedback."""

    def __init__(self, master: tk.Misc, text: str, command: Optional[Callable[[], None]] = None,
                 style: str = "primary", width: Optional[int] = None, height: int = 36,
                 icon: str = "", font_size: int = 10) -> None:
        self._label = f"{icon}  {text}" if icon else text
        self._style, self._command = style, command
        self._enabled, self._hover = True, False
        self._font = tkfont.Font(family=FONT, size=font_size, weight="bold")
        self._bw = width or (self._font.measure(self._label) + 40)
        self._bh = height
        self._bg_parent = parent_bg(master)
        super().__init__(master, width=self._bw, height=height, bg=self._bg_parent,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    # -- public API -----------------------------------------------------------
    def set_text(self, text: str, icon: str = "") -> None:
        self._label = f"{icon}  {text}" if icon else text
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    def set_command(self, command: Callable[[], None]) -> None:
        self._command = command

    # -- internals ----------------------------------------------------------------
    def _palette(self) -> tuple[str, str, str]:
        c = Colors
        return {
            "primary": (c.ACCENT, c.ACCENT_HOVER, "#FFFFFF"),
            "secondary": (c.SECONDARY, c.HOVER, c.TEXT),
            "danger": (c.ERROR, "#FF8A92", "#FFFFFF"),
            "success": (c.SUCCESS, "#5AD9A9", "#06281D"),
            "ghost": (self._bg_parent, c.HOVER, c.TEXT2),
        }.get(self._style, (c.ACCENT, c.ACCENT_HOVER, "#FFFFFF"))

    def _set_hover(self, value: bool) -> None:
        self._hover = value
        self._draw()

    def _on_release(self, event: tk.Event) -> None:
        if self._enabled and self._command and 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self._command()

    def _draw(self) -> None:
        self.delete("all")
        w = self.winfo_width() if self.winfo_width() > 1 else self._bw
        h = self.winfo_height() if self.winfo_height() > 1 else self._bh
        base, hover, fg = self._palette()
        if not self._enabled:
            fill, fg = Colors.SECONDARY, Colors.TEXT2
        else:
            fill = hover if self._hover else base
        round_rect(self, 0, 0, w - 1, h - 1, 10, fill=fill, outline=fill)
        self.create_text(w / 2, h / 2, text=self._label, fill=fg, font=self._font)


class Toggle(tk.Canvas):
    """Modern on/off switch bound to a BooleanVar."""

    def __init__(self, master: tk.Misc, variable: tk.BooleanVar,
                 command: Optional[Callable[[], None]] = None) -> None:
        super().__init__(master, width=42, height=24, bg=parent_bg(master), highlightthickness=0,
                         bd=0, cursor="hand2")
        self.var, self._command = variable, command
        self.bind("<Button-1>", lambda e: self.toggle())
        watch(self, variable, self._draw)
        self._draw()

    def toggle(self) -> None:
        self.var.set(not self.var.get())
        if self._command:
            self._command()

    def _draw(self) -> None:
        self.delete("all")
        on = bool(self.var.get())
        round_rect(self, 1, 2, 41, 22, 10, fill=Colors.ACCENT if on else Colors.BORDER, outline="")
        x = 31 if on else 11
        self.create_oval(x - 8, 4, x + 8, 20, fill="#FFFFFF", outline="")


def checkbox(parent: tk.Misc, text: str, variable: tk.BooleanVar, command: Optional[Callable[[], None]] = None,
             bg: Optional[str] = None) -> tk.Frame:
    frame = tk.Frame(parent, bg=bg or parent_bg(parent))
    toggle = Toggle(frame, variable, command)
    toggle.pack(side="left")
    lbl = tk.Label(frame, text=text, bg=bg or parent_bg(parent), fg=Colors.TEXT, font=fnt(10), cursor="hand2",
                   anchor="w", justify="left")
    lbl.pack(side="left", padx=(10, 0))
    lbl.bind("<Button-1>", lambda e: toggle.toggle())
    return frame


class Segmented(tk.Frame):
    """Segmented control (radio buttons) bound to a StringVar."""

    def __init__(self, master: tk.Misc, variable: tk.StringVar, options: Sequence[tuple[str, str]],
                 command: Optional[Callable[[], None]] = None) -> None:
        super().__init__(master, bg=Colors.SECONDARY, highlightthickness=1, highlightbackground=Colors.BORDER)
        self.var, self._command = variable, command
        self._labels: dict[str, tk.Label] = {}
        for value, text in options:
            lbl = tk.Label(self, text=text, font=fnt(9, "bold"), padx=12, pady=6, cursor="hand2")
            lbl.pack(side="left", padx=2, pady=2)
            lbl.bind("<Button-1>", lambda e, v=value: self._select(v))
            self._labels[value] = lbl
        watch(self, variable, self._refresh)
        self._refresh()

    def _select(self, value: str) -> None:
        self.var.set(value)
        if self._command:
            self._command()

    def _refresh(self) -> None:
        current = self.var.get()
        for value, lbl in self._labels.items():
            active = value == current
            lbl.configure(bg=Colors.ACCENT if active else Colors.SECONDARY,
                          fg="#FFFFFF" if active else Colors.TEXT2)


class LabeledSlider(tk.Frame):
    """Title + live value + slider. ``set_variable`` lets one slider serve several settings."""

    def __init__(self, master: tk.Misc, text: str, variable: tk.Variable, from_: int, to: int,
                 suffix: str = "") -> None:
        bg = parent_bg(master)
        super().__init__(master, bg=bg)
        self._suffix = suffix
        head = tk.Frame(self, bg=bg)
        head.pack(fill="x")
        self._title_lbl = label(head, text, 10, bg=bg)
        self._title_lbl.pack(side="left")
        self._value_lbl = label(head, "", 10, "bold", fg=Colors.ACCENT, bg=bg)
        self._value_lbl.pack(side="right")
        self.scale = tk.Scale(self, from_=from_, to=to, orient="horizontal", showvalue=False, resolution=1,
                              bg=bg, fg=Colors.TEXT, troughcolor=Colors.SECONDARY, highlightthickness=0,
                              bd=0, sliderrelief="flat", activebackground=Colors.ACCENT, sliderlength=18,
                              width=12, relief="flat")
        self.scale.pack(fill="x", pady=(2, 0))
        self._stop: Optional[Callable[[], None]] = None
        self.set_variable(variable)

    def set_variable(self, variable: tk.Variable, text: Optional[str] = None) -> None:
        if self._stop:
            self._stop()
        if text:
            self._title_lbl.configure(text=text)
        self.scale.configure(variable=variable)
        self._variable = variable
        self._stop = watch(self, variable, self._update)
        self._update()

    def _update(self) -> None:
        try:
            shown = int(float(self._variable.get()))
        except (ValueError, tk.TclError):
            shown = 0
        self._value_lbl.configure(text=f"{shown}{self._suffix}")


class Field(tk.Frame):
    """Bordered text entry."""

    def __init__(self, master: tk.Misc, variable: tk.StringVar, width: int = 12, justify: str = "left") -> None:
        super().__init__(master, bg=Colors.SECONDARY, highlightthickness=1,
                         highlightbackground=Colors.BORDER, highlightcolor=Colors.ACCENT)
        self.entry = tk.Entry(self, textvariable=variable, width=width, bg=Colors.SECONDARY, fg=Colors.TEXT,
                              insertbackground=Colors.TEXT, relief="flat", bd=0, highlightthickness=0,
                              font=fnt(10), justify=justify, disabledbackground=Colors.SECONDARY,
                              disabledforeground=Colors.TEXT2, selectbackground=Colors.ACCENT,
                              selectforeground="#FFFFFF")
        self.entry.pack(fill="x", padx=8, pady=6)
        self.entry.bind("<FocusIn>", lambda e: self.configure(highlightbackground=Colors.ACCENT))
        self.entry.bind("<FocusOut>", lambda e: self.configure(highlightbackground=Colors.BORDER))

    def set_enabled(self, enabled: bool) -> None:
        self.entry.configure(state="normal" if enabled else "disabled")


class Dropdown(ttk.Combobox):
    """Styled read-only dropdown mapping display labels to stored values."""

    def __init__(self, master: tk.Misc, variable: tk.StringVar, options: Sequence[tuple[str, str]],
                 width: int = 24, command: Optional[Callable[[], None]] = None) -> None:
        self._to_label = {v: t for v, t in options}
        self._to_value = {t: v for v, t in options}
        self._variable, self._command = variable, command
        super().__init__(master, state="readonly", values=[t for _, t in options], width=width,
                         style="Modern.TCombobox", font=fnt(10))
        self.bind("<<ComboboxSelected>>", self._selected)
        watch(self, variable, self._sync)
        self._sync()

    def _selected(self, _event: object = None) -> None:
        self._variable.set(self._to_value.get(self.get(), self.get()))
        self.selection_clear()
        if self._command:
            self._command()

    def _sync(self) -> None:
        self.set(self._to_label.get(self._variable.get(), self._variable.get()))

    def set_options(self, options: Sequence[tuple[str, str]]) -> None:
        self._to_label = {v: t for v, t in options}
        self._to_value = {t: v for v, t in options}
        self.configure(values=[t for _, t in options])
        self._sync()


class ProgressBar(tk.Canvas):
    """Rounded progress bar (value 0..1)."""

    def __init__(self, master: tk.Misc, height: int = 10) -> None:
        super().__init__(master, height=height, bg=parent_bg(master), highlightthickness=0, bd=0)
        self._value, self._color = 0.0, Colors.ACCENT
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, fraction: float, color: Optional[str] = None) -> None:
        self._value = max(0.0, min(1.0, fraction))
        self._color = color or Colors.ACCENT
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            return
        round_rect(self, 0, 0, w, h, h / 2, fill=Colors.SECONDARY, outline=Colors.SECONDARY)
        if self._value > 0:
            round_rect(self, 0, 0, max(h, w * self._value), h, h / 2, fill=self._color, outline=self._color)


# --------------------------------------------------------------------------- #
# Scrolling
# --------------------------------------------------------------------------- #
class ScrollFrame(tk.Frame):
    """Vertically scrollable frame. Put children in ``.inner``."""

    is_scroll_frame = True

    def __init__(self, master: tk.Misc, bg: Optional[str] = None, width: Optional[int] = None) -> None:
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, **({"width": width} if width else {}))
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                  style="Modern.Vertical.TScrollbar")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vbar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))

    def scroll_by(self, units: int) -> None:
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(units, "units")

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0)


def install_mousewheel(root: tk.Misc) -> None:
    """One global wheel handler that scrolls the ScrollFrame under the mouse pointer."""
    def target(event: tk.Event) -> Optional[ScrollFrame]:
        widget = root.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if isinstance(widget, (ttk.Treeview, tk.Listbox, tk.Text, tk.Scale)):
                return None                          # these scroll themselves
            if getattr(widget, "is_scroll_frame", False):
                return widget                        # type: ignore[return-value]
            widget = widget.master
        return None

    def on_wheel(event: tk.Event) -> None:
        frame = target(event)
        if frame is None:
            return
        if getattr(event, "num", 0) == 4:
            frame.scroll_by(-3)
        elif getattr(event, "num", 0) == 5:
            frame.scroll_by(3)
        elif event.delta:
            step = -int(event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
            frame.scroll_by(step * 3)

    root.bind_all("<MouseWheel>", on_wheel, add="+")
    root.bind_all("<Button-4>", on_wheel, add="+")
    root.bind_all("<Button-5>", on_wheel, add="+")


# --------------------------------------------------------------------------- #
# Pages and dialogs
# --------------------------------------------------------------------------- #
class Page(tk.Frame):
    """Base class for every sidebar page."""
    title = ""
    subtitle = ""
    key = ""

    def is_current(self) -> bool:
        return getattr(self.app, "current_page", "") == self.key

    def __init__(self, master: tk.Misc, app: "object") -> None:
        super().__init__(master, bg=Colors.BG)
        self.app = app
        head = tk.Frame(self, bg=Colors.BG)
        head.pack(fill="x", padx=28, pady=(22, 10))
        label(head, self.title, 20, "bold").pack(anchor="w")
        if self.subtitle:
            label(head, self.subtitle, 10, fg=Colors.TEXT2).pack(anchor="w", pady=(2, 0))
        self.content = tk.Frame(self, bg=Colors.BG)
        self.content.pack(fill="both", expand=True, padx=28, pady=(0, 18))

    def on_show(self) -> None:           # called each time the page becomes visible
        pass

    def on_store_changed(self) -> None:  # image list / statistics changed
        pass

    def on_options_changed(self) -> None:  # any setting changed
        pass


class ThemedDialog(tk.Toplevel):
    """Small modal dialog that matches the application theme."""

    def __init__(self, parent: tk.Misc, title: str) -> None:
        super().__init__(parent)
        self.withdraw()
        self._parent = parent
        self.title(title)
        self.configure(bg=Colors.CARD)
        self.transient(parent)
        self.result = None
        self.body = tk.Frame(self, bg=Colors.CARD, padx=24, pady=20)
        self.body.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda e: self.destroy())

    def show(self, resizable: bool = False):
        self.resizable(resizable, resizable)
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        x = self._parent.winfo_rootx() + max(0, (self._parent.winfo_width() - w) // 2)
        y = self._parent.winfo_rooty() + max(0, (self._parent.winfo_height() - h) // 3)
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass
        self.focus_set()
        self.wait_window(self)
        return self.result


class InputDialog(ThemedDialog):
    """Ask for one line of text."""

    def __init__(self, parent: tk.Misc, title: str, prompt: str, initial: str = "", ok_text: str = "OK") -> None:
        super().__init__(parent, title)
        label(self.body, prompt, 10, wraplength=360).pack(anchor="w", pady=(0, 8))
        self.var = tk.StringVar(value=initial)
        field = Field(self.body, self.var, width=40)
        field.pack(fill="x")
        field.entry.focus_set()
        field.entry.select_range(0, "end")
        row = tk.Frame(self.body, bg=Colors.CARD)
        row.pack(fill="x", pady=(16, 0))
        RoundedButton(row, ok_text, self._ok, width=100).pack(side="right")
        RoundedButton(row, "Cancel", self.destroy, style="secondary", width=90).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self._ok())

    def _ok(self) -> None:
        self.result = self.var.get().strip()
        self.destroy()


def ask_text(parent: tk.Misc, title: str, prompt: str, initial: str = "", ok_text: str = "OK") -> Optional[str]:
    value = InputDialog(parent, title, prompt, initial, ok_text).show()
    return value if value else None


def make_logo(size: int = 64):
    """Application logo (rounded gradient square with a 'Z') rendered with Pillow."""
    from PIL import Image, ImageDraw, ImageFont
    scale = 4
    s = size * scale
    gradient = Image.new("RGB", (s, s))
    a, b = Colors.ACCENT, Colors.ACCENT2
    ca = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    cb = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    draw = ImageDraw.Draw(gradient)
    for y in range(s):                       # simple vertical gradient
        t = y / max(1, s - 1)
        draw.line([(0, y), (s, y)], fill=tuple(int(ca[k] + (cb[k] - ca[k]) * t) for k in range(3)))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), s // 4, fill=255)
    logo = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    logo.paste(gradient, (0, 0), mask)
    d = ImageDraw.Draw(logo)
    try:
        font = ImageFont.load_default(size=int(s * 0.62))
    except TypeError:                         # very old Pillow
        font = ImageFont.load_default()
    d.text((s / 2, s / 2), "Z", fill="white", font=font, anchor="mm")
    return logo.resize((size, size), Image.Resampling.LANCZOS)
