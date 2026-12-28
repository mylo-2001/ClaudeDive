"""Turns the music down while ClaudeDive listens, so the microphone hears the person. Each program gets its own volume back after."""
from __future__ import annotations

import ctypes
import json
import os
import re
import uuid

import screen as s

KEEP, LOW = s.STATE / "volumes.json", 0.3
CALLS = re.compile(r"viber|teams|zoom|skype|discord|whatsapp|signal|telegram|webex")  # a talk with people stays as loud as it is
FREE: set[str] = set()  # the person chose a level for these just now: they are not turned down again in this talk
ole = ctypes.windll.ole32
P = ctypes.c_void_p


class Own(P):
    """A COM interface that is given back when nobody holds it any more."""

    def __del__(self):
        try:
            if self.value:
                p, self.value = self.value, None
                ctypes.WINFUNCTYPE(ctypes.c_ulong, P)(ctypes.cast(ctypes.cast(p, ctypes.POINTER(P))[0], ctypes.POINTER(P))[2])(p)
        except (TypeError, AttributeError, OSError):
            pass  # the program is ending


def guid(t: str):
    return (ctypes.c_byte * 16)(*[b - 256 if b > 127 else b for b in uuid.UUID(t).bytes_le])


def call(p, i: int, *a) -> int:
    table = ctypes.cast(ctypes.cast(p, ctypes.POINTER(P))[0], ctypes.POINTER(P))
    return ctypes.WINFUNCTYPE(ctypes.c_long, P, *[type(x) if isinstance(x, ctypes._SimpleCData) else P for x in a])(table[i])(p, *a)


def ask(p, what: str):
    out = Own()
    return None if call(p, 0, guid(what), ctypes.byref(out)) else out


def programs(calls: bool = False):
    """(name, volume control) of every program that has sound on the speakers."""
    ole.CoInitializeEx(None, 0)
    many, one, man, names = Own(), Own(), Own(), Own()
    if ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(many)) \
            or call(many, 4, ctypes.c_int(0), ctypes.c_int(0), ctypes.byref(one)) \
            or call(one, 3, guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), ctypes.c_uint32(23), None, ctypes.byref(man)) \
            or call(man, 5, ctypes.byref(names)):
        return
    n = ctypes.c_int()
    call(names, 3, ctypes.byref(n))
    for i in range(n.value):
        x, pid = Own(), ctypes.c_uint32()
        if call(names, 4, ctypes.c_int(i), ctypes.byref(x)):
            continue
        more, vol = ask(x, "bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), ask(x, "87CE5498-68D6-44E5-9215-6DA47EF883D8")
        if more and vol:
            call(more, 14, ctypes.byref(pid))
            if pid.value and pid.value != os.getpid() and (name := exe(pid.value)) and (calls or not CALLS.search(name)):
                yield name, vol


def exe(pid: int) -> str:
    h = s.k.OpenProcess(0x1000, False, pid)
    b, n = ctypes.create_unicode_buffer(500), ctypes.c_uint32(500)
    ok = h and s.k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n))
    s.k.CloseHandle(h)
    return b.value.rsplit("\\", 1)[-1].lower() if ok else ""


def down() -> None:
    old = json.loads(KEEP.read_text()) if KEEP.exists() else {}
    for name, vol in programs():
        if name in FREE:
            continue
        v = ctypes.c_float()
        call(vol, 4, ctypes.byref(v))
        if name not in old and v.value > LOW + .01:
            old[name] = v.value
            s.STATE.mkdir(exist_ok=True)
            KEEP.write_text(json.dumps(old))  # first on the disk: a crash must not leave the music quiet for good
        if v.value > LOW + .01 and name in old:
            call(vol, 3, ctypes.c_float(LOW), None)


def up() -> None:
    FREE.clear()
    if not KEEP.exists():
        return
    old = json.loads(KEEP.read_text())
    for name, vol in programs():
        if name in old:
            call(vol, 3, ctypes.c_float(old[name]), None)
    KEEP.unlink(missing_ok=True)
