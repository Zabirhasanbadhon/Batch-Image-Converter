"""Plain-text conversion report (shown after a run and saved on request)."""
from __future__ import annotations

from datetime import datetime

from core.compressor import describe
from core.file_manager import resolve_format
from utils.constants import APP_NAME, APP_VERSION
from utils.helpers import format_size, percent_change

MODE_TITLES = {"convert": "Conversion", "rename_copy": "Rename (copy)", "rename_move": "Rename (in place)"}


def build_report(summary: dict) -> str:
    results = summary["results"]
    opts = summary["opts"]
    mode = summary["mode"]
    ok = [r for r in results if r.status == "success"]
    bad = [r for r in results if r.status == "failed"]
    skipped = [r for r in results if r.status == "skipped"]
    out = [f"{APP_NAME} v{APP_VERSION} - {MODE_TITLES.get(mode, mode)} report",
           f"Finished: {datetime.now():%Y-%m-%d %H:%M:%S}   (took {summary['elapsed']:.1f} s)",
           "=" * 72, ""]
    if summary["was_cancelled"]:
        out += ["*** The operation was cancelled before every image was processed. ***", ""]
    out += [f"Total images : {summary['total']}",
            f"Succeeded    : {len(ok)}",
            f"Failed       : {len(bad)}",
            f"Skipped      : {len(skipped)}",
            f"Cancelled    : {summary['cancelled']}"]
    if mode == "convert":
        orig, new = summary["orig_bytes"], summary["out_bytes"]
        out += ["", f"Original size : {format_size(orig)}", f"Converted size: {format_size(new)}",
                f"Space saved   : {format_size(max(0, orig - new))}  ({percent_change(orig, new):.1f}%)"]
        fmts = sorted({r.dest.suffix.upper().lstrip('.') for r in ok})
        out += [f"Output format : {opts.output_format}  ({', '.join(fmts) or '-'})"]
        if ok:
            out += [f"Compression   : {describe(resolve_format(ok[0].item, opts), opts)}"]
        if opts.resize_mode != "none":
            out += [f"Resize        : {opts.resize_mode} ({opts.width}x{opts.height}, {opts.percent}%, {opts.resample})"]
    out += ["", "SUCCESSFUL FILES", "-" * 72]
    for r in ok:
        line = f"{r.item.name}  ->  {r.dest}"
        if mode == "convert":
            line += f"   [{format_size(r.item.size)} -> {format_size(r.out_size)}, {r.out_dims[0]}x{r.out_dims[1]}]"
        out.append(line)
        out += [f"      note: {n}" for n in r.notes]
    if not ok:
        out.append("(none)")
    out += ["", "FAILED FILES", "-" * 72]
    out += [f"{r.item.path}  -  {r.message}" for r in bad] or ["(none)"]
    if skipped:
        out += ["", "SKIPPED FILES", "-" * 72] + [f"{r.item.name}  -  {r.message}" for r in skipped]
    return "\n".join(out) + "\n"
