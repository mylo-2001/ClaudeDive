"""Files that are dropped on the creature or the button: it asks what to do with them, and the next sentence is about them."""
from __future__ import annotations

import codecs
import ctypes
import re
import time
import zipfile
from pathlib import Path

import lang
import screen as s

say = lang.say
DROP, LONG = 0x233, 300
PICTURE, TEXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}, {".txt", ".md", ".csv", ".log", ".json", ".xml", ".html", ".css", ".js", ".ts", ".tsx", ".py", ".sql", ".yaml", ".yml", ".ini", ".srt", ".java", ".c", ".cpp", ".cs", ".php", ".rb", ".go"}
SECRET = re.compile(r"(?i)^\.env|\.env$|\benv\.(?:local|prod\w*|dev\w*)$|^\.(?:npmrc|pypirc|netrc|pgpass|htpasswd|git-credentials|dockercfg)|id_(?:rsa|dsa|ecdsa|ed25519)|\.(?:pem|key|pfx|p12|p8|jks|keystore|kdbx?|ppk|ovpn|asc|gpg)$|service[-_ ]?account|wallet\.|seed[-_ ]?phrase|mnemonic|^pass(?:es)?[-_ (]*\d*\)?\.(?!png$|jpe?g$|webp$|pdf$|pkpass$)\w+$|^(?:my|all|old|new|web|site)[-_ ]?pass(?:es)?\b|^pass(?:es)?[-_ ](?:list|word|old|new|web|site|bank|mail|work|home)|κλειδι[αά]?\b")
INSIDE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|\"private_key\"\s*:")
MOST = 120_000


def ready(win) -> None:
    """The window takes files from now on, also when it was made again for another monitor."""
    ctypes.windll.shell32.DragAcceptFiles(win, True)


def names(drop: int) -> list[Path]:
    sh = ctypes.windll.shell32
    sh.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
    sh.DragFinish.argtypes = [ctypes.c_void_p]
    out = []
    try:
        for i in range(min(200, sh.DragQueryFileW(drop, 0xFFFFFFFF, None, 0))):
            b = ctypes.create_unicode_buffer(sh.DragQueryFileW(drop, i, None, 0) + 1)
            sh.DragQueryFileW(drop, i, b, len(b))
            out.append(Path(b.value))
    finally:
        sh.DragFinish(drop)
    return out


def take(live, paths: list[Path]) -> None:
    paths = [p for p in paths if p.exists()]
    if not paths:
        return
    if not live.keep.get("agreed", {}).get("files"):
        live.permit()
        return live.show(say("Άνοιξε τα «Αρχεία» στις άδειες", "Turn on “Files” in the permissions"), "yours")
    live.given = (time.time(), paths)
    live.switch(True)
    what = f"«{paths[0].name[:40]}»" if len(paths) == 1 else say(f"{len(paths)} αρχεία", f"{len(paths)} files")
    kind = paths[0].suffix.lower()
    import cuts
    hint = say("Π.χ. κόψε τις παύσεις, βάλε υπότιτλους, κάν' το κάθετο", "For example: cut the pauses, add subtitles, make it vertical") if kind in cuts.KINDS else \
        say("Π.χ. κάνε περίληψη, τι λέει, βάλ' το στον φάκελο Πελάτες", "For example: sum it up, what does it say, put it in the folder Clients")
    live.stay = time.time() + 20
    live.answer(say(f"{what}\nΤι θέλεις να κάνω με αυτό;\n{hint}", f"{what}\nWhat shall I do with it?\n{hint}"), hold=20)


class Full(Exception):
    """Enough was read."""


def parts_of(o, left: list[int], going, start, end, text) -> None:
    """Goes through one XML part piece by piece. Own entities, which can make a small file huge, end it."""
    from xml.parsers import expat
    p = expat.ParserCreate()

    def no(*_):
        raise Full
    deep = [0]

    def into(n, a) -> None:
        deep[0] += 1
        left[1] -= 1
        if deep[0] > 256 or left[1] < 0:  # no real document is like this
            raise Full
        start(n, a)

    def out_of(n) -> None:
        deep[0] -= 1
        end(n)
    p.EntityDeclHandler, p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = no, into, out_of, text
    try:
        while left[0] > 0 and going() and (b := o.read(min(65_536, left[0]))):
            left[0] -= len(b)  # one budget for all parts together
            p.Parse(b)
    except (Full, expat.ExpatError, LookupError):
        pass


