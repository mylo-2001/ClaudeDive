"""Windows 11 itself: taskbar, theme, colours, wallpaper, desktops, settings pages, and a look for updates. No administrator needed.
Every value is kept the first time it changes, so "επανέφερε τα Windows όπως ήταν" puts all of them back. Updates are only looked up.
  windows.py state             reads everything, changes nothing
  windows.py updates           what Windows Update and Lenovo have for this computer
  windows.py do "σκούρο θέμα" """
from __future__ import annotations

import ctypes
import json
import os
import random
import re
import sys
import threading
import urllib.request
import winreg
import xml.etree.ElementTree as ET
from ctypes import wintypes as w
from pathlib import Path

import card
import laptop
import screen as s

u, say, OFF = ctypes.windll.user32, laptop.say, laptop.OFF
BEFORE = Path.home() / ".claude/skills-data/copilot-windows.json"
CV = r"Software\Microsoft\Windows\CurrentVersion"
ADV, LOOK = CV + r"\Explorer\Advanced", CV + r"\Themes\Personalize"
# name: (key, value, value when it was never set)
REG = {"apps": (LOOK, "AppsUseLightTheme", 1), "system": (LOOK, "SystemUsesLightTheme", 1), "glass": (LOOK, "EnableTransparency", 1),
       "barcolor": (LOOK, "ColorPrevalence", 0), "align": (ADV, "TaskbarAl", 1), "taskview": (ADV, "ShowTaskViewButton", 1),
       "seconds": (ADV, "ShowSecondsInSystemClock", 0), "labels": (ADV, "TaskbarGlomLevel", 0), "endings": (ADV, "HideFileExt", 1),
       "hidden": (ADV, "Hidden", 2), "searchbox": (CV + r"\Search", "SearchboxTaskbarMode", 2), "icons": (ADV, "HideIcons", 0),
       "autocolor": (r"Control Panel\Desktop", "AutoColorization", 0), "papertype": (CV + r"\Explorer\Wallpapers", "BackgroundType", 0),
       "spotlight": (CV + r"\DesktopSpotlight\Settings", "EnabledState", 0)}
PAGES = (("windowsupdate", r"windows update|ενημερωσ|αναβαθμισ|updates?\b"), ("taskbar", r"γραμμη[σ]? εργασιων|taskbar"), ("personalization-background", r"φοντο|ταπετσαρια|wallpaper|background"),
         ("colors", r"χρωματ|colou?rs"), ("themes", r"θεμα|themes?\b"), ("lockscreen", r"οθονη[σ]? κλειδωματοσ|lock screen"), ("personalization-start", r"μενου εναρξη|εναρξησ|start menu"),
         ("personalization", r"εξατομικευση|personali"), ("nightlight", r"νυχτερινο|night ?light"), ("display", r"οθονη|display|αναλυση|resolution"), ("sound", r"ηχο|sound"),
         ("bluetooth", r"bluetooth|μπλουτουθ|συσκευ|devices"), ("printers", r"εκτυπωτ|printer"), ("mousetouchpad", r"ποντικ|mouse"), ("devices-touchpad", r"touchpad|επιφανεια αφησ"), ("typing", r"πληκτρολογ|keyboard"),
         ("network-wifi", r"wi-?fi|ασυρματ"), ("network-vpn", r"\bvpn\b"), ("network", r"δικτυ|ιντερνετ|internet|network"), ("batterysaver", r"μπαταρ|battery|ενεργεια|power"),
         ("storagesense", r"αποθηκευτικ|χωρ(ο|οσ|ου) αποθηκευση|δισκ|storage"), ("notifications", r"ειδοποιησ|notification"), ("quiethours", r"μην ενοχλειτε|do not disturb|focus"),
         ("appsfeatures", r"εφαρμογ|προγραμματ|\bapps"), ("defaultapps", r"προεπιλεγμεν|default"), ("startupapps", r"στην εκκινηση|startup"), ("regionlanguage", r"γλωσσ|language"),
         ("dateandtime", r"ωρασ|ημερομην|date|time"), ("easeofaccess", r"προσβασιμοτητ|accessibility"), ("easeofaccess-mousepointer", r"δεικτη|pointer"), ("fonts", r"γραμματοσειρ|fonts"),
         ("privacy", r"απορρητ|privacy"), ("clipboard", r"προχειρ|clipboard"), ("multitasking", r"πολλαπλ|multitask|snap"), ("recovery", r"επαναφορ|recovery"), ("about", r"συστηματ|about|system"))
