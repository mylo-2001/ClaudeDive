"""Files and folders anywhere on the computer: open, find, list, create, move, take out, copy, rename, recycle.
Nothing is ever written over. Deleting always needs a yes on the screen, and goes to the Recycle Bin.
  files.py find "τιμολόγιο μαρτίου" """
from __future__ import annotations

import ctypes
import difflib
import os
import re
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes as w
from pathlib import Path

import laptop
import screen as s

say, HOME = laptop.say, Path.home()
PLACES = (("Desktop", r"επιφανεια(σ)? εργασιασ|desktop"), ("Personal", r"(τα )?εγγραφα( μου)?|(my )?documents"), ("{374DE290-123F-4565-9164-39C4925E467B}", r"ληψεισ|downloads?|κατεβασμενα"),
          ("My Pictures", r"(τισ )?(εικονεσ|φωτογραφιεσ)( μου)?|(my )?pictures"), ("My Music", r"(τη )?μουσικη( μου)?|(my )?music"), ("My Video", r"(τα )?βιντεο( μου)?|(my )?videos"))
SKIP = {"node_modules", "appdata", "__pycache__", "windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information", "recovery"}
CODE = {".js", ".py", ".pyw", ".ps1", ".bat", ".cmd", ".vbs", ".ts", ".sh", ".jse", ".wsf"}  # shown in Notepad, never run
PAPERS = {".txt", ".md", ".rtf", ".csv", ".tsv", ".log", ".pdf", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp", ".epub", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".avif", ".svg", ".ico", ".psd", ".ai", ".blend", ".sketch", ".fig", ".dwg", ".dxf", ".stl", ".obj", ".glb", ".gltf", ".fbx",
          ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma", ".mid", ".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".wmv", ".zip", ".rar", ".7z", ".gz", ".tar", ".json", ".xml", ".yaml", ".yml", ".ini", ".html", ".htm", ".css", ".srt", ".vtt", ".ics", ".vcf", ".eml", ".msg", ".pages", ".numbers", ".key", ".prproj", ".aep", ".drp", ".als", ".flp"}  # opened without a question; everything else could be a program
RUNS = {".exe", ".com", ".scr", ".lnk", ".jar", ".hta", ".url", ".appref-ms"}
SETS = re.compile(r"\.(msi|msix|msixbundle|appx|appinstaller|reg|inf|cpl)$|(setup|install)[^\\]*\.exe$", re.I)
LAST: list[tuple[Path, Path]] = []  # moves of this session, for the way back
MADE: list[Path] = []  # folders made in this session: "put it in there" means these
SEEN: dict = {"at": 0.0, "all": []}


def place(text: str) -> Path | None:
    """The folder for 'επιφάνεια εργασίας', 'Έγγραφα', 'Λήψεις', or a full path."""
    t = re.sub(r"^(στα |στισ |στην |στη |στο |στον |τα |τισ |την |τη |the |my )", "", s.plain(text).strip(" «»\"'.;,"))
    if re.match(r"[a-zA-Z]:[\\/]", text.strip()) and Path(text.strip()).exists():
        return Path(text.strip())
    if m := re.fullmatch(r"([^\\/]+)[\\/](.+)", text.strip()):  # Desktop\Πελάτες
        return base / m[2] if (base := place(m[1])) and ".." not in m[2] and (base / m[2]).exists() else None
    for name, rule in PLACES:
        if re.fullmatch(rule, t):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k, name)[0]))
    return None


