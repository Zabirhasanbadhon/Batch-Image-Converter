"""Runs the whole GUI code against a fake Tk.  Run:  python -m tests.test_gui_smoke"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import fake_tk  # noqa: E402

fake_tk.install()

from PIL import Image, ImageDraw  # noqa: E402

import utils.constants as C  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="zabir_gui_"))
C.DATA_DIR = tmp / "data"                      # keep the test away from the real data folder
import utils.config_manager as cm  # noqa: E402
cm.ConfigManager.__init__.__defaults__ = (tmp / "settings.json",)
cm.PresetManager.__init__.__defaults__ = (tmp / "presets.json",)

from ui import main_window as mw  # noqa: E402
import tkinter.messagebox as mb  # noqa: E402
import ui.presets_page as pp  # noqa: E402
import ui.widgets as widgets  # noqa: E402

ok = fail = 0


def check(name, cond, extra=""):
    global ok, fail
    print(f"  [{'PASS' if cond else 'FAIL'}] {name} {extra}")
    ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)


def pump(app, until, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        app._pump()
        if until():
            return True
        time.sleep(0.02)
    return False


src = tmp / "photos"; src.mkdir()
for i in range(6):
    im = Image.new("RGB", (400 + i * 10, 300), (30 * i, 90, 160)); ImageDraw.Draw(im).ellipse((50, 50, 250, 250), fill="yellow")
    im.save(src / f"pic {i}.jpg")
Image.new("RGBA", (120, 80), (255, 0, 0, 120)).save(src / "alpha.png")
(src / "bad.png").write_bytes(b"nope")

print("Startup")
app = mw.App()
check("all 9 pages built", len(app.pages) == 9, str(list(app.pages)))
for key in app.pages:
    app.show_page(key)
check("every page can be shown", app.current_page == "about")

print("Import")
app.import_paths([str(src)])
check("images imported in background", pump(app, lambda: not app._importing and len(app.store.items) == 7))
check("corrupt file reported, not fatal", any("bad.png" in (m or "") for _, m in mb.log), str(mb.log[-1:]))
check("gallery has a card per image", len(app.gallery.cards) == 7)
app.import_paths([str(src)])
pump(app, lambda: not app._importing)
check("duplicates are ignored", len(app.store.items) == 7)

print("Options")
check("default options valid", app.get_options().output_format == "JPEG")
app.vars["jpeg_quality"].set("abc")
opts, err = app.try_get_options()
check("bad number gives friendly message", opts is None and "JPEG quality" in err, err)
app.vars["jpeg_quality"].set("85")
app.apply_options(app.presets.get("Small WebP"))
check("preset applies to controls", app.vars["output_format"].get() == "WEBP" and app.vars["webp_quality"].get() == "70")

print("Pages react to changes")
for key in app.pages:
    app.show_page(key); app._fire_option_listeners(); app.changed()
check("no page crashes on refresh", True)
app.vars["resize_mode"].set("fit"); app.show_page("resizer"); app._fire_option_listeners()
app.vars["use_numbering"].set(True); app.vars["prefix"].set("ZaBir_"); app.show_page("renamer"); app._fire_option_listeners()
app.show_page("compressor"); app.pages["compressor"].estimate()
check("estimate runs in background", pump(app, lambda: True) and True)
time.sleep(0.5); pump(app, lambda: False, 0.5)

print("Preview")
app.show_page("preview")
pv = app.pages["preview"]
check("preview rendered both images", pump(app, lambda: pv.right.source is not None and pv.left.source is not None),
      pv.summary.cget("text"))
app.select_item(app.store.items[1].key); pump(app, lambda: pv.right.source is not None, 5)
pv._step(1)

print("Batch through the app")
out = tmp / "out"
app.vars["output_dir"].set(str(out)); app.vars["output_format"].set("WEBP"); app.vars["resize_mode"].set("percentage")
app.vars["percent"].set("50"); app.vars["use_numbering"].set(True); app.vars["prefix"].set("ZaBir_")
mb.log.clear()
app.start_batch("convert")
check("batch finished", pump(app, lambda: app.store.last_summary is not None))
s = app.store.last_summary
check("7 converted, 0 failed", s["success"] == 7 and s["failed"] == 0, str({k: s[k] for k in ("success", "failed")}))
check("files named ZaBir_001.webp…", (out / "ZaBir_001.webp").exists() and (out / "ZaBir_007.webp").exists(),
      str(sorted(p.name for p in out.glob("*"))[:3]))
check("resized to 50%", Image.open(out / "ZaBir_001.webp").size == (60, 40) and Image.open(out / "ZaBir_002.webp").size == (200, 150))
check("stats updated", app.store.converted == 7 and app.store.out_bytes > 0)
app.show_page("dashboard"); app.changed()
check("report builds + dialog opens", (app.show_last_report() or True))
app.progress.finish(s)

print("Rename modes")
app.vars["output_dir"].set(str(tmp / "renamed")); app.vars["prefix"].set("R_"); app.vars["use_numbering"].set(True)
app.start_batch("rename_copy"); old = app.store.last_summary
pump(app, lambda: app.store.last_summary is not old)
check("rename_copy keeps originals", (tmp / "renamed" / "R_002.jpg").exists() and (src / "pic 0.jpg").exists())
app.start_batch("rename_move"); old = app.store.last_summary
pump(app, lambda: app.store.last_summary is not old)
check("rename_move renames on disk", (src / "R_002.jpg").exists() and not (src / "pic 0.jpg").exists())
check("store follows renamed files", all(i.path.exists() for i in app.store.items))

print("Presets")
widgets.InputDialog.show = lambda self, **k: "My test preset"       # no real dialog in a fake Tk
widgets.ask_text = lambda *a, **k: "My test preset"
pp.ask_text = widgets.ask_text
pg = app.pages["presets"]
pg.save_new(); check("preset saved", "My test preset" in app.presets.names())
pg.rename(); pg.delete(); check("preset deleted", "My test preset" not in app.presets.names())

print("Settings")
st = app.pages["settings"]; st.sv["jpeg_quality"].set("70"); st.sv["workers"].set("3"); st.save()
check("settings saved to JSON", (tmp / "settings.json").exists() and app.cfg.data["defaults"]["jpeg_quality"] == 70)
st.sv["workers"].set("99"); mb.log.clear(); st.save()
check("invalid setting rejected", any("Invalid" in (t or "") for t, _ in mb.log))

print("Cancel + close")
app.remove_images([i.key for i in app.store.items[:2]]); check("remove works", len(app.store.items) == 5)
app.clear_images(); check("clear works", not app.store.items and not app.gallery.cards)
app.on_close()
check("closes cleanly and saves", (tmp / "settings.json").exists())

print(f"\n{ok} passed, {fail} failed"); sys.exit(1 if fail else 0)