KEYS = {"desktop": (0x5B, 0x44), "views": (0x5B, 0x09), "new": (0x5B, 0x11, 0x44), "nextdesk": (0x5B, 0x11, 0x27), "prevdesk": (0x5B, 0x11, 0x25), "closedesk": (0x5B, 0x11, 0x73),
        "clipboard": (0x5B, 0x56), "emoji": (0x5B, 0xBE), "notes": (0x5B, 0x4E), "quick": (0x5B, 0x41), "widgets": (0x5B, 0x57), "snap": (0x5B, 0x5A), "start": (0x5B,),
        "captions": (0x5B, 0x11, 0x4C), "cast": (0x5B, 0x4B)}


def parse(text: str) -> tuple[str, str] | None:
    """('theme', 'dark') from a sentence that is only about Windows, or None."""
    t = s.plain(text).strip(" .!;,·")
    if re.search(r"claudedive|γραψε |type |write ", t) or len(t.split()) > 12:
        return None
    if x := made(t):
        return "paper", x
    win = re.search(r"windows|γουιντοουσ|υπολογιστ|λαπτοπ|laptop|συστηματοσ", t)
    bar = re.search(r"γραμμη[σ]? εργασιων|taskbar|μπαρα[σ]? (των |στα |του )?windows|(nav ?bar|windows) .*(windows|nav ?bar|μπαρα)", t)
    off = bool(OFF.search(t) or re.search(r"κρυψ|κρυβ|hide|αφαιρεσ", t))
    way = "off" if off else "on"
    if re.search(r"(επ[αε]ν[αε]φερε|γυρισε|φερε|βαλε|restore|undo).*(windows|εμφανιση|γραμμη εργασιων).*(ηταν|πριν|πισω|before|back)|(επ[αε]ν[αε]φερε|restore) (τα |την )?(windows|εμφανιση)", t):
        return "restore", ""
    if re.search(r"ενημερωσ|αναβαθμισ|updates?\b", t) and (win or re.search(r"\bbios\b|vantage|lenovo|driver|οδηγ", t) or re.search(r"^(υπαρχουν|εχ(ω|ει|ουμε)|ελεγ|ψαξε|δεσ|check)", t)):
        if re.search(r"vantage|lenovo", t):
            return "vantage", ""
        if re.search(r"^(ανοιξε|open)", t):
            return "page", "windowsupdate"
        return "install" if re.search(r"εγκατ[αε]στ|περασ|install|^(κανε|βαλε)", t) else "updates", ""
    if re.search(r"\bbios\b", t) and re.search(r"εκδοση|νεο|version|newer|δεσ|ελεγ", t):
        return "updates", ""
    if re.search(r" και | and ", t):
        return None  # more than one thing: needs thinking
    if re.search(r"ρυθμισ|settings", t):
        if re.fullmatch(r"(ανοιξε |δειξε |open |show )?(μου )?(τισ |the )?(ρυθμισεισ|settings)( των| του| στα)?( windows| υπολογιστη| συστηματοσ)?", t):
            return "page", ""
        if re.match(r"(ανοιξε|δειξε|παμε|πηγαινε|open|show|go to|ρυθμισεισ|settings)", t):
            return next((("page", p) for p, rule in PAGES if re.search(rule, t)), None)
        return None
    if bar:
        if re.search(r"αριστερ|left", t):
            return "taskbar", "left"
        if re.search(r"κεντρ|μεση|cent", t):
            return "taskbar", "center"
        if re.search(r"αναζητηση|search", t):
            return "searchbox", "off" if off else "icon" if re.search(r"εικονιδιο|icon", t) else "on"
        if re.search(r"δευτερολεπτ|seconds", t):
            return "seconds", way
        if re.search(r"ονοματα|ετικετ|labels|names", t):
            return "labels", way
        if re.search(r"προβολη εργασιων|task view", t):
            return "taskview", way
        if re.search(r"αυτοματ|auto", t) and off or re.search(r"κρυψ|κρυβ|hide", t):
            return "taskbar", "hide"
        if re.search(r"εμφανισ|δειξε|παντα|show|ξεκρυψ", t):
            return "taskbar", "show"
        if (c := card.color(t)) or re.search(r"χρωμα|colou?r", t):
            return "barcolor", "off" if off else "#%02x%02x%02x" % c if c else "on"
        return "page", "taskbar"
    if re.search(r"ρολοι|clock", t) and re.search(r"δευτερολεπτ|seconds", t):
        return "seconds", way
    if re.search(r"(σκουρο|σκοτειν|μαυρο|dark|φωτειν|ανοιχτο|ασπρο|λευκο|light)\w* (θεμα|εμφανιση|λειτουργια|theme|mode)|(θεμα|εμφανιση|theme|mode) (σε )?(σκουρ|σκοτειν|μαυρ|dark|φωτειν|ανοιχτ|ασπρ|λευκ|light)"
                 r"|windows (πιο )?(σκουρ|σκοτειν|μαυρ|dark|φωτειν|ανοιχτοχρ|ασπρ|light)", t):
        return "theme", "dark" if bool(re.search(r"σκουρ|σκοτειν|μαυρ|dark", t)) != off else "light"
    if re.search(r"διαφανεια|transparency", t) and (win or re.match(r"(ανοιξε|κλεισε|βαλε|βγαλε|turn)", t)):
        return "glass", way
    if re.search(r"φοντο|ταπετσαρια|wallpaper|background", t) and (win or re.search(r"επιφανεια[σ]? εργασιασ|desktop|ταπετσαρια|wallpaper|οθονη", t) or
                                                                    re.search(r"(φωτογραφια|εικονα) .*(φοντο|background)|(φοντο|background) .*(φωτογραφια|εικονα)", t)):
        if m := re.search(r"(?:φωτογραφια|εικονα|αρχειο|photo|picture) (?:με ονομα |που λεγεται |named )?(.+?)(?: (?:για|σαν|ωσ|στο|as) (?:το )?(?:φοντο|ταπετσαρια|wallpaper|background).*)?$", t):
            if not re.search(r"^(φοντο|του φοντου|στο φοντο|για|σαν|στην|τησ)\b|αλλη|επομενη|τυχαια|random|next", m[1]):
                return "paper", "this" if re.match(r"αυτη|που βλεπω|this", m[1]) else m[1]
        if re.search(r"αυτη(ν)? τη|this", t):
            return "paper", "this"
        if c := card.color(t):
            return "paper", ("blend " if re.search(r"ντεγκραντε|σβησιμο|gradient|διαβαθμιση", t) else "plain ") + "#%02x%02x%02x" % c
        if re.search(r"αλλαξ|αλλη|αλλο|επομεν|τυχαι|βαλε|change|next|random|set", t):
            return "paper", "next"
        return None
    if re.search(r"(χρωμα|τονισμ|accent|colou?r).*windows|windows.*(χρωμα|accent|colou?r)|χρωμα τονισμου|accent colou?r", t) or win and re.match(r"(κανε|βαψε|make) (τα )?windows", t):
        return ("accent", "#%02x%02x%02x" % c) if (c := card.color(t)) else ("page", "colors") if re.search(r"χρωμα|colou?r|accent", t) else None
    if re.search(r"(καταληξ|επεκτασ)\w* .*(αρχει|ονομ)|file (extensions|endings)", t):
        return "endings", way
    if re.search(r"κρυφ\w+ (αρχεια|φακελ)|hidden (files|folders)", t):
        return "hidden", "off" if OFF.search(t) or re.match(r"κρυψ|hide", t) else "on"
    desk = re.search(r"επιφανει(α|ασ|εσ) εργασιασ|desktop", t)
    if desk and re.search(r"εικονιδια|icons", t):
        return "icons", way
    if desk and re.search(r"\bνεα|καινουργια|new", t):
        return "keys", "new"
    if desk and re.search(r"επομενη|δεξια|next", t):
        return "keys", "nextdesk"
    if desk and re.search(r"προηγουμενη|αριστερα|previous", t):
        return "keys", "prevdesk"
    if desk and re.search(r"κλεισ|close", t):
        return "keys", "closedesk"
    if desk and re.match(r"(δειξε|πηγαινε|ελαχιστοποιησε|show|go|επιφανεια|desktop)", t):
        return "keys", "desktop"
    if not re.match(r"(πατα|πατησε|κλικ|κανε κλικ|επιλεξε|click|press|που |δειξε μου που)", t):
        for name, rule in (("views", r"(ολα τα|all( the)?) (ανοιχτα )?(παραθυρα|windows)$|task view|προβολη εργασιων"), ("clipboard", r"(ιστορικο|history).*(προχειρ|αντιγραφ|clipboard)|(προχειρ|clipboard).*(ιστορικο|history)"),
                           ("emoji", r"^(ανοιξε |βαλε |δειξε |open )?(τα |το |the )?(emojis?|φατσουλεσ|εμοτζι)$"), ("notes", r"^(ανοιξε |δειξε |open |show )(μου )?(τισ |the )?(ειδοποιησεισ|notifications|ημερολογιο των windows)$"),
                           ("quick", r"γρηγορ\w+ ρυθμισ|quick settings|κεντρο ελεγχου"), ("widgets", r"^(ανοιξε |δειξε |open |show )(τα |the )?widgets$"), ("snap", r"διαταξ\w+ (των )?παραθυρ|snap layout"),
                           ("start", r"(μενου εναρξη|μενου εναρξησ|start menu)$"), ("captions", r"ζωντανοι υποτιτλοι|ζωντανουσ υποτιτλουσ|live captions"), ("cast", r"ασυρματη οθονη|ασυρματη προβολη|\bcast\b")):
            if re.search(rule, t):
                return "keys", name
        if m := re.fullmatch(r"(ελαχιστοποιησ\w*|minimi[sz]e|μεγιστοποιησ\w*|maximi[sz]e|μεγαλωσε|πληρησ οθονη|επ[αε]ν[αε]φερε|restore)( το| the| αυτο το| this)?( παραθυρο| window| it)?", t):
            if m[3] or re.match(r"ελαχ|μεγιστ|m[ai]", m[1]):
                return "window", "min" if re.match(r"ελαχ|mini", m[1]) else "normal" if re.match(r"επ[αε]ν|rest", m[1]) else "max"
    return None


