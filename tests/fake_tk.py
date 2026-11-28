"""A minimal fake of tkinter for headless smoke tests (no display, no Tk install needed).

It records widget trees and runs variable traces, but draws nothing.  It is *strict*:
unknown attribute names raise AttributeError so typos in GUI code are caught.
"""
from __future__ import annotations

import re
import sys
import types

_ALLOWED = re.compile(
    r"^(winfo_|wm_|pack|grid|place|bind|unbind|config|after|update|focus|option_|grab_|wait_|lift|lower|tkraise|"
    r"iconify|deiconify|withdraw|title$|geometry|minsize|resizable|overrideredirect|transient|protocol|iconphoto|"
    r"mainloop|create_|delete|itemconfig|coords|yview|xview|insert|see|selection|current$|heading|column$|tag_|"
    r"state$|bell|drop_|dnd_|invoke|event_|image_|measure|bbox|select_|scan_|tk_)")


class TclError(Exception):
    pass


class Event:
    x = y = x_root = y_root = delta = num = state = 0
    widget = None


class Variable:
    def __init__(self, master=None, value=None, name=None):
        self._v, self._traces = value, []

    def get(self):
        return self._v

    def set(self, value):
        self._v = value
        for cb in list(self._traces):
            cb("v", "", "write")

    def trace_add(self, mode, cb):
        self._traces.append(cb)
        return cb

    def trace_remove(self, mode, cb):
        if cb in self._traces:
            self._traces.remove(cb)


class StringVar(Variable):
    def __init__(self, master=None, value="", name=None):
        super().__init__(master, str(value))

    def set(self, value):
        super().set(str(value))


class BooleanVar(Variable):
    def __init__(self, master=None, value=False, name=None):
        super().__init__(master, bool(value))

    def set(self, value):
        super().set(bool(value))


class Misc:
    _count = 0

    def __init__(self, master=None, *args, **kw):
        self.master = master
        self._cfg = dict(kw)
        self._kids: list = []
        self._dead = False
        self._sel: tuple = ()
        self._cur = -1
        self.tk = types.SimpleNamespace(splitlist=lambda s: s.split())
        if isinstance(master, Misc):
            master._kids.append(self)

    def __getattr__(self, name):
        if name.startswith("_") or not _ALLOWED.match(name):
            raise AttributeError(f"{type(self).__name__} has no attribute {name!r}")
        return lambda *a, **k: None

    # --- things whose return values matter ---------------------------------
    def cget(self, key):
        return self._cfg.get(key, "#000000")

    def configure(self, *a, **kw):
        self._cfg.update(kw)
    config = configure

    def __setitem__(self, k, v):
        self._cfg[k] = v

    def winfo_children(self):
        return [k for k in self._kids if not k._dead]

    def winfo_exists(self):
        return 0 if self._dead else 1

    def winfo_width(self):
        return 900

    def winfo_height(self):
        return 600

    winfo_reqwidth = winfo_width
    winfo_reqheight = winfo_height

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def winfo_x(self):
        return 0
    winfo_y = winfo_rootx = winfo_rooty = winfo_x

    def winfo_ismapped(self):
        return 1

    def winfo_containing(self, x, y):
        return None

    def destroy(self):
        self._dead = True
        for k in self._kids:
            k.destroy()

    def after(self, ms, func=None, *args):
        Misc._count += 1
        return f"after#{Misc._count}"

    def focus_get(self):
        return None

    def bind(self, *a, **k):
        return "bind"

    bind_all = bind

    def curselection(self):
        return self._sel

    def selection_set(self, i):
        self._sel = (i,)

    def current(self, i=None):
        if i is None:
            return self._cur
        self._cur = i

    def get_children(self, *a):
        return []

    def insert(self, *a, **k):
        return "iid"

    def get(self, *a):
        return self._cfg.get("text", "")

    def set(self, *a):
        pass

    def yview(self, *a):
        return (0.0, 1.0)

    def bbox(self, *a):
        return (0, 0, 10, 10)


class Tk(Misc):
    pass


class Toplevel(Misc):
    pass


for _n in ("Frame", "Label", "Canvas", "Entry", "Scale", "Text", "Listbox", "Scrollbar", "Spinbox", "Button",
           "Checkbutton", "Radiobutton"):
    globals()[_n] = type(_n, (Misc,), {})


class PhotoImage:
    def __init__(self, *a, **k):
        self.image = a[0] if a else None

    def width(self):
        return 10

    height = width


def install() -> None:
    tk = types.ModuleType("tkinter")
    for n in ("Misc", "Tk", "Toplevel", "Frame", "Label", "Canvas", "Entry", "Scale", "Text", "Listbox",
              "Scrollbar", "Spinbox", "Button", "Checkbutton", "Radiobutton", "StringVar", "BooleanVar",
              "Variable", "TclError", "Event", "PhotoImage"):
        setattr(tk, n, globals()[n])
    tk.Widget = Misc

    ttk = types.ModuleType("tkinter.ttk")
    for n in ("Combobox", "Treeview", "Scrollbar"):
        setattr(ttk, n, type(n, (Misc,), {}))

    class Style(Misc):
        def __getattr__(self, name):
            if name in ("theme_use", "map", "layout", "lookup"):
                return lambda *a, **k: None
            return super().__getattr__(name)
    ttk.Style = Style
    tk.ttk = ttk

    font = types.ModuleType("tkinter.font")

    class Font:
        def __init__(self, *a, **k):
            pass

        def measure(self, text):
            return 7 * len(text)
    font.Font = Font

    answers = types.SimpleNamespace(yes=True)
    mb = types.ModuleType("tkinter.messagebox")
    mb.log = []
    for n in ("showinfo", "showwarning", "showerror"):
        setattr(mb, n, lambda title=None, msg=None, **k: mb.log.append((title, msg)))
    mb.askyesno = lambda *a, **k: answers.yes
    fd = types.ModuleType("tkinter.filedialog")
    fd.askopenfilenames = lambda **k: ()
    fd.askdirectory = lambda **k: ""
    fd.asksaveasfilename = lambda **k: ""
    cc = types.ModuleType("tkinter.colorchooser")
    cc.askcolor = lambda **k: (None, None)
    tk.messagebox, tk.filedialog, tk.colorchooser, tk.font = mb, fd, cc, font

    pil_tk = types.ModuleType("PIL.ImageTk")
    pil_tk.PhotoImage = lambda image=None, *a, **k: PhotoImage(image)
    pil_tk.BitmapImage = PhotoImage
    import PIL
    PIL.ImageTk = pil_tk

    for name, mod in (("tkinter", tk), ("tkinter.ttk", ttk), ("tkinter.font", font), ("tkinter.messagebox", mb),
                      ("tkinter.filedialog", fd), ("tkinter.colorchooser", cc), ("PIL.ImageTk", pil_tk)):
        sys.modules[name] = mod
