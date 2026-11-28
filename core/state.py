"""Shared, GUI-independent application state (image list, statistics, activity log)."""
from __future__ import annotations

from collections import deque
from typing import Optional

from core.file_manager import ImageItem
from core.image_processor import JobResult
from utils.helpers import format_size, now_str, percent_change


class AppState:
    def __init__(self) -> None:
        self.items: list[ImageItem] = []
        self._index: dict[str, ImageItem] = {}
        self.selected: list[str] = []          # keys; the last one is the 'primary' selection
        self.added_total = 0
        self.converted = 0
        self.failed = 0
        self.orig_bytes = 0
        self.out_bytes = 0
        self.activity: deque[dict] = deque(maxlen=60)
        self.last_summary: Optional[dict] = None

    # -- image list -----------------------------------------------------------------
    def has(self, key: str) -> bool:
        return key in self._index

    def get(self, key: str) -> Optional[ImageItem]:
        return self._index.get(key)

    def add(self, items: list[ImageItem]) -> list[ImageItem]:
        """Add items, skipping duplicates. Returns the ones actually added."""
        added = []
        for item in items:
            if item.key in self._index:
                continue
            self._index[item.key] = item
            self.items.append(item)
            added.append(item)
        self.added_total += len(added)
        return added

    def remove(self, keys: list[str]) -> None:
        drop = set(keys)
        self.items = [i for i in self.items if i.key not in drop]
        for k in drop:
            self._index.pop(k, None)
        self.selected = [k for k in self.selected if k not in drop]

    def clear(self) -> None:
        self.items.clear()
        self._index.clear()
        self.selected.clear()

    def primary(self) -> Optional[ImageItem]:
        return self._index.get(self.selected[-1]) if self.selected else None

    def total_size(self) -> int:
        return sum(i.size for i in self.items)

    # -- results ------------------------------------------------------------------------
    def record_result(self, result: JobResult, mode: str) -> None:
        item = result.item
        old_key = item.key
        if result.status == "success":
            item.status, item.message, item.notes = "success", result.message, result.notes
            item.out_size, item.out_dims, item.output_path = result.out_size, result.out_dims, result.dest
            if mode == "convert":
                self.converted += 1
                self.orig_bytes += item.size
                self.out_bytes += result.out_size
                change = percent_change(item.size, result.out_size)
                detail = f"→ {result.dest.name}  ({format_size(item.size)} → {format_size(result.out_size)}, {-change:+.0f}%)"
            elif mode == "rename_copy":
                detail = f"copied as {result.dest.name}"
            else:
                detail = f"renamed to {result.dest.name}"
                item.path = result.dest                      # the file really moved
                item.status, item.output_path = "pending", None
                if old_key != item.key:
                    self._index.pop(old_key, None)
                    self._index[item.key] = item
                    self.selected = [item.key if k == old_key else k for k in self.selected]
        elif result.status == "failed":
            item.status, item.message, item.notes = "failed", result.message, []
            self.failed += 1
            detail = result.message
        else:
            item.status = "skipped" if result.status == "skipped" else "pending"
            item.message = result.message
            detail = result.message
        self.activity.appendleft({"time": now_str(), "name": result.item.name, "status": result.status,
                                  "detail": detail})