def explorer() -> tuple[Path | None, list[Path]]:
    """The folder of the File Explorer window that is most in front, and what is selected in it."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    order = {h: i for i, h in enumerate(s.windows())}
    best = None
    for x in win32com.client.Dispatch("Shell.Application").Windows():
        try:
            if x.HWND in order and (best is None or order[x.HWND] < best[0]):
                best = order[x.HWND], Path(x.Document.Folder.Self.Path), [Path(i.Path) for i in x.Document.SelectedItems()]
        except (AttributeError, pythoncom.com_error):
            continue
    return (best[1], best[2]) if best else (None, [])


def everything() -> list[tuple[str, str, bool]]:
    """(name, path, is folder) of the person's own files, then of the rest of the drives. Kept for a minute."""
    if time.time() - SEEN["at"] < 60:
        return SEEN["all"]
    out, end = [], time.time() + 25
    for first in (str(HOME), *os.listdrives()):
        left = [first]
        while left and time.time() < end:
            try:
                for e in os.scandir(left.pop()):
                    folder = e.is_dir(follow_symlinks=False)
                    if folder and (e.name.lower() in SKIP or e.name.startswith((".", "$")) or first != str(HOME) and e.path.lower() == str(HOME).lower()):
                        continue
                    out.append((e.name, e.path, folder))
                    if folder:
                        left.append(e.path)
            except OSError:
                continue
    SEEN.update(at=time.time(), all=out)
    return out


def find(name: str, folder: bool | None = None, inside: Path | None = None) -> list[Path]:
    """Best matches only: the exact name, else names with all the words, else a name that sounds the same. Newest first."""
    name = name.strip(" «»\"'.;,")
    if p := place(name):
        return [p]
    want = s.plain(name)
    words = [x for x in re.split(r"[\W_]+", want) if x]
    if not words:
        return []
    groups: list[list] = [[], [], []]
    for n, path, is_folder in everything():
        if folder is not None and folder != is_folder or inside and Path(path).parent != inside:
            continue
        low = s.plain(n)
        stem = low if is_folder else low.rsplit(".", 1)[0]
        if want in (low, stem):
            groups[0].append(path)
        elif all(x in low for x in words):
            groups[1].append(path)
        elif len(want) > 3 and abs(len(stem) - len(want)) < 4 and difflib.SequenceMatcher(None, want, stem).ratio() > 0.82:
            groups[2].append(path)
    best = [Path(x) for x in next((g for g in groups if g), []) if os.path.exists(x)]
    return sorted(best, key=lambda f: f.stat().st_mtime, reverse=True)


def near(f: Path) -> str:
    """A short way to say where it is."""
    try:
        return "\\".join(f.relative_to(HOME).parts[-3:])
    except ValueError:
        return str(f)


def one(name: str, folder: bool | None = None, inside: Path | None = None) -> list[Path]:
    """Exactly what the person means, for anything that changes a file. Several matches: it lists them and stops."""
    if re.fullmatch(r"selected|(αυτ\w+|this|τ\w+)?( το| τα| τον| τουσ)? ?(επιλεγμεν\w+|selected|διαλεγμεν\w+)?( αρχει\w+| φακελο\w*| files?| folders?)?", s.plain(name).strip()):
        at, got = explorer()
        if not got:
            raise s.Stop(say("Διάλεξε πρώτα το αρχείο στον φάκελο ή πες το όνομά του", "Select the file in its folder first, or say its name"))
        return got
    hits = find(name, folder, inside)
    if not hits and folder is not None:
        hits = find(name, None, inside)
    if not hits:
        raise s.Stop(say(f"Δεν βρήκα «{name[:26]}»", f"I did not find “{name[:26]}”"))
    if len(hits) > 1 and folder and MADE and MADE[-1] in hits:
        return [MADE[-1]]
    if len(hits) > 1:
        raise Many(hits)
    return hits


class Many(s.Stop):
    def __init__(self, hits: list[Path]):
        super().__init__(say(f"Βρήκα {len(hits)}. Πες μου ποιο, με τον φάκελό του:", f"I found {len(hits)}. Tell me which one, with its folder:") + "\n" + "\n".join(f"• {near(h)}" for h in hits[:6]))


KEYS = {".ssh", ".gnupg", ".claude", ".claude.json", ".aws", ".azure", ".kube", ".docker", ".config", ".git-credentials", ".netrc", "_netrc", ".npmrc", ".pypirc", ".pgpass", ".env"}  # where programs keep keys and passwords


