"""Linux and Mac: a table, slides or a text go into the LibreOffice that is open in one step, without mouse or keyboard, and can be put back. suite_uno.py does it, in the Python of LibreOffice.
The way in is a pipe with a name nobody can guess. It is there only while a job works; to put something back a new one is opened."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import lang
import shape
from rules import Stop, plain

say, MAC = lang.say, sys.platform == "darwin"
OURS = re.compile(r"soffice|libreoffice", re.I)
HERE = re.compile(r"\b(?:εδω|σε αυτο|στο ανοιχτο|αυτο το|αυτην? την?|here|into this|in this|this (?:document|sheet|file|table)|προσθεσ\w*|συνεχισ\w*|συμπληρωσ\w*|επιπλεον|ακομα|add|append|continue|hier|ici|aqui|ajoute\w*|anade\w*|aggiung\w*|adiciona\w*|hinzu\w*)\b")
NEW = re.compile(r"\b(?:νεο|νεα|καινουρι\w*|αλλο αρχειο|new|another (?:file|document|sheet)|nouveau|nouvelle|neue[sn]?|nuevo|nueva|nuovo|nuova|novo|nova)\b(?! (?:γραμμ|στηλ|σελιδ|παραγραφ|row|line|column|page|paragraph|ligne|zeile|spalte|seite|fila|columna|riga|colonna|linha|coluna))")
KEYS = (*shape.KINDS, "change")
RULES = """
- This is LibreOffice. A whole table, slides or a text go in with ONE step, never cell by cell. Put it into "do", alone:
{"sheet": [["Product", "Price"], ["Coffee", 3.5], ["Total", "=SUM(B2:B2)"]], "at": "A1", "head": true} rows into cells; numbers as numbers; formulas with English names and commas
{"slides": [{"title": "...", "points": ["..."]}], "color": "#rrggbb"} the first one is the cover, its points are the subtitle; 3 to 5 short points on the others; a colour that suits the subject
{"doc": [{"as": "h", "text": "Title"}, {"as": "p", "text": "..."}]} h title, h2 smaller title, p paragraph, li point
{"change": "old words", "to": "new words"} everywhere in the open text at once; never open find and replace
  They go into an empty or a new document, and into the open one only when the person says so. Nothing is saved. When you made up prices, dates or names, say in done that they are examples to change. A new document has its own window, which you do not see: then the work with it is over."""
lock = threading.Lock()


def places(pid: int) -> tuple[str, str] | None:
    """(the program, its Python) of the LibreOffice that runs, or None when there is no way in: one from a closed box (Snap, Flatpak), or without its Python."""
    if MAC:
        app = next((x for x in (Path("/Applications/LibreOffice.app"), Path.home() / "Applications/LibreOffice.app") if x.exists()), None)
        return (str(app / "Contents/MacOS/soffice"), str(app / "Contents/Resources/python")) if app and (app / "Contents/Resources/python").exists() else None
    try:
        home = Path(os.readlink(f"/proc/{int(pid)}/exe")).parent
        box = Path(f"/proc/{int(pid)}/root").resolve() != Path("/")
    except (OSError, ValueError):
        return None
    if box or not (home / "soffice").exists():
        return None
    for py in (home / "python", Path("/usr/bin/python3")):
        if py.exists() and not subprocess.run([str(py), *flags(str(py)), "-c", "import uno"], capture_output=True, timeout=20).returncode:
            return str(home / "soffice"), str(py)
    return None


def flags(py: str) -> list[str]:
    return ["-I"] if py == "/usr/bin/python3" else ["-s"]  # its own Python needs the places it is told


def both(said: str, old: str, new: str) -> bool:
    """Did the person say these two themselves, as whole words and in this order?"""
    word = lambda t: rf"(?<!\w){re.escape(t.strip())}(?!\w)"
    return min(len(old.strip()), len(new.strip())) > 2 and bool(re.search(word(old) + ".*?" + word(new), said, re.S))


def private(name: str) -> bool:
    """Other users of this computer can read the name of the door in the list of programs, so only this user may open it. False: it did not come, or it is not ours; then nothing goes through it."""
    end = time.time() + 30
    while time.time() < end:
        for x in [x for folder in dict.fromkeys(("/tmp", "/var/tmp")) for x in Path(folder).glob(f"OSL_PIPE_*{name}")]:
            try:
                at = os.lstat(x)
                if stat.S_ISSOCK(at.st_mode) and at.st_uid == os.getuid():
                    os.chmod(x, 0o600)
                    return stat.S_IMODE(os.lstat(x).st_mode) == 0o600
            except OSError:
                pass  # it is still being made
        time.sleep(.01)
    return False


class Suite:
    """For one window. .do(step, wish) says to Claude what happened; .ways: how each step is put back, also after .close()."""
    rules, keys = RULES, KEYS

    def __init__(self, pid: int, title):
        self.pid = pid
        self.where, self.title, self.ways, self.p, self.mine, self.made, self.now = places(pid), title, [], None, set(), set(), ""  # mine: documents we wrote in, made: new ones of ours, now: the new document we made, the next step belongs to it

    def enter(self) -> None:
        soffice, py = self.where
        name = "claudedive" + secrets.token_hex(16)
        door = f"pipe,name={name};urp;"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "UNO_", "URE_"))}
        self.tell = lambda what: subprocess.Popen([soffice, f"--{what}={door}", "--norestore", "--nologo", "--nodefault"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        self.tell("accept")
        if not private(name):
            self.tell("unaccept")
            raise Stop(say("Το LibreOffice δεν άνοιξε ιδιωτική σύνδεση, οπότε δεν το αγγίζω.", "LibreOffice did not open a private connection, so I do not touch it."))
        self.p = subprocess.Popen([py, *flags(py), str(Path(__file__).with_name("suite_uno.py"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", env=env)
        self.p.stdin.write(name + "\n")
        self.p.stdin.flush()
        if not self.line(30).get("ready"):
            raise Stop(say("Το LibreOffice δεν απαντά.", "LibreOffice does not answer."))

    def line(self, wait: float) -> dict:
        got: list[str] = []
        t = threading.Thread(target=lambda: got.append(self.p.stdout.readline()), daemon=True)
        t.start()
        t.join(wait)
        try:
            return json.loads(got[0])
        except (IndexError, ValueError):
            self.close()
            raise Stop(say("Το LibreOffice δεν απαντά. Ίσως έχει ανοιχτή μια ερώτηση.", "LibreOffice does not answer. Perhaps it shows a question.")) from None

    def ask(self, x: dict) -> dict:
        with lock:
            if not self.p or self.p.poll() is not None:
                self.enter()
            try:
                self.p.stdin.write(json.dumps(x) + "\n")
                self.p.stdin.flush()
            except OSError:
                self.close()
                return {"ok": False, "why": "GONE"}
            return self.line(40)

    def do(self, step: dict, wish: str, sure=lambda text: False) -> str:
        kind, said, where = next(k for k in KEYS if k in step), plain(wish), self.now or self.title()
        if kind == "change":
            old, new = ("".join(c for c in str(t) if c in "\n\t" or unicodedata.category(c)[0] != "C") for t in (step["change"], step.get("to") or ""))
            if not old.strip():
                return "refused: there are no such words"
            if len(old) > 300 or len(new) > 600:  # the question must show all of it
                return "refused: too long for one change, at most 300 letters into 600"
            if not both(said, plain(old), plain(new)) and not sure(say(f"Να αλλάξω παντού στο κείμενο το «{old}» σε «{new}»;", f"Shall I change “{old}” to “{new}” everywhere in the text?")):
                return "refused: the person said no to this change"
            x = {"do": "change", "old": old, "new": new}
        else:
            try:
                x = shape.clean(step, bool(HERE.search(said)) and not NEW.search(said) or where in self.mine)
            except shape.Wrong as e:
                return f"refused: {e}"
            except shape.Outside:
                return "refused: that formula reaches out of the sheet, leave it out"
        if x.get("over") and where not in self.made and not sure(say("Σε αυτά τα κελιά ίσως υπάρχει ήδη κάτι. Να γράψω από πάνω;", "There may be something in those cells already. Shall I write over it?")):
            return "refused: the person said no to writing over the cells"
        if where != (self.now or self.title()):  # the question took a moment, and another document came to its place
            return "refused: another document is open now"
        name = "ClaudeDive " + secrets.token_hex(3)  # so it stands in the undo list of the person
        got = self.ask({**x, "name": name, "title": where})
        if got.get("why") == "TWO":
            return "refused: two open documents have this same name, and it is not clear which one is meant. Say in done that one of them must be closed first."
        if not got["ok"]:
            return "these words are not in the open text" if got["why"] == "NONE" else shape.told(got)
        self.mine.add(got["title"])
        if got["new"]:
            self.now = got["title"]
            self.made.add(got["title"])
        self.ways.append((got["name"] or "LibreOffice", lambda: self.back(name, got.get("more", 0))))
        return "changed everywhere in the text" if kind == "change" else shape.told(got)

    def back(self, name: str, more: int = 0) -> bool:
        there = self.p is not None
        try:
            os.kill(self.pid, 0)  # it must not start again only for this
        except (OSError, TypeError):
            return False
        try:
            return self.ask({"do": "back", "name": name, "more": more})["ok"]
        finally:
            there or self.close()

    def close(self) -> None:
        p, self.p = self.p, None
        if p:
            p.kill()
            self.tell("unaccept")