# ---------- the values ----------
def read(name: str):
    key, value, normal = REG[name]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, value)[0]
    except OSError:
        return None


def remember(name: str, old) -> None:
    """Only the first value counts: the one the person had."""
    kept = json.loads(BEFORE.read_text(encoding="utf-8")) if BEFORE.exists() else {}
    if name not in kept:
        BEFORE.parent.mkdir(parents=True, exist_ok=True)
        BEFORE.write_text(json.dumps({**kept, name: old}, ensure_ascii=False, indent=1), encoding="utf-8")


def write(name: str, n: int | None, keep: bool = True) -> None:
    key, value, normal = REG[name]
    if keep:
        remember(name, read(name))
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            if n is not None:
                return winreg.SetValueEx(k, value, 0, winreg.REG_DWORD, n)
            if read(name) is not None:
                winreg.DeleteValue(k, value)
    except PermissionError as e:
        raise s.Stop(say("Τα Windows το κρατούν κλειδωμένο. Άλλαξέ το στις Ρυθμίσεις", "Windows keeps this locked. Change it in Settings")) from e


def tell(area: str = "ImmersiveColorSet") -> None:
    """Every window hears that the setting changed. Beside the work, because slow windows make it take seconds."""
    def call() -> None:
        for name in (area, "TraySettings"):
            u.SendMessageTimeoutW(w.HWND(0xFFFF), 0x1A, 0, ctypes.c_wchar_p(name), 2, 200, None)
        ctypes.windll.shell32.SHChangeNotify(0x8000000, 0x1000, None, None)
    threading.Thread(target=call).start()


