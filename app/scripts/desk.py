"""Work around the windows: open an app, arrange windows, save or copy a picture, film a window, music keys."""
from __future__ import annotations

import lang
import ctypes
import difflib
import json
import os
import re
import subprocess
import time
from functools import cache
from types import SimpleNamespace
from ctypes import wintypes as w
from pathlib import Path
from urllib.parse import quote

import screen as s

u = ctypes.windll.user32
NOT_OPENED = re.compile(r"^uninstall|^install |installer$|κατάργηση εγκατάστασης|reload configuration", re.I)  # opened by the person; every other app opens, but screen.py types in no terminal
MEDIA = {"play": 0xB3, "next": 0xB0, "previous": 0xB1, "louder": 0xAF, "quieter": 0xAE, "mute": 0xAD}


@cache
def apps() -> list[dict]:
    """The Start menu; asked once, because it takes a second."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);Get-StartApps|ConvertTo-Json -Compress"],
                       capture_output=True, timeout=30, creationflags=0x08000000)
    return json.loads(r.stdout.decode("utf-8-sig") or "[]")


ALSO = {r"(?:φ[οω]τ[οω]|foto|photo) ?(?:μπουθ|μπουτ|μπουφ|μπους|buth|but|booth|boot)(?: (?:προ|pro))?": "photo booth pro",
        r"vs ?code|βιζουαλ στουντιο( κο+υ?ντ?)?|βι ?εσ κο+υντ": "visual studio code", r"τσατ ?τζι ?πι ?τι|chat gpt": "chatgpt", r"paint|πειντ": "ζωγραφικη", r"notepad|νοουτπαντ": "σημειωματαριο",
        r"calculator|κομπιουτερακι": "αριθμομηχανη", r"(file )?explorer|φακελοι|διαχειριση αρχειων": "εξερευνηση αρχειων", r"terminal": "τερματικο", r"task manager": "διαχειριση εργασιων", r"control panel": "πινακασ ελεγχου",
        r"cmd|command prompt": "γραμμη εντολων", r"camera": "καμερα", r"photos": "φωτογραφιεσ", r"settings": "ρυθμισεισ", r"store": "microsoft store", r"(lenovo )?vantage|βανταζ": "lenovo commercial vantage"}


def sound(t: str) -> str:
    """The consonants as they are heard, so 'βάιμπερ' finds Viber and 'ντίσκορντ' Discord."""
    t = re.sub(r"[^a-zα-ω0-9]", "", s.plain(t))
    for a, b in (("^γου", "v"), ("μπ", "b"), ("ντ", "d"), ("γκ", "g"), ("γγ", "g"), ("τζ", "g"), ("ph", "f"), ("ch", "k"), ("ck", "k"), ("sh", "s"), ("nt", "d"), ("c(?=[eiy])", "s"), ("xs", "x"), ("[cq]", "k"),
                 ("^w", "v"), ("w", ""), ("j", "g"), ("κ", "k"), ("β", "v"), ("γ", "g"), ("δ", "d"), ("ζ", "z"), ("θ", "t"), ("λ", "l"), ("μ", "m"), ("ν", "n"), ("ξ", "x"), ("π", "p"), ("ρ", "r"), ("σ", "s"), ("τ", "t"),
                 ("φ", "f"), ("χ", "h"), ("ψ", "ps"), ("[aeiouyαειουωη]", ""), (r"(.)\1+", r"\1")):
        t = re.sub(a, b, t)
    return t


asked = 0.0  # when the Start menu was read again


def find_app(name: str) -> list[dict]:
    """As below; when nothing fits, the Start menu is read again: the app may have been installed a minute ago."""
    global asked
    if not (hits := fitting(name)) and time.time() - asked > 20:
        asked = time.time()
        apps.cache_clear()
        hits = fitting(name)
    return hits


def fitting(name: str) -> list[dict]:
    """The app that is meant, best first: the exact name, its start, a word of it, the same sound. Manuals come last."""
    want = " ".join(re.findall(r"\w+", s.plain(name)))
    want = next((b for a, b in ALSO.items() if re.fullmatch(a, want)), want)
    heard, best = sound(want), []
    for a in apps():
        n = " ".join(re.findall(r"\w+", s.plain(a["Name"])))
        words = n.split()
        score = 0 if n == want else 1 if n.startswith(want + " ") else 2 if f" {want} " in f" {n} " else 3 if len(want) > 3 and want in n else 4 if len(words) > 1 and want.split() and all(x in words for x in want.split()) \
            else 5 if len(heard) > 1 and sound(n) == heard else 6 if len(heard) > 2 and len(words) < 3 and any(sound(x) == heard for x in words) else 7 if difflib.SequenceMatcher(None, n, want).ratio() > 0.8 else None
        if score is not None:
            best.append((score + (20 if re.search(r"documentation|manual|release notes|website|support cent|^uninstall|^install|faqs|module docs|εγχειριδιο", n) else 0), len(n), a["Name"], a))
    return [a for *_, a in sorted(best, key=lambda x: x[:3])]


def splash(h: int) -> bool:
    """The picture that a program shows while it loads: it has no title bar and no size border."""
    b = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(ctypes.c_void_p(h), b, 64)
    return "splash" in b.value.lower() or not u.GetWindowLongW(ctypes.c_void_p(h), -16) & 0xC40000


def open_app(name: str) -> None:
    """Starts an app from the Start menu and waits for its window."""
    if name.startswith("spotify:"):  # spotify:search:words opens the search inside the app
        os.startfile("spotify:" + quote(name[8:], safe=":"))
        print("sent to Spotify; look at its window next")
        return
    hits = find_app(name)
    if not hits:
        raise s.Stop(f"the Start menu has no app called '{name}'")
    if NOT_OPENED.search(hits[0]["Name"]):
        raise s.Stop(f"'{hits[0]['Name']}' is opened by the person")
    want = s.plain(hits[0]["Name"])
    for h in s.windows():  # already open: bring it to the front
        if want in (s.plain(s.exe(h)), s.plain(s.title(h))) or s.plain(s.title(h)).endswith("- " + want):
            s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
            print(f"was open: {s.title(h)}")
            return
    before = set(s.windows())
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + hits[0]["AppID"]])
    end = time.time() + 20
    while time.time() < end:
        new = [h for h in s.windows() if h not in before and s.title(h) and not splash(h)]
        if new:
            time.sleep(0.3)
            if new[0] not in s.windows():  # it was only a picture while loading
                continue
            print(f"opened: {s.title(new[0])}")
            return
        time.sleep(0.15)
    print(f"started {hits[0]['Name']}; no new window appeared (it may have used one that was open)")


def arrange(layout: str, titles: list[str]) -> None:
    """Puts windows side by side on the monitor where the first one is. Nothing is closed."""
    hs = [s.find(t) for t in titles]

    class INFO(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("monitor", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]
    u.MonitorFromWindow.restype = ctypes.c_void_p
    i = INFO(ctypes.sizeof(INFO))
    u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromWindow(ctypes.c_void_p(hs[0]), 2)), ctypes.byref(i))
    x, y, ww, hh = i.work.left, i.work.top, i.work.right - i.work.left, i.work.bottom - i.work.top
    n = len(hs)
    cols = {"left": 2, "right": 2, "full": 1, "columns": n, "grid": 2 if n < 5 else 3}[layout]
    rows = -(-n // cols) if layout == "grid" else 1
    for k, h in enumerate(hs):
        cell = k + 1 if layout == "right" else k
        c, r = cell % cols, cell // cols if layout == "grid" else 0
        u.ShowWindow(ctypes.c_void_p(h), 4 if u.IsIconic(ctypes.c_void_p(h)) else 1 if u.IsZoomed(ctypes.c_void_p(h)) else 4)
        outer, inner = s.rect(h), w.RECT()  # Windows adds invisible borders around the visible frame
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 9, ctypes.byref(inner), ctypes.sizeof(inner))
        left, top = inner.left - outer[0], inner.top - outer[1]
        right, bottom = outer[0] + outer[2] - inner.right, outer[1] + outer[3] - inner.bottom
        cw, ch = ww // cols, hh // rows
        u.SetWindowPos(ctypes.c_void_p(h), None, x + c * cw - left, y + r * ch - top, cw + left + right,
                       ch + top + bottom, 0x4 | 0x10)
        print(f"placed: {s.title(h)}")


def shot(h: int, path: Path, area: list[int] | None, copy: bool) -> None:
    from PIL import Image
    s.picture(h, path)
    if area:
        with Image.open(path) as im:
            part = im.crop((area[0], area[1], area[0] + area[2], area[1] + area[3]))
        part.save(path)
    if copy:
        import io

        import win32clipboard as c
        out = io.BytesIO()
        Image.open(path).convert("RGB").save(out, "BMP")
        c.OpenClipboard()
        try:
            c.EmptyClipboard()
            c.SetClipboardData(c.CF_DIB, out.getvalue()[14:])
        finally:
            c.CloseClipboard()
    print(f"picture: {path}" + (" (also copied, paste with ctrl+v)" if copy else ""))


def film(h: int, path: Path, seconds: float) -> None:
    """Films one window, not the whole screen, with a visible sign while it runs."""
    import cv2
    import numpy as np
    from PIL import Image
    fps, seconds = 15, min(60.0, max(0.5, seconds))
    still = s.STATE / "film.bmp"
    friend = s.Companion(True)
    _, _, ww, hh = s.rect(h)
    size = (ww // 2 * 2, hh // 2 * 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = None
    for api, code in ((cv2.CAP_MSMF, "H264"), (cv2.CAP_MSMF, "avc1"), (cv2.CAP_FFMPEG, "mp4v")):
        out = cv2.VideoWriter(str(path), api, cv2.VideoWriter_fourcc(*code), fps, size)
        if out.isOpened():
            break
    if not out.isOpened():
        friend.close()
        raise s.Stop("Windows could not start the video encoder")
    try:
        friend.tell("wait", own=lang.say("Γράφω βίντεο", "Recording"))
        start, n = time.time(), 0
        while n < seconds * fps:
            s.picture(h, still)
            with Image.open(still) as im:
                a = np.asarray(im.convert("RGB"))[:size[1], :size[0], ::-1]
            if a.shape[:2] != (size[1], size[0]):
                raise s.Stop("the window changed size while filming")
            due = min(int(seconds * fps), int((time.time() - start) * fps) + 1)
            while n < due:  # a slow frame is repeated, so the film keeps real time
                out.write(np.ascontiguousarray(a))
                n += 1
            time.sleep(max(0, start + n / fps - time.time()))
        friend.tell("done")
    finally:
        out.release()
        still.unlink(missing_ok=True)
        friend.close()
    print(f"film: {path} ({seconds:g} s)")


def media(key: str, times: int) -> None:
    for _ in range(max(1, min(25, times))):
        u.keybd_event(MEDIA[key], 0, 1, 0)
        u.keybd_event(MEDIA[key], 0, 3, 0)
        time.sleep(0.03)
    print(f"sent: {key}")