def office(f: Path, going=lambda: True) -> str:
    left = [25_000_000, 800_000]  # bytes and marks
    kind, out, size, shared = f.suffix.lower(), [], [0], []
    rule = {".docx": r"word/document\.xml", ".pptx": r"ppt/slides/slide\d+\.xml", ".xlsx": r"xl/worksheets/sheet\d+\.xml"}[kind]
    now = {"cell": "", "in": False, "kind": "", "row": [], "size": 0}

    def add(line: str) -> None:
        if line.strip():
            out.append(line)
            size[0] += len(line) + 1
            if size[0] > MOST:
                raise Full

    def text(x: str) -> None:
        if now["in"] and len(now["cell"]) < 4000:
            now["cell"] += x[:4000]

    def tag(n: str) -> str:
        return n.rpartition(":")[2]

    def open_(n, a) -> None:
        n = tag(n)
        if n == "c":
            now["cell"], now["kind"] = "", a.get("t", "")
        now["in"] = now["in"] or n in ("t", "v")
        if n in ("tab", "br") and kind != ".xlsx":
            now["cell"] += " "

    def shut(n) -> None:
        n = tag(n)
        if n in ("t", "v"):
            now["in"] = False
        elif n == "p" and kind != ".xlsx":
            line, now["cell"] = now["cell"], ""
            add(line)
        elif n == "c":
            c, now["cell"] = now["cell"], ""
            if now["size"] < 20_000 and len(now["row"]) < 500:
                now["row"].append(shared[int(c)] if now["kind"] == "s" and c.isdigit() and len(c) < 9 and int(c) < len(shared) else c)
                now["size"] += len(now["row"][-1])
        elif n == "row":
            line, now["row"], now["size"] = " | ".join(now["row"])[:20_000], [], 0
            add(line)

    def shut_si(n) -> None:
        n = tag(n)
        if n == "t":
            now["in"] = False
        elif n == "si":
            shared.append(now["cell"])
            now["cell"] = ""
            size[0] += len(shared[-1])
            if size[0] > 3_000_000 or len(shared) > 200_000:
                raise Full
    with zipfile.ZipFile(f) as z:
        if any(i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for i in z.infolist()):
            raise zipfile.BadZipFile  # no Office program writes that, and the others swell without a limit
        if kind == ".xlsx" and "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as o:
                parts_of(o, left, going, open_, shut_si, text)
            size[0], now["cell"], now["in"] = 0, "", False
        for i in sorted((i for i in z.infolist() if re.fullmatch(rule, i.filename)), key=lambda i: (len(i.filename), i.filename))[:200]:
            if size[0] > MOST or min(left) <= 0 or not going():
                break
            with z.open(i) as o:
                parts_of(o, left, going, open_, shut, text)
            now.update(cell="", row=[], size=0)
            now["in"] = False
    return "\n".join(out)[:MOST]


def words(f: Path, going=lambda: True) -> str:
    """The text of a document, without its program and without anything in it being run."""
    kind = f.suffix.lower()
    if kind in TEXT:
        with f.open("rb") as o:
            raw = o.read(MOST * 4)
        for code in ("utf-8-sig", "utf-16", "cp1253", "latin-1") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1253", "latin-1"):
            try:
                return codecs.getincrementaldecoder(code)().decode(raw, len(raw) < MOST * 4)[:MOST]  # the last letter may be cut in the middle
            except UnicodeDecodeError:
                continue
    return office(f, going) if kind in (".docx", ".pptx", ".xlsx") else ""


TOKEN = re.compile(r"\b(?:sk|pk|rk|gh[a-z]|github_pat|glpat|npm|hf|xox[a-z]|AKIA|ASIA|AIza|SG)[-_.][-_.A-Za-z0-9]{12,}|\b(?:AKIA|ASIA|AIza)[A-Za-z0-9_-]{12,}|\beyJ[\w-]{20,}\.|://[^/\s:@]{1,80}:[^/\s@]{1,200}@")
LEFT = "[left out here: looks like a password]"


