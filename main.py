"""ZaBir Batch Image Converter - entry point.  Run with:  python main.py"""
from __future__ import annotations

import logging
import sys
import traceback


def main() -> int:
    from utils.constants import DATA_DIR, LOG_FILE

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("main")
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("Tkinter is not installed. On Windows re-run the Python installer and tick 'tcl/tk and IDLE'.")
        return 1
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("Pillow is missing. Install it with:  pip install -r requirements.txt")
        return 1

    from ui.main_window import App

    app = App()

    def on_error(exc_type, exc, tb) -> None:          # Tk callback errors: log them, never show a traceback
        log.error("Unhandled GUI error\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        try:
            app.set_status("An unexpected error occurred - details are in data/app.log", "error")
        except Exception:                              # noqa: BLE001
            pass

    app.report_callback_exception = on_error
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
