"""See, use and draw on one Windows app window. Windows 10/11, Python 3.9+, Pillow.

  screen.py windows                         open windows
  screen.py look  "Title" [--out a.png]     picture of that window + its controls
  screen.py run   "Title" STEPS [--dry]     STEPS: JSON list, a .json file, or - for stdin
  screen.py open    "App name"              start an app from the Start menu
  screen.py arrange left|right|full|columns|grid "Title" ["Title" ...]
  screen.py shot    "Title" [--out a.png] [--area x,y,w,h] [--copy]
  screen.py film    "Title" SECONDS [--out a.mp4]
  screen.py media   play|next|previous|louder|quieter|mute [--times 3]
  screen.py camera [--out a.jpg]            one photo, after a visible 3-2-1; only when the person asked for it
  screen.py clear                           remove drawings

Exit codes: 0 done, 2 refused or not found, 3 the person took over (touched mouse or keyboard).
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from ctypes import wintypes as w
from pathlib import Path

if sys.platform != "win32":  # everything below talks to Windows itself
    import system
    sys.exit(system.sorry(system.other()))
import lang
from rules import FIELDS, HARD, HUSH, KEYLIKE, RISKY, VAGUE, card, costs, due, even, figures, hush, near_card, acts, decide, firm, strict, loud, picks, line, pays, personal, plain, read, sealed, seen, till, to_pay  # noqa: F401 - also used as screen.plain and so on

u, k, g = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.gdi32
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
for fn in (u.GetForegroundWindow, u.WindowFromPoint, u.GetAncestor, u.GetWindowDC, u.GetParent):
    fn.restype = ctypes.c_void_p
u.WindowFromPoint.argtypes = [w.POINT]
u.GetAncestor.argtypes = [ctypes.c_void_p, w.UINT]
for fn in (u.SetForegroundWindow, u.IsIconic, u.IsWindowVisible, u.BringWindowToTop, u.GetWindowTextLengthW):
    fn.argtypes = [ctypes.c_void_p]
u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u.InternalGetWindowText.argtypes = [ctypes.c_void_p, w.LPWSTR, ctypes.c_int]
u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.RECT)]
u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.DWORD)]
k.OpenProcess.restype = ctypes.c_void_p
k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
k.CloseHandle.argtypes = [ctypes.c_void_p]

FX = Path(__file__).resolve().parent / "fx.py"
STATE = Path(tempfile.gettempdir()) / "screen-copilot"
SECRET = {"1password", "bitwarden", "keepass", "keepassxc", "lastpass", "dashlane", "protonpass", "proton pass", "credentialuibroker", "enpass", "nordpass", "roboform", "robotaskbaricon", "keeper", "keeperpasswordmanager", "authy", "authy desktop"}
NO_HANDS = {  # can be looked at, never clicked or typed into
    "windowsterminal", "openconsole", "conhost", "cmd", "powershell", "pwsh", "wezterm-gui", "alacritty", "mintty",
    "code", "cursor", "windsurf", "devenv", "claude", "regedit", "taskmgr", "mmc", "sechealthui",
}
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc"}
NO_HANDS |= BROWSERS  # voice.py opens these when the person allowed it in panel.py
SENDS = BROWSERS | {"slack", "discord", "ms-teams", "teams", "whatsapp", "whatsapp.root", "telegram", "viber", "signal", "messenger"}  # Enter may send
RISKY_KEYS = {frozenset(k.split("+")) for k in ("ctrl+enter", "alt+s", "shift+delete", "ctrl+delete", "ctrl+d", "alt+f4",
                                                "ctrl+f4", "ctrl+w", "ctrl+q")}  # send, delete for good, close
VK = {"period": 0xBE, "comma": 0xBC, "plus": 0xBB, "minus": 0xBD, "enter": 13, "tab": 9, "esc": 27, "escape": 27, "return": 13, "del": 46, "control": 17, "pgup": 33, "pgdn": 34, "up arrow": 38, "arrowup": 38, "arrowdown": 40, "arrowleft": 37, "arrowright": 39, "space": 32, "backspace": 8, "delete": 46, "home": 36, "end": 35, "pageup": 33,
      "pagedown": 34, "menu": 0x5D, "pause": 0x13, "break": 3, "scrolllock": 0x91, "insert": 45, "left": 37, "up": 38, "right": 39, "down": 40, "ctrl": 17, "shift": 16, "alt": 18,
      **{f"f{i}": 111 + i for i in range(1, 13)}}
CLICKABLE = {"Button", "SplitButton", "Hyperlink", "MenuItem", "TabItem", "CheckBox", "RadioButton", "Edit", "ComboBox"}
PASSIVE = {"Text", "Pane", "Window", "Group", "Image", "Custom"}
EXTENDED = {33, 34, 35, 36, 37, 38, 39, 40, 46}


HALT = threading.Event()  # set by voice.py when the person says stop


def risky(h: int, c: dict, items: list[dict]) -> str:
    """Why this control may be hard to undo, or "". A plain Yes or OK counts when its small window talks about deleting."""
    if c["type"] in ("ListItem", "TreeItem", "DataItem", "Edit") and (c["type"] == "Edit" or re.search(r"\d", c["name"]) and not (exe(h) in BROWSERS and pays(c["name"]))):
        return ""  # a row like "Order 5" is data, not a button that orders
    if film and c["type"] in ("Hyperlink", "Image") and plain(c["name"]) == plain(film) and exe(h) == "msedge" and "netflix" in plain(title(h)):
        return ""  # the picture of the film the person just chose: "Made to order" is its title
    if RISKY.search(read(c["name"])):
        return f"'{c['name']}'"
    if VAGUE.fullmatch(plain(even(c["name"]))) and len(items) < 60:
        for t in [title(h), *(i["name"] for i in items if i["type"] in ("Text", "Window", "Pane", "Group"))]:
            if RISKY.search(read(t)):
                t = line(t, 2000)
                m = RISKY.search(plain(t))
                a = max(0, m.start() - 150) if m and len(t) > 300 else 0
                return f"'{c['name']}' under '{'…' if a else ''}{t[a:a + 300]}{'…' if len(t) > a + 300 else ''}'"  # the dangerous words are always among them
    return ""


class Stop(Exception):
    def __init__(self, msg: str, code: int = 2):
        super().__init__(msg)
        self.code = code


OWN = True  # clicks go through ClaudeDive's own pointer when the control allows it; False: always the real mouse


class Ask(Stop):
    """Can go on after a yes of the person. `what` names the thing they say yes to."""
    def __init__(self, msg: str, what: str, about: str = ""):
        super().__init__(msg)
        self.what, self.about = what, about  # about: the field a text goes to


OF_BROWSER = {frozenset(k.split("+")) for k in ("ctrl+w", "ctrl+t", "ctrl+tab", "ctrl+shift+tab", "alt+left", "alt+right", "f5", "f11", "esc")}  # they move the browser, not the page


OWN_WISH = threading.local()  # set while something runs that the person asked for in so many words, like dictation


@contextlib.contextmanager
def by_person(on: bool = True):
    """The rules for web pages are for what Claude decides. Without this they always hold."""
    old = getattr(OWN_WISH, "on", False)
    OWN_WISH.on = bool(on)
    try:
        yield
    finally:
        OWN_WISH.on = old


def amounts(name: str, items: list[dict]) -> tuple[str, bool]:
    return due(name, [i["name"] for i in items if i["type"] not in ("Edit", "ComboBox", "Button", "TabItem", "Window")],
               [i["name"] for i in items if i["type"] in ("Button", "ComboBox") and i["name"] != name])


def page_of(h: int, items: list[dict]) -> tuple[list[dict], bool]:
    """All of a page, also what is scrolled away, and whether that was really all."""
    import uia
    for _ in range(3):  # a part that disappeared while it was read makes the list incomplete
        try:
            got = uia.controls(h, 9000, True)
            return got or items, bool(got) and len(got) < 9000
        except (OSError, ValueError):
            time.sleep(.2)
    return items, False


def payment(h: int, name: str, items: list[dict]) -> str:
    """What the person says yes to before the button that pays with a saved card is pressed. "": it is not such a button, or the page does not show how much."""
    if exe(h) not in BROWSERS or not getattr(OWN_WISH, "pays", False) or not pays(name):
        return ""
    where = site(h)
    much = amounts(name, items)[0]
    return bought(name, where, much) if where and much else ""


def bought(name: str, where: str, much: str) -> str:
    """The question before a payment. Each line says what it is, because names and lines of a page are written by strangers."""
    return lang.say(f"Κουμπί: «{line(name)}»\nΣελίδα: {where}\n", f"Button: “{line(name)}”\nSite: {where}\n") + "\n".join("· " + x for x in much.split("\n"))


def on_page(h: int) -> bool:
    return exe(h) in BROWSERS and not getattr(OWN_WISH, "on", False)


def own_page(h: int) -> str:
    """The page in front is mail, a bank, a payment or a sign-in, and the step comes from Claude."""
    if not on_page(h):
        return ""
    if sealed(title(h)):
        raise Stop("private windows and pages with codes or passwords are used by the person only: say so and stop")
    kind = personal(title(h), getattr(OWN_WISH, "pays", False))
    if kind != "shop":
        return kind
    return "" if site(h) in getattr(OWN_WISH, "shops", ()) else "bank"  # the yes was for one shop


def site(h: int) -> str:
    """The host in the address bar, "" when it cannot be read."""
    import tabs
    try:
        return tabs.address(h)
    except (Stop, OSError):
        return ""


def person_only(h: int) -> None:
    """What works without the mouse shows no question, so it is not for such a page."""
    if own_page(h):
        raise Stop("on a mail, bank, payment or sign-in page use only click, type and keys: each one waits for a yes of the person")


def filled_by_them(h: int, c: dict | None) -> None:
    if on_page(h) and c and c["type"] in ("Edit", "ComboBox", "Document") and FIELDS.search(plain(f"{c['name']} {c['id']}")):
        raise Stop("passwords, codes, card and account numbers are filled by the person: say so and stop")


FREE = OF_BROWSER | {frozenset(k.split("+")) for k in ("tab", "shift+tab", "up", "down", "left", "right", "pageup", "pagedown", "home", "end", "ctrl+home", "ctrl+end", "ctrl+f", "ctrl+plus", "ctrl+minus", "ctrl+0")}
PLAYER = {"f", "k", "j", "l", "m", "space"}  # keys of a video


def by_letters(h: int, key: str, items: list[dict], approved) -> None:
    """Keys that write or press on a web page: the same questions as for a text and a click. What is not known to be harmless asks."""
    if not on_page(h):
        return
    parts, c = frozenset(key.replace(" ", "").split("+")), next((i for i in items if i["focus"]), None)
    if c and c["type"] == "Slider" and parts & {"left", "right", "up", "down", "home", "end", "pageup", "pagedown"} and approved not in (True, key) \
            and (loud(c["name"]) or firm(c["name"]) or till(title(h), [i["name"] for i in items if i["type"] not in ("Edit", "Window", "TabItem")])):
        raise Ask("a slider on a web page: ask the person", key)  # some pages pay by sliding
    if parts in FREE or parts == {"enter"} and not (c and c["type"] in CLICKABLE):  # enter() asks by itself
        return
    writes = c and c["type"] in ("Edit", "ComboBox")
    if c and c["type"] in CLICKABLE and parts & {"space", "enter"}:
        return guard(h, c, items, None, approved)
    if parts == {"space"} and c and not writes and c["type"] != "Document":  # it presses whatever the page made a button of
        return guard(h, c, items, None, approved)
    if len(parts) == 1 and parts <= PLAYER and not writes and (c or parts != {"space"}):
        return
    filled_by_them(h, c)
    what = key
    if "v" in parts and parts & {"ctrl", "shift"} or parts == {"shift", "insert"}:  # they read what is pasted, not the names of two keys
        import once
        what = once.copied().strip() or key
    if approved not in (True, what):
        raise Ask("a text on a web page: ask the person", what)


def guard(h: int, c: dict | None, items: list[dict], target, approved) -> None:
    """Stops before a click that sends, deletes or pays. A yes counts for that one name only."""
    under = [c] if c else []
    if isinstance(target, list):  # an icon inside a button has no name: look at every button below the point
        x, y = target[:2]
        under += [i for i in items if i["type"] in CLICKABLE and i["rect"][0] <= x < i["rect"][0] + i["rect"][2]
                  and i["rect"][1] <= y < i["rect"][1] + i["rect"][3]]
    web = exe(h) in BROWSERS
    texts = [t["name"] for t in items if t["type"] not in ("Edit", "Window", "TabItem")] if web else []
    all_, done = items, True
    if web and getattr(OWN_WISH, "pays", False) and under:  # a total or a card may be scrolled out of sight
        all_, done = page_of(h, items)
        texts = [t["name"] for t in all_ if t["type"] not in ("Edit", "Window", "TabItem")]
    money = any(figures(t) for t in texts)
    top = next((d["rect"][1] for d in items if d["type"] == "Document" and d["rect"][3] > 30), 0)  # the page itself comes before the frames in it
    for i in under:
        if web and i["type"] == "TabItem" and i["rect"][1] + i["rect"][3] <= top + 2:
            continue  # a tab of the browser, called like its page
        why = risky(h, i, items)
        buying, link = web and getattr(OWN_WISH, "pays", False), i["type"] != "Button"
        link = i["type"] == "Hyperlink" or (None if i["type"] not in ("Button", "MenuItem", "SplitButton") else False)
        cost = costs(i["name"], link, money or buying) if web and i["type"] not in ("Edit", "ComboBox", "Document", "Window", "ScrollBar") and not (i["type"] == "TabItem" and picks(i["name"])) else ""
        if cost == "hard" and approved is not True:
            raise Stop(lang.say(f"«{line(i['name'], 60)}» κοστίζει ή σε δεσμεύει. Αυτό το κουμπί πάτα το εσύ.", f"“{line(i['name'], 60)}” costs money or binds you. Press this button yourself."))
        near = web and not buying and (i["type"] in ("Button", "Hyperlink", "SplitButton", "MenuItem") or i["type"] in ("CheckBox", "RadioButton", "TabItem") and not picks(i["name"])) and near_card(i["name"], link is not False, texts)
        why = why or (cost or near) and f"'{i['name']}'"
        there = buying and (not done or till(title(h), texts))  # a page that was not read to its end may be the one that pays
        kind = {"CheckBox": "choice", "RadioButton": "choice", "TabItem": "choice", "Edit": "field", "ComboBox": "field", "Hyperlink": "link"}.get(i["type"]) or ("text" if link is None else "button")
        way = decide(i["name"], kind, there, done, texts) if buying and i["type"] not in ("Document", "Window", "ScrollBar") and (kind != "text" or len(i["name"]) <= 200) else ""
        paying = way == "pay"  # it may be the payment itself
        if buying and (paying or why and pays(i["name"])) and not done:
            raise Stop(lang.say("Η σελίδα είναι πολύ μεγάλη για να βρω σίγουρα το ποσό. Αυτό το κουμπί πάτα το εσύ.", "The page is too long for me to be sure of the amount. Press this button yourself."))
        if why and (paying or not way) and (sum_ := payment(h, i["name"], all_)):
            if approved == sum_:  # a new amount needs a new yes
                return
            raise Ask("a payment: ask the person", sum_)
        if way:
            much = why
            if paying:
                if not (where := site(h)):
                    raise Stop(lang.say("Δεν μπορώ να διαβάσω τη διεύθυνση αυτής της σελίδας. Αυτό το κουμπί πάτα το εσύ.", "I cannot read the address of this page. Press this button yourself."))
                got, clear = amounts(i["name"], all_)
                if (not clear or not got) and firm(i["name"]) or not clear and strict(i["name"], there):
                    raise Stop(lang.say("Τα ποσά αυτής της σελίδας δεν είναι καθαρά. Αυτό το κουμπί πάτα το εσύ.", "The amounts of this page are not clear. Press this button yourself."))
                if not clear:  # it only seems to go on: the question says that the amount is not known
                    got = lang.say("Τα ποσά αυτής της σελίδας δεν είναι καθαρά", "The amounts of this page are not clear")
                much = bought(i["name"], where, got or lang.say("Η σελίδα δεν δείχνει ποσό", "The page shows no amount"))
            much = much or f"'{i['name']}'"
            if approved == much:
                return
            raise Ask("a payment: ask the person" if paying else "the way to the payment: ask the person", much)
        if why:
            about = " ".join([why, *(t["name"] for t in items)] if re.search(r"confirm|επιβεβαιωσ", read(why)) else [why])
            if approved is True or approved == why and not HARD.search(read(about)):
                return
            msg = f"{why} may be hard to undo: ask the person, then add \"approved\": true"
            raise Stop(msg) if HARD.search(read(about)) else Ask(msg, why)
    buttons = [i for i in under if i["type"] in CLICKABLE]
    if exe(h) in BROWSERS and buttons and not any(i["name"].strip() for i in buttons) and not approved \
            and not (time.time() < game and re.match(r"τριλιζα|tic.?tac|ναρκαλιευτησ|minesweeper|solitaire|πασιεντζα", plain(title(h)))):
        raise Ask("a button without a name on a web page: ask the person", "?")


film = ""  # the title that voice.py offered last
game = 0.0  # until when the squares of a game that voice.py opened itself may be clicked; they have no names
typed = ""  # the last text that was written, to see which address Enter would open


BAR = re.compile(r"address and search bar|(?:search|search with .{1,30}) or enter (?:web )?address|address bar|γραμμη διευθυνσεων και αναζητησησ|αναζητηση .{0,30}πληκτρολογηση διευθυνσησ|αναζητηστε .{0,40}διευθυνση|adress- und suchleiste|(?:mit .{1,30} )?suchen? oder adresse eingeben|barre d.adresse et de recherche|rechercher .{0,30}saisir une adresse"
                 r"|barra de direcciones y de busqueda|buscar .{0,30}introducir (?:la )?direccion|barra degli indirizzi e di ricerca|cerca .{0,30}inserisci un indirizzo|barra de endereco e de pesquisa|pesquis\w* .{0,30}(?:digite|introduz\w*) (?:um |o )?endereco")  # the bar of the browser itself; "Address" in a form is not it


def writable(h: int, target, items: list[dict]) -> None:
    """"type" with "into" clicks first. It may click only a place for text: anything else is a press, and that has its own questions."""
    r, c = locate(target, items)
    x, y = target[:2] if isinstance(target, list) else (r[0] + r[2] // 2, r[1] + r[3] // 2)  # the click goes to the middle: what lies there counts, not only what was named
    under = ([c] if c else []) + [i for i in items if i["type"] in CLICKABLE and i["rect"][0] <= x < i["rect"][0] + i["rect"][2] and i["rect"][1] <= y < i["rect"][1] + i["rect"][3]]
    web = exe(h) in BROWSERS
    if web:  # a page can make a button of any text
        room = 2 * max([r[2] * r[3], *(i["rect"][2] * i["rect"][3] for i in under if i["type"] != "Document")])  # a box around the whole form is no button
        under += [i for i in items if i["type"] in ("Text", "Group", "Custom", "Image", "ListItem", "DataItem") and i["rect"][0] <= x < i["rect"][0] + i["rect"][2] and i["rect"][1] <= y < i["rect"][1] + i["rect"][3]
                  and (len(i["name"]) <= 60 or i["rect"][2] * i["rect"][3] <= room) and (acts(i["name"]) or RISKY.search(read(i["name"])))]
    for i in under:
        if i["type"] in CLICKABLE - {"Edit", "ComboBox"} or web and (i["type"] not in ("Edit", "ComboBox", "Document") or i["type"] != "Document" and acts(i["name"])):
            raise Stop(f"{i['type']} '{line(i['name'], 60)}' is no place for text; use \"click\" to press it")
    if web and not under:
        raise Stop("no field at this place")


def enter(h: int, approved) -> None:
    """Enter sends in a browser or a chat. It is free only in a search field or the address bar."""
    if exe(h) not in SENDS:
        return
    some = controls(h)
    c = next((i for i in some if i["focus"]), None)
    page = next((i["rect"][1] for i in some if i["type"] == "Document" and i["rect"][3] > 30), None)
    bar = bool(c and c["type"] in ("Edit", "ComboBox") and BAR.fullmatch(" ".join(plain(c["name"]).split())) and (page is None or c["rect"][1] + c["rect"][3] <= page + 2))
    if on_page(h) and getattr(OWN_WISH, "pays", False) and not bar and (got := page_of(h, some)) and (not got[1] or till(title(h), [i["name"] for i in got[0] if i["type"] not in ("Edit", "Window", "TabItem")])):
        raise Stop("Enter may order here without showing the amount: click the button instead")
    if approved:
        return
    name = plain(f"{c['name']} {c['id']}") if c and c["type"] in ("Edit", "ComboBox") else ""
    if bar:
        if not re.search(r"[?=@#]", typed):  # an address with data in it could carry something out
            return
        raise Ask("this address carries data: ask the person", typed[:60])
    if not re.search(r"search|find|αναζητ|ευρεσ", name):
        raise Ask("Enter may send here: ask the person", "Enter")


# ---------- windows ----------
def title(h: int) -> str:
    b = ctypes.create_unicode_buffer(1024)
    u.InternalGetWindowText(h, b, len(b))  # GetWindowText asks the window itself and waits for ever when one of ours is busy
    return b.value


def pid_of(h: int) -> int:
    p = w.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def exe(h: int) -> str:
    p = k.OpenProcess(0x1000, False, pid_of(h))
    if not p:
        return "?"
    b, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
    k.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n))
    k.CloseHandle(p)
    return Path(b.value).stem.lower()


def rect(h: int) -> tuple[int, int, int, int]:
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def control(h: int) -> bool:
    """The Control Center. A press there is an order of the person, so no job may work in it."""
    return title(h) in ("Control Center", lang.say("Κέντρο ελέγχου", "Control Center")) and ours(h)


def windows() -> list[int]:
    out: list[int] = []

    @ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        cloaked = w.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 14, ctypes.byref(cloaked), 4)
        if u.IsWindowVisible(h) and title(h) and not cloaked.value and title(h) not in ("screen-copilot", lang.say("ClaudeDive σκηνή", "ClaudeDive Visualizer")) and not control(h):
            out.append(h)
        return True
    u.EnumWindows(each, None)
    return out


def find(name: str) -> int:
    hits = [h for h in windows() if name.lower() in title(h).lower()]
    hits = hits or [h for h in windows() if exe(h) == name.lower()]  # a player's title is the song, so its program name works
    exact = [h for h in hits if title(h).lower() == name.lower()]
    hits = exact or hits
    if not hits:
        raise Stop(f"no open window has '{name}' in its title; run: screen.py windows")
    if len(hits) > 1:
        raise Stop("several windows match, use a longer title: " + " | ".join(title(h) for h in hits))
    if exe(hits[0]) in SECRET:
        raise Stop("password managers are never opened by this script")
    return hits[0]


# ---------- seeing ----------
def picture(h: int, path: Path | None = None):
    """The window alone, even when another one covers it, so nothing else on the screen is captured."""
    from PIL import Image
    if u.IsIconic(h):
        raise Stop("the window is minimised")
    _, _, ww, hh = rect(h)
    if ww < 8 or hh < 8:
        raise Stop("the window has no picture")
    g.CreateCompatibleDC.restype = g.CreateCompatibleBitmap.restype = g.SelectObject.restype = ctypes.c_void_p
    head = (ctypes.c_uint32 * 10)(40, ww, (-hh) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(ww * hh * 4)
    dc, mem, bmp, old = ctypes.c_void_p(u.GetWindowDC(ctypes.c_void_p(h))), None, None, None
    try:
        mem = ctypes.c_void_p(g.CreateCompatibleDC(dc))
        bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, ww, hh))
        if not (dc and mem and bmp):
            raise Stop("the window has no picture")
        old = ctypes.c_void_p(g.SelectObject(mem, bmp))
        u.PrintWindow(ctypes.c_void_p(h), mem, 2)
        g.SelectObject(mem, old)
        g.GetDIBits(mem, bmp, 0, hh, buf, head, 0)
    finally:  # Windows has only so many of them, and the replay takes a picture every moment
        if bmp:
            g.DeleteObject(bmp)
        if mem:
            g.DeleteDC(mem)
        if dc:
            u.ReleaseDC(ctypes.c_void_p(h), dc)
    im = Image.frombuffer("RGB", (ww, hh), buf, "raw", "BGRX", 0, 1)
    k = stretch(h)
    if k > 1.01:  # an older app draws small and Windows enlarges it: the picture gets the size that is on the screen, or every click lands beside its target
        im = im.crop((0, 0, round(ww / k), round(hh / k))).resize((ww, hh), Image.LANCZOS)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path)
    return im


def stretch(h: int) -> float:
    """How much Windows enlarges this window because the app does not know about the scale of the screen; 1 for most apps."""
    u.MonitorFromWindow.restype = ctypes.c_void_p
    x, y = w.UINT(), w.UINT()
    if ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(u.MonitorFromWindow(ctypes.c_void_p(h), 2)), 0, ctypes.byref(x), ctypes.byref(y)):
        return 1.0
    return x.value / (u.GetDpiForWindow(ctypes.c_void_p(h)) or x.value)


def pid_of_us() -> int:
    return ctypes.windll.kernel32.GetCurrentProcessId()


def popups(h: int) -> list[int]:
    """Open menus and lists of this app. For Windows they are windows of their own, so the picture of the app does not have them."""
    out, pid, name = [], pid_of(h), ctypes.create_unicode_buffer(64)

    @ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p)
    def each(x, _):
        if x == h or not u.IsWindowVisible(ctypes.c_void_p(x)) or pid_of(x) != pid:
            return True
        u.GetClassNameW(ctypes.c_void_p(x), name, 64)
        cloaked = w.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(x), 14, ctypes.byref(cloaked), 4)
        _, _, ww, hh = rect(x)
        menu = name.value == "#32768" or not title(x) and u.GetWindowLongW(ctypes.c_void_p(x), -16) & 0x80000000 and not u.GetWindowLongW(ctypes.c_void_p(x), -20) & 0x20
        if menu and not cloaked.value and ww > 24 and hh > 14 and "tooltip" not in name.value.lower() and "shadow" not in name.value.lower():
            out.append(x)
        return len(out) < 6
    u.EnumWindows(each, None)
    return out[::-1]  # the last one that opened lies on top


def controls(h: int) -> list[dict]:
    """Controls with their rectangle relative to the window picture."""
    import uia
    for left in range(7, -1, -1):
        try:
            items = uia.controls(h)
            break
        except OSError as e:  # the window is changing at this moment
            if not left:
                raise Stop(f"could not read the controls: {e}")
            time.sleep(0.15)
    for x in popups(h):
        try:
            items = [*uia.controls(x, 200), *items]
        except OSError:
            continue
    x0, y0, _, _ = rect(h)
    for c in items:
        c["rect"] = [c["rect"][0] - x0, c["rect"][1] - y0, *c["rect"][2:]]
    return items


# ---------- hands ----------
class KEY(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class MOUSE(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD),
                ("extra", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class U(ctypes.Union):
        _fields_ = [("ki", KEY), ("mi", MOUSE)]
    _anonymous_, _fields_ = ("u",), [("type", w.DWORD), ("u", U)]


def scale(x: int, y: int) -> float:
    """How much Windows enlarges things on the monitor of this point."""
    a, b = ctypes.c_uint32(), ctypes.c_uint32()
    u.MonitorFromPoint.restype = ctypes.c_void_p
    try:
        if not ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(u.MonitorFromPoint(w.POINT(x, y), 2)), 0, ctypes.byref(a), ctypes.byref(b)) and a.value:
            return max(1.0, a.value / 96)
    except OSError:
        pass
    return max(1.0, u.GetDpiForSystem() / 96)


def tie(p: subprocess.Popen) -> subprocess.Popen:
    """Windows ends this child when our process ends, however it ends: no microphone is left open behind us."""
    global JOB
    if not JOB:
        k.CreateJobObjectW.restype = ctypes.c_void_p
        JOB = ctypes.c_void_p(k.CreateJobObjectW(None, None))
        info = (ctypes.c_ubyte * 144)()
        ctypes.c_uint32.from_buffer(info, 16).value = 0x2000  # kill on close
        if not k.SetInformationJobObject(JOB, 9, info, 144):
            raise Stop("Windows refused the safety net for the microphone")
    k.AssignProcessToJobObject(JOB, ctypes.c_void_p(int(p._handle)))
    return p


JOB = None


class GUI(ctypes.Structure):
    _fields_ = [("n", w.DWORD), ("flags", w.DWORD), ("active", ctypes.c_void_p), ("focus", ctypes.c_void_p), ("rest", ctypes.c_void_p * 4), ("caret", w.RECT)]


def ours(h: int) -> bool:
    """A window of ClaudeDive itself: of this process or of one it started. Another Python program is a program like every other."""
    class ENTRY(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("use", ctypes.c_ulong), ("pid", ctypes.c_ulong), ("heap", ctypes.c_size_t), ("mod", ctypes.c_ulong), ("threads", ctypes.c_ulong),
                    ("parent", ctypes.c_ulong), ("base", ctypes.c_long), ("flags", ctypes.c_ulong), ("name", ctypes.c_wchar * 260)]
    if not h or exe(h) not in ("python", "pythonw"):
        return False
    pid, me = pid_of(h), os.getpid()
    if pid == me:
        return True
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap = ctypes.c_void_p(k.CreateToolhelp32Snapshot(2, 0))
    up, e = {}, ENTRY()
    e.size = ctypes.sizeof(ENTRY)
    try:
        more = k.Process32FirstW(snap, ctypes.byref(e))
        while more:
            up[e.pid] = e.parent
            more = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    for _ in range(4):  # python.exe of an environment starts the real one
        pid = up.get(pid, 0)
        if pid == me:
            return True
    return False


def focus(h: int) -> int:
    """The part of a window that gets the keyboard."""
    g = GUI(ctypes.sizeof(GUI))
    u.GetGUIThreadInfo(u.GetWindowThreadProcessId(h, None), ctypes.byref(g))
    return g.focus or 0


class Hands:
    """Sends input only while the target app is in front and the person is not using mouse or keyboard."""

    IDLE = 0.8  # seconds without mouse or keyboard before it starts; voice.py needs less, the person has just asked
    mine = -1  # time of the last input that was sent from here, which is not the person

    def __init__(self, h: int, speed: float, plain: bool):
        self.h, self.speed, self.pid = h, speed, pid_of(h)
        if exe(h) in NO_HANDS:
            raise Stop(f"'{exe(h)}' can be looked at but not used: terminals and editors have their own tools, "
                       "browsers have the browser tools, and system consoles belong to the person")
        self.friend = Companion(not plain)
        try:
            self.wait_idle()
            self.front()
            self.mark()
        except Stop as e:
            self.bye(e.code)
            raise

    def bye(self, code: int) -> None:
        self.friend.tell({0: "done", 3: "yours"}.get(code, "stop"))
        self.friend.close()

    @staticmethod
    def last_input() -> int:
        class LII(ctypes.Structure):
            _fields_ = [("size", w.UINT), ("t", w.DWORD)]
        i = LII(8, 0)
        u.GetLastInputInfo(ctypes.byref(i))
        return i.t

    @staticmethod
    def cursor() -> tuple[int, int]:
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    def wait_idle(self) -> None:
        end = time.time() + 15
        while (k.GetTickCount() - self.last_input()) & 0xFFFFFFFF < self.IDLE * 1000 and self.last_input() != Hands.mine:
            if time.time() > end:
                raise Stop("the person is using the computer; nothing was done", 3)
            time.sleep(0.03)

    def front(self) -> None:
        if u.GetForegroundWindow() == self.h and not u.IsIconic(self.h):
            return
        if u.IsIconic(self.h):
            u.ShowWindow(self.h, 9)
        me, other = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
        u.AttachThreadInput(me, other, True)
        u.BringWindowToTop(self.h)
        u.SetForegroundWindow(self.h)
        u.AttachThreadInput(me, other, False)
        end = time.time() + 0.6
        while pid_of(u.GetForegroundWindow()) != self.pid and time.time() < end:
            time.sleep(0.02)
        time.sleep(0.05)
        if pid_of(u.GetForegroundWindow()) != self.pid:
            raise Stop("Windows did not let the app come to the front; ask the person to click on it once")

    def mark(self) -> None:
        time.sleep(0.03)
        self.seen, self.pos = self.last_input(), self.cursor()
        Hands.mine = self.seen

    def check(self) -> None:
        if HALT.is_set():
            raise Stop("stopped by voice")
        x, y = self.cursor()
        if self.last_input() != self.seen or math.hypot(x - self.pos[0], y - self.pos[1]) > 4:
            raise Stop("the person took over", 3)
        if pid_of(u.GetForegroundWindow()) != self.pid:
            raise Stop(f"another app came to the front ({exe(u.GetForegroundWindow())}); stopped")

    def send(self, *events: INPUT) -> None:
        a = (INPUT * len(events))(*events)
        if u.SendInput(len(events), a, ctypes.sizeof(INPUT)) != len(events):
            raise Stop("Windows blocked the input (the app may run as administrator)")

    def pause(self, s: float) -> None:
        end = time.time() + s
        while time.time() < end:
            self.check()
            time.sleep(0.03)

    def move(self, x: int, y: int) -> None:
        self.check()
        x0, y0 = self.cursor()
        if any(l <= x < l + a and t <= y < t + b for l, t, a, b in map(rect, popups(self.h))):
            x0, y0 = x - 3, y  # straight into an open menu: passing over other entries would close it
        n = max(2, int(math.hypot(x - x0, y - y0) / (28 * self.speed)))
        for i in range(1, n + 1):
            self.check()
            t = i / n
            t = t * t * (3 - 2 * t)
            u.SetCursorPos(round(x0 + (x - x0) * t), round(y0 + (y - y0) * t))
            self.mark_fast()
            time.sleep(0.008)
        self.mark()

    def mark_fast(self) -> None:
        self.seen, self.pos = self.last_input(), self.cursor()

    def own(self, x: int, y: int) -> None:
        at = u.WindowFromPoint(w.POINT(x, y)) or 0
        if pid_of(at) != self.pid and u.GetAncestor(at, 2) != self.h:  # Store apps draw from a second process
            raise Stop(f"another window covers the point {x},{y}")

    def mouse(self, flags: int, data: int = 0) -> None:
        self.send(INPUT(0, INPUT.U(mi=MOUSE(0, 0, data & 0xFFFFFFFF, flags, 0, 0))))

    def click(self, x: int, y: int, times: int = 1, right: bool = False) -> None:
        self.move(x, y)
        self.own(x, y)
        down, up = (8, 16) if right else (2, 4)
        self.friend.send(click=[x, y])
        for _ in range(times):
            self.mouse(down)
            self.mouse(up)
            time.sleep(0.05)
        self.mark()

    def drag(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.move(x1, y1)
        self.own(x1, y1)
        self.own(x2, y2)
        self.friend.send(click=[x1, y1])
        self.mouse(2)
        self.mark()
        try:
            self.move(x2, y2)
        finally:
            self.mouse(4)
        self.mark()

    def type(self, text: str) -> None:
        global typed
        typed, line = text, "shift+enter" if exe(self.h) in SENDS else "enter"  # a new line must not send a half message
        if exe(self.h) == "notepad" and self.whole(text):
            return
        for ch in text.replace("\r\n", "\n"):  # one letter at a time and not faster than mark(): several at once come out as the last one repeated in some programs
            self.check()
            if ch in "\n\t":
                self.keys(line if ch == "\n" else "tab")
                continue
            raw = ch.encode("utf-16-le")
            units = [int.from_bytes(raw[i:i + 2], "little") for i in range(0, len(raw), 2)]
            self.send(*[INPUT(1, INPUT.U(ki=KEY(0, c, f, 0, 0))) for c in units for f in (4, 6)])
            self.mark()

    def whole(self, text: str) -> bool:
        """The text goes into the box in one piece, at the cursor. Ctrl+Z of the program takes it out again."""
        self.check()
        x, name = focus(self.h), ctypes.create_unicode_buffer(64)
        u.GetClassNameW(ctypes.c_void_p(x), name, 64)
        if not x or not name.value.lower().startswith(("richedit", "edit")):
            return False
        b = ctypes.create_unicode_buffer(text.replace("\r\n", "\n").replace("\n", "\r" if name.value.lower().startswith("rich") else "\r\n"))
        done = ctypes.c_size_t()
        ok = u.SendMessageTimeoutW(ctypes.c_void_p(x), 0xC2, ctypes.c_size_t(1), b, 2, 3000, ctypes.byref(done))  # EM_REPLACESEL
        self.mark()
        return bool(ok)

    def draw(self, strokes: list[list[tuple[int, int]]]) -> None:
        """Lines with the button held down, for drawing programs."""
        for line in strokes:
            self.move(*line[0])
            for p in line:
                self.own(*p)
            self.mouse(2)
            self.mark()
            left, top, wide, high = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
            try:
                for (xa, ya), (xb, yb) in zip(line, line[1:]):
                    n = max(1, int(math.hypot(xb - xa, yb - ya) / 24))
                    for i in range(1, n + 1):
                        self.check()
                        x, y = xa + (xb - xa) * i / n, ya + (yb - ya) * i / n
                        # a real movement of the mouse: drawing programs do not see a cursor that only jumps
                        self.send(INPUT(0, INPUT.U(mi=MOUSE(int((x - left + .5) * 65536 / wide), int((y - top + .5) * 65536 / high), 0, 0x8000 | 0x4000 | 1, 0, 0))))
                        time.sleep(0.012)
                        self.mark_fast()
                time.sleep(0.03)
            finally:
                self.mouse(4)
            self.mark()

    def keys(self, combo: str) -> None:
        self.check()
        codes = []
        for part in combo.lower().split("+"):
            if part in VK:
                codes.append(VK[part])
            elif len(part) == 1 and part.isascii() and part.isalnum():
                codes.append(ord(part.upper()))
            else:
                raise Stop(f"unknown key '{part}' (the Windows key is left out on purpose)")
        ev = lambda c, up: INPUT(1, INPUT.U(ki=KEY(c, 0, (2 if up else 0) | (1 if c in EXTENDED else 0), 0, 0)))
        self.send(*[ev(c, 0) for c in codes], *[ev(c, 1) for c in reversed(codes)])
        self.mark()


# ---------- drawing ----------
def draw(marks: list[dict], seconds: float) -> None:
    STATE.mkdir(exist_ok=True)
    f = STATE / f"marks-{os.getpid()}-{time.time_ns()}.json"
    f.write_text(json.dumps({"marks": marks, "for": seconds}), encoding="utf-8")
    subprocess.Popen([sys.executable, str(FX), "marks", str(f)], creationflags=0x08000000 | 0x8,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 4
    while f.exists() and time.time() < end:
        time.sleep(0.02)


class Companion:
    """The drop next to the cursor that says what is being done. Purely visual: if it fails, the work goes on."""
    GREEK = lang.GREEK
    WORDS = {"click": ("Πατάω", "Clicking"), "double": ("Ανοίγω", "Opening"), "right": ("Δεξί κλικ", "Right click"),
             "type": ("Γράφω", "Typing"), "keys": ("Πλήκτρα", "Keys"), "down": ("Κατεβαίνω", "Scrolling down"),
             "up": ("Ανεβαίνω", "Scrolling up"), "drag": ("Σέρνω", "Dragging"), "wait": ("Περιμένω", "Waiting"),
             "show": ("Δες εδώ", "Look here"), "start": ("Ξεκινάω", "Starting"), "done": ("Έτοιμο", "Done"),
             "yours": ("Δικό σου", "All yours"), "stop": ("Σταμάτησα", "Stopped")}

    def __init__(self, on: bool, home: tuple[int, int] | None = None):
        self.p = None
        if on:
            self.p = subprocess.Popen([sys.executable, str(FX), "companion", *map(str, home or ())], stdin=subprocess.PIPE, encoding="utf-8",
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            self.tell("start")

    def send(self, **m) -> None:
        if self.p:
            try:
                self.p.stdin.write(json.dumps(m) + "\n")
                self.p.stdin.flush()
            except OSError:
                self.p = None

    def tell(self, word: str, detail: str = "", own: str = "") -> None:
        text = own or lang.say(*self.WORDS[word]) + (f": {detail}" if detail else "")
        self.send(say=text, mood=word if word in ("done", "yours", "stop") else "work")

    def close(self) -> None:
        if self.p:
            try:
                self.p.stdin.close()  # it says goodbye by itself
            except OSError:
                pass


def camera(path: Path, index: int) -> None:
    """One photo. The countdown is always shown, so the camera is never used unseen."""
    import cv2
    friend = Companion(True)
    if index == 0:  # a real camera before a pretend one
        import devices
        index = next((i for i, _ in devices.cameras()), 0)
    cam = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    try:
        if not cam.isOpened():
            raise Stop("no camera, or Windows does not allow it (Settings, Privacy, Camera)")
        for n in (3, 2, 1):
            friend.tell("wait", own=f"{lang.say('Κάμερα', 'Camera')}: {n}")
            end = time.time() + 1
            while time.time() < end:
                cam.read()  # lets the light settle
        ok, frame = cam.read()
        if not ok:
            raise Stop("the camera gave no picture; another program may be using it")
        done, data = cv2.imencode(".jpg", frame)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.tobytes())
        friend.tell("done")
    except Stop:
        friend.tell("stop")
        raise
    finally:
        cam.release()
        friend.close()


# ---------- steps ----------
ACTIONS = ("click", "double", "right", "type", "keys", "scroll", "drag", "wait", "until", "box", "circle", "arrow", "note", "image")


def locate(target, items: list[dict]) -> tuple[list[int], dict | None]:
    """A control by name or id, or [x, y] in the window picture -> rectangle and the control under it."""
    if isinstance(target, list):
        x, y = target[:2]
        under = [c for c in items if c["rect"][0] <= x < c["rect"][0] + c["rect"][2]
                 and c["rect"][1] <= y < c["rect"][1] + c["rect"][3]]
        return [x, y, 0, 0], min(under, key=lambda c: c["rect"][2] * c["rect"][3], default=None)
    t = target.lower()
    for test in (lambda c: c["name"].lower() == t or c["id"].lower() == t, lambda c: t in c["name"].lower()):
        hits = [c for c in items if test(c)]
        useful = [c for c in hits if c["type"] in CLICKABLE] or [c for c in hits if c["type"] not in PASSIVE] or hits
        useful = list({tuple(c["rect"]): c for c in reversed(useful)}.values())[::-1]  # web apps list one thing twice
        if len(useful) > 1:
            raise Stop(f"'{target}' matches {len(useful)} controls, use its id or [x, y]: "
                       + "; ".join(f"{c['type']} '{c['name']}' id={c['id']} {c['rect']}" for c in useful[:6]))
        if useful:
            return useful[0]["rect"], useful[0]
    raise Stop(f"no control called '{target}'; look again")


def run(h: int, steps: list[dict], speed: float, dry: bool, plain: bool) -> None:
    for i, s in enumerate(steps, 1):
        if not isinstance(s, dict) or sum(a in s for a in ACTIONS) != 1:
            raise Stop(f"step {i} needs exactly one of: {', '.join(ACTIONS)}")
    if OWN and not dry and not plain and len(steps) == 1 and ("click" in steps[0] or "scroll" in steps[0]):
        import pointer
        if not ("click" in steps[0] and own_page(h) and not steps[0].get("approved")) and (pointer.click if "click" in steps[0] else pointer.scroll)(h, steps[0]):
            return
    moves = any(a in s for s in steps for a in ACTIONS[:7])
    hands = Hands(h, speed, plain) if moves and not dry else None
    code = 2
    try:
        work(h, steps, hands, dry)
        code = 0
    except Stop as e:
        code = e.code
        raise
    finally:
        if hands:
            hands.bye(code)


def work(h: int, steps: list[dict], hands: Hands | None, dry: bool) -> None:
    speed = hands.speed if hands else 1
    items, fresh = [], False
    for i, s in enumerate(steps, 1):
        act = next(a for a in ACTIONS if a in s)
        v = s[act]
        try:
            mine = own_page(h) and not s.get("approved")
            if mine and (act == "drag" or act == "keys" and frozenset(str(v).lower().replace(" ", "").split("+")) not in OF_BROWSER):
                raise Ask("a step on a personal page: ask the person", str(v) if act == "keys" else "↔")
            if act == "type" and isinstance(v, str) and on_page(h):
                v = seen(v)  # what nobody can see is not in the question, so it is not written either
                if re.search(r"[\r\n\t]", v):  # in a field of one line this is Enter, and Enter may send or order
                    box = locate(s["into"], controls(h))[1] if "into" in s else next((c for c in controls(h) if c["focus"]), None)
                    if getattr(OWN_WISH, "pays", False) or "\t" in v or not box or box["rect"][3] < 45:
                        raise Stop("one line for one field: no new lines and no tabs here")
                s = {**s, act: v}
            if act == "type" and "into" in s:
                writable(h, s["into"], controls(h))  # before the question, and also for an empty text: the click alone would press a button
            if act == "type" and v and on_page(h) and s.get("approved") not in (True, v):  # strangers write what stands on a page: the person reads each text first
                box = locate(s["into"], controls(h))[1] if "into" in s else next((c for c in controls(h) if c["focus"]), None)
                filled_by_them(h, box)  # before the question, not after it
                raise Ask("a text on a web page: ask the person", v, " ".join(even(box["name"], " ").split())[:60] if box else "")
            needs = act in ("click", "double", "right", "type", "drag") or isinstance(v, str) and act in ("box", "circle") \
                or isinstance(s.get("at"), str)
            if needs and not fresh:
                items, fresh = controls(h), True
            x0, y0, _, _ = rect(h)
            mid = lambda r: (x0 + r[0] + r[2] // 2, y0 + r[1] + r[3] // 2)
            what, own = "", str(s.get("say", ""))
            tell = lambda word, detail="": hands.friend.tell(word, detail, own) if hands else None
            if act in ("click", "double", "right"):
                r, c = locate(v, items)
                what = f"{c['type']} '{c['name']}'" if c else "no known control"
                if c and not c["enabled"]:
                    raise Stop(f"{what} is disabled")
                guard(h, c, items, v, s.get("approved"))
                if mine:
                    raise Ask("a step on a personal page: ask the person", f"'{c['name']}'" if c and c["name"].strip() else "?")
                tell(act, c["name"][:40] if c else "")
                if hands:
                    hands.click(*mid(r), times=2 if act == "double" else 1, right=act == "right")
                    hands.pause(0.25 / speed)
                fresh = False
            elif act == "type":
                if "into" in s:
                    r, c = locate(s["into"], items)
                    writable(h, s["into"], items)
                    if c and c["password"]:
                        raise Stop("password boxes are filled by the person")
                    filled_by_them(h, c)
                    what = f"into {c['type']} '{c['name']}'" if c else ""
                    tell("type", c["name"][:40] if c else "")
                    if hands:
                        hands.click(*mid(r))
                        if s.get("replace"):  # not every text box knows ctrl+a; in a table cell only ctrl+a is safe
                            for combo in ("ctrl+home", "ctrl+shift+end") if c and c["type"] == "Edit" else ("ctrl+a",):
                                hands.keys(combo)
                            if not v:
                                hands.keys("delete")
                elif any(c["focus"] and c["password"] for c in items):
                    raise Stop("password boxes are filled by the person")
                else:
                    filled_by_them(h, next((c for c in items if c["focus"]), None))
                    tell("type")
                if hands:
                    hands.type(v)
                fresh = False
            elif act == "keys":
                v = "+".join({"escape": "esc", "return": "enter", "del": "delete", "control": "ctrl"}.get(x.strip(), x.strip()) for x in v.lower().split("+"))  # one name for each key, so the checks below know it
                if frozenset(v.lower().split("+")) in RISKY_KEYS and s.get("approved") not in (True, v):
                    raise Ask(f"{v} can send, close or delete: ask the person, then add \"approved\": true", v)
                by_letters(h, v, controls(h) if on_page(h) else [], s.get("approved"))
                if "enter" in v.lower():
                    enter(h, s.get("approved"))
                tell("keys", v)
                if hands:
                    hands.keys(v)
                    hands.pause(0.2 / speed)
                fresh = False
            elif act == "scroll":
                tell("down" if v < 0 else "up")
                if hands:
                    r = locate(s["at"], items)[0] if "at" in s else [0, 0, *rect(h)[2:]]
                    hands.move(*mid(r))
                    hands.own(*mid(r))
                    for _ in range(abs(int(v))):
                        hands.check()
                        hands.mouse(0x800, 120 if v > 0 else -120)
                        hands.mark()
                        time.sleep(0.03 / speed)
                    hands.pause(0.2 / speed)
                fresh = False
            elif act == "drag":
                if on_page(h):  # pressing and letting go is a click, and some pages pay by sliding
                    if abs(v[0] - v[2]) + abs(v[1] - v[3]) < 12:
                        raise Stop("too short for a drag: use click")
                    for spot in (v[:2], v[2:4]):
                        try:
                            guard(h, None, items, spot, None)
                        except Ask as e:
                            raise Stop(f"a drag over {e.what}: click it instead") from None
                    if getattr(OWN_WISH, "pays", False) and ((got := page_of(h, items))[1] is False or till(title(h), [i["name"] for i in got[0] if i["type"] not in ("Edit", "Window", "TabItem")])):
                        raise Stop("no drag on a page that pays: the person does it")
                    if s.get("approved") not in (True, "↔"):
                        raise Ask("a drag on a web page: ask the person", "↔")
                tell("drag")
                if hands:
                    hands.drag(v[0] + x0, v[1] + y0, v[2] + x0, v[3] + y0)
                fresh = False
            elif act == "until":  # wait for something to appear, so slow pages need no guessing
                tell("wait", str(v)[:30])
                end = time.time() + min(60, float(s.get("max", 20)))
                while not dry:
                    if any(v.lower() in c["name"].lower() or v == c["id"] for c in controls(h)):
                        break
                    if time.time() > end:
                        raise Stop(f"'{v}' did not appear")
                    if hands:
                        hands.pause(0.2)
                    else:
                        time.sleep(0.2)
                fresh = False
            elif act == "wait":
                tell("wait")
                hands.pause(v) if hands else None if dry else time.sleep(v)
                fresh = False
            else:
                if act in ("box", "circle"):
                    at = list(locate(v, items)[0]) if isinstance(v, str) else list(v)
                    at = [at[0] + x0, at[1] + y0, at[2], at[3]]
                elif act == "image":
                    if not Path(v).is_file():
                        raise Stop(f"no picture at {v}")
                    at = [s["at"][0] + x0, s["at"][1] + y0, s["at"][2]]
                else:
                    at = [n + (x0, y0)[j % 2] for j, n in enumerate(v)]
                tell("show")
                if not dry:
                    draw([{"kind": act, "at": at, "text": s.get("text", ""),
                           "file": v if act == "image" else "", "opacity": float(s.get("opacity", 1))}], float(s.get("for", 5)))
            print(f"{'would do' if dry else 'done'} {i}: {act} {what}".rstrip())
        except Stop as e:
            e.args = (f"step {i} of {len(steps)} ({act}): {e}" + ("" if i == 1 or dry else f"; steps 1-{i - 1} were done"),)
            raise


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("windows")
    s.add_parser("clear")
    s.add_parser("open").add_argument("name")
    a = s.add_parser("arrange")
    a.add_argument("layout", choices=("left", "right", "full", "columns", "grid"))
    a.add_argument("titles", nargs="+")
    a = s.add_parser("shot")
    a.add_argument("title")
    a.add_argument("--out")
    a.add_argument("--area")
    a.add_argument("--copy", action="store_true")
    a = s.add_parser("film")
    a.add_argument("title")
    a.add_argument("seconds", type=float)
    a.add_argument("--out")
    a = s.add_parser("media")
    a.add_argument("key", choices=("play", "next", "previous", "louder", "quieter", "mute"))
    a.add_argument("--times", type=int, default=1)
    a = s.add_parser("camera")
    a.add_argument("--out")
    a.add_argument("--index", type=int, default=0)
    a = s.add_parser("look")
    a.add_argument("title")
    a.add_argument("--out")
    a = s.add_parser("run")
    a.add_argument("title")
    a.add_argument("steps")
    a.add_argument("--dry", action="store_true")
    a.add_argument("--speed", type=float, default=1.0, help="mouse speed, 0.3 slow to 3 fast")
    a.add_argument("--plain", action="store_true", help="without the companion next to the cursor")
    o = p.parse_args()
    try:
        if o.cmd == "windows":
            for h in windows():
                e = exe(h)
                print(f"{title(h)}  [{e}]" + ("  (blocked)" if e in SECRET else "  (look only)" if e in NO_HANDS else ""))
        elif o.cmd == "clear":
            STATE.mkdir(exist_ok=True)
            (STATE / "clear").write_text("x")
        elif o.cmd in ("open", "arrange", "shot", "film", "media"):
            import desk
            if o.cmd == "open":
                desk.open_app(o.name)
            elif o.cmd == "arrange":
                desk.arrange(o.layout, o.titles)
            elif o.cmd == "shot":
                area = [int(n) for n in o.area.split(",")] if o.area else None
                desk.shot(find(o.title), Path(o.out) if o.out else STATE / "shot.png", area, o.copy)
            elif o.cmd == "film":
                desk.film(find(o.title), Path(o.out) if o.out else STATE / "film.mp4", o.seconds)
            else:
                desk.media(o.key, o.times)
        elif o.cmd == "camera":
            out = Path(o.out) if o.out else STATE / "camera.jpg"
            camera(out, o.index)
            print(f"picture: {out}")
        elif o.cmd == "look":
            h = find(o.title)
            out = Path(o.out) if o.out else STATE / "look.png"
            picture(h, out)
            print(f"picture: {out}")
            for c in controls(h):
                if c["name"] or c["id"]:
                    flags = "".join(f" {n}" for n, on in (("PASSWORD", c["password"]), ("disabled", not c["enabled"]),
                                                          ("focused", c["focus"])) if on)
                    print(f"{c['type']} '{c['name'][:80]}' id={c['id']} {c['rect']}{flags}")
        else:
            src = sys.stdin.buffer.read().decode("utf-8") if o.steps == "-" else o.steps
            if src.endswith(".json"):
                src = Path(src).read_text(encoding="utf-8")
            steps = json.loads(src)
            run(find(o.title), steps if isinstance(steps, list) else [steps], min(3, max(0.3, o.speed)), o.dry, o.plain)
        return 0
    except Stop as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return e.code
    except json.JSONDecodeError as e:
        print(f"STOPPED: the steps are not valid JSON: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.modules["screen"] = sys.modules["__main__"]  # desk.py uses this same module, not a second copy
    sys.exit(main())