class Bar(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("h", w.HWND), ("msg", w.UINT), ("edge", w.UINT), ("rc", w.RECT), ("value", w.LPARAM)]


def autohide(on: bool | None = None) -> bool:
    api = ctypes.windll.shell32.SHAppBarMessage
    api.argtypes, api.restype = [w.DWORD, ctypes.POINTER(Bar)], ctypes.c_size_t
    b = Bar(ctypes.sizeof(Bar), u.FindWindowW("Shell_TrayWnd", None))
    if on is not None:
        b.value = 1 if on else 0
        api(10, ctypes.byref(b))
    return bool(api(4, ctypes.byref(b)) & 1)


def accent(rgb: tuple | None = None) -> tuple[int, int, int]:
    """The accent colour, with the two functions that the Settings app itself uses (uxtheme, by number, not documented)."""
    ux, p = ctypes.WinDLL("uxtheme"), (ctypes.c_uint32 * 2)()
    ux[120](p, 0)
    if rgb:
        p[1] = p[0] = 0xFF000000 | rgb[2] << 16 | rgb[1] << 8 | rgb[0]
        if ux[122](p, 1):
            raise s.Stop(say("Τα Windows δεν άλλαξαν το χρώμα", "Windows did not change the colour"))
        ux[120](p, 0)
    return p[1] & 255, p[1] >> 8 & 255, p[1] >> 16 & 255


