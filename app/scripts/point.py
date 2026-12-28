"""What the mouse points at, and tables and words that stand in a picture: "τι κάνει αυτό;", "βάλε αυτόν τον πίνακα στο Excel",
"αντέγραψε το κείμενο από την εικόνα". One picture of one window goes to Claude, only when it is asked for."""
from __future__ import annotations

import ctypes
import os
import re
import time

import lang
import once
import screen as s

say = lang.say
THIS = r"(?:αυτο|αυτη|αυτοσ|αυτο εδω|εδω|αυτο το (?:κουμπι|εικονιδιο|σημαδι|πραγμα|πεδιο|σφαλμα|λαθοσ)|this|this (?:button|icon|thing|field|error)|that|ayto|auto)"
ASK = re.compile(rf"(?:claude,? )?(?:τι (?:κανει|ειναι|σημαινει|λεει|κανω με)|σε τι χρησιμευει|εξηγησε μου|ti (?:kanei|einai)|what (?:does|is)|explain) {THIS}(?: (?:do|mean|εδω|here|που δειχνω|που εχω το ποντικι|στο ποντικι|under (?:the|my) mouse|i point at))*")
TABLE = re.compile(r"(?:claude,? )?(?:βαλ\w*|παρ\w*|αντ[εi]γραψ\w*|αντιγραψ\w*|βγαλ\w*|κανε|μεταφερε|put|take|copy|grab|get|vale|pare)(?: (?:μου|me|αυτον|αυτο|τον|το|αυτα|τα|this|that|the))* "
                   r"(?P<w>πινακα\w*|νουμερα|αριθμουσ|στοιχεια|κειμενο|table|numbers|text|data|pinaka|keimeno)(?: (?:(?:που (?:βλεπεισ|φαινεται|ειναι))|αυτον|αυτο|απο (?:την |το |τη )?(?:εικονα|οθονη|βιντεο|παραθυρο|pdf|φωτογραφια)|from (?:the |this )?(?:picture|image|screen|video|window|pdf|photo)|"
                   r"(?:στην|on the) (?:εικονα|οθονη|screen)|(?P<x>(?:(?:και )?(?:βαλ\w* )?(?:τον |το |τα |it )?)?(?:στο|σε|σε ενα|in|into|to|sto) (?:ενα |an |a )?(?:excel|εξελ|csv))|(?:στο|to the) (?:προχειρο|clipboard)))*")


def parse(raw: str) -> tuple[str, str] | None:
    if len(raw) > 240:
        return None
    t = re.sub(r"\s+", " ", re.sub(r"['’`]", " ", s.plain(raw))).strip(" .!;,·?")
    if ASK.fullmatch(t):
        return "point", raw
    if (m := TABLE.fullmatch(t)) and (m["x"] or re.search(r"εικονα|οθονη|βιντεο|παραθυρ|pdf|φωτογραφ|picture|image|screen|video|photo|αυτον|this|table|πινακα", t)):
        return "grab", raw
    return None


def under(x: int, y: int) -> int:
    h = s.u.WindowFromPoint(s.w.POINT(x, y)) or 0
    s.u.GetAncestor.restype = ctypes.c_void_p
    return s.u.GetAncestor(ctypes.c_void_p(h), 2) or 0 if h else 0