def own(f: Path) -> Path:
    """Stops before a change in folders that Windows, the programs or ClaudeDive's own settings need."""
    f = Path(os.path.abspath(f))
    real = Path(os.path.realpath(f)) if f.exists() else Path(os.path.realpath(f.parent)) / f.name
    for p in (f, real):
        parts = [x.lower() for x in p.parts]
        if str(p).startswith("\\\\") or len(parts) < 2 or parts[1] in SKIP or "appdata" in parts or "$recycle.bin" in parts or any(x in KEYS for x in parts):
            raise s.Stop(say("Εκεί είναι αρχεία των Windows ή των προγραμμάτων. Δεν τα πειράζω", "Those files belong to Windows or the programs. I leave them alone"))
    return f


def secret(at: str, names: list[str]) -> list[str]:
    """What a copy of a folder leaves out: keys and passwords of programs, and links to somewhere else."""
    return [n for n in names if n.lower() in KEYS or n.lower() == "appdata" or os.path.islink(p := os.path.join(at, n)) or os.path.isjunction(p)]


def whole(f: Path) -> Path:
    """The folder of the person, or Desktop, Documents and so on, are never moved or deleted themselves."""
    f = own(f)
    if f == HOME or f in HOME.parents or f in [place(x) for x in ("desktop", "documents", "downloads", "pictures", "music", "videos")] or f.parent == HOME and f.name.lower().startswith("onedrive"):
        raise s.Stop(say("Αυτός είναι βασικός φάκελος των Windows. Δεν τον πειράζω", "That is a main folder of Windows. I leave it alone"))
    return f


def free(f: Path) -> Path:
    n, g = 2, f
    while g.exists():
        g, n = f.with_name(f"{f.stem} ({n}){f.suffix}"), n + 1
    return g


def recycle(f: Path) -> None:
    class Op(ctypes.Structure):
        _fields_ = [("h", w.HWND), ("do", w.UINT), ("a", ctypes.c_wchar_p), ("b", ctypes.c_wchar_p), ("flags", ctypes.c_ushort), ("stopped", w.BOOL), ("names", ctypes.c_void_p), ("title", ctypes.c_wchar_p)]
    if ctypes.windll.kernel32.GetDriveTypeW(f.anchor) != 3:
        raise s.Stop(say("Αυτός ο δίσκος δεν έχει Κάδο. Σβήσ’ το εσύ", "That drive has no Recycle Bin. Delete it yourself"))
    op = Op(None, 3, str(f) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000)  # to the bin; Windows itself warns when it does not fit there
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.stopped or f.exists():
        raise s.Stop(say("Τα Windows δεν το έσβησαν. Ίσως είναι ανοιχτό", "Windows did not delete it. It may be open"))


# ---------- what was said ----------
THING = r"(?:(?:το|τα|τον|την|τη|τουσ|ενα|εναν|the|a|my|μου|νεο|καινουργιο|new|αυτο|αυτον) )*"
KIND = r"(αρχει[οα]|εγγραφο|φακελο(?:υσ|σ)?|φακελουσ|υποφακελο|files?|folders?|document)"
WORD = r"(?: (?:με ονομα|με το ονομα|που λεγεται|που να λεγεται|που το λενε|ονομα|named|called))?"
SELF = r"(?:αυτ\w+ (?:το|τα|τον) |τ\w+ επιλεγμεν\w+ )(?:αρχει[οα]|φακελο\w*)|τα επιλεγμενα"