def icons(hide: bool) -> None:
    """The switch of the right click menu of the desktop."""
    if bool(read("icons")) == hide:
        return
    remember("icons", read("icons"))
    found = []

    def look(h, _):
        if v := u.FindWindowExW(w.HWND(h), None, "SHELLDLL_DefView", None):
            found.append(v)
        return True
    u.FindWindowExW.restype = ctypes.c_void_p
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(look), None)
    for v in found[:1]:
        u.SendMessageTimeoutW(w.HWND(v), 0x111, 0x7402, None, 2, 2000, None)


# ---------- wallpaper ----------
PAPER = r"(?:φοντο|ταπετσαρια|wallpaper|background)"
LAST = BEFORE.parent / "wallpaper-last.txt"


def made(t: str) -> str:
    """'make έναν γαλαξία' for a wallpaper that is painted here, 'scene' for the live scene, 'back' for the one before."""
    if not re.search(rf"\b{PAPER}\b", t) or re.search(r"καρτα|γραμματ|excel|word|slide|site|σελιδα|zoom|teams|video|βιντεο|παρασκηνιο|κειμεν|κουμπι", t):
        return ""
    if re.search(rf"^(?:γυρν\w*|γυρισε|φερε|βαλε|επαναφερε|restore)\b.*(?:παλιο|προηγουμενο|πισω|πριν|old|previous|back)", t):
        return "back"
    if re.search(rf"^(?:κανε|βαλε|make|set)\b.*(?:τη σκηνη|αυτη τη σκηνη|the scene)\b", t):
        return "scene"
    m = re.match(rf"(?:θελω |μπορεισ να |να )*(?:φτιαξε|φτιαξεισ|ζωγραφισε|σχεδιασε|βαλε|βαλεισ|αλλαξε|αλλαξεισ|κανε|θελω|make|paint|set|put)\b(.*)$", t)
    if not m:
        return ""
    left = re.sub(rf"\b(?:{PAPER}|μου|το|τη|την|τον|ενα|εναν|μια|στο|στον|στην|στη|για|σαν|ωσ|να|εχει|ειναι|δειχνει|με|επιφανεια|επιφανειασ|εργασιασ|οθονη|οθονησ|οθονη|υπολογιστη|υπολογιστη|laptop|pc|πισι|desktop|windows|τησ|του|ωραιο|ομορφο|νεο|καινουριο|καινουργιο|αλλο|a|an|the|my|of|with|for|new|nice|μονοσ|σου)\b", " ", m[1])
    left = " ".join(re.sub(r"[^\w ]", " ", left).split())
    if len(left) < 4 or card.color(left) or re.search(r"\b(?:φωτογραφια|εικονα|αρχειο|photo|picture|αλλη|επομεν\w*|τυχαι\w*|next|random|αυτη|this|χρωμα|color|μαυρο|ασπρο)\b", left):
        return ""
    return "make " + left


def paper(path: str | None = None) -> str:
    now = ctypes.create_unicode_buffer(520)
    u.SystemParametersInfoW(0x73, 520, now, 0)
    if path is not None:
        remember("paper", now.value)
        if now.value != path:
            LAST.write_text(now.value, encoding="utf-8")
        write("papertype", 0)
        write("spotlight", 0)  # or Windows Spotlight puts its own picture back tomorrow
        if not u.SystemParametersInfoW(0x14, 0, ctypes.c_wchar_p(path), 3):
            raise s.Stop(say("Τα Windows δεν δέχτηκαν την εικόνα", "Windows did not take the picture"))
        return path
    return now.value


