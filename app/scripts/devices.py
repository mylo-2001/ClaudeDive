"""Microphones and cameras, on a laptop or on a desktop computer with a headset and a webcam. Read again each time one is opened,
so what was plugged in a moment ago is there. The microphone is the one chosen in Windows (Settings, Sound), not the first of the list."""
from __future__ import annotations

import ctypes
import re
import subprocess
import uuid

PRETEND = re.compile(r"virtual|\bobs\b|snap camera|droidcam|\bir\b|infrared|hello", re.I)  # no picture of the person, or only grey


def listed() -> dict[str, list[tuple[str, str]]]:
    """{'video': [(name, address)], 'audio': [...]} in the order Windows gives them."""
    got: dict[str, list[tuple[str, str]]] = {"video": [], "audio": []}
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"], capture_output=True, timeout=15, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        return got
    kind = name = ""
    for line in r.stderr.decode("utf-8", "replace").splitlines():
        if m := re.search(r'"([^"]+)" \((audio|video|none|audio, video|video, audio)\)', line):
            name, kind = m[1], "video" if "video" in m[2] else "audio" if m[2] == "audio" else ""
            if kind:
                got[kind].append((name, name))
        elif (m := re.search(r'Alternative name "([^"]+)"', line)) and kind:
            got[kind][-1] = (name, m[1])
    return got


def chosen() -> str:
    """The id of the microphone that Windows uses, like '{BCDA8BEC-...}'; '' when there is none."""
    import laptop
    ole, call = ctypes.windll.ole32, laptop.Sound.call
    ole.CoInitializeEx(None, 0)
    guid = lambda t: (ctypes.c_byte * 16)(*[b - 256 if b > 127 else b for b in uuid.UUID(t).bytes_le])
    many, one, text = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    if ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(many)):
        return ""
    try:
        if call(many, 4, ctypes.c_int(1), ctypes.c_int(0), ctypes.byref(one)):
            return ""
        try:
            if call(one, 5, ctypes.byref(text)):
                return ""
            full = ctypes.wstring_at(text)
            ole.CoTaskMemFree(text)
            return full.rsplit(".", 1)[-1].upper()
        finally:
            call(one, 2)
    finally:
        call(many, 2)


def microphone() -> tuple[str, str] | None:
    """(name, address) of the one Windows uses, else the first real one."""
    all_ = listed()["audio"]
    want = chosen()
    return next((x for x in all_ if want and want in x[1].upper()), None) or next((x for x in all_ if not re.search(r"stereo mix|what u hear|virtual|cable output", x[0], re.I)), None) or (all_[0] if all_ else None)


def cameras() -> list[tuple[int, str]]:
    """(number for OpenCV, name), real cameras first. Empty when the list could not be read."""
    all_ = [(i, n) for i, (n, _) in enumerate(listed()["video"])]
    return sorted(all_, key=lambda x: bool(PRETEND.search(x[1])))