def parse(text: str) -> tuple[str, dict] | None:
    """('move', {'name': 'Α.pdf', 'to': 'Τιμολόγια'}) from a sentence about one file or folder, or None."""
    raw = text.strip(" .!;,·")
    t = s.plain(raw)
    if re.search(r" και (?!φακελ)| and |,", t) or re.match(r"(γραψε|type|write|πατα|πατησε|κλικ|click|press)\b", t) or re.search(r"μενου|menu|κουμπι|button", t):
        return None

    def got(verb: str, rule: str, **more):
        if not (m := re.fullmatch(rule, t)):
            return None
        return verb, {**{a: raw[m.start(a):m.end(a)].strip(" «»\"'") for a, b in m.groupdict().items() if b}, **more}
    folder = {"folder": True} if re.search(r"^\w+ " + THING + r"(υπο)?(φακελ|folder)", t) else {"folder": False} if re.search(r"^\w+ " + THING + r"(αρχει|εγγραφ|file|document)", t) else {}
    dot = r"[^\\/:*?\"<>|]+\.[a-z0-9]{2,5}"
    to = r"(?: (?:μεσα )?(?:στον|στο|στουσ|σε|στην|στη|στα|στισ|into|to|in)(?: the| εναν?)?(?: φακελο| folder)? (?P<to>.+?))"
    place_to = r"(?: (?:στον φακελο|σε φακελο|στο φακελο|in(?:to)?(?: the)? folder|to(?: the)? folder) (?P<to>.+)| (?:στην|στη|στα|στισ|in|on|to)(?: the| my)? (?P<spot>επιφανεια εργασιασ|desktop|εγγραφα|documents|ληψεισ|downloads|εικονεσ|pictures|μουσικη|βιντεο))"
    if re.fullmatch(r"(αναιρεσε|αναιρεση|undo) (τη |την |της |τησ |the )?(τελευταια )?(μετακινηση|move)|(φερε|γυρισε) (πισω )?το αρχειο( πισω)?( εκει που ηταν)?", t):
        return "back", {}
    for x in (got("delete", rf"(?:διεγραψε|διαγραψε|σβησε|πεταξε|delete|remove|trash)(?: μου)? (?P<name>{SELF})"),
              got("delete", rf"(?:διεγραψε|διαγραψε|σβησε|πεταξε|delete|remove|trash)(?: μου)? {THING}(?:{KIND}{WORD} (?P<name>.+?)|(?P<dot>{dot}))(?: (?:απο|from)(?: τον| το| τη| την| τα| τισ| the)?(?: φακελο| folder)? (?P<out>.+))?", **folder),
              got("folder", rf"(?:φτιαξε|δημιουργησε|ανοιξε νεο|καν[ετ]+|create|make)(?: μου)? {THING}(?:φακελο|folder){WORD}(?: (?P<name>.+?))?{place_to}?"),
              got("file", rf"(?:φτιαξε|δημιουργησε|create|make)(?: μου)? {THING}(?:αρχειο|εγγραφο|file){WORD} (?P<name>.+?){place_to}?"),
              got("rename", rf"(?:μετονομασε|rename) {THING}(?:{KIND}{WORD} )?(?P<name>.+?) (?:σε|to) (?P<new>.+)", **folder),
              got("copy", rf"(?:αντεγραψε|αντιγραψε|copy) (?:(?P<me>{SELF})|{THING}{KIND}{WORD} (?P<name>.+?)|(?P<dot>{dot})){place_to}", **folder),
              got("take", rf"(?:βγαλε|take out|remove)(?: μου)? (?:(?P<me>{SELF})|{THING}(?:{KIND}{WORD} )?(?P<name>.+?)) (?:απο|from)(?: τον| το| the)? (?:φακελο|folder) (?P<out>.+?){place_to}?", **folder),
              got("move", rf"(?:βαλε|μετακινησε|μεταφερε|πηγαινε|στειλε|move|put)(?: μου)? (?:(?P<me>{SELF})|{THING}{KIND}{WORD} (?P<name>.+?)|(?P<dot>{dot})){place_to}", **folder),
              got("list", rf"(?:τι (?:εχει|υπαρχει)(?: μεσα)?|δειξε μου τι εχει|what is in|list) (?:ο |στον |στο |μεσα στον |the )?(?:φακελο[σ]?|folder) (?P<name>.+)"),
              got("find", rf"(?:βρεσ|ψαξε|που ειναι|που εχω|find|where is)(?: μου)? {THING}{KIND}{WORD} (?P<name>.+)", **folder),
              got("open", rf"(?:ανοιξε|δειξε|open|show)(?: μου)? {THING}(?:{KIND}{WORD} (?P<name>.+)|(?P<dot>{dot}))", **folder)):
        if x:
            a = x[1]
            for new, olds in (("name", ("dot", "me")), ("to", ("spot",))):
                for old in olds:
                    if a.get(old):
                        a[new] = a[old]
                    a.pop(old, None)
            return x
    if (m := re.fullmatch(r"(?:ανοιξε|δειξε|open|show)(?: μου)? (?:(?:τα|τισ|την|τη|the|my) )?(.+)", t)) and not re.search(r"εργασιασ|desktop", m[1]) and place(m[1]):
        return "open", {"name": m[1], "folder": True}
    return None


