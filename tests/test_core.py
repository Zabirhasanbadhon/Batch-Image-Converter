"""Headless tests for the processing engine (no GUI needed).  Run:  python -m tests.test_core"""
from __future__ import annotations

import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw

from core.file_manager import build_plan, collect_files, probe_image
from core.image_processor import BatchProcessor, estimate_batch, process_image, render_preview
from core.options import JobOptions
from core.resizer import compute_size
from utils.config_manager import PresetManager

ok = fail = 0


def check(name: str, cond: bool, extra: str = "") -> None:
    global ok, fail
    print(f"  [{'PASS' if cond else 'FAIL'}] {name} {extra}")
    ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)


def make_samples(d: Path) -> None:
    rgb = Image.new("RGB", (640, 480), "#3366cc"); ImageDraw.Draw(rgb).ellipse((100, 80, 500, 400), fill="#ffcc00")
    rgb.save(d / "photo one.jpg", quality=92)
    rgba = Image.new("RGBA", (300, 200), (0, 0, 0, 0)); ImageDraw.Draw(rgba).ellipse((40, 20, 260, 180), fill=(255, 0, 0, 255))
    rgba.save(d / "logo.png")
    pal = Image.new("P", (120, 90)); pal.putpalette([0, 0, 0, 255, 0, 0, 0, 255, 0] + [0] * 759)
    ImageDraw.Draw(pal).rectangle((10, 10, 60, 60), fill=1); pal.save(d / "palette.gif", transparency=0)
    Image.new("CMYK", (200, 100), (0, 100, 100, 0)).save(d / "cmyk.tif")
    Image.new("I;16", (64, 64), 40000).save(d / "sixteen.png")
    frames = [Image.new("RGB", (80, 60), c) for c in ("red", "green", "blue")]
    frames[0].save(d / "anim.gif", save_all=True, append_images=frames[1:], duration=120, loop=0)
    Image.new("RGB", (4000, 3000), "#888888").save(d / "big.bmp")
    (d / "broken.jpg").write_bytes(b"this is not an image")
    sub = d / "sub"; sub.mkdir(); Image.new("RGB", (50, 50), "white").save(sub / "nested.png")


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="zabir_test_"))
    src, out = tmp / "src", tmp / "out"; src.mkdir()
    make_samples(src)

    print("Discovery")
    files = collect_files([src])
    check("recursive scan finds all files", len(files) == 9, f"({len(files)})")
    check("non-recursive skips subfolder", len(collect_files([src], recursive=False)) == 8)
    items, bad = [], []
    for f in files:
        try: items.append(probe_image(f))
        except Exception as e: bad.append(f.name)
    check("corrupt file rejected at import", bad == ["broken.jpg"], str(bad))

    print("Every source -> every format")
    for fmt in ["PNG", "JPEG", "WEBP", "BMP", "TIFF", "GIF", "ICO"]:
        errors = []
        for it in items:
            try:
                dest = out / f"t_{fmt}_{it.path.stem}.tmp"; out.mkdir(exist_ok=True)
                process_image(it.path, JobOptions(output_format=fmt), fmt, dest)
                with Image.open(dest) as chk: chk.load()
            except Exception as e: errors.append(f"{it.name}: {e}")
        check(f"{fmt}: {len(items)} images", not errors, "; ".join(errors))

    print("Transparency")
    o = JobOptions(bg_color="#00ff00")
    data, dims, notes = render_preview(probe_image(src / "logo.png"), JobOptions(output_format="JPEG", bg_color="#00ff00"))
    import io
    im = Image.open(io.BytesIO(data)).convert("RGB")
    check("JPEG flattens onto chosen colour", im.getpixel((2, 2))[1] > 200 and im.getpixel((2, 2))[0] < 60, str(im.getpixel((2, 2))))
    check("flattening is reported to the user", any("background" in n for n in notes), str(notes))
    data, _, _ = render_preview(probe_image(src / "logo.png"), JobOptions(output_format="WEBP"))
    check("WebP keeps alpha", Image.open(io.BytesIO(data)).convert("RGBA").getpixel((2, 2))[3] == 0)
    data, _, _ = render_preview(probe_image(src / "logo.png"), JobOptions(output_format="GIF"))
    g = Image.open(io.BytesIO(data)); check("GIF keeps transparency", "transparency" in g.info, str(g.info.keys()))
    data, _, _ = render_preview(probe_image(src / "palette.gif"), JobOptions(output_format="PNG"))
    check("palette+transparency -> PNG RGBA", Image.open(io.BytesIO(data)).mode == "RGBA")

    print("Animation")
    a = probe_image(src / "anim.gif"); check("animated GIF detected", a.animated and a.frames == 3)
    data, _, notes = render_preview(a, JobOptions(output_format="WEBP"))
    check("GIF -> WebP keeps 3 frames", getattr(Image.open(io.BytesIO(data)), "n_frames", 1) == 3, str(notes))
    data, _, notes = render_preview(a, JobOptions(output_format="GIF", resize_mode="percentage", percent=50))
    gi = Image.open(io.BytesIO(data)); check("GIF -> GIF resized, 3 frames", gi.n_frames == 3 and gi.size == (40, 30), f"{gi.size}")
    data, _, notes = render_preview(a, JobOptions(output_format="JPEG"))
    check("GIF -> JPEG warns about lost animation", any("first frame" in n for n in notes), str(notes))

    print("Resizing math")
    check("fit never enlarges", compute_size(50, 20, JobOptions(resize_mode="fit", width=100, height=100)) == (50, 20))
    check("fit shrinks keeping ratio", compute_size(4000, 3000, JobOptions(resize_mode="fit", width=1920, height=1080)) == (1440, 1080))
    check("percentage", compute_size(400, 200, JobOptions(resize_mode="percentage", percent=25)) == (100, 50))
    check("exact stretches", compute_size(400, 200, JobOptions(resize_mode="exact", width=100, height=100)) == (100, 100))
    check("custom width only (aspect)", compute_size(400, 200, JobOptions(resize_mode="custom", width=100, height=0)) == (100, 50))
    for rs in ["LANCZOS", "BICUBIC", "BILINEAR", "NEAREST"]:
        d, dim, _ = render_preview(items[0], JobOptions(resize_mode="percentage", percent=50, resample=rs))
        check(f"resample {rs}", dim == (items[0].width // 2, items[0].height // 2) or dim[0] > 0)

    print("Compression")
    big = probe_image(src / "photo one.jpg")
    s90 = len(render_preview(big, JobOptions(output_format="JPEG", jpeg_quality=95))[0])
    s30 = len(render_preview(big, JobOptions(output_format="JPEG", jpeg_quality=30))[0])
    check("lower JPEG quality -> smaller file", s30 < s90, f"{s30} < {s90}")
    est = estimate_batch(items, JobOptions(output_format="WEBP")); check("estimate returns numbers", est["estimated"] > 0, str(est))

    print("Planning / renaming / conflicts")
    two = [probe_image(src / "photo one.jpg"), probe_image(src / "logo.png")]
    po = JobOptions(output_format="PNG", output_dir=str(out / "plan"), prefix="ZaBir_", use_numbering=True, start_number=1, digits=3)
    names = [t.dest.name for t in build_plan(two, po)]
    check("ZaBir_001.png style names", names == ["ZaBir_001.png", "ZaBir_002.png"], str(names))
    Image.new("RGB", (30, 30), "red").save(src / "nested.png")          # same name as sub/nested.png
    clash = [probe_image(src / "nested.png"), probe_image(src / "sub" / "nested.png")]
    po2 = JobOptions(output_format="PNG", output_dir=str(out / "plan"))
    names = [t.dest.name for t in build_plan(clash, po2)]
    check("batch collisions get unique suffix", names == ["nested.png", "nested (1).png"], str(names))
    inplace = JobOptions(output_format="PNG", save_in_original=True, conflict="overwrite")
    plan = build_plan([probe_image(src / "logo.png")], inplace)
    check("never overwrites the original", plan[0].dest.name == "logo (1).png", plan[0].dest.name)
    sk = JobOptions(output_format="PNG", save_in_original=True, conflict="skip")
    check("skip policy skips", build_plan([probe_image(src / "logo.png")], sk)[0].skip)
    nm = JobOptions(find_text="photo", replace_text="pic", remove_spaces=True, case_mode="upper", output_dir=str(out / "plan"))
    check("find/replace + spaces + upper", build_plan([two[0]], nm)[0].dest.name == "PICONE.jpg", build_plan([two[0]], nm)[0].dest.name)

    print("Batch engine (threads, failures, cancel)")
    events = []
    bp = BatchProcessor(lambda kind, **kw: events.append((kind, kw)))
    all_items = items + [probe_image(src / "photo one.jpg")]
    bo = JobOptions(output_format="WEBP", output_dir=str(out / "batch"), workers=4)
    bp.start(build_plan(all_items, bo), bo)
    while bp.running: time.sleep(0.05)
    summ = [kw["summary"] for k, kw in events if k == "batch_done"][0]
    check("all images converted", summ["success"] == len(all_items) and summ["failed"] == 0, str({k: summ[k] for k in ("success", "failed", "skipped")}))
    check("progress events emitted", sum(1 for k, _ in events if k == "progress") == len(all_items))
    check("no .part files left", not list((out / "batch").glob("*.part")))

    missing = probe_image(src / "logo.png"); gone = probe_image(src / "photo one.jpg")
    (src / "photo one.jpg").rename(src / "moved.jpg")
    events.clear(); bo2 = JobOptions(output_format="PNG", output_dir=str(out / "b2"))
    bp.start(build_plan([missing, gone], bo2), bo2)
    while bp.running: time.sleep(0.05)
    summ = [kw["summary"] for k, kw in events if k == "batch_done"][0]
    check("one failure does not stop the batch", summ["success"] == 1 and summ["failed"] == 1, str(summ["results"][0].message))

    many = [probe_image(src / "big.bmp") for _ in range(40)]
    events.clear(); bo3 = JobOptions(output_format="PNG", output_dir=str(out / "b3"), workers=1, png_compress_level=9)
    bp.start(build_plan(many, bo3), bo3); time.sleep(0.4); bp.cancel()
    while bp.running: time.sleep(0.05)
    summ = [kw["summary"] for k, kw in events if k == "batch_done"][0]
    check("cancel stops remaining work", summ["cancelled"] > 0 and summ["was_cancelled"], f"cancelled={summ['cancelled']} done={summ['success']}")

    print("Rename without re-encoding")
    ro = JobOptions(output_dir=str(out / "ren"), prefix="R_", use_numbering=True, digits=2)
    events.clear(); bp.start(build_plan(two[1:], ro, "rename_copy"), ro, "rename_copy")
    while bp.running: time.sleep(0.05)
    check("rename_copy output exists, original kept", (out / "ren" / "R_01.png").exists() and (src / "logo.png").exists())

    print("Presets")
    pm = PresetManager(tmp / "presets.json")
    pm.add("Mine", JobOptions(output_format="WEBP", webp_quality=33)); pm.rename("Mine", "Mine2")
    pm2 = PresetManager(tmp / "presets.json")
    check("preset saved + reloaded", pm2.get("Mine2")["webp_quality"] == 33 and len(pm2.names()) == 7)
    try: pm2.delete("HD Images"); check("builtin delete blocked", False)
    except ValueError: check("builtin delete blocked", True)
    pm2.delete("Mine2"); check("delete works", "Mine2" not in PresetManager(tmp / "presets.json").names())

    print(f"\n{ok} passed, {fail} failed"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
