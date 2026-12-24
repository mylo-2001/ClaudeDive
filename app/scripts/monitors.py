"""Moves windows between monitors. Each keeps its place and share of the monitor; a full-size window stays full size."""
from __future__ import annotations

import base64
import ctypes
import difflib
import io
import re
import time
from ctypes import wintypes as w

from PIL import Image, ImageDraw, ImageGrab

import lang
import screen as s

u = ctypes.windll.user32
GREEK = s.Companion.GREEK  # read once: voice.py puts its own companion there later
say = lang.say
WHERE = r"(πρωτη|δευτερη|τριτη|τεταρτη|αλλη|[1-9]η?|αριστερη|δεξια|μεσαια|κυρια|first|second|third|fourth|other|middle|left|right|main)"
OTHER = re.compile(r"θεμα|φωτειν|φοντο|χρωμα|αναλυση|φωτια|brightness|wallpaper|theme")


class INFO(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("full", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]


def areas() -> list[tuple[int, int, int, int]]:
    """The usable part of every monitor: the main one first, then from left to right."""
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    def one(m, *_):
        i = INFO(size=ctypes.sizeof(INFO))
        u.GetMonitorInfoW(ctypes.c_void_p(m), ctypes.byref(i))
        r = i.work
        found.append((not i.flags & 1, r.left, r.top, r.right, r.bottom))
        return 1
    u.EnumDisplayMonitors(None, None, one, None)
    return [x[1:] for x in sorted(found)]


def on(h: int, at: list) -> int:
    """The number of the monitor that holds the middle of the window."""
    x, y, wide, tall = s.rect(h)
    mx, my = x + wide / 2, y + tall / 2
    return min(range(len(at)), key=lambda i: max(at[i][0] - mx, 0, mx - at[i][2]) + max(at[i][1] - my, 0, my - at[i][3]))


def names(at: list) -> list[str]:
    """'1 (main, left)' and so on, as a person would call them."""
    if len(at) < 2:
        return ["1 (the only one)"]
    row = sorted(range(len(at)), key=lambda i: (at[i][0], at[i][1]))
    stacked = max(a[0] for a in at) < min(a[2] for a in at)  # one above the other
    if stacked:
        row.sort(key=lambda i: at[i][1])
    ends = ("top", "bottom") if stacked else ("left", "right")
    side = {i: ends[0] if k == 0 else ends[1] if k == len(row) - 1 else "middle" if len(row) == 3 else f"number {k + 1} from the {ends[0]}" for k, i in enumerate(row)}
    return [f"{i + 1} ({'main, ' if i == 0 else ''}{side[i]})" for i in range(len(at))]


def shot(which: int, hidden) -> str:
    """One monitor, or all with -1, as a JPEG in base64. Windows of the programs for which hidden(exe) is true are painted over."""
    at = areas()
    if not -1 <= which < len(at):
        raise s.Stop(say(f"Βλέπω μόνο {len(at)} οθόνες", f"I see only {len(at)} monitors") if len(at) > 1 else say("Βλέπω μόνο μία οθόνη", "There is only one monitor"))
    pick = at if which < 0 else [at[which]]
    x0, y0, x1, y1 = min(a[0] for a in pick), min(a[1] for a in pick), max(a[2] for a in pick), max(a[3] for a in pick)
    order, cloak = [], w.DWORD()

    @ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p)
    def one(h, _):
        p = ctypes.c_void_p(h)
        ctypes.windll.dwmapi.DwmGetWindowAttribute(p, 14, ctypes.byref(cloak), 4)
        if u.IsWindowVisible(p) and not u.IsIconic(p) and not cloak.value:
            order.append((h, hidden(s.exe(h)), s.rect(h), u.GetWindowLongW(p, -20)))
        return True
    u.EnumWindows(one, None)
    real = ImageGrab.grab((x0, y0, x1, y1), all_screens=True).convert("RGB")
    out, pen = real.copy(), None
    pen = ImageDraw.Draw(out)
    for h, hide, (x, y, wide, tall), style in reversed(order):  # from the bottom to the top
        box = max(x - x0, 0), max(y - y0, 0), min(x - x0 + wide, out.width), min(y - y0 + tall, out.height)
        if box[2] - box[0] < 8 or box[3] - box[1] < 8:
            continue
        if hide:
            pen.rectangle(box, fill=(120, 120, 120))
            pen.text((box[0] + 12, box[1] + 12), f"not shown: {s.exe(h)}", fill="white", font_size=26)
        elif not style & 0x80020:  # one that can be seen through would bring back what is under it
            r = w.RECT()  # without the invisible border, which would show a strip of the window below
            if ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 9, ctypes.byref(r), ctypes.sizeof(r)):
                continue
            inner = max(r.left - x0, 0) + 2, max(r.top - y0, 0) + 2, min(r.right - x0, out.width) - 2, min(r.bottom - y0, out.height) - 2
            if inner[2] > inner[0] and inner[3] > inner[1]:
                out.paste(real.crop(inner), inner[:2])
    k = min(1.0, 1500 / max(out.size))
    b = io.BytesIO()
    out.resize((round(out.width * k), round(out.height * k)), Image.Resampling.LANCZOS).save(b, "JPEG", quality=80)
    return base64.b64encode(b.getvalue()).decode()