def do(verb: str, a: dict, sure) -> str:
    try:
        return act(verb, a, sure)
    except (OSError, shutil.Error) as e:
        raise s.Stop(say("Τα Windows δεν το άφησαν. Ίσως είναι ανοιχτό σε άλλο πρόγραμμα", "Windows did not allow it. It may be open in a program")) from e


def act(verb: str, a: dict, sure) -> str:
    """Does one thing. `sure(kind, name, where)` asks the person on the screen; it must say yes before a delete and before a program starts."""
    name, folder = str(a.get("name") or ""), a.get("folder")
    inside = one(str(a["out"]), True)[0] if a.get("out") else None
    if verb in ("folder", "file", "move", "copy", "take", "rename", "delete", "back"):
        SEEN["at"] = min(SEEN["at"], time.time() - 45)  # what changes now is looked up again soon
    to = None
    if a.get("to"):
        to = one(str(a["to"]), True)[0]
        if not to.is_dir():
            raise s.Stop(say(f"Το «{to.name[:24]}» δεν είναι φάκελος", f"“{to.name[:24]}” is not a folder"))
    if verb == "find" or verb == "list":
        hits = [explorer()[0]] if verb == "list" and name in ("", "this") else find(name, True if verb == "list" else folder)
        if not hits or not hits[0]:
            raise s.Stop(say(f"Δεν βρήκα «{name[:26]}»", f"I did not find “{name[:26]}”"))
        if verb == "find":
            return "\n".join(f"• {near(h)}" for h in hits[:8]) + (say(f"\nκαι {len(hits) - 8} ακόμα", f"\nand {len(hits) - 8} more") if len(hits) > 8 else "")
        inner = sorted(hits[0].iterdir(), key=lambda f: (f.is_file(), f.name.lower()))
        return f"{hits[0].name}: {len(inner)}\n" + "\n".join(f"• {f.name[:44]}" for f in inner[:9]) + ("\n…" if len(inner) > 9 else "")
    if verb == "open":
        hits = one(name) if name == "selected" else find(name, folder) or find(name)
        if not hits:
            raise s.Stop(say(f"Δεν βρήκα «{name[:26]}»", f"I did not find “{name[:26]}”"))
        f = hits[0]
        kind = f.suffix.lower() if f.is_file() else ""
        if SETS.search(f.name) and kind:
            subprocess.Popen(f'explorer.exe /select,"{f}"')
            return say(f"Το «{f.name[:30]}» εγκαθιστά ή αλλάζει τα Windows. Σου το έδειξα, το ανοίγεις εσύ.", f"“{f.name[:30]}” installs something or changes Windows. Here it is; you open it.")
        if kind in CODE:
            subprocess.Popen(["notepad.exe", str(f)])
        elif f.is_file() and kind not in PAPERS and not sure("run", f.name, str(f.parent)):
            raise s.Stop(say("Εντάξει, δεν το άνοιξα", "All right, not opened"))
        else:
            os.startfile(str(f))
        return say("Άνοιξα: ", "Opened: ") + near(f) + (say(f"\nΥπάρχουν άλλα {len(hits) - 1} με αυτό το όνομα.", f"\n{len(hits) - 1} more have this name.") if len(hits) > 1 else "")
    if verb in ("folder", "file"):
        if not (clean := re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name).strip(" .")):
            clean = say("Νέος φάκελος", "New folder") if verb == "folder" else say("Νέο αρχείο", "New file")
        if verb == "file" and "." not in clean:
            clean += ".txt"
        if Path(clean).suffix.lower() in CODE | RUNS or SETS.search(clean):
            raise s.Stop(say("Δεν φτιάχνω προγράμματα, μόνο έγγραφα", "I create documents, not programs"))
        f = free(own((to or explorer()[0] or place("desktop")) / clean))
        if verb == "folder":
            f.mkdir()
            MADE.append(f)
        elif f.suffix.lower() in (".docx", ".xlsx", ".pptx", ".pdf"):
            raise s.Stop(say("Αυτό το φτιάχνω μέσα από το πρόγραμμά του. Πες: άνοιξε το Word", "I make that inside its program. Say: open Word"))
        else:
            f.write_text(str(a.get("text") or ""), encoding="utf-8")
        return say("Έφτιαξα: ", "Created: ") + near(f)
    if verb == "back":
        if not LAST:
            raise s.Stop(say("Δεν έχω μετακινήσει κάτι", "I have not moved anything"))
        now, was = LAST.pop()
        shutil.move(str(now), str(free(was)))
        return say("Γύρισε: ", "Back: ") + near(was)
    things = one(name, folder, inside)
    if verb == "delete":
        things = [whole(f) for f in things]
        what = things[0].name if len(things) == 1 else say(f"{len(things)} αρχεία: ", f"{len(things)} files: ") + ", ".join(f.name for f in things)
        where = str(things[0].parent)
        if things[0].is_dir() and len(things) == 1:
            n = sum(len(x[2]) for x in os.walk(things[0]))
            where += say(f" · έχει μέσα {n} αρχεί{'ο' if n == 1 else 'α'}", f" · with {n} file{'s' * (n != 1)} in it") if n else ""
        if not sure("delete", what, where):
            raise s.Stop(say("Εντάξει, δεν το έσβησα", "All right, not deleted"))
        for f in things:
            recycle(f)
        return say("Στον Κάδο: ", "In the Recycle Bin: ") + (things[0].name if len(things) == 1 else str(len(things)))
    done = []
    for f in things:
        f = whole(f)
        if verb == "rename":
            new = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", str(a.get("new") or "")).strip(" .")
            if not new:
                raise s.Stop(say("Πες μου το νέο όνομα", "Tell me the new name"))
            if f.is_file() and not f.suffix and Path(new).suffix.lower() and Path(new).suffix.lower() not in PAPERS:
                raise s.Stop(say("Αυτό το όνομα θα το έκανε πρόγραμμα. Πες άλλο", "That name would make it a program. Say another one"))
            if f.is_file() and Path(new).suffix.lower() != f.suffix.lower():
                new += f.suffix  # the kind of the file stays
            goal = free(own(f.with_name(new)))
        else:
            goal = free(own((to or (f.parent.parent if verb == "take" else None) or place("desktop")) / f.name))
            if goal.parent == f.parent and verb != "copy":
                raise s.Stop(say("Είναι ήδη εκεί", "It is already there"))
            if f == goal.parent or f in goal.parents:
                raise s.Stop(say("Ένας φάκελος δεν μπαίνει μέσα στον εαυτό του", "A folder cannot go into itself"))
        if verb == "copy":
            shutil.copytree(f, goal, ignore=secret) if f.is_dir() else shutil.copy2(f, goal)
        else:
            shutil.move(str(f), str(goal))
            LAST.append((goal, f))
        done.append(goal)
    return {"copy": say("Αντέγραψα: ", "Copied: "), "rename": say("Νέο όνομα: ", "New name: ")}.get(verb, say("Μετακίνησα: ", "Moved: ")) + (near(done[0]) if len(done) == 1 else f"{len(done)} → {near(done[0].parent)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(map(str, find(sys.argv[2])[:20])) if sys.argv[1] == "find" else "files.py find NAME")
