"""Pictures and films of the screen, with the Snipping Tool of Windows or on our own.

  "βγάλε απόκομμα"                       the person draws the area (Win+Shift+S)
  "βγάλε screenshot όλη την οθόνη"        a file in Pictures, Screenshots
  "ξεκίνα εγγραφή οθόνης"                 the recorder of the Snipping Tool: they draw the area and press Start (Win+Shift+R)
  "σταμάτα την εγγραφή"                   presses its Stop
  "γράψε το παράθυρο 5 δευτερόλεπτα"      films this window by itself; the film can then be pasted, also into a mail"""
import ctypes
import re
import shutil
import subprocess
import time
from pathlib import Path

import lang
import screen as s

say = lang.say
NUM = {"ενα": 1, "δυο": 2, "τρια": 3, "τεσσερα": 4, "πεντε": 5, "εξι": 6, "επτα": 7, "εφτα": 7, "οκτω": 8, "οχτω": 8, "εννεα": 9, "εννια": 9, "δεκα": 10, "δεκαπεντε": 15, "εικοσι": 20, "τριαντα": 30,
       "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}
SCREEN = r"(?:οθον\w*|screen\w*|othon\w*|παραθυρ\w*|window)"
REC = r"(?:εγγραφ\w*|eggraf\w*|ηχογραφ\w*|record\w*|καταγραφ\w*|μαγνητοσκοπ\w*)"


def parse(t: str) -> str | None:
    """'snip', 'record', 'stop' or 'film|5'. t in plain() letters."""
    t = re.sub(r"^(?:claude|κλοντ|κλωντ)[\s,.!]+", "", t.strip(" .!;,·"))
    if len(t.split()) > 12 or re.search(r"\b(?:email|mail|μειλ|στειλε|send|επισυν\w*|attach|excel|word)\b", t):
        return None
    if re.search(rf"\b(?:σταματα|τελοσ|τελειωσε|κλεισε|stop|end|finish|stamata)\b.*\b{REC}", t):
        return "stop"
    secs = re.search(r"\b(\d{1,2}|" + "|".join(NUM) + r")[- ]*(?:δευτερολεπτ\w*|δευτερα|δευτ|sec\w*|deutera\w*)", t)
    if (re.search(rf"\b{REC}", t) or re.search(r"\b(?:βιντεο|video)\b", t) and re.search(r"\b(?:τραβα|τραβηξε|βγαλε|παρε|κανε|take|make|film)\b", t) or re.search(r"\b(?:γραψε|τραβα|τραβηξε|film)\b", t) and secs) and re.search(SCREEN, t):
        if secs:
            return f"film|{min(60, max(1, int(secs[1]) if secs[1].isdigit() else NUM[secs[1]]))}"
        return "record"
    if re.search(r"\b(?:αποκομμα\w*|apokomma\w*|snip\w*|snipping)\b", t) and not re.search(r"\b(?:ανοιξε|open|anoikse)\b", t):
        return "snip"
    return None


def paste_file(path: Path) -> None:
    """Puts a file on the clipboard, as Explorer does: ctrl+v attaches it."""
    import struct

    import win32clipboard as c
    data = struct.pack("<5I", 20, 0, 0, 0, 1) + str(path).encode("utf-16-le") + b"\0\0\0\0"
    for _ in range(10):
        try:
            c.OpenClipboard()
            break
        except Exception:  # another program holds it for a moment
            time.sleep(.05)
    else:
        raise s.Stop(say("Το πρόχειρο είναι απασχολημένο", "The clipboard is busy"))
    try:
        c.EmptyClipboard()
        c.SetClipboardData(c.CF_HDROP, data)
    finally:
        c.CloseClipboard()


def film(h: int, seconds: float) -> Path:
    import desk
    f = Path.home() / "Videos/ClaudeDive" / time.strftime("screen-%Y%m%d-%H%M%S.mp4")
    desk.film(h, f, min(60.0, max(1.0, float(seconds))))
    if exe := shutil.which("ffmpeg"):  # Windows may write an old kind that browsers and phones do not play
        new = f.with_name(f.stem + "-.mp4")
        r = subprocess.run([exe, "-y", "-v", "error", "-i", str(f), "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(new)],
                           capture_output=True, creationflags=0x08000000)
        if r.returncode == 0 and new.exists() and new.stat().st_size:
            new.replace(f)
        else:
            new.unlink(missing_ok=True)
    paste_file(f)
    return f


def shot(h: int, area: list | None) -> None:
    """This window, or a part of it, on the clipboard: ctrl+v puts it in."""
    import desk
    f = s.STATE / "copied.png"
    s.STATE.mkdir(exist_ok=True)
    desk.shot(h, f, area, True)
    f.unlink(missing_ok=True)


def snip(h: int) -> None:
    """The Windows Snipping Tool itself, drawn around this window. The picture is on the clipboard then."""
    import laptop
    hands = s.Hands(h, 3, True)  # waits until the person's hands are off, and brings the window to the front
    x, y, w, hh = s.rect(h)
    before, had = s.u.GetClipboardSequenceNumber(), set(every())
    laptop.tap(0x5B, 0x10, 0x53)
    end = time.time() + 5
    while not set(every()) - had and time.time() < end:
        time.sleep(.05)
    time.sleep(.6)
    back = hands.cursor()
    x0, y0, x1, y1 = x + 9, y + 3, x + w - 9, y + hh - 9
    try:
        s.u.SetCursorPos(x0, y0)
        time.sleep(.12)
        s.u.mouse_event(2, 0, 0, 0, 0)
        for n in range(1, 25):
            s.u.SetCursorPos(round(x0 + (x1 - x0) * n / 24), round(y0 + (y1 - y0) * n / 24))
            time.sleep(.014)
        time.sleep(.1)
    finally:
        s.u.mouse_event(4, 0, 0, 0, 0)
        time.sleep(.05)
        s.u.SetCursorPos(*back)
        s.Hands.mine = s.Hands.last_input()
    end = time.time() + 5
    while time.time() < end:
        if s.u.GetClipboardSequenceNumber() != before and (s.u.IsClipboardFormatAvailable(8) or s.u.IsClipboardFormatAvailable(2)):
            time.sleep(.3)
            return
        time.sleep(.05)
    laptop.tap(0x1B)
    raise s.Stop(say("Το απόκομμα δεν βγήκε", "The snip was not taken"))


def do(how: str, h: int = 0) -> str:
    import laptop
    if how == "snip":
        laptop.tap(0x5B, 0x10, 0x53)
        return say("Διάλεξε το κομμάτι", "Choose the area")
    if how == "record":
        laptop.tap(0x5B, 0x10, 0x52)
        return say("Διάλεξε περιοχή και πάτα «Έναρξη»", "Choose the area and press Start")
    if how == "stop":
        for x in every():
            for c in s.controls(x):
                if c["type"] == "Button" and re.search(r"διακοπη|τερματισμ|\bstop\b", s.plain(c["name"] + " " + c["id"])):
                    s.run(x, [{"click": [round(c["rect"][0] + c["rect"][2] / 2), round(c["rect"][1] + c["rect"][3] / 2)]}], 5, False, False)
                    return say("Σταμάτησε η εγγραφή", "The recording stopped")
        raise s.Stop(say("Δεν βλέπω εγγραφή να τρέχει", "I see no recording"))
    f = film(h, float(how.split("|")[1]))
    return say(f"Έτοιμο, επικόλλησέ το με Ctrl+V: {f.name}", f"Done, paste it with Ctrl+V: {f.name}")


def every() -> list[int]:
    """All windows of the Snipping Tool, also its bar, which is not in the list of normal windows."""
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        if s.u.IsWindowVisible(ctypes.c_void_p(h)) and s.exe(h) in ("snippingtool", "screenclippinghost"):
            out.append(h)
        return 1
    s.u.EnumWindows(each, None)
    return out