def movable() -> list[int]:
    """Open windows of programs, the top one first. Not the desktop, the taskbar, small ones or ClaudeDive's own."""
    out = []
    for h in s.windows():
        b = ctypes.create_unicode_buffer(40)
        u.GetClassNameW(ctypes.c_void_p(h), b, 40)
        if not u.IsIconic(ctypes.c_void_p(h)) and s.title(h) not in ("", "screen-copilot", "ClaudeDive") and b.value not in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "#32770"):
            out.append(h)
    return out


def move(h: int, a: tuple, b: tuple) -> None:
    p = ctypes.c_void_p(h)
    big = bool(u.IsZoomed(p))
    if big:
        u.ShowWindow(p, 9)
        x, y, wide, tall = b[0] + 60, b[1] + 60, (b[2] - b[0]) * 3 // 4, (b[3] - b[1]) * 3 // 4
    else:
        r = s.rect(h)
        kx, ky = (b[2] - b[0]) / (a[2] - a[0]), (b[3] - b[1]) / (a[3] - a[1])
        x, y, wide, tall = round(b[0] + (r[0] - a[0]) * kx), round(b[1] + (r[1] - a[1]) * ky), round(r[2] * kx), round(r[3] * ky)
    for _ in range(2):  # a monitor with another scale changes the size after the first move
        u.SetWindowPos(p, None, x, y, wide, tall, 0x14)
    if big:
        u.ShowWindow(p, 3)


def parse(t: str) -> tuple[str, str, str] | None:
    """('swap', '', '') or ('move', 'chrome', 'πρωτη') from plain words, or None."""
    t = t.strip(" .,!;·")
    if not re.search(r"οθον|screen|monitor", t) or OTHER.search(t):
        return None
    if re.search(r"\b(αλλαξε|ανταλλαξε|αλλαξεισ|ανταλλαξεισ|αντιστρεψε|swap|switch)\b.*\b(οθονεσ|screens|monitors)\b", t) \
            or re.search(r"πρωτη\w*.*δευτερη|δευτερη\w*.*πρωτη|first.*second|second.*first", t) and len(re.findall(r"πρωτη|δευτερη|first|second", t)) > 2:
        return "swap", "", ""
    if m := re.match(rf"(?:(?:μπορεισ )?να |θελω να )?(?:βαλε|πηγαινε|πηγαινεισ|μετακινησε|μεταφερε|φερε|στειλε|παρε|πετα|ριξε|move|put|send|bring)(?: (?:μου|το|τη|την|τον|τα|the))* ?(.*?) ?(?:στην|στη|προσ την|σε|to the|to)(?: (?:the))? ?{WHERE} (?:οθονη|screen|monitor)$", t):
        return "move", m[1], m[2]
    return None


