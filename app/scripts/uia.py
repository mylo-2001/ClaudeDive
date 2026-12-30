"""Reads the visible controls of a window through Windows UI Automation (COM), with ctypes only."""
from __future__ import annotations

import ctypes
from ctypes import POINTER, byref, c_int, c_long, c_void_p

TYPES = dict(enumerate(
    "Button Calendar CheckBox ComboBox Edit Hyperlink Image ListItem List Menu MenuBar MenuItem ProgressBar RadioButton "
    "ScrollBar Slider Spinner StatusBar Tab TabItem Text ToolBar ToolTip Tree TreeItem Custom Group Thumb DataGrid "
    "DataItem Document SplitButton Window Pane Header HeaderItem Table TitleBar Separator SemanticZoom AppBar".split(),
    50000))
RECT, TYPE, NAME, FOCUS, ENABLED, AUTO_ID, PASSWORD, OFFSCREEN = 30001, 30003, 30005, 30008, 30010, 30011, 30019, 30022
PROPS = (RECT, TYPE, NAME, FOCUS, ENABLED, AUTO_ID, PASSWORD, OFFSCREEN)
ole, oleaut = ctypes.windll.ole32, ctypes.windll.oleaut32


class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_byte * 16)]

    def __init__(self, s: str):
        super().__init__()
        ole.CLSIDFromString(ctypes.c_wchar_p(s), byref(self))


class VARIANT(ctypes.Structure):
    class V(ctypes.Union):
        _fields_ = [("i", c_int), ("b", ctypes.c_short), ("p", c_void_p), ("pad", ctypes.c_byte * 16)]
    _anonymous_, _fields_ = ("v",), [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("v", V)]


def call(obj: c_void_p, index: int, *args) -> None:
    table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
    types = [c_int if isinstance(a, int) else type(a) if isinstance(a, c_void_p) else c_void_p for a in args]
    hr = ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(table[index])(
        obj, *[a if isinstance(a, (int, c_void_p)) else ctypes.cast(a, c_void_p) for a in args])
    if hr < 0:
        raise OSError(f"UI Automation call {index} failed: 0x{hr & 0xFFFFFFFF:08X}")


def release(obj: c_void_p) -> None:
    if obj:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0][2])(obj)


def value(element: c_void_p, prop: int):
    v = VARIANT()
    call(element, 12, prop, byref(v))  # GetCachedPropertyValue
    try:
        if v.vt == 8:
            return ctypes.wstring_at(v.p) if v.p else ""
        if v.vt == 11:
            return bool(v.b)
        if v.vt == 3:
            return v.i
        if v.vt == 0x2005:
            data = c_void_p()
            oleaut.SafeArrayAccessData(c_void_p(v.p), byref(data))
            out = [int(x) for x in ctypes.cast(data, POINTER(ctypes.c_double))[:4]]
            oleaut.SafeArrayUnaccessData(c_void_p(v.p))
            return out
        return None
    finally:
        oleaut.VariantClear(byref(v))


def at(x: int, y: int) -> dict | None:
    """The one control under a point of the screen."""
    ole.CoInitializeEx(None, 0)
    uia, req, e = (c_void_p() for _ in range(3))
    try:
        if ole.CoCreateInstance(byref(GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1, byref(GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(uia)) < 0:
            return None
        call(uia, 20, byref(req))
        for p in PROPS:
            call(req, 3, p)
        table = ctypes.cast(uia, POINTER(POINTER(c_void_p)))[0]
        point = ctypes.c_longlong((y & 0xFFFFFFFF) << 32 | x & 0xFFFFFFFF)  # POINT by value
        if ctypes.WINFUNCTYPE(c_long, c_void_p, ctypes.c_longlong, c_void_p, c_void_p)(table[11])(uia, point, req, byref(e)) < 0 or not e:  # ElementFromPointBuildCache
            return None
        return {"name": value(e, NAME) or "", "type": TYPES.get(value(e, TYPE), "Other"), "id": value(e, AUTO_ID) or "", "password": bool(value(e, PASSWORD))}
    finally:
        for o in (e, req, uia):
            release(o)


def controls(hwnd: int, limit: int = 900, far: bool = False) -> list[dict]:
    """far: also what was scrolled out of sight. Visible controls: name, type, id, rect [x, y, width, height] in screen pixels, password, enabled, focus."""
    ole.CoInitializeEx(None, 0)
    uia, root, req, view, seen, cond, arr = (c_void_p() for _ in range(7))
    try:
        hr = ole.CoCreateInstance(byref(GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1,
                                  byref(GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(uia))
        if hr < 0:
            raise OSError(f"UI Automation is not available: 0x{hr & 0xFFFFFFFF:08X}")
        call(uia, 6, c_void_p(hwnd), byref(root))       # ElementFromHandle
        call(uia, 20, byref(req))                        # CreateCacheRequest
        for p in PROPS:
            call(req, 3, p)                              # AddProperty
        call(uia, 18, byref(view))                       # ControlViewCondition
        no = VARIANT()
        no.vt, no.b = 11, 0
        call(uia, 23, OFFSCREEN, byref(no), byref(seen))  # CreatePropertyCondition: the app itself leaves out what is not visible
        call(uia, 25, view, seen, byref(cond))           # CreateAndCondition
        call(root, 8, 4, view if far else cond, req, byref(arr))          # FindAllBuildCache, descendants
        n = c_int()
        call(arr, 3, byref(n))
        out = []
        for i in range(n.value):
            e = c_void_p()
            call(arr, 4, i, byref(e))
            try:
                r = value(e, RECT)
                if not far and (value(e, OFFSCREEN) or not r or r[2] < 2 or r[3] < 2):
                    continue
                r = r or [0, 0, 0, 0]
                out.append({"name": value(e, NAME) or "", "type": TYPES.get(value(e, TYPE), "Other"),
                            "id": value(e, AUTO_ID) or "", "rect": r, "password": bool(value(e, PASSWORD)),
                            "enabled": bool(value(e, ENABLED)), "focus": bool(value(e, FOCUS))})
            except OSError:  # this one disappeared while the app was redrawing; the others are still good
                if far:
                    raise
                continue
            finally:
                release(e)
            if len(out) >= limit:
                break
        return out
    finally:
        for o in (arr, cond, seen, view, req, root, uia):
            release(o)