def folders() -> list[Path]:
    got = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CV + r"\Explorer\User Shell Folders") as k:
        for name in ("My Pictures", "Desktop", "{374DE290-123F-4565-9164-39C4925E467B}"):
            try:
                got.append(Path(os.path.expandvars(winreg.QueryValueEx(k, name)[0])))
            except OSError:
                pass
    return [f for f in got if f.is_dir()]


def pictures(name: str = "") -> list[Path]:
    """Pictures in Pictures, Desktop and Downloads (three folders deep) whose name has all the words, newest first."""
    words, out = [x for x in re.split(r"[\W_]+", s.plain(name)) if x and x not in ("τη", "την", "το", "τησ", "του", "με", "the", "jpg", "png", "jpeg")], []
    for base in folders():
        for at, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith((".", "node_modules"))] if len(Path(at).relative_to(base).parts) < 3 else []
            out += [Path(at, f) for f in files if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".webp")) and all(x in s.plain(f) for x in words)]
            if len(out) > 4000:
                break
    return sorted(out, key=lambda f: f.stat().st_mtime, reverse=True)


def picture(arg: str) -> str:
    """The file for 'plain #rrggbb', 'blend #rrggbb', 'next', 'this' or a name."""
    from PIL import Image
    if arg == "back":
        old = LAST.read_text(encoding="utf-8") if LAST.exists() else ""
        if not old or not Path(old).is_file():
            raise s.Stop(say("Δεν έχω κρατήσει προηγούμενο φόντο", "I kept no earlier wallpaper"))
        return old
    if arg.startswith(("plain", "blend")):
        kind, c = arg.split()
        rgb = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
        size = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        im = Image.new("RGB", size, rgb)
        if kind == "blend":
            import numpy as np
            y, x = np.mgrid[0:1:size[1] * 1j, 0:1:size[0] * 1j]
            k = np.clip(((x + y) / 2)[..., None] + np.random.default_rng(3).normal(0, 0.006, (size[1], size[0], 1)), 0, 1)  # a little grain: no stripes
            a, b = np.array([c + (255 - c) * 0.28 for c in rgb]), np.array([c * 0.38 for c in rgb])
            im = Image.fromarray((a * (1 - k) + b * k).astype("uint8"))
        f = BEFORE.parent / f"wallpaper-{kind}-{c[1:]}.png"
        im.save(f)
        return str(f)
    if arg == "this":  # the picture that is open in a viewer: its name is in the title
        for h in s.windows():
            if m := re.search(r"([^\\/:*?\"<>|]+\.(?:jpe?g|png|bmp|webp))", s.title(h), re.I):
                if f := [p for p in pictures() if p.name.lower() == m[1].strip().lower()]:
                    return str(f[0])
        raise s.Stop(say("Άνοιξε πρώτα τη φωτογραφία ή πες μου το όνομά της", "Open the picture first, or tell me its name"))
    if arg == "next":
        big = []
        for f in random.sample(all_ := pictures(), min(60, len(all_))):
            try:
                with Image.open(f) as im:
                    if im.width >= 1600 and im.width > im.height * 1.2:
                        big.append(f)
            except OSError:
                pass
            if big:
                return str(big[0])
        raise s.Stop(say("Δεν βρήκα μεγάλη φωτογραφία στις Εικόνες σου", "No large picture in your Pictures"))
    if not (f := pictures(arg)):
        raise s.Stop(say(f"Δεν βρήκα φωτογραφία «{arg[:24]}»", f"No picture “{arg[:24]}”"))
    return str(f[0])


def restore() -> int:
    """Everything back to what it was before the first change."""
    if not BEFORE.exists():
        return 0
    kept = json.loads(BEFORE.read_text(encoding="utf-8"))
    if "icons" in kept:
        icons(bool(kept["icons"]))
    for name, old in kept.items():
        if name == "autohide":
            autohide(old)
        elif name == "accent":
            accent(tuple(old))
        elif name == "paper":
            u.SystemParametersInfoW(0x14, 0, ctypes.c_wchar_p(old), 3)
    for name, old in kept.items():  # last, because the calls above write some of them too
        if name in REG and name != "icons":
            write(name, old, False)
    tell()
    BEFORE.unlink()
    return len(kept)