def do(verb: str, name: str, where: str, front: int) -> str:
    at = areas()
    if len(at) < 2:
        raise s.Stop(say("Βλέπω μόνο μία οθόνη", "There is only one monitor"))
    top = u.GetForegroundWindow()
    all_ = [(h, on(h, at)) for h in movable()]
    if verb == "swap":
        jobs = [(h, i, 1 - i) for h, i in all_ if i < 2]
    else:
        left = sorted(range(len(at)), key=lambda i: at[i][0])
        n = {"μεσαια": left[len(left) // 2], "middle": left[len(left) // 2], "α": left[0], "l": left[0], "δεξια": left[-1], "right": left[-1]}.get("α" if where == "αριστερη" else "l" if where == "left" else where)
        if n is None:
            n = int(where[0]) - 1 if where[:1].isdigit() else next((i for i, x in enumerate((r"πρωτη|κυρια|first|main", r"δευτερη|second", r"τριτη|third", r"τεταρτη|fourth")) if re.match(x, where)), -1)
        if n >= len(at):
            raise s.Stop(say("Δεν υπάρχουν τόσες οθόνες", "There are not so many monitors"))
        if re.match(r"(ολα|ολεσ|everything|all)\b", name):
            pick = all_
        elif not name or re.match(r"(αυτο|αυτη|αυτα|παραθυρο|σελιδα|this|it|window)\b", name):
            pick = [(h, i) for h, i in all_ if h == front]
        else:
            word = name.split()[-1]
            pick = [(h, i) for h, i in all_ if word in s.plain(s.exe(h)) or word in s.plain(s.title(h))][:1]
        if not pick:
            raise s.Stop(say(f"Δεν βρήκα ανοιχτό «{name[:20]}»", f"“{name[:20]}” is not open"))
        jobs = [(h, i, n if n >= 0 else (i + 1) % len(at)) for h, i in pick]
    jobs = [x for x in jobs if x[1] != x[2]]
    for h, a, b in reversed(jobs):  # the lowest first, so the order stays
        move(h, at[a], at[b])
    time.sleep(0.2)
    u.SetForegroundWindow(ctypes.c_void_p(top))
    stuck = [s.exe(h) for h, _, b in jobs if on(h, at) != b]
    if stuck:
        return say("Δεν μετακινήθηκε: ", "Did not move: ") + ", ".join(dict.fromkeys(stuck))
    return say("Άλλαξα τις οθόνες", "Screens swapped") if verb == "swap" else say("Το μετακίνησα", "Moved") if jobs else say("Είναι ήδη εκεί", "Already there")


# ---------- one window: smaller, gone, back, full, half, closed ----------
THE = r"(?: (?:μου|το|τη|την|τον|τα|the|my|παραθυρο|window|του|of))*"
ACTS = [(a, re.compile(r)) for a, r in (
    ("minall", r"(?:ελαχιστοποιησε|μικρυνε|κρυψε|κατεβασε|κλεισε|minimi[sz]e|hide)(?: ?τα)? (?:ολα|ολα τα παραθυρα|τα παραθυρα|all|everything)$"),
    ("restall", r"(?:ανοιξε|φερε|επαναφερε|δειξε|restore|bring back)(?: ?τα)?(?: πισω| ξανα)? (?:(?:ολα )?τα παραθυρα|ολα)(?: (?:ξανα|παλι|πισω|back))?$"),
    ("again", r"(?:ανοιξε|φερε|επαναφερε|δειξε|μεγαλωσε|ξαναανοιξε|restore|open)(?: ?(?:το|τον|την|it))?(?: (?:ξανα|παλι|πισω|again|back))$|ξανα ?ανοιξε ?(?:το|τον|την)$"),
    ("min", rf"(?:ελαχιστοποιησε|μικρυνε|κρυψε|κατεβασε κατω|minimi[sz]e|hide){THE}(?P<x>(?: .+)?)$|(?:κανε|βαλε){THE}(?P<y>(?: .+?)?) ελαχιστοποιηση$"),
    ("max", rf"(?:μεγιστοποιησε|maximi[sz]e){THE}(?P<x>(?: .+)?)$|(?:κανε|βαλε|ανοιξε|μεγαλωσε){THE}(?P<y>(?: .+?)?)(?: σε)? (?:μεγιστοποιηση|πληρη οθονη|ολη την οθονη|ολοκληρη την οθονη|full ?screen)$"),
    ("small", rf"(?:κανε|φτιαξε){THE}(?P<x>(?: .+?)?) (?:πιο )?(?:μικρο|μικροτερο|μικρη|μικροτερη|μικρον|smaller)$"),
    ("half-left", rf"(?:βαλε|πηγαινε|κολλησε|put|snap){THE}(?P<x>(?: .+?)?) (?:στα |τερμα |on the )?(?:αριστερα|left)$"),
    ("half-right", rf"(?:βαλε|πηγαινε|κολλησε|put|snap){THE}(?P<x>(?: .+?)?) (?:στα |τερμα |on the )?(?:δεξια|right)$"),
    ("front", rf"(?:φερε|βαλε|δειξε|πηγαινε|bring){THE}(?P<x>(?: .+?)?) (?:μπροστα|μπροστα μου|to the front|front)$|(?:φερε μπροστα|γυρνα στο|γυρισε στο|πηγαινε στο|switch to){THE}(?P<y> .+)$"),
    ("close", rf"(?:κλεισε|close|quit){THE}(?P<x>(?: .+)?)$"),
)]


def which(name: str, also: str = "") -> int:
    """The open window with this name, minimised ones too. Exact program names first."""
    name = s.plain(name).strip()
    names = {x for x in (name, s.plain(also)) if len(x) > 2}
    there = [h for h in s.windows() if s.title(h) not in ("", "screen-copilot", "ClaudeDive")]
    if name in ("browser", "μπραουζερ", "φυλλομετρητησ", "φυλλομετρητη"):
        mine = [h for h in there if s.exe(h) in s.BROWSERS]  # one that can be seen, Chrome before the others
        return min(mine, key=lambda h: (bool(u.IsIconic(ctypes.c_void_p(h))), s.exe(h) != "chrome"), default=0)
    for test in (lambda h, n: n == s.exe(h), lambda h, n: n in s.exe(h) or s.exe(h) in n.split(), lambda h, n: s.plain(s.title(h)).endswith(n),
                 lambda h, n: difflib.SequenceMatcher(None, n, s.exe(h)).ratio() > 0.78):
        if h := next((h for h in there for n in names if test(h, n)), 0):
            return h
    return 0


def window(t: str, app=lambda x: "") -> tuple[str, int] | None:
    """('min', window) from plain words; window 0 is the one in front. None when no open window has that name."""
    t = t.strip(" .,!;·")
    if " και " in t or " and " in t:
        return None
    for act, rule in ACTS:
        if m := rule.match(t):
            got = m.groupdict()
            name = re.sub(r"^ ?πιο$", "", got.get("x") or got.get("y") or "").strip()
            if act == "close" and not name and not re.search(r"παραθυρο|window", t):
                return None
            if not name or name in ("αυτο", "αυτη", "αυτον", "this", "it", "σελιδα"):
                return act, 0
            h = which(name, app(name))
            return (act, h) if h else None
    return None


hidden: list[int] = []  # what was made small here, the last one at the end


def act(what: str, h: int) -> str:
    p, done = ctypes.c_void_p(h), say("Έγινε", "Done")
    if what == "minall":
        hidden[:] = [x for x in reversed(movable())]
        for x in hidden[::-1]:
            u.ShowWindow(ctypes.c_void_p(x), 6)
        return done
    if what in ("again", "restall"):
        back = [x for x in (hidden if what == "restall" else hidden[-1:]) if u.IsWindow(ctypes.c_void_p(x))]
        if not back:
            raise s.Stop(say("Ποιο παράθυρο να ανοίξω;", "Which window?"))
        for x in back:
            u.ShowWindow(ctypes.c_void_p(x), 9)
        del hidden[-len(back):]
        s.Hands.front(s.ctypes and __import__("types").SimpleNamespace(h=back[-1], pid=s.pid_of(back[-1])))
        return done
    if what == "min":
        u.ShowWindow(p, 6)
        hidden.append(h)
        return done
    if what == "close":
        u.PostMessageW(p, 0x10, 0, 0)  # as with its own x: the program can still ask about unsaved work
        end = time.time() + 2.5
        while time.time() < end:
            if not u.IsWindow(p) or not u.IsWindowVisible(p):
                return say("Το έκλεισα", "Closed")
            time.sleep(0.1)
        return say("Σε ρωτάει κάτι πριν κλείσει", "It asks something before closing")
    s.Hands.front(__import__("types").SimpleNamespace(h=h, pid=s.pid_of(h)))
    if what == "front":
        return done
    if what == "max":
        u.ShowWindow(p, 3)
        return done
    at = areas()
    a = at[on(h, at)]
    u.ShowWindow(p, 9)
    wide, tall = a[2] - a[0], a[3] - a[1]
    x, y, ww, hh = (a[0] + wide // 5, a[1] + tall // 5, wide * 3 // 5, tall * 3 // 5) if what == "small" else (a[0] + (wide // 2 if what == "half-right" else 0), a[1], wide // 2, tall)
    r, i = s.rect(h), w.RECT()  # Windows keeps a thin empty edge around the part that is seen
    ctypes.windll.dwmapi.DwmGetWindowAttribute(p, 9, ctypes.byref(i), ctypes.sizeof(i))
    l, o, ri, b = i.left - r[0], i.top - r[1], r[0] + r[2] - i.right, r[1] + r[3] - i.bottom
    u.SetWindowPos(p, None, x - l, y - o, ww + l + ri, hh + o + b, 0x4)
    return done
