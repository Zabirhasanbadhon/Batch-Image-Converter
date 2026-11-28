"""The image-processing pipeline and the threaded batch engine.

Nothing in this module imports Tkinter. The engine reports progress by calling
an ``emit(kind, **data)`` callback from worker threads; the GUI forwards those
calls through a thread-safe queue so widgets are only touched on the main thread.
"""
from __future__ import annotations

import logging
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Callable, Optional, Union

from PIL import Image, ImageOps, ImageSequence

from core.compressor import build_save_kwargs
from core.converter import has_alpha, normalize_mode, prepare_for_format, unify_frames
from core.file_manager import ImageItem, PlannedTask, resolve_format
from core.options import JobOptions
from core.resizer import resize_image
from utils.constants import ANIMATION_FORMATS
from utils.helpers import ProcessingError, friendly_error

log = logging.getLogger(__name__)
Target = Union[Path, BytesIO]
MIN_FREE_BYTES = 20 * 1024 * 1024


@dataclass
class ProcessResult:
    width: int
    height: int
    notes: list[str] = field(default_factory=list)


@dataclass
class JobResult:
    """Outcome of one task in a batch."""
    item: ImageItem
    dest: Optional[Path]
    status: str                      # success | failed | skipped | cancelled
    message: str = ""
    notes: list[str] = field(default_factory=list)
    out_size: int = 0
    out_dims: tuple[int, int] = (0, 0)
    seconds: float = 0.0


# --------------------------------------------------------------------------- #
# Single-image pipeline
# --------------------------------------------------------------------------- #
def process_image(src: Path, opts: JobOptions, fmt: str, target: Target) -> ProcessResult:
    """Open ``src``, apply resize + format preparation, and encode it into ``target``."""
    notes: list[str] = []
    with Image.open(src) as im:
        n_frames = getattr(im, "n_frames", 1)
        keep_animation = n_frames > 1 and fmt in ANIMATION_FORMATS
        icc = im.info.get("icc_profile") if im.mode in ("RGB", "RGBA", "P") else None

        if n_frames > 1 and not keep_animation:
            notes.append(f"Multi-frame image: only the first frame was saved ({fmt} cannot store animation)")
        elif keep_animation:
            notes.append(f"Animation preserved ({n_frames} frames)")

        if keep_animation:
            frames, durations = [], []
            for frame in ImageSequence.Iterator(im):
                durations.append(frame.info.get("duration", 100))
                frames.append(resize_image(normalize_mode(frame.copy()), opts))
            loop = im.info.get("loop", 0)
            frames = unify_frames(frames)
            prepared = []
            extra: dict = {}
            for fr in frames:
                fr2, extra, frame_notes = prepare_for_format(fr, fmt, opts)
                prepared.append(fr2)
                for n in frame_notes:
                    if n not in notes:
                        notes.append(n)
            first, rest = prepared[0], prepared[1:]
            kwargs = {**build_save_kwargs(fmt, opts), **extra}
            kwargs.update(save_all=True, append_images=rest, duration=durations, loop=loop)
            if fmt == "GIF":
                kwargs["disposal"] = 2
        else:
            im.seek(0)
            base = ImageOps.exif_transpose(im)
            first = resize_image(normalize_mode(base), opts)
            first, extra, frame_notes = prepare_for_format(first, fmt, opts)
            notes.extend(frame_notes)
            kwargs = {**build_save_kwargs(fmt, opts), **extra}

        if icc and fmt in ("JPEG", "PNG", "WEBP", "TIFF") and first.mode in ("RGB", "RGBA"):
            kwargs["icc_profile"] = icc

        first.save(target, format=fmt, **kwargs)
        return ProcessResult(first.width, first.height, notes)


def render_preview(item: ImageItem, opts: JobOptions) -> tuple[bytes, tuple[int, int], list[str]]:
    """Encode ``item`` in memory exactly as a real run would (used for previews/estimates)."""
    buffer = BytesIO()
    fmt = resolve_format(item, opts)
    result = process_image(item.path, opts, fmt, buffer)
    return buffer.getvalue(), (result.width, result.height), result.notes