# ---------- updates: only a look ----------
def windows_updates() -> list[str]:
    """Titles that Windows Update offers. It takes about half a minute; nothing is downloaded."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    found = win32com.client.Dispatch("Microsoft.Update.Session").CreateUpdateSearcher().Search("IsInstalled=0 and IsHidden=0").Updates
    return [found.Item(i).Title for i in range(found.Count)]


def bios() -> dict:
    """The BIOS here and the newest one in Lenovo's public list. Only the model code (like 21ST) is in the address."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
        maker, model, here = (str(winreg.QueryValueEx(k, n)[0]) for n in ("SystemManufacturer", "SystemProductName", "BIOSVersion"))
    number = lambda t: tuple(int(x) for x in m[1].split(".")) if (m := re.search(r"(\d+\.\d+)", t)) else ()
    got = {"maker": maker.title(), "here": ".".join(map(str, number(here))) or here, "newest": ""}
    if "lenovo" not in maker.lower() or not re.match(r"\w{4}", model):
        return got
    site = "https://download.lenovo.com/"

    def fetch(url: str) -> ET.Element:
        if not url.startswith(site):
            raise s.Stop("unexpected address in the list of Lenovo")
        with urllib.request.urlopen(url, timeout=15) as r:
            return ET.fromstring(r.read(3_000_000).decode("utf-8-sig"))
    for p in fetch(f"{site}catalog/{model[:4]}_Win11.xml").iter("package"):
        if re.search(r"BIOS", p.findtext("category") or ""):
            v = fetch((p.findtext("location") or "").strip()).get("version", "")
            if number(v) > number(got["newest"]):
                got["newest"] = v
    got["new"] = number(got["newest"]) > number(here)
    return got


def updates() -> str:
    got: dict = {}

    def run(name, f):
        try:
            got[name] = f()
        except Exception as e:
            got[name] = e
    both = [threading.Thread(target=run, args=x, daemon=True) for x in (("win", windows_updates), ("bios", bios))]
    [x.start() for x in both]
    [x.join(120) for x in both]
    win, b, lines = got.get("win"), got.get("bios"), []
    if not isinstance(win, list):
        lines.append(say("Windows: δεν απάντησε το Windows Update", "Windows Update did not answer"))
    elif not win:
        lines.append(say("Windows: όλα ενημερωμένα", "Windows: up to date"))
    else:
        lines.append(say(f"Windows: {len(win)} {'ενημέρωση' if len(win) == 1 else 'ενημερώσεις'}", f"Windows: {len(win)} update{'s' * (len(win) > 1)}"))
        lines += [f"• {x if len(x) < 47 else x[:44].rstrip() + '…'}" for x in win[:6]]
        if len(win) > 6:
            lines.append(say(f"και {len(win) - 6} ακόμα", f"and {len(win) - 6} more"))
    if not isinstance(b, dict):
        lines.append(say("BIOS: δεν απάντησε η Lenovo", "BIOS: Lenovo did not answer"))
    elif not b["newest"]:
        lines.append(f"BIOS {b['here']}: " + say(f"δες το στην εφαρμογή της {b['maker']}", f"look in the app of {b['maker']}"))
    else:
        lines.append(f"BIOS {b['here']}: " + (say(f"βγήκε η {b['newest']}", f"{b['newest']} is out") if b["new"] else say("είναι η πιο νέα", "the newest")))
    if win or isinstance(b, dict) and b.get("new"):
        lines.append(say("Την εγκατάσταση την πατάς εσύ.", "You press install yourself."))
    return "\n".join(lines)


