"""Batch renaming rules (pure functions, shared by the preview and the engine)."""
from __future__ import annotations

from core.options import JobOptions
from utils.helpers import safe_filename


def build_stem(original_stem: str, index: int, opts: JobOptions) -> str:
    """Return the new file name *without* extension.

    Order of operations:
      1. find / replace in the original name
      2. remove spaces
      3. numbering (replaces the name, or is appended when 'keep original name' is on)
      4. prefix + suffix
      5. lower / upper case for the whole name
    """
    base = original_stem
    if opts.find_text:
        base = base.replace(opts.find_text, opts.replace_text)
    if opts.remove_spaces:
        base = base.replace(" ", "")

    if opts.use_numbering:
        number = str(opts.start_number + index).zfill(opts.digits)
        base = f"{base}_{number}" if (opts.keep_original_name and base) else number

    name = f"{opts.prefix}{base}{opts.suffix}"
    if opts.case_mode == "lower":
        name = name.lower()
    elif opts.case_mode == "upper":
        name = name.upper()
    return safe_filename(name)