def tidy_up(text: str) -> str:
    """Without the lines that look like a password. A bank number stays: people ask for it, and it is no secret."""
    secret = lambda x: s.hush(re.sub(r"(?i)iban", "", x))
    rows, out, beside = text.split("\n"), [], False
    full = [x for x in rows[:200] if x.strip() and not re.fullmatch(r"sep=.", x.strip())][:3]
    cut = r"[,;|\t]"
    if len(full) > 1 and re.search(cut, full[0]) and secret(full[0][:4000]) and any(re.search(cut, y) for y in full[1:]):  # the first line of a list
        raise s.Stop(say("Έχει στήλη με κωδικούς, δεν το διαβάζω", "It has a column of passwords, I do not read it"))
    for i, x in enumerate(rows):
        cells = [c.strip(" \"'") for c in re.split(r"[,;|\t]", x[:2000])]
        if len(cells) > 1 and any(0 < len(c) <= 60 and not re.search(r"[:=]\s*\S", c) and secret(c) for c in cells) and any(len(re.split(r"[,;|\t]", y[:2000])) >= max(2, len(cells) - 1) for y in rows[i + 1:i + 3] if y.strip()):
            raise s.Stop(say("Έχει στήλη με κωδικούς, δεν το διαβάζω", "It has a column of passwords, I do not read it"))
        bad = secret(x[:4000])
        if beside and x.strip():
            out.append(LEFT)
            beside = False
            continue
        if TOKEN.search(x) or bad and (re.search(r"[:=|;\t]\s*\S|,\S", x) or len(x) <= 60):
            out.append(LEFT)
        else:
            out.append(x)
        beside = beside and not x.strip() or bad and len(x) <= 40 and not re.search(r"[:=]\s*\S", x)  # the value stands on the next line
    return "\n".join(out)