def do(what: str, arg: str, h: int = 0) -> str:
    """Does it and returns what is true now, in few words."""
    on = arg != "off"
    rgb = tuple(int(arg[i:i + 2], 16) for i in (1, 3, 5)) if re.fullmatch(r"#[0-9a-f]{6}", arg) else None
    shown = say("φαίνεται", "shown") if on else say("κρυφό", "hidden")
    if what == "restore":
        return say("Όλα όπως ήταν", "All as it was") if restore() else say("Δεν έχω αλλάξει κάτι", "I have not changed anything")
    if what == "updates":
        return updates()
    if what in ("page", "install"):
        os.startfile("ms-settings:" + ("windowsupdate" if what == "install" else arg))
        return say("Άνοιξα το Windows Update. Την εγκατάσταση την πατάς εσύ.", "Windows Update is open. You press install yourself.") if what == "install" else say("Ρυθμίσεις", "Settings")
    if what == "keys":
        laptop.tap(*KEYS[arg])
        return say("Έτοιμο", "Done")
    if what == "window":
        u.ShowWindow(w.HWND(h), {"min": 6, "max": 3, "normal": 9}[arg])
        return say("Έτοιμο", "Done")
    if what == "theme":
        for name in ("apps", "system"):
            write(name, int(arg == "light"))
        tell()
        return say("Φωτεινό θέμα", "Light theme") if arg == "light" else say("Σκούρο θέμα", "Dark theme")
    if what == "taskbar" and arg in ("left", "center"):
        write("align", int(arg == "center"))
        tell()
        return say("Γραμμή εργασιών: ", "Taskbar: ") + (say("αριστερά", "left") if arg == "left" else say("κέντρο", "centre"))
    if what == "taskbar":
        remember("autohide", autohide())
        return say("Γραμμή εργασιών: ", "Taskbar: ") + (say("κρύβεται μόνη της", "hides itself") if autohide(arg == "hide") else say("πάντα εδώ", "always here"))
    if what == "accent" or what == "barcolor" and rgb:
        remember("accent", accent())
        write("autocolor", 0)
        accent(rgb)
    if what == "barcolor":
        write("barcolor", int(on))
        more = on and read("system") != 0
        if more:
            write("system", 0)  # Windows 11 colours the taskbar only while its own parts are dark
        tell()
        return say("Χρώμα στη γραμμή εργασιών", "Colour on the taskbar") + (say(" (έγινε και σκούρα, αλλιώς δεν το δείχνουν τα Windows)", " (dark too, or Windows does not show it)") if more else "") if on \
            else say("Γραμμή εργασιών χωρίς χρώμα", "Taskbar without colour")
    if what == "accent":
        tell()
        return say("Νέο χρώμα στα Windows", "New colour in Windows")
    if what == "icons":
        icons(not on)
        return say("Εικονίδια: ", "Icons: ") + shown
    if what == "paper":
        spot = read("papertype") == 3
        f = picture(arg)
        paper(f)
        return say("Νέο φόντο", "New wallpaper") + ("" if arg.startswith(("plain", "blend")) else f": {Path(f).name[:30]}") + (say(". Σταμάτησε η φωτογραφία της ημέρας των Windows· «επανέφερε τα Windows όπως ήταν» τη φέρνει πίσω.",
               ". The daily Windows picture stopped; “restore Windows” brings it back.") if spot else "")
    n = {"glass": int(on), "seconds": int(on), "labels": 2 if on else 0, "taskview": int(on), "endings": int(not on), "hidden": 1 if on else 2,
         "searchbox": {"off": 0, "icon": 1}.get(arg, 2)}[what]
    write(what, n)
    tell()
    return {"glass": say("Διαφάνεια στα Windows: ", "Transparency: "), "seconds": say("Δευτερόλεπτα: ", "Seconds: "), "labels": say("Ονόματα: ", "Names: "), "taskview": say("Προβολή εργασιών: ", "Task view: "),
            "endings": say("Καταλήξεις: ", "Endings: "), "hidden": say("Κρυφά αρχεία: ", "Hidden files: "), "searchbox": say("Αναζήτηση: ", "Search: ")}[what] + (shown if what != "glass" else say("ναι", "on") if on else say("όχι", "off"))


def state() -> dict:
    got = {n: read(n) for n in REG}
    for name, f in (("autohide", autohide), ("accent", accent), ("paper", paper), ("changed", lambda: json.loads(BEFORE.read_text(encoding="utf-8")) if BEFORE.exists() else {})):
        try:
            got[name] = f()
        except Exception as e:
            got[name] = f"{type(e).__name__}: {e}"
    return got


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "state":
        print(json.dumps(state(), ensure_ascii=False, indent=1))
    elif sys.argv[1] == "updates":
        print(updates())
    else:
        order = parse(sys.argv[2])
        if not order or order[0] in ("vantage", "window"):
            sys.exit("STOPPED: not a Windows command for this way of use")
        print(order, "->", do(*order))
