"""Linux and Mac: one key for the whole desktop. Held, ClaudeDive hears only that; pressed for a moment, the field opens.
It is a process of its own and says "ready", "down" and "up", nothing else. It sees no other key: the system tells it only about this one. Ends with its parent."""
from __future__ import annotations

import os
import sys
import threading
import time

MAC = sys.platform == "darwin"
NAME = "Ctrl+Option+D" if MAC else "Ctrl+Alt+Space"


def tell(word: str) -> None:
    print(word, flush=True)


def linux() -> None:
    if os.environ.get("WAYLAND_DISPLAY"):  # there a key can be held only for the program in front
        return tell("taken")
    from Xlib import XK, X, display, error
    d = display.Display()
    root, code, bad = d.screen().root, d.keysym_to_keycode(XK.XK_space), []
    d.set_error_handler(lambda e, *a: bad.append(e))
    for extra in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):  # with Caps Lock or Num Lock on it is another combination
        root.grab_key(code, X.ControlMask | X.Mod1Mask | extra, False, X.GrabModeAsync, X.GrabModeAsync)
    d.sync()
    if bad:
        return tell("taken")
    tell("ready")
    down = False
    while True:
        e = d.next_event()
        if e.type == X.KeyPress and not down:
            down = True
            tell("down")
        elif e.type == X.KeyRelease and down:
            time.sleep(.02)  # a key that is held repeats itself as up and down at the same moment
            if d.pending_events():
                n = d.next_event()
                if n.type == X.KeyPress and abs(n.time - e.time) < 3:
                    continue
            down = False
            tell("up")


def mac() -> None:
    import ctypes
    from ctypes import util

    from AppKit import NSApplication, NSApplicationActivationPolicyProhibited
    c = ctypes.CDLL(util.find_library("Carbon"))
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyProhibited)

    class Kind(ctypes.Structure):
        _fields_ = [("group", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

    class Id(ctypes.Structure):
        _fields_ = [("sign", ctypes.c_uint32), ("id", ctypes.c_uint32)]
    do = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    c.GetEventKind.argtypes, c.GetEventKind.restype = [ctypes.c_void_p], ctypes.c_uint32
    c.GetApplicationEventTarget.restype = ctypes.c_void_p
    c.InstallEventHandler.argtypes = [ctypes.c_void_p, do, ctypes.c_ulong, ctypes.POINTER(Kind), ctypes.c_void_p, ctypes.c_void_p]
    c.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, Id, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    hear = do(lambda a, e, b: (tell("down" if c.GetEventKind(e) == 5 else "up"), 0)[1])
    group = int.from_bytes(b"keyb", "big")
    to, ref = c.GetApplicationEventTarget(), ctypes.c_void_p()
    if c.InstallEventHandler(to, hear, 2, (Kind * 2)(Kind(group, 5), Kind(group, 6)), None, None) or c.RegisterEventHotKey(2, 0x1000 | 0x0800, Id(int.from_bytes(b"cdiv", "big"), 1), to, 0, ctypes.byref(ref)):
        return tell("taken")
    tell("ready")
    app.run()


def main() -> None:
    threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
    try:
        mac() if MAC else linux()
    except Exception as e:  # noqa: BLE001 - without this key everything else still works
        print("talkkey", type(e).__name__, file=sys.stderr, flush=True)
        tell("taken")


if __name__ == "__main__":
    main()