def handle(live, text: str, turn: int) -> bool:
    """True when the sentence was about the files that were given."""
    at, paths = live.given
    paths = [p for p in paths if p.exists()]
    if not paths or time.time() - at > LONG:
        live.given = (0.0, [])
        return False
    t = re.sub(r"\s+", " ", re.sub(r"['’`]", " ", s.plain(text))).strip(" .!;,·?")
    if re.fullmatch(r"(?:claude )?(?:τιποτα|αστο|ασ το|ακυρο|ακυρωσ\w*|nothing|cancel|never mind)(?: .{0,12})?", t):
        live.given = (0.0, [])
        live.show(say("Εντάξει", "All right"), "done")
        return True
    import cuts
    import files
    import papers
    f = paths[0]
    going = lambda: turn == live.turn and not s.HALT.is_set()
    fresh = time.time() - at < 60

    def used() -> None:
        live.given = (time.time() - 60, paths)  # a real use keeps them for a while, but then the sentence has to name them
    move = re.fullmatch(r"(?:claude )?(?P<v>βαλ\w*|μετακινησ\w*|μεταφερ\w*|πηγαιν\w*|αντ[ει]γραψ\w*|move|put|copy)(?: (?:το|τα|αυτο|αυτα|it|them|this|these))* (?:στον|στο|στη|στην|στα|στισ|σε|into|in|to)(?: (?:τον|the|εναν?|ενα))?(?: (?:φακελο|folder))? (?P<to>.+)", t)
    name = re.fullmatch(r"(?:claude )?(?:μετονομασ\w*|rename|πεσ|call)(?: (?:το|αυτο|it|this))*(?: (?:σε|to))? (?P<n>.+)", t)
    if move and not re.search(r"excel|εξελ|word|γουορντ|pdf", move["to"]):
        raw = text.strip(" .!;,·?")
        to = raw[-len(move["to"]):] if len(s.plain(raw)) == len(raw) else move["to"]
        verb = "copy" if re.match(r"αντ|copy", move["v"]) else "move"
        told = [files.do(verb, {"name": str(p), "to": to}, live.sure) for p in paths]
        live.given = (0.0, [])
        live.told(told[0] if len(told) == 1 else say(f"Έγινε για {len(told)} αρχεία", f"Done for {len(told)} files"))
        return True
    if name and len(paths) == 1 and re.match(r"(?:claude )?(?:μετονομ|rename)", t):
        raw = text.strip(" .!;,·?")
        live.told(files.do("rename", {"name": str(f), "new": raw[-len(name["n"]):] if len(s.plain(raw)) == len(raw) else name["n"]}, live.sure))
        live.given = (0.0, [])
        return True
    if re.fullmatch(r"(?:claude )?(?:σβησ\w*|διαγραψ\w*|πεταξ\w*|delete|remove)(?: (?:το|τα|αυτο|αυτα|it|them|this))*", t):
        told = [files.do("delete", {"name": str(p)}, live.sure) for p in paths]
        live.given = (0.0, [])
        live.told(told[-1])
        return True
    if re.fullmatch(r"(?:claude )?(?:ανοιξ\w*|open)(?: (?:το|τα|it|them))*", t):
        live.told(files.do("open", {"name": str(f)}, live.sure))
        used()
        return True
    if f.suffix.lower() in cuts.KINDS and (how := cuts.parse(text if re.search(r"βιντεο|video|αρχειο|file", t) else text + say(" στο βίντεό μου", " in my video"))):
        used()
        cuts.GIVEN = f
        try:
            live.act("cuts", how)
        finally:
            cuts.GIVEN = None
        return True
    if not fresh and not re.search(r"\b(?:αυτ[οα]\w*|this|these|them|αρχει\w+|εγγραφ\w+|file|document|pdf|εικον\w+|φωτογραφ\w+|picture|περιληψ\w+|summary|λεει|γραφει|says?)\b", t):
        return False
    if not re.search(r"\b(?:αυτ\w+|το|τα|this|it|these|them|αρχει\w+|εγγραφ\w+|file|document|pdf|εικον\w+|φωτογραφ\w+|picture|περιληψ\w+|summary|sum|μεταφρασ\w+|translate|τι|what|ποσ\w+|how|ποι\w+|which|who|βρεσ|find|εξηγησ\w+|explain|διαβασ\w+|read|γραψε|write)\b", t):
        return False  # about something else
    import once
    bad = next((p for p in paths if SECRET.search(p.name) or s.hush(p.name)), None)
    if bad:
        raise s.Stop(say("Αυτό μοιάζει με αρχείο κωδικών ή κλειδιών, δεν το διαβάζω", "That looks like a file with passwords or keys, I do not read it"))
    pics, pdfs, body = [], [], []
    for p in paths[:8]:
        kind = p.suffix.lower()
        if p.is_dir():
            body.append(f"Folder {p.name}: " + ", ".join(x.name for x in sorted(p.iterdir())[:200]))
        elif kind in PICTURE:
            import io
            from PIL import Image
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((1568, 1568))
                b = io.BytesIO()
                im.save(b, "JPEG", quality=88)
                pics.append(b.getvalue())
            body.append(f"Picture {len(pics)}: {p.name}")
        elif kind == ".pdf":
            if p.stat().st_size + sum(len(b) for _, b in pdfs) > 20_000_000:
                raise s.Stop(say("Το PDF είναι πάνω από 20 MB, δεν το στέλνω", "The PDF is larger than 20 MB, I do not send it"))
            pdfs.append((p.name, p.read_bytes()))
            body.append(f"PDF: {p.name}")
        else:
            try:
                got = words(p, going)
            except (OSError, zipfile.BadZipFile, ValueError, LookupError, RuntimeError, NotImplementedError):  # also locked with a password
                got = ""
            if not got.strip():
                raise s.Stop(say(f"Δεν ξέρω να διαβάσω «{p.name[:30]}». Μπορώ να το βάλω σε φάκελο ή να το μετονομάσω", f"I cannot read “{p.name[:30]}”. I can put it in a folder or rename it"))
            if INSIDE.search(got):
                raise s.Stop(say("Μέσα έχει κλειδί, δεν το διαβάζω", "There is a key in it, I do not read it"))
            got = tidy_up(got)
            body.append(f"--- {p.name}\n{got}")
    live.show(say("Το διαβάζω", "Reading it"), "work")
    used()
    kind = papers.kind(text)
    got = once.ask(f"A person gave you files and says what they want to know or have written from them. Answer in {lang.NAME} unless they ask for another language, only from what the files hold; say it when something is not in them. "
                   + ("Write the finished text for a document, a table as lines with | between the cells." if kind else "At most 140 words, plain text without markdown."),
                   "\n\n".join(body)[:MOST * 2] + f"\n\nThe person says: {text}", going, "sonnet", pics, pdfs, 150)
    if kind:
        out = once.store(kind, f.stem, got)
        live.answer(say(f"Έτοιμο: {out.name}, στα Έγγραφα, ClaudeDive", f"Ready: {out.name}, in Documents, ClaudeDive"))
    else:
        live.stay = time.time() + 30
        live.answer(got[:2200], hold=min(50, 14 + len(got) / 13))
    return True