def estimate_batch(items: list[ImageItem], opts: JobOptions, samples: int = 4) -> dict:
    """Encode a few evenly spaced images and extrapolate the total output size."""
    if not items:
        return {"original": 0, "estimated": 0, "sampled": 0, "ratio": 1.0, "errors": 0}
    step = max(1, len(items) // samples)
    chosen = items[::step][:samples]
    src_total = out_total = errors = 0
    for item in chosen:
        try:
            data, _, _ = render_preview(item, opts)
            src_total += item.size
            out_total += len(data)
        except Exception:                                # noqa: BLE001 - estimate only
            errors += 1
    ratio = out_total / src_total if src_total else 1.0
    original = sum(i.size for i in items)
    return {"original": original, "estimated": int(original * ratio), "sampled": len(chosen) - errors,
            "ratio": ratio, "errors": errors}


# --------------------------------------------------------------------------- #
# Threaded batch engine
# --------------------------------------------------------------------------- #
class BatchProcessor:
    """Runs a planned batch in a background thread pool.

    Events sent through ``emit`` (always from worker threads):
      ``batch_start`` total
      ``current``     name
      ``progress``    done, total, result (JobResult)
      ``batch_done``  summary (dict)
    """

    def __init__(self, emit: Callable[..., None]) -> None:
        self._emit = emit
        self._cancel = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def cancel(self) -> None:
        self._cancel.set()

    def wait(self, timeout: float = 3.0) -> None:
        """Block until the batch thread ends (used when the window is closed)."""
        if self._thread is not None:
            self._thread.join(timeout)

    def start(self, tasks: list[PlannedTask], opts: JobOptions, mode: str = "convert") -> None:
        if self.running:
            raise RuntimeError("A batch is already running.")
        self._cancel.clear()
        self._thread = threading.Thread(target=self._run, args=(tasks, opts, mode), daemon=True,
                                        name="batch-coordinator")
        self._thread.start()

    # -- internals ----------------------------------------------------------- #
    def _run(self, tasks: list[PlannedTask], opts: JobOptions, mode: str) -> None:
        started = time.time()
        total = len(tasks)
        results: list[JobResult] = []
        self._emit("batch_start", total=total)
        try:
            with ThreadPoolExecutor(max_workers=max(1, opts.workers)) as pool:
                futures = [pool.submit(self._work, t, opts, mode) for t in tasks]
                for done, future in enumerate(as_completed(futures), start=1):
                    result = future.result()                 # _work never raises
                    results.append(result)
                    self._emit("progress", done=done, total=total, result=result)
        except Exception as exc:                             # noqa: BLE001
            log.exception("Batch crashed")
            self._emit("batch_error", message=friendly_error(exc))
        count = lambda s: sum(1 for r in results if r.status == s)   # noqa: E731
        summary = {
            "total": total, "success": count("success"), "failed": count("failed"),
            "skipped": count("skipped"), "cancelled": count("cancelled"),
            "orig_bytes": sum(r.item.size for r in results if r.status == "success"),
            "out_bytes": sum(r.out_size for r in results if r.status == "success"),
            "elapsed": time.time() - started, "was_cancelled": self._cancel.is_set(),
            "results": results, "mode": mode, "opts": opts,
        }
        self._emit("batch_done", summary=summary)

    def _work(self, task: PlannedTask, opts: JobOptions, mode: str) -> JobResult:
        item, dest = task.item, task.dest
        t0 = time.time()
        if self._cancel.is_set():
            return JobResult(item, dest, "cancelled", "Cancelled by user")
        if task.skip:
            return JobResult(item, dest, "skipped", task.note)
        self._emit("current", name=item.name)
        tmp = dest.with_name(dest.name + ".part")
        try:
            if not item.path.exists():
                raise FileNotFoundError(str(item.path))
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ProcessingError(f"Cannot create output folder '{dest.parent}': {friendly_error(exc)}") from exc
            if shutil.disk_usage(dest.parent).free < max(MIN_FREE_BYTES, item.size * 2):
                raise ProcessingError("Not enough free disk space in the output location.")

            notes = [task.note] if task.note else []
            out_dims = (item.width, item.height)
            if mode == "convert":
                res = process_image(item.path, opts, task.fmt, tmp)
                notes.extend(res.notes)
                out_dims = (res.width, res.height)
                os.replace(tmp, dest)
            elif mode == "rename_copy":
                shutil.copy2(item.path, tmp)
                os.replace(tmp, dest)
            else:                                            # rename_move
                shutil.move(str(item.path), str(dest))
            return JobResult(item, dest, "success", "OK", notes, dest.stat().st_size, out_dims,
                             time.time() - t0)
        except Exception as exc:                             # noqa: BLE001 - one failure never stops the batch
            log.warning("Failed: %s -> %s", item.path, exc, exc_info=not isinstance(exc, ProcessingError))
            return JobResult(item, dest, "failed", friendly_error(exc), seconds=time.time() - t0)
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
