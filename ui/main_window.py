"""Main application window: layout, navigation, shared state and batch control."""
from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from dataclasses import fields, replace
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable, Optional

from PIL import ImageTk

from core.file_manager import build_plan, collect_files, probe_image
from core.image_processor import BatchProcessor
from core.options import JobOptions
from core.state import AppState
from ui.about_page import AboutPage
from ui.compressor_page import CompressorPage
from ui.converter_page import ConverterPage
from ui.dashboard import DashboardPage
from ui.gallery import ThumbnailService
from ui.presets_page import PresetsPage
from ui.preview_page import PreviewPage
from ui.progress_panel import ProgressPanel, ReportDialog
from ui.renamer_page import RenamerPage
from ui.resizer_page import ResizerPage
from ui.settings_page import SettingsPage
from ui.sidebar import Sidebar
from ui.widgets import (ask_text, configure_styles, fnt, install_mousewheel, make_logo, round_rect)
from utils.config_manager import ConfigManager, PresetManager
from utils.constants import (APP_NAME, DEFAULT_HEIGHT, DEFAULT_WIDTH, DEVELOPER, ICON_FONT, IS_WINDOWS,
                             MIN_HEIGHT, MIN_WIDTH, OUTPUT_DIR, Colors)
from utils.helpers import format_size, friendly_error, open_in_file_manager, path_key

log = logging.getLogger(__name__)

# Optional drag & drop support (pip install tkinterdnd2). The app works without it.
try:
    from tkinterdnd2 import TkinterDnD            # type: ignore[import-not-found]
    _RootBase: type = TkinterDnD.Tk
    HAS_DND = True
except Exception:                                  # noqa: BLE001
    _RootBase = tk.Tk
    HAS_DND = False

PAGE_CLASSES = {
    "dashboard": DashboardPage, "converter": ConverterPage, "resizer": ResizerPage,
    "compressor": CompressorPage, "renamer": RenamerPage, "preview": PreviewPage,
    "presets": PresetsPage, "settings": SettingsPage, "about": AboutPage,
}
FIELD_LABELS = {
    "jpeg_quality": "JPEG quality", "webp_quality": "WebP quality", "png_compress_level": "PNG compression level",
    "width": "Width", "height": "Height", "percent": "Percentage", "start_number": "Starting number",
    "digits": "Number of digits", "workers": "Worker threads",
}


class TitleBar(tk.Frame):
    """Custom title bar: logo, title and (on Windows) minimise / maximise / close."""

    def __init__(self, master: tk.Misc, app: "App", custom: bool) -> None:
        super().__init__(master, bg=Colors.SIDEBAR, height=44)
        self.app = app
        self.pack_propagate(False)
        self._logo_img = ImageTk.PhotoImage(make_logo(28))
        logo = tk.Label(self, image=self._logo_img, bg=Colors.SIDEBAR)
        logo.pack(side="left", padx=(14, 10))
        title = tk.Label(self, text=APP_NAME, font=fnt(11, "bold"), bg=Colors.SIDEBAR, fg=Colors.TEXT)
        title.pack(side="left")
        tk.Label(self, text=f"  by {DEVELOPER}", font=fnt(9), bg=Colors.SIDEBAR, fg=Colors.TEXT2).pack(side="left")
        if custom:
            for glyph, command, hover in (("✕", app.on_close, Colors.ERROR),
                                          ("▢", app.toggle_maximize, Colors.HOVER),
                                          ("—", app.minimize, Colors.HOVER)):
                btn = tk.Label(self, text=glyph, font=(ICON_FONT, 11), width=5, bg=Colors.SIDEBAR,
                               fg=Colors.TEXT, cursor="hand2")
                btn.pack(side="right", fill="y")
                btn.bind("<Button-1>", lambda e, c=command: c())
                btn.bind("<Enter>", lambda e, b=btn, h=hover: b.configure(bg=h))
                btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=Colors.SIDEBAR))
            for widget in (self, logo, title):
                widget.bind("<ButtonPress-1>", self._start_drag)
                widget.bind("<B1-Motion>", self._drag)
                widget.bind("<Double-Button-1>", lambda e: app.toggle_maximize())
        self._dx = self._dy = 0

    def _start_drag(self, event: tk.Event) -> None:
        self._dx = event.x_root - self.app.winfo_x()
        self._dy = event.y_root - self.app.winfo_y()

    def _drag(self, event: tk.Event) -> None:
        if self.app.maximized:
            self.app.toggle_maximize()
            self._dx, self._dy = self.app.winfo_width() // 2, 18
        self.app.geometry(f"+{event.x_root - self._dx}+{event.y_root - self._dy}")


