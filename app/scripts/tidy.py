"""Sorting a folder: first a list of what would go where, then the yes, then the moves. Many files get new names in the same way. Nothing is deleted or overwritten, and all of it goes back."""
from __future__ import annotations

import os
import re
import time
import unicodedata
from pathlib import Path

import lang
import screen as s

say = lang.say
HALF = {".crdownload", ".part", ".tmp", ".download", ".partial", ".opdownload"}
SORTS = (
    (say("Εικόνες", "Pictures"), {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tif", ".tiff", ".ico", ".avif", ".psd"}),
    (say("Βίντεο", "Videos"), {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"}),
    (say("Μουσική και ήχος", "Music and sound"), {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".wma"}),
    ("PDF", {".pdf"}),
    (say("Έγγραφα", "Documents"), {".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".epub", ".pages"}),
    (say("Πίνακες", "Spreadsheets"), {".xls", ".xlsx", ".xlsm", ".csv", ".ods"}),
    (say("Παρουσιάσεις", "Slides"), {".ppt", ".pptx", ".odp", ".key"}),
    (say("Συμπιεσμένα", "Archives"), {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"}),
    (say("Εγκαταστάσεις", "Installers"), {".exe", ".msi", ".msix", ".appx"}),
    (say("Κώδικας", "Code"), {".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".json", ".xml", ".sql", ".sh", ".ps1", ".bat", ".java", ".c", ".cpp", ".cs", ".php", ".yml", ".yaml"}),
)
KINDS = {**dict.fromkeys(("φωτογραφιεσ", "φωτο", "εικονεσ", "photos", "pictures", "images"), SORTS[0][1]), **dict.fromkeys(("βιντεο", "videos"), SORTS[1][1]), **dict.fromkeys(("τραγουδια", "songs"), SORTS[2][1])}
NO = re.compile(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?")
WORK = {".git", ".svn", ".hg", "package.json", "pyproject.toml", "requirements.txt", "cargo.toml", "go.mod", "pom.xml", "build.gradle", "composer.json", "gemfile", "makefile", "cmakelists.txt", "dockerfile", "node_modules", ".venv", "venv"}
VERB = r"(?:τακτοποιησ\w*|οργανωσ\w*|συμμαζεψ\w*|ταξινομησ\w*|taktopoihse|taktopoiise|tidy(?: up)?|organi[sz]e|sort|clean up)"
RULE = re.compile(rf"(?:claude,? )?(?:μπορεισ να |can you |please )?{VERB}(?: (?:μου|me|my|the|τα|τισ|την|το|τον|αρχεια|files|φακελο|folder|στα|στισ|στην|στον|in|of|αυτον|this))*(?: (?P<f>.+?))?(?: (?:φακελο|folder))?(?: (?:ανα|κατα|με βαση|συμφωνα με|σε φακελουσ|by|into|per) (?P<by>.+))?")


MANY = r"(?:αρχεια|φωτογραφιεσ|φωτο|εικονεσ|βιντεο|εγγραφα|τραγουδια|files|photos|pictures|images|videos|documents|songs)"
RENAME = re.compile(rf"(?:claude,? )?(?:μπορεισ να |can you |please )?(?:μετονομασ\w*|αλλαξε (?:τα )?ονοματα|metonomase|rename)(?: (?:μου|me|my|all|ολα|ολεσ|the|τα|τισ|σε|σ|of))* {MANY}(?: (?:μου|my))?"
                    r"(?: (?:στα|στισ|στην|στον|στο|απο|τα|in|from|of)(?: (?:the|my|τον|την|το|φακελο|folder))* (?P<f>.+?))?(?: (?:σε|ωσ|σαν|to|as|like|so that|ωστε)|:) (?P<by>.+)")
ASK = """You give files new names. You get numbered names with their dates, and the wish of a person. Answer with ONE JSON object and nothing else.
When one pattern fits all: {"pattern": "Summer in Paros {n}", "order": "date"}. {n} is the number, {date} the date of the file (2026-08-14), {name} its old name. order: "date", "name".
Else: {"names": {"0": "new name", "4": "new name"}}, only for files that change. Names without the ending; it stays as it is. Use only what the old names, the dates and the wish say; make nothing up."""


def renames(raw: str) -> tuple[str, str] | None:
    raw = re.sub(r"\s+", " ", raw).strip(" .!;,·?")
    t = s.plain(raw)
    if len(raw) > 400 or not (m := RENAME.fullmatch(t)):
        return None
    import files
    where = re.sub(r"(?:^| )(?:μου|my)$", "", (m["f"] or "").strip())
    if where and not files.place(where) and not re.search(r"φακελο|folder", t):
        return None
    return "tidy", f"{where}\n={re.search(MANY, t)[0]}|{raw[m.start('by'):m.end('by')] if len(raw) == len(t) else m['by']}"  # a name keeps its capitals and accents


def parse(raw: str) -> tuple[str, str] | None:
    if got := renames(raw):
        return got
    if len(raw) > 240:
        return None
    t = re.sub(r"\s+", " ", s.plain(raw)).strip(" .!;,·?")
    if not (m := RULE.fullmatch(t)) or re.search(r"(?:mails?|email|inbox|εισερχομεν|καρτελ|tabs?\b|παραθυρ|window|ημερολογ|calendar|κωδικα|code\b|excel|στηλ|λιστα|list|σημειωσ|notes|και )", t):
        return None
    import files
    where = re.sub(r"(?:^| )(?:μου|my)$", "", (m["f"] or "").strip())
    if where and not files.place(where) and not re.search(r"φακελο|folder", t):
        return None
    if not where and not re.search(r"φακελο|folder|αρχεια|files", t):
        return None
    return "tidy", f"{where}\n{m['by'] or ''}"


def lying(folder: Path) -> list[Path]:
    """Only the files that lie directly in it."""
    rows = [f for f in sorted(folder.iterdir(), key=lambda f: f.name.lower()) if f.is_file() and not f.is_symlink() and f.suffix.lower() not in HALF and f.name.lower() not in ("desktop.ini", "thumbs.db")
            and f.suffix.lower() not in (".lnk", ".url") and not f.name.startswith("~$")]
    if len(rows) > 1500:
        raise s.Stop(say("Έχει πάνω από 1500 αρχεία. Διάλεξε μικρότερο φάκελο", "It has more than 1500 files. Choose a smaller folder"))
    return rows


def named(folder: Path, wish: str, going) -> list[tuple[Path, str]]:
    """(file, new name), each name once and never one that is taken by a file that stays."""
    import once
    rows = lying(folder)
    if (m := re.search(MANY, s.plain(wish.split("|", 1)[0]))) and (kinds := KINDS.get(m[0])):
        rows = [f for f in rows if f.suffix.lower() in kinds]
    rows, day = [f for f in rows if not f.name.startswith(".")][:300], lambda f: time.strftime("%Y-%m-%d", time.localtime(f.stat().st_mtime))
    if not rows:
        return []
    got = once.found(once.ask(ASK, f"The wish: {wish.split('|', 1)[-1]}\n" + "\n".join(f"{i}. {f.name}  ({day(f)})" for i, f in enumerate(rows)), going, "haiku" if len(rows) < 60 else "sonnet"))
    want: dict[Path, str] = {}
    if pattern := str(got.get("pattern") or ""):
        order = sorted(rows, key=lambda f: (f.stat().st_mtime, f.name.lower())) if got.get("order") == "date" else rows
        for i, f in enumerate(order, 1):
            want[f] = pattern.replace("{n}", str(i).zfill(max(2, len(str(len(order)))))).replace("{date}", day(f)).replace("{name}", f.stem)
    elif isinstance(got.get("names"), dict):
        want = {rows[int(i)]: str(x) for i, x in got["names"].items() if str(i).isdecimal() and int(i) < len(rows)}
    used, out = {x.name.lower() for x in folder.iterdir()} - {f.name.lower() for f in want}, []
    for f, name in want.items():
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", "".join(c for c in name if unicodedata.category(c) not in ("Cf", "Cc")))
        name = " ".join(name.split()).strip(" .")[:80]
        if name.lower().endswith(f.suffix.lower()) and f.suffix:
            name = name[:-len(f.suffix)].strip(" .")
        if not f.suffix:  # a file without an ending gets none, or a harmless one could become a program
            name = " ".join(name.replace(".", " ").split())
        if not name or NO.fullmatch(name):
            name = f.stem
        new, k = name + f.suffix, 2
        while new.lower() in used:
            new, k = f"{name} ({k}){f.suffix}", k + 1
        used.add(new.lower())
        if new != f.name:
            out.append((f, new))
    return out


def swap(pairs: list[tuple[Path, Path]], done: list, going=lambda: True) -> int:
    """Each file to its new place in the same folder, also when two change names with each other. done: (where it is now, what it was)."""
    missed, first = 0, []
    busy = {str(a).lower() for a, _ in pairs}
    for i, (a, b) in enumerate(pairs):
        if not going():
            break
        way = a.with_name(f"~cd{os.getpid()}-{i}{a.suffix}") if str(b).lower() in busy else b
        try:
            if os.path.lexists(way) and str(way).lower() != str(a).lower():
                raise OSError
            os.rename(a, way)
        except OSError:  # open in a program, or somebody made a file with that name meanwhile
            missed += 1
            continue
        done.append([way, a])
        if way != b:
            first.append((done[-1], b))
    for x, b in first:  # always to the end, or a file would keep the name in between
        import files
        try:
            goal = b if not os.path.lexists(b) else files.free(b)
            os.rename(x[0], goal)
            x[0] = goal
        except OSError:
            missed += 1
    return missed


def rename(live, folder: Path, wish: str, going) -> None:
    pairs = named(folder, wish, going)
    if not going():
        return
    if not pairs:
        raise s.Stop(say(f"Δεν βρήκα κάτι να μετονομάσω στο «{folder.name}»", f"I found nothing to rename in “{folder.name}”"))
    if not live.sure("tidy", "\n".join([say("Πριν → Μετά", "Before → After"), *(f"· {f.name if len(f.name) < 62 else f.name[:44] + '…' + f.name[-16:]}  →  {new}" for f, new in pairs)]), str(folder)):
        raise s.Stop(say("Εντάξει, δεν πείραξα τίποτα", "All right, I touched nothing"))
    done: list = []

    def back() -> bool:
        now, done[:] = [(x[0], x[1]) for x in reversed(done)], []
        moved: list = []
        swap(now, moved)
        gone = {str(x[1]).lower() for x in moved}
        done.extend([a, b] for a, b in reversed(now) if str(a).lower() not in gone)  # open in a program: it stays on the list for the next time
        if done:
            live.did, live.did_now = job, True
        return not done
    job = [(say(f"ονόματα στο «{folder.name}»", f"names in “{folder.name}”"), back)]
    live.did, live.did_now, live.way = job, True, job  # before the first one changes
    missed = swap([(f, f.with_name(new)) for f, new in pairs], done, going)
    import files
    files.SEEN["at"] = 0
    live.answer(say(f"Άλλαξα {len(done)} ονόματα.", f"Changed {len(done)} names.") + (say(f" {missed} δεν άλλαξαν, ίσως είναι ανοιχτά.", f" {missed} did not change, they may be open.") if missed else "")
                + say("\nΠες «γύρνα το πίσω» για να γίνει όπως πριν.", "\nSay “put it back” to have it as before."), hold=14)


def plan(folder: Path, by: str, going) -> dict[str, list[Path]]:
    """Folder name -> files."""
    rows = lying(folder)
    out: dict[str, list[Path]] = {}
    if not by or re.fullmatch(r"(?:ειδοσ|τυπο|τυποσ|kind|type)(?: .*)?", by):
        for f in rows:
            if name := next((n for n, kinds in SORTS if f.suffix.lower() in kinds), ""):
                out.setdefault(name, []).append(f)
        return out
    if m := re.match(r"(μηνα|month|χρονο|ετοσ|year|ημερομηνια|date)", by):
        for f in rows:
            out.setdefault(time.strftime("%Y" if m[1] in ("χρονο", "ετοσ", "year") else "%Y-%m", time.localtime(f.stat().st_mtime)), []).append(f)
        return out
    import once
    if len(rows) > 300:
        raise s.Stop(say("Για αυτό το μοίρασμα είναι πολλά, ως 300 αρχεία τη φορά", "That is too many for this kind of sorting, up to 300 files at a time"))
    got = once.found(once.ask("You sort files into folders by their names. You get numbered names and the wish of a person. Answer with ONE JSON object and nothing else: {\"folder name\": [numbers], ...}. "
                              f"Short folder names in {lang.NAME}, at most 14 folders. A file that fits nowhere is left out.",
                              f"The wish: by {by}\n" + "\n".join(f"{i}. {f.name}" for i, f in enumerate(rows)), going, "haiku" if len(rows) < 60 else "sonnet"))
    used = set()
    for name, nums in got.items():
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", str(name)).strip(" .")[:50]
        for i in nums if isinstance(nums, list) else ():
            if name and not NO.fullmatch(name) and isinstance(i, int) and 0 <= i < len(rows) and i not in used:
                used.add(i)
                out.setdefault(name, []).append(rows[i])
    return out


def shown(folder: Path, parts: dict[str, list[Path]], stay: int) -> str:
    rows = [say("Πριν → Μετά", "Before → After")]
    for name, fs in sorted(parts.items()):
        rows.append(f"▸ {name}  ({len(fs)}{'' if (folder / name).is_dir() else say(', νέος φάκελος', ', new folder')})")
        rows += [f"· {f.name[:60]}" for f in fs]
    if stay:
        rows.append(say(f"Μένουν όπως είναι: {stay}", f"These stay where they are: {stay}"))
    return "\n".join(rows)


def works(folder: Path) -> bool:
    """A project or a program that runs from here: it needs its files where they are."""
    names = {x.name.lower() for x in folder.iterdir()}
    ends = {Path(n).suffix for n in names}
    return bool(names & WORK) or ".sln" in ends or ".csproj" in ends or ".exe" in ends and ".dll" in ends


def goals(folder: Path, parts: dict[str, list[Path]]) -> dict[str, Path]:
    """The folder for each group, all checked before the question: nothing can fail in the middle for that."""
    import files
    out = {}
    for name in parts:
        to = files.own(folder / name)
        if to.is_file():
            to = files.own(folder / f"{name} 2")
        if to.is_file() or os.path.lexists(to) and Path(os.path.realpath(to)).parent != Path(os.path.realpath(folder)):  # a link to somewhere else
            raise s.Stop(say(f"Το «{name}» δείχνει αλλού, δεν βάζω αρχεία εκεί", f"“{name}” leads somewhere else, I put no files there"))
        out[name] = to
    return out


def do(live, text: str, turn: int) -> None:
    import files
    live.need_files()
    where, _, by = text.partition("\n")
    going = lambda: turn == live.turn and not s.HALT.is_set()
    folder = files.one(where, True)[0] if where else files.explorer()[0] or files.place("downloads")
    folder = files.own(folder)
    if not folder.is_dir() or folder == Path.home() or folder == Path(folder.anchor) or works(folder):
        raise s.Stop(say("Αυτόν τον φάκελο δεν τον τακτοποιώ, κάτι μπορεί να χαλάσει", "I do not sort this folder, something could break"))
    live.show(say("Φτιάχνω το πλάνο", "Making the plan"), "work")
    if by.startswith("="):
        return rename(live, folder, by[1:], going)
    parts = plan(folder, by, going)
    n = sum(map(len, parts.values()))
    if not n:
        raise s.Stop(say(f"Δεν βρήκα κάτι να τακτοποιήσω στο «{folder.name}»", f"I found nothing to sort in “{folder.name}”"))
    targets = goals(folder, parts)
    stay = sum(f.is_file() for f in folder.iterdir()) - n
    if not live.sure("tidy", shown(folder, parts, stay), str(folder)):
        raise s.Stop(say("Εντάξει, δεν πείραξα τίποτα", "All right, I touched nothing"))
    done, made, missed = [], [], 0

    def back() -> bool:
        for x in reversed(done[:]):
            now, was = x
            try:
                os.rename(now, files.free(was))  # in the same folder, so it is one step: it goes whole or not at all
                done.remove(x)
            except OSError:
                pass  # open in a program: it stays on the list for the next time
        for d in made:
            try:
                d.rmdir()  # only an empty one goes
            except OSError:
                pass
        if done:
            live.did, live.did_now = job, True
        return not done
    job = [(say(f"αρχεία στο «{folder.name}»", f"files in “{folder.name}”"), back)]
    live.did, live.did_now, live.way = job, True, job  # before the first one moves
    for name, fs in parts.items():
        if not going():
            break
        to = targets[name]
        try:
            if not to.exists():
                to.mkdir()
                made.append(to)
        except OSError:
            missed += len(fs)
            continue
        for f in fs:
            if not going():
                break
            goal = files.free(to / f.name)
            try:
                os.rename(f, goal)
                done.append((goal, f))
            except OSError:  # open in a program
                missed += 1
    files.SEEN["at"] = 0
    live.answer(say(f"Τακτοποίησα {len(done)} αρχεία σε {len(parts)} φακέλους.", f"Sorted {len(done)} files into {len(parts)} folders.") + (say(f" {missed} ήταν ανοιχτά και έμειναν.", f" {missed} were open and stayed.") if missed else "")
                + say("\nΠες «γύρνα το πίσω» για να γίνει όπως πριν.", "\nSay “put it back” to have it as before."), hold=14)