def point(live, text: str, turn: int) -> None:
    """The place where the mouse last rested outside of ClaudeDive's own windows."""
    if live.eyes and live.eyes.on or not live.pointed or time.time() - live.pointed[2] > 60:
        return live.brain.ask(text, turn)  # they show something to the camera, or the mouse was nowhere
    x, y, _, h = live.pointed
    if not h or under(x, y) != h:
        raise s.Stop(say("Άλλαξε το παράθυρο εκεί. Δείξε το ξανά με το ποντίκι", "The window there changed. Point at it again"))
    import uia
    try:
        c = uia.at(x, y) or {}
    except OSError:
        c = {}
    if c.get("password"):
        raise s.Stop(say("Αυτό είναι πεδίο κωδικού, δεν το κοιτάω", "That is a password field, I do not look at it"))
    live.show(say("Κοιτάω εκεί που δείχνεις", "Looking where you point"), "work")
    k = (s.u.GetDpiForWindow(ctypes.c_void_p(h)) or 96) / 96 if h else 1
    near, whole = once.window(live, h, 700, (x, y), round(340 * k)), once.window(live, h, 1100)
    got = once.ask(f"A person points with the mouse at one thing in a program and asks what it is or does. You get the part around the mouse (a red ring marks the exact spot) and the whole window. "
                   f"Answer in {lang.NAME}, at most 45 words, plain text: what it is, what happens when it is used, and for an error what to do. Only about that thing. Say so when you are not sure.",
                   f"Program: {s.exe(h)}. Windows calls the thing: {c.get('type', '?')} '{str(c.get('name', ''))[:120]}'.\nThe person asks: {text}", lambda: turn == live.turn, pictures=[near, whole])
    live.answer(got[:900], hold=18)


def grab(live, text: str, turn: int) -> None:
    t = s.plain(text)
    words = bool(re.search(r"κειμενο|\btext\b|keimeno", t))
    h = live.front()
    live.show(say("Το διαβάζω από την εικόνα", "Reading it from the picture"), "work")
    pic = once.window(live, h, 2000)
    got = once.found(once.ask(
        "You read what stands in a picture of a window, exactly as it is, and never complete or correct it. Answer with ONE JSON object and nothing else: "
        + ('{"text": "the words of the main content or of the picture in it, with line breaks"}.' if words else
           '{"rows": [["heading", ...], ["cell", 12.5, ...]]}: the main table, every row that is visible, the headings first. Amounts and counts as JSON numbers without currency or thousands signs; codes, dates, phone numbers and anything with leading zeros as strings.')
        + ' What cannot be read is "?". When there is nothing of that kind: {"none": 1}.', "The request: " + text, lambda: turn == live.turn, "sonnet", [pic], wait=120))
    if words:
        body = str(got.get("text") or "").strip()
        if not body:
            raise s.Stop(say("Δεν βρήκα κείμενο εκεί", "I found no text there"))
        once.copy(body)
        return live.answer(say("Το αντέγραψα, κάνε Ctrl+V. Ρίξε μια ματιά:\n", "Copied, press Ctrl+V. Have a look:\n") + body[:700], hold=16)
    rows = [[c if isinstance(c, (int, float)) and not isinstance(c, bool) else " ".join(str(c if c is not None else "").split()) for c in r][:60] for r in got.get("rows") or [] if isinstance(r, list) and r][:1500]
    if len(rows) < 2:
        raise s.Stop(say("Δεν βρήκα πίνακα εκεί", "I found no table there"))
    # a cell from a picture must not become a formula when it is pasted
    safe = lambda c: str(c).replace(".", ",") if isinstance(c, float) and lang.CODE != "en" else str(c) if not isinstance(c, str) else "'" + c if re.match(r"[=+\-@]", c) else c
    odd = sum(c == "?" for r in rows for c in r)
    tell = say(f"{len(rows)} γραμμές. Διαβάστηκαν από εικόνα, έλεγξε τα νούμερα", f"{len(rows)} rows. They were read from a picture, check the numbers") + (say(f". {odd} δεν διαβάζονταν", f". {odd} could not be read") if odd else "")
    if re.search(r"excel|εξελ|csv", t):
        import files
        import papers
        d = (files.place("documents") or once.Path.home()) / "ClaudeDive"
        d.mkdir(parents=True, exist_ok=True)
        f = files.free(d / (time.strftime("%Y-%m-%d %H%M ") + say("Πίνακας", "Table") + ".xlsx"))
        papers.xlsx(f, "", rows)
        os.startfile(str(f))
        return live.answer(f"{f.name}\n{tell}", hold=14)
    once.copy("\r\n".join("\t".join(safe(c) for c in r) for r in rows))
    live.answer(tell + say(". Τον αντέγραψα, κάνε Ctrl+V", ". Copied, press Ctrl+V"), hold=12)