class App(_RootBase):  # type: ignore[misc, valid-type]
    """The application. Pages talk to it through the public methods below."""

    def __init__(self) -> None:
        self.cfg = ConfigManager()
        Colors.apply(self.cfg.get("theme", "Dark"))
        super().__init__()
        self.title(APP_NAME)
        self.configure(bg=Colors.BG)
        self.custom_chrome = IS_WINDOWS and bool(self.cfg.get("custom_titlebar", True))
        self.maximized = False
        self._normal_geometry = ""
        self._minimized = False
        self._min_w = self._min_h = 0

        self.store = AppState()
        self.presets = PresetManager()
        self.ui_queue: "queue.Queue[tuple]" = queue.Queue()
        self.option_job: Optional[str] = None
        self.current_page = ""
        self._importing = False
        self._import_added = 0
        self._run_mode = "convert"
        self._run_opts: Optional[JobOptions] = None

        self._setup_window()
        configure_styles(self)
        self._build_vars(self.cfg.startup_options())
        self.batch = BatchProcessor(lambda kind, **kw: self.ui_queue.put(("batch", kind, kw)))
        self.thumbs = ThumbnailService(self.post)
        self._build_layout()
        install_mousewheel(self)
        self._bind_shortcuts()
        self.show_page("dashboard")
        self.set_status("Ready")
        self.after(40, self._pump)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if self.custom_chrome:
            self.after(80, self._fix_taskbar)
            self.bind("<Map>", self._on_map)

    # ------------------------------------------------------------------ window setup
    def _setup_window(self) -> None:
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        saved = self.cfg.get("window", {})
        w = int(saved.get("width", DEFAULT_WIDTH))
        h = int(saved.get("height", DEFAULT_HEIGHT))
        self._min_w, self._min_h = min(MIN_WIDTH, sw), min(MIN_HEIGHT, sh)
        w = max(self._min_w, min(w, sw - 40))
        h = max(self._min_h, min(h, sh - 80))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(self._min_w, self._min_h)
        try:
            self._icon = ImageTk.PhotoImage(make_logo(64))
            self.iconphoto(True, self._icon)
        except Exception:                                   # noqa: BLE001 - icon is cosmetic
            pass
        if self.custom_chrome:
            self.overrideredirect(True)
        else:
            self._dark_native_titlebar()

    def _dark_native_titlebar(self) -> None:
        if not IS_WINDOWS or Colors.name == "Light":
            return
        try:
            import ctypes
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            value = ctypes.c_int(1)
            for attribute in (20, 19):                      # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old id)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value),
                                                           ctypes.sizeof(value))
        except Exception:                                   # noqa: BLE001 - purely cosmetic
            pass

    def _fix_taskbar(self) -> None:
        """Make a borderless window appear in the Windows taskbar."""
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            style = (style & ~0x00000080) | 0x00040000      # remove TOOLWINDOW, add APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, style)
            self.withdraw()
            self.after(10, self.deiconify)
        except Exception:                                   # noqa: BLE001
            log.warning("Could not adjust taskbar style", exc_info=True)

    def minimize(self) -> None:
        self.update_idletasks()
        self.overrideredirect(False)                        # a borderless window cannot be iconified on Windows
        self._minimized = True
        self.iconify()

    def _on_map(self, event: tk.Event) -> None:
        if event.widget is self and self._minimized:
            self._minimized = False
            self.after(10, lambda: (self.overrideredirect(True), self._fix_taskbar()))

    def toggle_maximize(self) -> None:
        if self.maximized:
            self.geometry(self._normal_geometry)
            self.maximized = False
            return
        self._normal_geometry = self.geometry()
        x, y, w, h = self._work_area()
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.maximized = True

    def _work_area(self) -> tuple[int, int, int, int]:
        if IS_WINDOWS:
            try:
                import ctypes
                import ctypes.wintypes
                rect = ctypes.wintypes.RECT()
                ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)   # SPI_GETWORKAREA
                return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
            except Exception:                               # noqa: BLE001
                pass
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    def _grip_drag(self, event: tk.Event) -> None:
        w = max(self._min_w, event.x_root - self.winfo_rootx())
        h = max(self._min_h, event.y_root - self.winfo_rooty())
        self.geometry(f"{w}x{h}")

    # ------------------------------------------------------------------------ layout
    def _build_layout(self) -> None:
        self.titlebar = TitleBar(self, self, self.custom_chrome)
        self.titlebar.pack(side="top", fill="x")
        tk.Frame(self, bg=Colors.BORDER, height=1).pack(side="top", fill="x")

        self.statusbar = tk.Frame(self, bg=Colors.SIDEBAR, height=28)
        self.statusbar.pack(side="bottom", fill="x")
        self.statusbar.pack_propagate(False)
        if self.custom_chrome:
            grip = tk.Label(self.statusbar, text="◢", font=(ICON_FONT, 10), bg=Colors.SIDEBAR, fg=Colors.TEXT2,
                            cursor="size_nw_se")
            grip.pack(side="right", padx=(0, 4))
            grip.bind("<B1-Motion>", self._grip_drag)
        self.count_label = tk.Label(self.statusbar, text="", font=fnt(9), bg=Colors.SIDEBAR, fg=Colors.TEXT2)
        self.count_label.pack(side="right", padx=14)
        self.status_label = tk.Label(self.statusbar, text="", font=fnt(9), bg=Colors.SIDEBAR, fg=Colors.TEXT2,
                                     anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True, padx=14)

        body = tk.Frame(self, bg=Colors.BG)
        body.pack(fill="both", expand=True)
        self.sidebar = Sidebar(body, self.show_page)
        self.sidebar.pack(side="left", fill="y")
        right = tk.Frame(body, bg=Colors.BG)
        right.pack(side="left", fill="both", expand=True)
        self.progress = ProgressPanel(right, self)
        self.progress.pack(side="bottom", fill="x", padx=28, pady=(0, 14))
        host = tk.Frame(right, bg=Colors.BG)
        host.pack(fill="both", expand=True)
        host.grid_rowconfigure(0, weight=1)
        host.grid_columnconfigure(0, weight=1)
        self.pages: dict[str, Any] = {}
        for key, cls in PAGE_CLASSES.items():
            page = cls(host, self)
            page.key = key
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = page
        self.gallery = self.pages["converter"].gallery
        self.gallery.enable_drop(self.import_paths)
        self._update_counts()

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.current_page = key
        page.tkraise()
        self.sidebar.set_active(key)
        page.on_show()

    # --------------------------------------------------------------------- shortcuts
    def _bind_shortcuts(self) -> None:
        self.bind("<Control-o>", lambda e: self.add_images_dialog())
        self.bind("<Control-O>", lambda e: self.add_folder_dialog())
        self.bind("<Delete>", self._on_delete_key)
        self.bind("<Control-a>", self._on_select_all)

    def _typing(self) -> bool:
        return isinstance(self.focus_get(), (tk.Entry, tk.Text, tk.Spinbox))

    def _on_delete_key(self, _event: object) -> None:
        if self.current_page == "converter" and not self._typing():
            self.remove_selected()

    def _on_select_all(self, _event: object) -> None:
        if self.current_page == "converter" and not self._typing():
            self.store.selected = [i.key for i in self.store.items]
            self.gallery.refresh_selection()
            self.changed()

    # -------------------------------------------------------------- thread-safe queue
    def post(self, fn: Callable[..., None], *args: Any) -> None:
        """Run ``fn(*args)`` on the GUI thread (safe to call from any thread)."""
        self.ui_queue.put(("call", fn, args))

    def _pump(self) -> None:
        try:
            for _ in range(300):
                message = self.ui_queue.get_nowait()
                try:
                    if message[0] == "call":
                        message[1](*message[2])
                    else:
                        self._on_batch_event(message[1], message[2])
                except Exception:                                  # noqa: BLE001 - keep the pump alive
                    log.exception("Error while handling a GUI event")
        except queue.Empty:
            pass
        self.after(40, self._pump)

    # ------------------------------------------------------------------ option vars
    def _build_vars(self, opts: JobOptions) -> None:
        self.vars: dict[str, tk.Variable] = {}
        for f in fields(JobOptions):
            value = getattr(opts, f.name)
            self.vars[f.name] = tk.BooleanVar(value=value) if isinstance(value, bool) else tk.StringVar(value=str(value))
        for var in self.vars.values():
            var.trace_add("write", self._on_option_write)

    def _on_option_write(self, *_: object) -> None:
        if self.option_job:
            self.after_cancel(self.option_job)
        self.option_job = self.after(150, self._fire_option_listeners)

    def _fire_option_listeners(self) -> None:
        self.option_job = None
        for page in self.pages.values():
            try:
                page.on_options_changed()
            except Exception:                                      # noqa: BLE001
                log.exception("Page failed to handle an options change")

    def get_options(self) -> JobOptions:
        """Read all controls into a validated JobOptions. Raises ValueError with a friendly message."""
        base = JobOptions()
        data: dict[str, Any] = {}
        for f in fields(JobOptions):
            default, raw = getattr(base, f.name), self.vars[f.name].get()
            if isinstance(default, bool):
                data[f.name] = bool(raw)
            elif isinstance(default, int):
                text = str(raw).strip()
                if text == "" and f.name in ("width", "height"):
                    data[f.name] = 0
                    continue
                try:
                    data[f.name] = int(float(text))
                except ValueError:
                    raise ValueError(f"{FIELD_LABELS.get(f.name, f.name)} must be a whole number (got '{raw}').") from None
            else:
                data[f.name] = str(raw).strip() if f.name in ("output_dir", "bg_color") else str(raw)
        opts = JobOptions.from_dict(data)
        opts.validate()
        return opts

    def try_get_options(self) -> tuple[Optional[JobOptions], str]:
        try:
            return self.get_options(), ""
        except ValueError as exc:
            return None, str(exc)

    def apply_options(self, values: dict[str, Any]) -> None:
        for key, value in values.items():
            var = self.vars.get(key)
            if var is not None:
                var.set(bool(value) if isinstance(var, tk.BooleanVar) else str(value))

    # --------------------------------------------------------------------- status bar
    def set_status(self, text: str, kind: str = "info") -> None:
        color = {"info": Colors.TEXT2, "success": Colors.SUCCESS, "error": Colors.ERROR,
                 "warn": Colors.WARNING}.get(kind, Colors.TEXT2)
        self.status_label.configure(text=text, fg=color)

    def _update_counts(self) -> None:
        n = len(self.store.items)
        sel = len(self.store.selected)
        text = f"{n} image{'s' if n != 1 else ''} · {format_size(self.store.total_size())}"
        if sel:
            text += f" · {sel} selected"
        self.count_label.configure(text=text)

    def changed(self) -> None:
        """Tell every page that the image list, selection or statistics changed."""
        self._update_counts()
        for page in self.pages.values():
            try:
                page.on_store_changed()
            except Exception:                                      # noqa: BLE001
                log.exception("Page failed to refresh")

    # ------------------------------------------------------------------ image import
    def add_images_dialog(self) -> None:
        exts = "*.png *.jpg *.jpeg *.jpe *.jfif *.bmp *.dib *.gif *.tif *.tiff *.webp *.ico *.cur *.ppm *.pgm *.pbm *.tga *.apng *.jp2 *.avif"
        paths = filedialog.askopenfilenames(parent=self, title="Add images",
                                            filetypes=[("Images", exts), ("All files", "*.*")])
        if paths:
            self.import_paths(list(paths))

    def add_folder_dialog(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="Add a folder of images", mustexist=True)
        if folder:
            self.import_paths([folder])

    def import_paths(self, paths: list[str]) -> None:
        if self._importing:
            self.set_status("Still importing - please wait a moment…", "warn")
            return
        self._importing, self._import_added = True, 0
        recursive = bool(self.cfg.get("include_subfolders", True))
        known = {i.key for i in self.store.items}
        self.set_status("Scanning for images…")

        def work() -> None:
            files = collect_files([Path(p) for p in paths], recursive)
            seen, batch, bad, dup = set(known), [], [], 0
            for f in files:
                key = path_key(f)
                if key in seen:
                    dup += 1
                    continue
                seen.add(key)
                try:
                    batch.append(probe_image(f))
                except Exception as exc:                           # noqa: BLE001 - bad files are reported, not fatal
                    bad.append((f.name, friendly_error(exc)))
                    continue
                if len(batch) >= 40:
                    self.post(self._add_items, batch)
                    batch = []
            if batch:
                self.post(self._add_items, batch)
            self.post(self._import_done, len(files), dup, bad)

        threading.Thread(target=work, daemon=True, name="importer").start()

    def _add_items(self, items: list) -> None:
        added = self.store.add(items)
        self._import_added += len(added)
        self.gallery.add_items(added)
        if added and not self.store.selected:
            self.store.selected = [added[0].key]
            self.gallery.refresh_selection()
        self.set_status(f"Importing… {len(self.store.items)} images")
        self.changed()

    def _import_done(self, found: int, dup: int, bad: list) -> None:
        self._importing = False
        if found == 0:
            self.set_status("No supported images found.", "warn")
            messagebox.showinfo("No images found", "No supported image files were found in the selection.", parent=self)
            return
        msg = f"Added {self._import_added} image{'s' if self._import_added != 1 else ''}"
        if dup:
            msg += f" · {dup} duplicate{'s' if dup != 1 else ''} skipped"
        if bad:
            msg += f" · {len(bad)} could not be read"
        self.set_status(msg, "warn" if bad else "success")
        if bad:
            lines = "\n".join(f"• {name}: {why}" for name, why in bad[:8])
            more = f"\n…and {len(bad) - 8} more." if len(bad) > 8 else ""
            messagebox.showwarning("Some files were skipped", f"These files could not be imported:\n\n{lines}{more}",
                                   parent=self)
        self.changed()

    def remove_images(self, keys: list[str]) -> None:
        if self.batch.running:
            self.set_status("Cannot remove images while processing.", "warn")
            return
        self.store.remove(keys)
        self.gallery.remove_items(keys)
        self.set_status(f"Removed {len(keys)} image{'s' if len(keys) != 1 else ''}")
        self.changed()

    def remove_selected(self) -> None:
        if not self.store.selected:
            self.set_status("Select one or more images first (Ctrl+click for several).", "warn")
            return
        self.remove_images(list(self.store.selected))

    def clear_images(self) -> None:
        if not self.store.items or self.batch.running:
            return
        if len(self.store.items) > 10 and not messagebox.askyesno(
                "Clear list", f"Remove all {len(self.store.items)} images from the list?\n(Your files are not deleted.)",
                parent=self):
            return
        self.store.clear()
        self.gallery.clear()
        self.set_status("Image list cleared")
        self.changed()

    def select_item(self, key: str, additive: bool = False) -> None:
        sel = self.store.selected
        if additive:
            if key in sel:
                sel.remove(key)
            else:
                sel.append(key)
        else:
            self.store.selected = [key]
        self.gallery.refresh_selection()
        item = self.store.primary()
        if item is not None:
            if item.status == "failed":
                self.set_status(f"{item.name}: {item.message}", "error")
            else:
                self.set_status(f"{item.name} - {item.format}, {item.width}×{item.height}, {format_size(item.size)}")
        self.changed()

    # -------------------------------------------------------------- output folders
    def browse_output_dir(self) -> None:
        current = self.vars["output_dir"].get().strip()
        initial = current if current and Path(current).is_dir() else str(OUTPUT_DIR)
        folder = filedialog.askdirectory(parent=self, title="Choose output folder", initialdir=initial)
        if folder:
            self.vars["output_dir"].set(folder)
            self.vars["save_in_original"].set(False)

    def new_output_folder(self) -> None:
        name = ask_text(self, "New output folder", "Name of the new folder (created inside the current output folder):",
                        "converted", "Create")
        if not name:
            return
        current = self.vars["output_dir"].get().strip()
        parent = Path(current) if current else OUTPUT_DIR
        target = parent / name
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Cannot create folder", friendly_error(exc), parent=self)
            return
        self.vars["output_dir"].set(str(target))
        self.vars["save_in_original"].set(False)
        self.set_status(f"Output folder: {target}", "success")

    def open_output_folder(self) -> None:
        opts, _ = self.try_get_options()
        target = Path(opts.output_dir) if opts and opts.output_dir else OUTPUT_DIR
        summary = self.store.last_summary
        if summary:
            done = [r for r in summary["results"] if r.status == "success" and r.dest]
            if done:
                target = done[0].dest.parent
        try:
            open_in_file_manager(target)
        except Exception as exc:                                  # noqa: BLE001
            messagebox.showerror("Cannot open folder", friendly_error(exc), parent=self)

    # ------------------------------------------------------------------- batch control
    def start_batch(self, mode: str = "convert") -> None:
        if self.batch.running:
            messagebox.showinfo("Busy", "A batch is already running. Wait for it to finish or cancel it.", parent=self)
            return
        items = list(self.store.items)
        if not items:
            messagebox.showinfo("No images", "Add some images first.", parent=self)
            self.show_page("converter")
            return
        try:
            opts = self.get_options()
        except ValueError as exc:
            messagebox.showerror("Please check your settings", str(exc), parent=self)
            return
        if mode == "rename_move":
            opts = replace(opts, save_in_original=True)
            if not (opts.prefix or opts.suffix or opts.use_numbering or opts.find_text or opts.remove_spaces
                    or opts.case_mode != "keep"):
                messagebox.showinfo("Nothing to rename", "Set at least one renaming rule first.", parent=self)
                return
        if not opts.save_in_original:
            try:
                Path(opts.output_dir or OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                messagebox.showerror("Invalid output folder", f"{friendly_error(exc)}\n\n{opts.output_dir}", parent=self)
                return
        where = "next to the original files" if opts.save_in_original else str(Path(opts.output_dir or OUTPUT_DIR))
        if mode == "rename_move":
            question = (f"Rename {len(items)} original file(s) on disk?\n\nThis changes the real file names and "
                        f"cannot be undone automatically.")
        elif self.cfg.get("confirm_before_convert", True):
            what = "Process" if mode == "convert" else "Copy and rename"
            question = f"{what} {len(items)} image(s)?\n\nOutput: {where}\nOriginals are never overwritten."
        else:
            question = ""
        if question and not messagebox.askyesno("Please confirm", question, parent=self):
            return
        for it in items:
            it.status, it.message = "pending", ""
        self.gallery.refresh_all()
        plan = build_plan(items, opts, mode)
        self._run_mode, self._run_opts = mode, opts
        self.batch.start(plan, opts, mode)
        self.set_status(f"Processing {len(items)} images…")

    def cancel_batch(self) -> None:
        if self.batch.running:
            self.batch.cancel()
            self.set_status("Cancelling - finishing the images already in progress…", "warn")

    def _on_batch_event(self, kind: str, data: dict) -> None:
        if kind == "batch_start":
            self._ok = self._failed = self._skipped = 0
            self.progress.start(data["total"])
        elif kind == "current":
            self.progress.set_current(data["name"])
        elif kind == "progress":
            result = data["result"]
            old_key = result.item.key
            self.store.record_result(result, self._run_mode)
            if result.status == "success":
                self._ok += 1
            elif result.status == "failed":
                self._failed += 1
            elif result.status == "skipped":
                self._skipped += 1
            self.progress.update_progress(data["done"], data["total"], self._ok, self._failed, self._skipped)
            if old_key != result.item.key:                         # file was renamed in place
                self.gallery.remove_items([old_key])
                self.gallery.add_items([result.item])
            else:
                self.gallery.refresh_item(old_key)
            self.changed()
        elif kind == "batch_error":
            messagebox.showerror("Processing error", data["message"], parent=self)
        elif kind == "batch_done":
            summary = data["summary"]
            self.store.last_summary = summary
            self.progress.finish(summary)
            self.changed()
            self.gallery.refresh_all()
            kind_ = "warn" if summary["failed"] or summary["was_cancelled"] else "success"
            self.set_status(f"Done: {summary['success']} succeeded, {summary['failed']} failed, "
                            f"{summary['skipped']} skipped.", kind_)
            if self.cfg.get("play_sound", False):
                self.bell()
            if self.cfg.get("notify_on_complete", True):
                self.after(150, self.show_last_report)

    def show_last_report(self) -> None:
        summary = self.store.last_summary
        if summary is None:
            messagebox.showinfo("No report yet", "Run a conversion first.", parent=self)
            return
        ReportDialog(self, summary, self.open_output_folder).show(resizable=True)

    # ------------------------------------------------------------------------ closing
    def on_close(self) -> None:
        if self.batch.running:
            if not messagebox.askyesno("Processing in progress",
                                       "Images are still being processed. Cancel and exit?", parent=self):
                return
            self.batch.cancel()
            self.batch.wait(3.0)
        try:
            if not self.maximized:
                self.cfg.data["window"] = {"width": self.winfo_width(), "height": self.winfo_height()}
            if self.cfg.get("auto_save_settings", True):
                opts, _ = self.try_get_options()
                if opts is not None:
                    self.cfg.data["last_options"] = opts.to_dict()
            self.cfg.save()
        except Exception:                                          # noqa: BLE001
            log.exception("Could not save settings on exit")
        self.thumbs.shutdown()
        self.destroy()
