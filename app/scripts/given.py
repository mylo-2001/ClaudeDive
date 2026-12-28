"""Files that are dropped on the creature or the button: it asks what to do with them, and the next sentence is about them."""
from __future__ import annotations

import ctypes
import html
import re
import time
import zipfile
from pathlib import Path

import lang
import screen as s

say = lang.say
DROP, LONG = 0x233, 300
PICTURE, TEXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}, {".txt", ".md", ".csv", ".log", ".json", ".xml", ".html", ".css", ".js", ".ts", ".tsx", ".py", ".sql", ".yaml", ".yml", ".ini", ".srt", ".java", ".c", ".cpp", ".cs", ".php", ".rb", ".go"}
SECRET = re.compile(r"(?i)^\.env|id_rsa|id_ed25519|\.(?:pem|key|pfx|p12|kdbx|ppk)$")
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


def words(f: Path) -> str:
    """The text of a document, without its program and without anything in it being run."""
    kind = f.suffix.lower()
    if kind in TEXT:
        with f.open("rb") as o:
            raw = o.read(MOST * 4)
        for code in ("utf-8-sig", "utf-16", "cp1253", "latin-1") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1253", "latin-1"):
            try:
                return raw.decode(code)[:MOST]
            except UnicodeDecodeError:
                continue
    if kind in (".docx", ".pptx", ".xlsx"):
        rule = {".docx": r"word/document\.xml", ".pptx": r"ppt/slides/slide\d+\.xml", ".xlsx": r"xl/(?:sharedStrings|worksheets/sheet\d+)\.xml"}[kind]
        out, left = [], 40_000_000
        with zipfile.ZipFile(f) as z:
            parts = sorted((i for i in z.infolist() if re.fullmatch(rule, i.filename)), key=lambda i: (len(i.filename), i.filename))
            read = {}
            for i in parts:
                with z.open(i) as o:  # not more than it says, and never a file that swells
                    b = o.read(left)
                left -= len(b)
                read[i.filename] = b.decode("utf-8", "replace")
                if left <= 0:
                    break
        plain = lambda t: html.unescape(re.sub(r"<[^>]+>", "", t))
        if kind == ".xlsx":
            shared = [plain(x) for x in re.findall(r"<si>(.*?)</si>", read.pop("xl/sharedStrings.xml", ""), re.S)]
            for t in read.values():
                for row in re.findall(r"<row[^>]*>(.*?)</row>", t, re.S):
                    cells = []
                    for a, c in re.findall(r"<c([^>]*)>(.*?)</c>", row, re.S):
                        v = re.search(r"<v>(.*?)</v>", c, re.S)
                        cells.append(shared[int(v[1])] if v and 't="s"' in a and v[1].isdigit() and int(v[1]) < len(shared) else plain(v[1]) if v else plain(c))
                    out.append(" | ".join(cells))
        else:
            for t in read.values():
                out += [plain(p) for p in re.findall(r"<(?:w|a):p[ >].*?</(?:w|a):p>", t, re.S)]
        return "\n".join(out)[:MOST]
    return ""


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
    live.given = (time.time(), paths)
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
        return True
    if f.suffix.lower() in cuts.KINDS and (how := cuts.parse(text if re.search(r"βιντεο|video|αρχειο|file", t) else text + say(" στο βίντεό μου", " in my video"))):
        cuts.GIVEN = f
        try:
            live.act("cuts", how)
        finally:
            cuts.GIVEN = None
        return True
    if not re.search(r"\b(?:αυτ\w+|το|τα|this|it|these|them|αρχει\w+|εγγραφ\w+|file|document|pdf|εικον\w+|φωτογραφ\w+|picture|περιληψ\w+|summary|sum|μεταφρασ\w+|translate|τι|what|ποσ\w+|how|ποι\w+|which|who|βρεσ|find|εξηγησ\w+|explain|διαβασ\w+|read|γραψε|write)\b", t):
        return False  # about something else
    import once
    bad = next((p for p in paths if SECRET.search(p.name) or s.HUSH.search(re.sub(r"[_\-.]+", " ", s.plain(p.name)))), None)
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
            if p.stat().st_size > 20_000_000:
                raise s.Stop(say("Το PDF είναι πάνω από 20 MB, δεν το στέλνω", "The PDF is larger than 20 MB, I do not send it"))
            pdfs.append((p.name, p.read_bytes()))
            body.append(f"PDF: {p.name}")
        else:
            try:
                got = words(p)
            except (OSError, zipfile.BadZipFile, ValueError):
                got = ""
            if not got.strip():
                raise s.Stop(say(f"Δεν ξέρω να διαβάσω «{p.name[:30]}». Μπορώ να το βάλω σε φάκελο ή να το μετονομάσω", f"I cannot read “{p.name[:30]}”. I can put it in a folder or rename it"))
            body.append(f"--- {p.name}\n{got}")
    live.show(say("Το διαβάζω", "Reading it"), "work")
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
