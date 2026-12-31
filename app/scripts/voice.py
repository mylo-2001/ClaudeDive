"""Hears the person through ffmpeg's built-in whisper, on this computer only. No sound is saved or sent.

  voice.py hear SECONDS      listens once and prints the words
  voice.py live --button     a button in the Claude window opens and closes the microphone; a fast Claude does the rest
  voice.py live              two claps (or Ctrl+Alt+D): start listening, one clap: stop. Simple commands act at once.
                             Everything else is printed as  ASK: words  for Claude to do.
      --open                 start listening at once, without claps
      --minutes 30           switches itself off (60 at most)
"""
from __future__ import annotations

import argparse
import ctypes
import faulthandler
import contextvars
import difflib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # numpy keeps about 30 MB for every core it may use, in each of our windows; nothing here needs more than one
if sys.platform != "win32":  # everything below talks to Windows itself
    import system
    sys.exit(system.sorry(system.other()))
import winreg
PRESSED = __name__ == "__main__" and "--button" in sys.argv and "--quiet" not in sys.argv and not os.environ.pop("CLAUDEDIVE_AGAIN", "")
def splash() -> bool:
    """The dive at the start and at the end, unless they turned it off in the permissions."""
    try:
        return ((__import__("json").loads((__import__("pathlib").Path.home() / ".claude/skills-data/copilot.json").read_text(encoding="utf-8")).get("agreed")) or {}).get("splash") is not False
    except (OSError, ValueError, AttributeError):
        return True


if PRESSED and splash():  # the person pressed the icon: first of all it answers
    subprocess.Popen([sys.executable, str(__import__("pathlib").Path(__file__).with_name("dive.py"))], creationflags=0x08000000, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import ImageGrab

import card
import coder
import desk
import direct
import duck
import playlist  # these two at the start: Live puts its own thing in the place of s.Companion, and a later first import would fail
import stage
import fx
import files
import lang
import mend
import laptop
import monitors
import spot
import tone
import scene
import watch
import screen as s
import windows
from urllib.parse import quote

DATA = Path.home() / ".claude" / "skills-data" / "whisper"
GREEK = s.Companion.GREEK
RATE, FRAME = 16000, 160  # 10 ms
KEEP = DATA.parent / "copilot.json"  # speed and what the person asked to remember
NOISE = re.compile(r"^\W*$|^[\[(*♪].*|υπότιτλοι|authorwave|subtitles|thank(s| you) for watching|^thank you\.?$|amara\.org|untertitel|sous-titr|subt[íi]tulos|sottotitoli|legendas|субтитр", re.I)
QUIET = 0x08000000


def out(*a) -> None:
    print(*a, flush=True)


def say(el: str, en: str) -> str:
    return lang.say(el, en)


def paths() -> None:
    """Programs installed a minute ago are in the PATH of Windows, but not yet in the one this program was started with."""
    import winreg
    more = [str(Path.home() / ".local" / "bin"), str(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links")]
    for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"), (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                more += os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]).split(os.pathsep)
        except OSError:
            pass
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(x for x in os.environ.get("PATH", "").split(os.pathsep) + more if x))


def can_hear() -> bool:
    """Speech is a choice at the installation. Without it everything works by typing."""
    import shutil
    return bool(shutil.which("ffmpeg")) and all((DATA / f"{m}.bin").is_file() for m in ("small", "turbo"))


# ---------- ears ----------
def microphone() -> str:
    """The one chosen in Windows; read again each time, so a headset that was plugged in a moment ago is used."""
    import devices
    m = devices.microphone()
    if not m:
        raise s.Stop("no microphone, or Windows does not allow it (Settings, Privacy, Microphone)")
    return m[1]


def words(pcm: bytes, model: str) -> str:
    """model: small answers in about a second, turbo in two to three and is more exact."""
    if not (DATA / f"{model}.bin").is_file():
        raise s.Stop(f"the speech model is missing: {DATA / (model + '.bin')}")
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-af",
                        f"whisper=model={model}.bin:language={lang.SPEECH}:queue=30:format=json:destination=-",
                        "-f", "null", "-"], input=pcm, cwd=DATA, capture_output=True, creationflags=QUIET)
    if r.returncode:
        raise s.Stop("whisper failed: " + r.stderr.decode("utf-8", "replace")[-200:])
    found = []
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        try:
            t = json.loads(line).get("text", "").strip()
        except json.JSONDecodeError:
            continue
        if not NOISE.search(t):
            found.append(t)
    return " ".join(found)


class Warm:
    """Keeps one speech model loaded, so a sentence does not wait for it: small 0.3-0.6 s, turbo 1.2-1.5 s.
    ffmpeg transcribes each time its queue is full, so every sentence is filled up with silence to exactly one queue."""

    def __init__(self, model: str, seconds: int):
        self.model, self.size = model, seconds * RATE // 1024 * 1024
        self.lock, self.p = threading.Lock(), None

    def start(self) -> None:
        if not (DATA / f"{self.model}.bin").is_file():
            raise s.Stop(f"the speech model is missing: {DATA / (self.model + '.bin')}")
        self.p = s.tie(subprocess.Popen(
            ["ffmpeg", "-v", "error", "-fflags", "nobuffer", "-probesize", "32", "-analyzeduration", "0", "-f", "s16le",
             "-ar", str(RATE), "-ac", "1", "-i", "-", "-af", f"whisper=model={self.model}.bin:language={lang.SPEECH}:"
             f"queue={-(-self.size // RATE)}:format=json:destination=-", "-flush_packets", "1", "-f", "null", "-"],
            cwd=DATA, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0, creationflags=QUIET))
        self.q, self.n = queue.Queue(), 0
        threading.Thread(target=lambda p, q: [q.put(x) for x in iter(p.stdout.readline, b"")], args=(self.p, self.q),
                         daemon=True).start()
        self.p.stdin.write(bytes(8 * 1024 * 2))  # a little ahead, so the queue fills without waiting for the next sentence

    def ask(self, pcm: bytes) -> str:
        with self.lock:
            if not self.p or self.p.poll() is not None:
                self.start()
            begin = self.n * self.size * 1000 // RATE - 50
            self.n += 1
            pcm = pcm[:self.size * 2]
            self.p.stdin.write(pcm + bytes(self.size * 2 - len(pcm)))
            found, end = [], time.time() + (6 if self.n == 1 else 2.5)
            while time.time() < end:
                try:
                    line = json.loads(self.q.get(timeout=max(0.01, end - time.time())))
                except (queue.Empty, json.JSONDecodeError):
                    break
                if line["start"] < begin:
                    continue  # a late answer to an earlier sentence
                if not NOISE.search(line["text"].strip()) and line["text"].strip() not in found:
                    found.append(line["text"].strip())
                end = min(end, time.time() + 0.04)
            return " ".join(found)

    def stop(self) -> None:
        if self.p:
            self.p.kill()
            self.p = None


class Ears(threading.Thread):
    """Reads the microphone. Puts on a queue: ('clap', n), ('level', x), ('early', (id, pcm)) after 0.2 s of silence so that
    understanding starts at once, and ('final', id) when the silence lasts."""

    def __init__(self, source: list[str]):
        super().__init__(daemon=True)
        self.q: queue.Queue = queue.Queue()
        self.open = False  # words are collected only while this is on
        self.talking = False  # the person is in the middle of something
        self.still = 0  # how many hundredths of a second it is quiet already
        self.id, self.early, self.used = 0, 0, 0  # last pause, its place in the sentence, the pause already acted on
        self.ends: dict = {}  # pause -> where the words before it ended; the same place as a part means the same words
        self.p = s.tie(subprocess.Popen(["ffmpeg", "-v", "error", *source, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                  bufsize=0, creationflags=QUIET))

    def run(self) -> None:
        from claps import Claps
        claps, floor = Claps(), deque([120.0] * 300, 300)
        before, talk, quiet, loud, n = deque(maxlen=35), [], 0, 0, 0
        sentence = part = 0  # part: where the last piece ended that was read while the person still speaks
        buf, limit = b"", 400.0
        while True:
            chunk = self.p.stdout.read(FRAME * 2 - len(buf))
            if not chunk:
                self.q.put(("end", 0))
                return
            buf += chunk
            self.talking = bool(talk)
            if len(buf) < FRAME * 2:
                continue
            raw, buf = buf, b""
            n += 1
            now, f = n * FRAME / RATE, np.frombuffer(raw, np.int16)
            c = claps.feed(f, now)
            if c:
                self.q.put(("clap", c))
                talk, quiet, loud = [], 0, 0
                before.clear()
                continue
            rms = float(np.sqrt((f.astype(np.float32) ** 2).mean()) + 1)
            floor.append(rms)
            if not self.open:
                before.clear()
                talk, loud = [], 0
                continue
            if n % 10 == 0:  # louder than the room: 2.6 times its quiet moments
                limit = max(260.0, float(np.percentile(floor, 20)) * 2.6)
            if n % 5 == 0:
                self.q.put(("level", min(1.0, rms / 3500)))
            if talk:
                if self.used and self.used == self.id:  # the command up to this pause is done; keep only what came after
                    talk, self.used = talk[self.early:], 0
                    if quiet >= len(talk):
                        before.extend(talk)
                        talk, quiet, loud = [], 0, 0
                        continue
                    sentence, part = sentence + 1, 0
                talk.append(raw)
                quiet = self.still = 0 if rms > limit * 0.75 else quiet + 1
                ended = len(talk) - quiet
                if ended - part > 60 and ended > 215 and (quiet == 7 or ended - part > 240):  # between two words, or when somebody speaks without any gap; a short command is over sooner than a part would be read
                    part = ended
                    self.q.put(("part", ((sentence, ended), b"".join(talk))))
                if (quiet == 20 or len(talk) > 1380) and len(talk) - quiet > 20:
                    self.id, self.early = self.id + 1, len(talk)
                    self.ends[self.id] = (sentence, ended)
                    self.ends.pop(self.id - 20, None)
                    self.q.put(("early", (self.id, b"".join(talk))))
                if quiet > 85 or len(talk) > 1380:  # people stop for half a second inside a sentence
                    if len(talk) - quiet > 20:
                        self.q.put(("final", self.id))
                    talk, quiet, loud = [], 0, 0
            else:
                before.append(raw)
                loud = loud + 1 if rms > limit else max(0, loud - 1)
                if loud > 8:
                    talk = list(before)
                    before.clear()
                    sentence, part = sentence + 1, 0


# ---------- what was meant ----------
SAME = {"save": "αποθηκευση", "open": "ανοιγμα", "close": "κλεισιμο", "search": "αναζητηση", "cancel": "ακυρωση",
        "next": "επομενο", "back": "πισω", "new": "νεο", "settings": "ρυθμισεις", "play": "αναπαραγωγη"}
APPS = {"σποτιφαι": "spotify", "σποτιφαη": "spotify", "ντισκορντ": "discord", "εξελ": "excel", "γουορντ": "word",
        "κρομ": "chrome", "νετφλιξ": "netflix", "υπολογιστικη": "αριθμομηχανη"}
MORE = r"(?: (?:λιγο|πολυ|παρα|τερμα|τελοσ|αρχη|πανω|κατω|ακομα|κι αλλο|στο|στην|μεχρι|το|a|bit|more|bottom|top|little))*\W*$"
SOUND = r" (?:λιγο )?(?:την?|τον|το) (?:ενταση|φωνη|μουσικη|ηχο|τραγουδι|spotify)"
RULES = [(kind, re.compile(rule)) for kind, rule in (
    ("stop", r"^(σταματα|στοπ|stop|ωπα|φτανει)\b(?! (?:να|με|μου|τη|την|τισ|ο|η|που|για|ωσ|μεχρι|πια να|ρε να)\b).{0,12}$"),
    ("close", r"^(κλεισε (το )?μικροφωνο|μη(ν)? ακουσ|stop listening)"),
    ("forget", r"^(ξεχνα τα ολα|ξεχασε τα ολα|σβησε τη(ν)? μνημη|forget everything|reset (your )?memory)\W*$"),
    ("rights", r"^((?:claude,? )?(?:θελω (?:να )?|μπορω να )?(?:(?:αν(?:οιξ\w+|οιγ\w+)|δειξ\w+|δω|αλλαξ\w+|αλλαζ\w+|anoikse|allakse|allakso) )?(?:μου |mou )?(?:τισ |tis |ta |τα )?(?:αδειεσ|δικαιωματα|adeies)(?: μου| σου| mou| sou)?|ρυθμισεισ (?:του )?(?:claude ?dive|κλοντ ?νταιβ)|(?:i want to |let me )?(?:(?:open|show|change|edit) )?(?:me )?(?:the |my |your )?permissions?)\W*$"),
    ("camera", r"^(?=.*(καμερα|camera|κραταω|σου δειχνω|που δειχνω|i.?m holding|showing you)).*\b(δεσ|κοιτα\w*|διαβασε|τι|ποιο|look|read|see|what)\b.*$"),
    ("recall", r"^(τι θυμασαι|what do you remember)"),
    ("remember", r"^(?:θυμησου|να θυμασαι|remember)(?: (?:οτι|πωσ|that))? (.{3,})$"),
    ("clear", r"^(καθαρισε|σβησε τ[αο] σχεδι|clear)"),
    ("circle", r"^(?:κυκλωσε|βαλε (?:σε )?κυκλο|circle)(?: (?:μου|στο|στη|στην|στον|το|τη|την|τον|the))* (.+)$"),
    ("song", r"^(?:ανοιξε (?:το )?(?:spotify|σποτιφα[ιη]) και )?(?:παιξε|βαλε|play)(?: μου)?(?: (?:το|ενα))?(?: τραγουδι)? (?!(?:πιο )?(?:δυνατα|σιγα|χαμηλα|κατι|οτι|ο,τι|οποιο)\b)(.{2,})$"),
    ("play", r"^(παιξε|play)\W*$"),
    ("next", r"^(επομενο|next)( τραγουδι| song)?\W*$"), ("previous", r"^(προηγουμενο|previous)( τραγουδι| song)?\W*$"),
    ("louder", r"^(βαλε (?:πιο )?δυνατα (?:τη μουσικη|το τραγουδι)|(?:δυναμωσε|ανεβασε)" + SOUND + r"|δυναμωσε|πιο δυνατα|louder|volume up|turn it up)" + MORE),
    ("quieter", r"^(βαλε (?:πιο )?(?:σιγα|χαμηλα) (?:τη μουσικη|το τραγουδι)|(?:χαμηλωσε|κατεβασε)" + SOUND + r"|χαμηλωσε|πιο σιγα|quieter|volume down|turn it down)" + MORE),
    ("mute", r"^(σιγαση|mute)\W*$"),
    ("down", r"^(?:κανε )?(κατεβα|κατεβασε|πιο κατω|πηγαινε κατω|(κυλιση|σκρολ) (προσ τα )?κατω|scroll down|go down)" + MORE),
    ("up", r"^(?:κανε )?(ανεβα|ανεβασε|πιο πανω|πηγαινε πανω|(κυλιση|σκρολ) (προσ τα )?πανω|scroll up|go up)" + MORE),
    ("again", r"^(παλι|ξανα|λιγο ακομα|κι αλλο|και αλλο|ακομα|again|more)\W*$"),
    ("save", r"^(αποθηκευση|αποθηκευσε(?: το)?|save)\W*$"), ("back", r"^(πισω|go back)\W*$"),
    ("faster", r"^(?:(?:αντε|ελα|ελατε|παμε|come on|hey),? )?(?:πιο γρηγορα|γρηγορα|γρηγοροτερα|faster|hurry up|quick(?:er|ly)?|μαστιγι[οα]|whip|pio grigora|pio grhgora|grigora)(?: (?:παιδια|ομαδα|βοηθοι|ζωακια|guys|team|everyone|paidia))?\W*$"), ("slower", r"^(πιο αργα|slower)\W*$"),
    ("undo", r"^(αναιρεση|undo)\W*$"), ("copy", r"^(αντιγραφη|αντεγραψε|copy)\W*$"), ("paste", r"^(επικολληση|paste)\W*$"),
    ("show", r"^(?:δειξε μου|που ειναι|που βρισκεται|show me|where is)(?: (?:που ειναι|το|τη|την|τον|τα|the))* (.+)$"),
    ("click", r"^(?:πατα|πατησε|κανε κλικ|κλικ|επιλεξε|click|press)(?: (?:στο|στη|στην|στον|το|τη|την|τον|the))? (.+)$"),
    ("type", r"^(?:γραψε|type|write) (.+)$"),
    ("open", r"^(?:ανοιξε|open)(?: (?:μου|το|τη|την|τον|the))* (.+)$"),
)]


# words that people write with Latin letters; only the ones at the start of a sentence are turned, never what is to be written
LATIN = {a: b for b, all_ in {"ανοιξε": "anoikse anoixe anikse anixe", "γραψε": "grapse grapste", "πες": "pes", "ρωτα": "rota rwta rotise", "στειλε": "steile stile",
                              "παιξε": "paikse paixe pekse pexe", "βαλε": "vale bale", "πατα": "pata patise", "δειξε": "deikse deixe dikse", "μου": "mou mu", "σταματα": "stamata",
                              "κλεισε": "kleise klise", "τρεξε": "trekse trexe", "ψαξε": "psakse psaxe", "χαμηλωσε": "xamilwse xamilose hamilose", "δυναμωσε": "dynamwse dinamose dynamose",
                              "κατεβα": "kateva kateba", "ανεβα": "aneva aneba", "επομενο": "epomeno", "προηγουμενο": "proigoumeno", "παυση": "pausi pafsi", "συνεχισε": "synexise sinexise",
                              "φτιαξε": "ftiakse ftiaxe", "δημιουργησε": "dimiourgise dimiourghse", "ενα": "ena", "εναν": "enan", "φακελο": "fakelo", "τραγουδι": "tragoudi", "το": "to", "τη": "ti", "την": "tin thn",
                              "τον": "ton", "στο": "sto", "στη": "sti", "στην": "stin sthn", "μουσικη": "mousiki mousikh", "ηχο": "hxo ixo iho", "πιο": "pio", "δυνατα": "dinata dynata", "σιγα": "siga", "τις": "tis", "αδειες": "adeies", "και": "kai", "να": "na", "παιζει": "paizei", "παιζουν": "paizoun", "τα": "ta", "η": "h", "αγαπημενη": "agapimeni agapimenh", "αγαπημενα": "agapimena", "τραγουδια": "tragoudia", "κανε": "kane", "αυριο": "aurio avrio", "παιχνιδι": "paixnidi paihnidi"}.items() for a in all_.split()}


ENGLISH = set("valve value save sale pasta paste please pause close clone rotate stale state steal else leave place αλλαζε".split())
KNOWN = "spotify netflix youtube discord chrome excel instagram facebook calculator notepad viber whatsapp telegram powerpoint firefox photoshop".split()


# real words that look like a slip of another order, some with the opposite meaning: "βγάλε" is not "βάλε", "κάλεσε" is not "κλείσε"
OTHERS = {"βγαλε", "vgale", "bgale", "καλεσε", "kalese", "κυλισε", "kylise", "kulise", "κλεψε", "klepse", "κατεβαινε", "katevaine", "ανεβαινε", "anevaine", "εβαλε", "evale", "εβγαλε", "evgale", "εκλεισε", "ekleise",
          "βαρε", "κλαψε", "καψε", "σωσε", "λυσε", "δεσε", "ανοιγε", "κλεινε", "παιζε", "γραφε"}


FAR = contextvars.ContextVar("far", default=False)  # this order came from the phone; it goes along with every job that comes out of it


class Line(ThreadPoolExecutor):
    """A waiting line whose jobs still know where their order came from."""
    def submit(self, fn, /, *args, **kw):
        return super().submit(contextvars.copy_context().run, fn, *args, **kw)


def meant(word: str, all_) -> str:
    """The verb that was meant by a slip of the fingers: 'vlae' -> 'vale', 'ανιξε' -> 'ανοιξε'. "" when it is another word."""
    if len(word) < 4 or word in ENGLISH or word in OTHERS:
        return ""
    near = [(difflib.SequenceMatcher(None, word, v).ratio() + (.2 if sorted(word) == sorted(v) else 0), v) for v in all_ if len(v) > 3 and v[0] == word[0] and v[-1] == word[-1] and abs(len(v) - len(word)) < 2]
    best = max(near, default=(0, ""))
    return best[1] if best[0] >= .82 else ""


def greek(text: str) -> str:
    """Greek written with Latin letters, in both alphabets at once or in a hurry: the words of the order are turned, never what is to be written."""
    parts = text.split(" ")
    first = s.plain(parts[0]).strip(".,!;")
    if not GREEK or not first:
        return text
    if re.search("[α-ω]", first):
        if first not in VERBS and (v := meant(first, VERBS)):
            parts[0], first = v, v
        if first not in VERBS or first.startswith("γραψ"):
            return " ".join(parts)
    elif first not in LATIN:
        some = {s.plain(x) for x in parts[1:]}
        sure = re.search("[α-ω]", " ".join(some)) or some & (LATIN.keys() - {"to", "ton", "ti", "sti", "pes", "ena"}) or parts[1:2] and s.plain(parts[1]) in ("to", "ton", "ti")
        if not sure or not (v := meant(first, LATIN)):
            if first not in ("open", "close", "play", "put", "start"):
                return text
        else:
            parts[0] = v
    for i, a in enumerate(parts):
        w_ = s.plain(a)
        if w_ in LATIN:
            parts[i] = LATIN[w_]
        elif i and re.fullmatch("[a-z]{4,}", w_):
            if (near := difflib.get_close_matches(w_, KNOWN, 1, .87)):
                parts[i] = near[0]
            else:
                break
        elif i and not re.search("[α-ω]", w_):
            break
    return " ".join(parts)


SITES = {"gmail": "https://mail.google.com", "youtube": "https://www.youtube.com", "netflix": "https://www.netflix.com/browse", "νετφλιξ": "https://www.netflix.com/browse", "google": "https://www.google.com", "instagram": "https://www.instagram.com", "tiktok": "https://www.tiktok.com",
         "facebook": "https://www.facebook.com", "github": "https://github.com", "google maps": "https://maps.google.com", "maps": "https://maps.google.com", "linkedin": "https://www.linkedin.com"}
SEARCH = {"netflix": "https://www.netflix.com/search?q=", "tiktok": "https://www.tiktok.com/search?q=", "youtube": "https://www.youtube.com/results?search_query=", "google maps": "https://www.google.com/maps/search/", "maps": "https://www.google.com/maps/search/"}
GAMES = {"φιδακι|snake": "fbx?fbx=snake_arcade", "τριλιζα|tic.?tac": "fbx?fbx=tic_tac_toe", "πασιεν\\w*|solitaire": "logos/fnbx/solitaire/standalone.html", "ναρκαλιευτη\\w*|minesweeper": "fbx?fbx=minesweeper", "pac.?man|πακμαν": "logos/2010/pacman10-i.html", "παιχνιδι|game": "fbx?fbx=snake_arcade"}


# a clear order to send what is already written; "send an email to X" is not one, because nobody has seen that email yet
SEND = re.compile(r"^(?:(?:ναι|ωραια|τωρα|οκ|ok|τελεια|λοιπον|ενταξει|ρε|και|μπορεισ|θελω|now|please|can you)[ ,]+)*(?:(?:στειλε|στειλτε|send)(?: μου)? (?:το|αυτο|it|this|that|the)(?: το)?(?: (?:e-?mail|mail|ημειλ|ιμειλ|μηνυμα|message))?|στειλ ?το|"
                  r"να (?:το )?στειλεισ(?: (?:το|αυτο))?(?: το)?(?: (?:e-?mail|mail|ημειλ|ιμειλ|μηνυμα))?|(?:πατα|πατησε|press)(?: (?:το|την|στο|στην))? (?:κουμπι )?(?:αποστολη|send))(?:[ ,]+(?:τωρα|πατα αποστολη|now|ρε|σε παρακαλω|please))*(?P<to> (?:στο|στον|στη|στην|προσ|to)(?: (?:τον|την|το))? (?!claude)\S.{2,60})?$")


def latin(t: str) -> str:
    """'γιωργοσπαππα7' -> 'giorgospappa7', to compare a spoken address with a written one."""
    for a, b in (("ου", "ou"), ("μπ", "b"), ("ντ", "d"), ("γκ", "g"), ("θ", "th"), ("χ", "h"), ("ψ", "ps"), ("ξ", "x"), *zip("αβγδεζηικλμνοπρστυφω", "avgdeziiklmnoprstifo")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", re.sub(r"(@|παπακ\w*|\.?gmail).*", "", t).replace("y", "i").replace("u", "i"))
TABS = ((r"(?:ανοιξε|κανε|new|open)(?: (?:μια|a))? ?(?:νεα|καινουργια|καινουρια|αλλη|new)? (?:καρτελα|tab)$", "ctrl+t"), (r"(?:κλεισε|close)(?: (?:αυτη|την|τη|the|this))* (?:καρτελα|tab)$", "ctrl+w"),
        (r"(?:(?:πηγαινε|παμε) (?:στην )?)?(?:επομενη|αλλη|next) (?:καρτελα|tab)$", "ctrl+tab"), (r"(?:(?:πηγαινε|παμε) (?:στην )?)?(?:προηγουμενη|previous) (?:καρτελα|tab)$", "ctrl+shift+tab"),
        (r"(?:ξανα ?ανοιξε|ανοιξε ξανα|επαναφερε)(?: την?)? (?:κλειστη )?(?:καρτελα|tab)$", "ctrl+shift+t"), (r"(?:ανανεωσε|ανανεωση|κανε (?:ανανεωση|refresh)|refresh|reload)(?: (?:τη|την|the))?(?: (?:σελιδα|page))?$", "f5"),
        (r"(?:επιλεξε|διαλεξε|select)(?: ?τα)? (?:ολα|all)$", "ctrl+a"), (r"(?:μεγαλωσε|κανε πιο μεγαλα)(?: (?:τη|την|τα))? (?:σελιδα|γραμματα)$|zoom in$", "ctrl+plus"),
        (r"(?:μικρυνε|κανε πιο μικρα)(?: (?:τη|την|τα))? (?:σελιδα|γραμματα)$|zoom out$", "ctrl+minus"))
NUMBER = {"ενα": 1, "μια": 1, "δυο": 2, "τρια": 3, "πεντε": 5, "δεκα": 10, "δεκαπεντε": 15, "εικοσι": 20, "τριαντα": 30, "μιση": 0.5}
MUSIC = r"(?:μουσικη\w*|τραγουδι\w*|κομματι|music|song)"
PAUSE = re.compile(rf"^(?:(?:μπορεισ να |θελω να |ρε |ελα )*(?:σταματα|σταματησε|σταματησεισ|κλεισε|κλεισεισ|κοψε|κοψεισ|παυση|παγωσε|stop|pause)\b(?: \w+){{0,3}}? {MUSIC}\b.*|(?:σταματα|παυση|stop|pause)(?: σ?το)? (?:spotify|σποτιφα[ιη])|(?:παυση|pause))$")
RESUME = re.compile(rf"^(?:(?:συνεχισε|ξαναβαλε|ξεκινα|βαλε (?:παλι|ξανα)|παιξε (?:παλι|ξανα)|resume|continue)\b(?: \w+){{0,2}}? {MUSIC}\b.*|συνεχισε|resume)$")


def misheard(t: str) -> str:
    """'θα ματατε μουσικη απο τουσ πο' -> 'pause'. Only for music, where a wrong guess does no harm."""
    w_ = s.plain(t).split()
    if not 2 <= len(w_) <= 9 or w_[0] in VERBS or not re.search(r"μουσικ|μουσηκ|τραγουδ|spotify|σποτιφ", " ".join(w_[1:])):
        return ""
    best = max(((difflib.SequenceMatcher(None, "".join(w_[:n]), verb).ratio(), kind) for n in (1, 2, 3) for kind, verbs in
                (("pause", ("σταματα", "σταματησε", "κλεισε")), ("resume", ("συνεχισε", "ξαναβαλε")), ("quieter", ("χαμηλωσε", "κατεβασε")), ("louder", ("δυναμωσε", "ανεβασε"))) for verb in verbs))
    return best[1] if best[0] >= 0.66 else ""


# names that the speech model writes by ear, and how they are really written
BY_EAR = [(re.compile(a, re.I), b) for a, b in (
    (r"\b(?:claude|cloud|clod|κλ[οόωώ][υύνντδαη]*) ?(?:dive?|divine|ντ?[αά][ιϊ]ν?[βμ]|διβ[αά][ιϊ]ν)\b", "ClaudeDive"),
    (r"\b(?:claude|cloud) count\b|\bcl[aoue]+n? ?(?:code|coat|count)\b|\bκ[υι]?λ[οω]ν ?κ[οόωώ]\w{0,3}\b", "Claude Code"),
    (r"\b[εέ]λ[αά]χ[ιί]στ[οό] ?π[οό]?[ιίηή]+σ(?:ε|αι)\b", "ελαχιστοποίησε"), (r"\bμ[εέ]γ[ιί]στ[οό] ?π[οό]?[ιίηή]+σ(?:ε|αι)\b", "μεγιστοποίησε"), (r"\b(?:brows\w+|μπρ[αά]ο?[υύ]?ζ[εέ]ρ)\b", "browser"), (r"\bφ[εέ]ραι\b", "φέρε"),
    (r"\b(?:κρ[οόωώ]+μ|χρ[οόωώ]+μ|τρ[οόωώ]+[μγ]ν?|crome|chrom|τρ[οό]μ[αο](?= (?:στα )?(?:αριστερ|δεξι)))\b", "Chrome"), (r"\bμπρ[αά]ο?[υύ]?σ\w*\b", "browser"), (r"\bστ[ηήιί]λ(ε|τε|το|εις)\b", r"στείλ\1"), (r"\bφ[υιη]δ(?:[χκ]\w*|[ιί]κ\w*|[αά]κ\w*)\b", "φιδάκι"),
    (r"\b(?:claude|cloud|κλ[οό]+[υύ]?ν?[ντδ]+|κλ[ωώ]ν?[ντδ]+) (?:code|κ[οό]+[υύ]?ν?[ντδ]+|κ[ωώ]ν?[ντδ]+)\b", "Claude Code"),
    (r"\b(?:κλ[οό]+[υύ]?ν?[ντδ]+|κλ[ωώ]ν?[ντδ]+|cloud(?= (?:τι|να|πως|πώς|app)\b))(?![\w])", "Claude"),
    (r"\b(?:vs|v s|β[ιί] ?[εέ]ς|βι[εέ]ς|μπ[ιί] ?[εέ]ς) ?(?:cone|code|con|κ[οό]+[υύ]?ν?[ντδ]+|κ[ωώ]ν?[ντδ]+)\b", "VS Code"),
    (r"\bφρ[οό]ντ ?[εέ]ντ?\b", "frontend"), (r"\bντιζ[αά][ιϊ]ν\b", "design"), (r"\bσημε[ιί]ο ?ματ[αά]ρι[οό]\b", "σημειωματάριο"),
    (r"\bspot ?(?:file|fine|fire|if ?i|ify|fight)\b", "Spotify"), (r"\bπλ[εέ]ι?[ιϊ]? ?λ[ιί]στ\w*|\bplay list\b", "playlist"), (r"\bτραγ(?:ώδ[οιί]\w*|ούδιο)\b", "τραγούδι"), (r"\b(?:π[αά]τησε|α[υύ]ξησε) την [εέ]ντε[υύ]ξη\b", "αύξησε την ένταση"),
    (r"^(?:βάλε (?:ένα )?)?παίξ(?= )", "παίξε"), (r"^σταματ[άα] το\b", "σταμάτα το"), (r"\b(?:σπ[οό]τ[ιί]?φ[αά][ιϊ]|σποτιφα[ιϊ]|spotifi|spotifai)\b", "Spotify"), (r"\b(?:τζ[ιί]?|γκ|τζι )μ[εέ][ιϊ]?λ\b", "Gmail"), (r"\bγιουτ[ιο]?[υύ]+μπ\b", "YouTube"), (r"\bκρ[οό]+[υύ]?μ\b", "Chrome"))]
VERBS = ("ελαχιστοποιησε μεγιστοποιησε μικρυνε κρυψε φερε ανανεωσε επιλεξε κλειδωσε πηγαινε σταματα ανοιξε κλεισε γραψε παιξε βαλε φτιαξε δημιουργησε χαμηλωσε δυναμωσε κατεβασε ανεβασε δειξε πατησε ρωτα στειλε τρεξε ψαξε συνεχισε διαβασε αλλαξε μετακινησε").split()


def heard(text: str) -> str:
    """What the microphone heard, with known names written right and a first word that only sounds like a verb turned into it."""
    text = re.sub("[«»“”]", "", text).strip()  # the model puts quotes around what is to be written
    for rule, name in BY_EAR:
        text = rule.sub(name, text)
    rest = re.sub(r"(?:^|(?<=[.!;]))\s*(?:(?:Σας |Σε )?Ευχαριστώ(?: πολύ)?|Υπότιτλοι[^.]*|Μουσική)[.!]", "", text, flags=re.I).strip()
    text = rest if re.search(r"\w{3}", rest) else text  # the speech model writes these into silence
    w_ = s.plain(text).split()
    if len(w_) < 2 or w_[0].strip(".,!;") in VERBS or REQUEST.search(" ".join(w_)) or meaning(text)[0] != "ask":
        return text
    n, ratio, verb = max(((n, difflib.SequenceMatcher(None, "".join(w_[:n]), v).ratio(), v) for n in (1, 2) for v in VERBS), key=lambda x: x[1])
    better = " ".join([verb, *text.split()[n:]])
    return better if ratio >= 0.72 and len(w_) > n and meaning(better)[0] != "ask" else text


BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi")


def browse(url: str, name: str = "") -> None:
    """A site that is open already comes to the front. Otherwise a new tab in the browser the person used last, never a second browser."""
    if not url.startswith("http"):
        if h := next((x for b in BROWSERS for x in s.windows() if s.exe(x) == b), 0):
            return s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
        url = "https://www.google.com"
    if "netflix.com" in url and not name and edge_pin("netflix"):  # the Netflix on the taskbar is a page that Edge keeps, signed in there
        name = "msedge"
    elif "netflix.com" not in url and __import__("tabs").go(url, name):
        return
    there = list(dict.fromkeys(s.exe(h) for h in s.windows() if s.exe(h) in BROWSERS))  # the one in front comes first
    for b in [name] if name else there or ["chrome"]:
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                exe = winreg.QueryValue(root, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{b}.exe").strip('"')
            except OSError:
                continue
            if Path(exe).is_file():
                subprocess.Popen([exe, "--app=" + url if "netflix.com" in url and name == "msedge" else url])
                return
    os.startfile(url)


SEEN = re.compile(r"(?:ναι|yes|ναι ?,? ?(?:το )?(?:εχω δει|ειδα)|(?:το |την )?(?:εχω (?:ξανα)?δει|ειδα|ξερω)(?: (?:αυτο|αυτη|ηδη))?|αλλο|κατι αλλο|βρεσ (?:μου )?(?:κατι )?αλλο|another(?: one)?|seen it)$")
NEW = re.compile(r"(?:οχι|no|nope|(?:οχι ?,? ?)?δεν (?:το |την )?(?:εχω (?:ξανα)?δει|ειδα|ξερω)|(?:οχι ?,? ?)?(?:βαλ\w* ?(?:το|την)|παιξε ?(?:το|την)|ξεκινα ?(?:το|την)?|play it|start it))$")


def beside(want: str, old: list[int], seconds: float = 12) -> int:
    """A window that just opened goes to the monitor where the person talks to ClaudeDive, next to the Claude window when there is room."""
    end = time.time() + seconds
    while time.time() < end:
        h = next((x for x in s.windows() if x not in old and s.exe(x) == "msedge" and want in s.plain(s.title(x))), 0)
        c = next((x for x in s.windows() if s.exe(x) == "claude" and not s.u.IsIconic(ctypes.c_void_p(x))), 0)
        if h and c:
            at = monitors.areas()
            x0, y0, x1, y1 = at[monitors.on(c, at)]
            right = s.rect(c)[0] + s.rect(c)[2] - 8
            x = right if x1 - right > 700 else x0 + 60
            s.u.ShowWindow(ctypes.c_void_p(h), 9)
            for _ in range(2):  # a monitor with another scale changes the size after the first move
                s.u.SetWindowPos(ctypes.c_void_p(h), None, x, y0, x1 - x + 8, y1 - y0, 0x40)
                time.sleep(.25)
            try:
                s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
            except s.Stop:
                pass
            return h
        time.sleep(.3)
    return 0


def already(name: str, spotify: bool = False) -> str:
    """The song or video is open already: it goes on where it is, nothing is searched again. "" when it is not."""
    if not re.search(r"\w{3}", name):
        return ""
    import tabs
    for app, state, *_, title in watch.player("list", who="spotify" if spotify else watch.ALL + "|spotify"):
        if tabs.same(name, title):  # Windows knows this player: its window is not needed
            if state != "Playing":
                watch.player("play", who=re.escape(app))
            return title.strip(" -")
    if spotify or not (h := tabs.video(name)):
        return ""
    title = re.sub(r"^\(\d+\) | - YouTube.*$", "", s.title(h))
    playing_ = lambda: any(p[1] == "Playing" and tabs.same(name, p[-1]) for p in watch.player("list"))
    s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
    if not playing_():
        time.sleep(.6)  # a tab that slept loads again and may start by itself
        if not playing_():
            tabs.focus_page(h)  # the tab strip has the keyboard after a tab was chosen
            s.run(h, [{"keys": "k"}], 3, False, False)
    return title


def video(name: str) -> str:
    """Opens the YouTube results in the browser and presses the first real video."""
    if title := already(name):
        return title
    browse(SEARCH["youtube"] + quote(name))
    end, h, want = time.time() + 20, 0, s.plain(name).split()[0]
    time.sleep(1.5)
    while time.time() < end:
        fits = [x for x in s.windows() if s.exe(x) in BROWSERS and want in s.plain(s.title(x)) and "youtube" in s.plain(s.title(x)) and not s.u.IsIconic(ctypes.c_void_p(x))]
        top = s.u.GetForegroundWindow()  # there may be an older page with the same search: the new one is in front
        h = top if top in fits else fits[0] if fits and time.time() > end - 14 else 0
        try:
            cs = s.controls(h) if h else []
        except s.Stop:
            cs = []
        x0, y0, w0, h0 = s.rect(h) if h else (0, 0, 0, 0)
        links = [c for c in cs if c["type"] == "Hyperlink"]
        hits = [c for c, after in zip(links, [*links[1:], {"name": ""}]) if c["rect"][2] > 120 and 150 < c["rect"][1] < h0 - 40
                and (re.match("μεταβαση στο καναλι|go to channel", s.plain(after["name"])) or re.search(r"\d+ (?:δευτερολεπτ|λεπτ|ωρ|second|minute|hour)", s.plain(c["name"]))) and "shorts" not in s.plain(c["name"])]
        if hits:
            c = min(hits, key=lambda c: (c["rect"][1] // 40, c["rect"][0]))
            title = re.sub(r"\s*\d+ (?:ώρ|λεπτ|δευτερ|hour|minute|second).*$", "", c["name"])
            x, y, w_, hh = c["rect"]
            s.run(h, [{"click": [x + min(40, w_ // 2), y + hh // 2], "say": say("Παίζω: ", "Playing: ") + title[:24]}], 2, False, False)
            return title
        time.sleep(.4)
    raise s.Stop(say("Άνοιξα τα αποτελέσματα, πες μου ποιο", "The results are open, tell me which"))


def edge_pin(site: str) -> bool:
    """Is this page pinned on the taskbar through Edge?"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Taskband") as k:
            return site.encode("utf-16-le") in winreg.QueryValueEx(k, "Favorites")[0].lower()
    except OSError:
        return False


def trace(what: str, picture: bool = False) -> None:
    """Only while the person tests it (a file "test" in the state folder): what was heard and a picture of the screen, kept on this computer."""
    if not (s.STATE / "test").exists():
        return
    d = s.STATE / "trace"
    d.mkdir(exist_ok=True)
    at = time.strftime("%H-%M-%S")
    with (d / "trace.txt").open("a", encoding="utf-8") as f:
        f.write(f"{at} {what}\n")
    if picture and len(list(d.glob("*.jpg"))) < 80:
        try:
            ImageGrab.grab(all_screens=True).convert("RGB").resize((1600, 500)).save(d / f"{at}.jpg", quality=70)
        except OSError:
            pass


def playing() -> bool | None:
    """Spotify shows the song in its title while it plays. None: Spotify is not open."""
    names = [s.title(h) for h in s.windows() if s.exe(h) == "spotify"]
    return any(" - " in n for n in names) if names else None


def extra(raw: str) -> tuple[str, str] | None:
    """A site, a search, a game, a chat with Claude, a key, or an app and then something in it."""
    t = s.plain(raw).rstrip(" .!;,·")
    if re.match(r"(?:(?:καν|βαλ|γυρν\w*|γυρισ\w*|φτιαξ\w*|επαναφερε)['’ ]*(?:ε |α )?(?:το|τα|τη|την)? ?)?(?:παλι |ξανα |πισω )*(?:οπωσ|ετσι οπωσ) (?:ηταν(?: πριν)?|πριν)(?: ηταν)?$|(?:undo|put it back|as it was)$", t):
        return "revert", raw
    if re.match(r"(?:γυρν\w*|γυρισ\w*|επαναφερε|φερ\w*|αναιρεσ\w*|παρ\w*|ακυρωσ\w*|undo|put)['’ ]*(?:μου )?(?:τα )?(?:ολα|everything|it all|all)(?: (?:αυτα|οσα εκανεσ))?(?: (?:πισω|οπωσ ηταν|back))?$|(?:ξεκανε|σβησε) (?:ολα )?(?:οσα|οτι|ο,τι) εκανεσ$|undo (?:the )?(?:whole|last) (?:job|thing)$", t):
        return "unwind", raw
    if monitors.parse(t):
        return "screens", t
    if m := next((k for r, k in TABS if re.match(r, t)), ""):
        return "tab", m
    if re.match(r"(?:τι ωρα (?:ειναι|εχουμε|πηγε)|πεσ μου την ωρα|what time is it|τι (?:μερα|ημερομηνια) (?:ειναι|εχουμε)(?: σημερα)?)$", t):
        return "clock", t
    if m := re.match(r"(?:βαλε|ξυπνα με|ειδοποιησε με|θυμισε μου|set)\b(.*?)\b(?:σε|για|in|for) (\d{1,3}|ενα|δυο|τρια|πεντε|δεκα|δεκαπεντε|εικοσι|τριαντα|μιση|μια) ?(λεπτ\w+|δευτερολεπτ\w+|ωρ\w+|minutes?|seconds?|hours?)(.*)$", t):
        return "timer", "|".join((m[2], m[3], re.sub(r"ξυπνητηρι|χρονομετρο|υπενθυμιση|timer|alarm|\b(?:ενα|μια|να|οτι)\b", "", m[1] + m[4]).strip()))
    if re.match(r"(?:κλεισε|σβησε|τερματισε|shut ?down)(?: (?:το|τον|the))? (?:υπολογιστη|laptop|λαπτοπ|pc|computer)$|shut ?down$", t):
        return "off", "off"
    if re.match(r"(?:κανε )?(?:επανεκκινηση|restart|reboot)(?: (?:το|τον|στον|του|the))?(?: (?:υπολογιστη|laptop|pc|computer))?$", t):
        return "off", "restart"
    if not laptop.parse(t) and not windows.parse(t) and not PAUSE.match(t) and (m := monitors.window(t, lambda n: next((a["Name"] for a in desk.find_app(app(n))), ""))):
        return "window", f"{m[0]} {m[1]}"
    if gone := shut(t):
        return "closed", gone
    if SEND.match(t.replace("'", " ").replace("’", " ").replace("  ", " ")):
        return "send", raw
    if len(t.split()) < 10 and PAUSE.match(t) and " και " not in t:
        return "pause", raw
    if len(t.split()) < 8 and RESUME.match(t) and " και " not in t:
        return "resume", raw
    if re.match(r"(?:ανοιξε|open)(?: (?:μου|το|τον|the|my))* (?:browser|μπραουζερ|φυλλομετρητη|internet|ιντερνετ)$", t):
        return "web", "browser"
    if m := re.match(r"(.+?) (?:στο|στον|με|απο|με το|απο το|in|on) (?:το )?(chrome|edge|firefox|brave)(?: browser)?$", t):
        if (inner := extra(raw[:m.end(1)])) and inner[0] == "web":
            return "web", inner[1] + " " + m[2].replace("edge", "msedge")
    if m := re.match(r"(?:ανοιξε|παμε|μπεσ|πηγαινε|open|go to)(?: μου)?(?: (?:το|στο|τα|στα|the|to))?(?: site (?:του )?)? (.+)$", t):
        if m[1] in SITES:
            return "web", SITES[m[1]]
    if re.match(r"(?:ανοιξε|φτιαξε|open)(?: (?:μου|ενα|το|a|an?other|the))*(?: (?:νεο|νεα|καινουργιο|καινουριο|αλλο|neo|new))(?: (?:παραθυρο|window))?(?: (?:του|of))? (?:vs ?code|visual studio code)$", t):
        return "newcode", ""
    if m := re.match(r"(?:ψαξε|αναζητησε|search)(?: μου)?(?: (?:στο|on) (google maps|google|youtube|netflix|νετφλιξ|tiktok|internet|ιντερνετ|maps))(?: (?:για|for))? (.+)$", t):
        return "web", SEARCH.get(m[1].replace("νετφλιξ", "netflix"), "https://www.google.com/search?q=") + quote(raw[m.start(2):m.end(2)])
    if re.match(r"(?:ανοιξε|παιξε|βαλε|παιξουμε|open|play)\b", t) and len(t.split()) < 8 and not re.search(r"τραγουδι|song|μουσικη", t):
        if g := next((b for a, b in GAMES.items() if re.search(rf"\b(?:{a})\b", t)), None):
            return "web", "https://www.google.com/" + g
    if m := re.match(r"(?:πατα|πατησε|press)(?: (?:το|the))?(?: (?:πληκτρο|key))? (enter|tab|esc|escape|space|delete|backspace|f\d{1,2}|(?:ctrl|alt|shift)(?: ?\+ ?\w+)+)$", t):
        return "key", m[1].replace(" ", "").replace("escape", "esc")
    if m := re.match(r"(γραψε|πεσ|ρωτα|ρωτησε|στειλε|write|tell|ask|send)(?: (?:μηνυμα|message))?(?: (?:στο|στον|το|τον|to))? (?:claude|κλοντ|κλωντ)(?: app)?(?! ?(?:code|κωντ|κοουντ|κοντ))[\s:,]+(.+)$", t):
        return "chat", ("draft " if m[1] in ("γραψε", "write") else "send ") + raw[m.start(2):]
    if m := re.match(r"(?:ανοιξε|open)(?: (?:μου|το|τη|την|τον|the))* (.{2,30}?)(?: και|,| and)(?: μετα)? (.+)$", t):
        name, rest = m[1], raw[m.start(2):]
        if re.search(r"spotify|σποτιφα", name) and re.match(r"(παιξε|βαλε|play)", m[2]):
            return None  # the song rule knows this
        if re.fullmatch(r"claude(?: app)?|κλοντ", name) and (g := re.match(r"(γραψε|πεσ|ρωτα|στειλε|write|ask|send)(?: (?:του|μου|it))? (.+)$", m[2])):
            return "chat", ("draft " if g[1] in ("γραψε", "write") else "send ") + rest[g.start(2):]
        if re.fullmatch(r"vs ?code|visual studio code", name) or re.fullmatch(coder.NAME, name):
            if c := coder.parse(rest):
                return "code", rest
            if g := re.match(r"(?:γραψε|write|type) (.+)$", m[2]):
                return "code", "γράψε στο VS Code " + rest[g.start(1):]
        if re.fullmatch(r"cmd|τερματικο|terminal|powershell", name) and (g := re.match(r"(?:γραψε|τρεξε|write|run|type)(?: (?:την )?εντολη)? (.+)$", m[2])):
            return "code", "τρέξε στο cmd " + rest[g.start(1):]
        if name not in SITES and desk.find_app(app(name)):
            return "then", f"{app(name)}\n{rest}"
    return None


KEYS = {"undo": "ctrl+z", "copy": "ctrl+c", "paste": "ctrl+v", "save": "ctrl+s", "back": "alt+left"}


def called(text: str) -> bool:
    """The name stands among the first three words, also when the microphone wrote it wrong."""
    for x in re.findall(r"\w+", s.plain(text))[:3]:
        if re.fullmatch(r"claude?\w{0,2}|cloud\w?|clod\w?|κλ(?:ο|ω|ου|οου|αου|αο|ογ)ν?(?:τ|δ|ντ|θ)\w{0,2}", x) or len(x) > 4 and max(difflib.SequenceMatcher(None, x, n).ratio() for n in ("claude", "κλοουντ", "κλαουντ")) > .8:
            return True
    return False


SPOKEN = lang.spoken(s.plain) if lang.OTHER else {}


def meaning(text: str) -> tuple[str, str]:
    """An order for the computer first. What is left may be talk: a friend, a place, a look, help with a choice."""
    kind, rest = order(text)
    if (kind == "ask" or kind == "windows" and re.search(r"αναβαθμισ|upgrade", s.plain(text))) and (how := __import__("pal").parse(text)):
        return "pal", how + "\n" + text
    return kind, rest


# what people add to an order when they write quickly, in the languages of the program: it says nothing about what to do
FILLER = re.compile(r"(?<![\w'’-])(?:p\.?x\.?|π\.?χ\.?|πχ|k?lp|κλπ|κτλ|ktl|btw|by the way|pl[sz]+|pl(?:ea)?z|please|parakal[owv]|παρακαλω|σε παρακαλω|se parakal[owv]|asap|th?x|thanks?|thank you|ty|lol|re|ρε|dld|δλδ|δηλαδη|"
                    r"bitte|danke|mal|bzw|z\.? ?b\.?|stp|svp|s'il (?:te|vous) pla[iî]t|merci|por ?favor|porfa|xfa|gracias|per favore|x favore|pf|grazie|pfv|pff|obg|obrigad[oa])(?![\w'’-])[.,!]*", re.I)
ABROAD = {a: b for b, all_ in {"open": "öffne offne ouvre ouvrir abre abra apri", "close": "schließe schliesse ferme cierra chiudi feche fecha", "play": "spiele spiel joue pon reproduce metti suona toca toque", "stop": "stopp arrête arrete para pare ferma"}.items() for a in all_.split()}
WRITES = re.compile(r"(?:γραψ\w*|grap[s]\w*|type|write|πληκτρολογησε|schreib\w*|écri\w*|ecri\w*|escrib\w*|escrev\w*|scriv\w*|/)")


def short(text: str) -> str:
    """'btw anoikse px to spotify pls' -> 'anoikse to spotify'. What is to be written stays as it is."""
    if WRITES.match(s.plain(text).strip()) or text.startswith("/"):
        return text
    t = re.sub(r"\s+", " ", FILLER.sub(" ", text)).strip(" ,.")
    t = re.sub(r"^(?:can|could) (?:you|u) |^(?:μπορεις|μπορείς|mporeis|boreis) (?:να|na) (?:μου |mou )?", "", t, flags=re.I)
    w_ = t.split(" ")
    if lang.OTHER and w_[0].lower() in ABROAD:
        t = " ".join([ABROAD[w_[0].lower()], *(w_[2:] if len(w_) > 2 and w_[1].lower() in ("o", "a", "le", "la", "el", "il", "lo", "das", "den", "die", "der", "los", "las", "les") else w_[1:])])
    t = re.sub(r"^(anoi\w+|kleise|vale|ανοι\w+|κλει\w+|open|close) (?:k|κ) ", r"\1 ", t, flags=re.I)
    return re.sub(r"^(ανοίξ|ανοιξ|κλείσ|κλεισ|βάλ|βαλ|παίξ|παιξ)εις\b", r"\1ε", t) or text


def order(text: str) -> tuple[str, str]:
    """('click', 'Αποθήκευση') for a simple command, ('ask', text) for everything that needs thinking."""
    text = mend.mend(text, lambda t: known(t)[0] not in ("ask", "then", "song"))
    kind, rest = known(text)
    if kind in ("ask", "open", "song", "click", "show", "circle") and (less := short(text)) != text:
        other = known(less)
        if other[0] != "ask":
            return other
    return kind, rest


def known(text: str) -> tuple[str, str]:
    """What the rules make of exactly these words."""
    if how := __import__("commands").parse(text):
        return "command", "\n".join(how)
    if text.lstrip().startswith("/") and (how := __import__("skills").parse(text)):
        return "skills", "\n".join(how)
    text = greek(text)
    if lang.OTHER:
        text = SPOKEN.get(s.plain(text).strip(" .!?"), text)
    if re.fullmatch(r"(?:βαλε|κανε|πατα|vale|kane|do|put)? ?(?:το |τη |την |to |the )?(?:pause|stop|παυση)(?: (?:στο|στη|στην|το|τη|την|on|in|sto|stin|the) (?:spotify|σποτιφαι|σποτιφαϊ|youtube|μουσικη|music|mousiki|τραγουδι|song|βιντεο|video))", s.plain(text).strip(" .!?")):
        return "pause", text  # two languages in one sentence, and never a song named "pause"
    if how := lang.parse(s.plain(text)):
        return "lang", how
    if (how := __import__("doctor").parse(s.plain(text))) is not None:
        return "doctor", how
    if how := __import__("brain").engine(s.plain(text)):
        return "engine", how
    if how := __import__("artifacts").parse(text):
        return "artifact", "\n".join(how)
    if how := __import__("extras").parse(text):
        return "extras", how
    if how := __import__("vault").parse(text):
        return "vault", how
    if (how := __import__("skills").parse(text)) and not __import__("jobs").parse(text) and not coder.parse(text):
        return "skills", "\n".join(how)
    if how := __import__("board").parse(text):
        return "board", "|".join(how)
    if how := __import__("board").rule(text):
        return "claps", "|".join(how)
    if how := __import__("booth").parse(text):
        return ("ask", text) if how == "see" else ("booth", how)
    if how := __import__("cuts").parse(text):
        return "cuts", how
    if how := __import__("play").parse(text):
        return "game", how
    if how := __import__("capture").parse(s.plain(text)):
        return "capture", how
    if how := __import__("jobs").parse(text):
        return "jobs", "|".join(how)
    if how := __import__("dev").parse(text):
        return "dev", "|".join(how)
    if coder.parse(text):
        return "code", text
    t = re.sub(r"^(claude|κλοντ|κλωντ|κλωδ|κλοουντ|ρε|λοιπον|οκ|ok|ωραια|τωρα)[\s,.!]+", "", s.plain(text))
    raw = text[len(text) - len(t):]
    if how := __import__("daily").parse(raw):
        return "daily", "|".join(how)
    if how := __import__("today").parse(text):
        return "today", "|".join(how)
    if how := __import__("slides").parse(t):
        return "slides", how
    if windows.made(t):
        return "windows", t
    if how := __import__("maker").parse(t):
        return "make", how[0] + "|" + raw
    if how := __import__("digits").parse(t):
        return "digits", how
    if how := __import__("eyes").parse(t):
        return "eyes", how + "|" + text
    if scene.ASKS.search(t) and len(t.split()) < 16 and re.search(r"σειρα|ταινια|επεισοδι|netflix|σκηνη|movie|episode|scene|ηρωα", t):
        return "explain", text
    if how := __import__("playlist").parse(t):
        return "playlist", "|".join(how)
    if how := watch.parse(t):
        return "watch", how
    if __import__("links").AGAIN.search(t):
        return "links", "again"
    if __import__("links").parse(t):
        return "links", text
    if m := re.match(r"(?:εχει|υπαρχει|exei) (πολυ |πολλη |poli )?(φασαρια|κοσμο|θορυβο|ησυχια|fasaria|kosmo|isixia)\b|(ακου(?:σε)? μονο εμενα)\b", t):
        return "crowd", "off" if m[2] in ("ησυχια", "isixia") else "on"
    if m := re.match(r"(?:ανοιξε (?:το )?(?:youtube|γιουτουμπ) και )?(?:παιξε|βαλε|ξεκινα|ξεκινησε|play|put on|start)(?: μου)?(?: (?:το|ενα|a|the))?(?: (?:βιντεο|video))?(?: (?:με|του|τησ|απο|of))? (.+?) (?:στο|απο το|on) (?:youtube|γιουτουμπ)$", t.rstrip(" .!;")):
        if not re.match(r"(?:πρωτο|δευτερο|τριτο|βιντεο|video)\b", m[1]):
            return "video", re.sub(r"\s+(?:που (?:[εέ]χω|ε[ιί]ναι)|(?:that )?i have)(?: [ηή]δη| already)?(?: ανοιχτ\w+| open)", "", raw[m.start(1):m.end(1)], flags=re.I)
    if (how := __import__("lookout").parse(raw))[0]:
        return "wait", "|".join(how)
    if (how := __import__("teach").parse(t))[0]:
        return "teach", "|".join(how)
    if how := __import__("phone").parse(t):
        return "phone", how
    if how := __import__("stage").parse(t):
        return "stage", how
    if tone.where(t):
        return "tone", t
    if __import__("pet").parse(t):
        return "pet", t
    if tone.parse(t) is not None:
        return "tone", t
    if how := spot.parse_track(t):
        return how, t
    if (how := __import__("pc").parse(raw)) and how[0] == "level" and how[1][-1].isdigit():
        return "command", f"computer\n{raw}"
    if spot.parse_other(t) or spot.parse(t) or spot.parse_plain(t):
        return "sound", t
    if more := extra(raw):
        return more
    if how := __import__("tv").parse(raw):
        return "command", f"tv\n{how}"
    if __import__("pc").parse(raw):
        return "command", f"computer\n{raw}"
    if job := __import__("away").parse(raw):
        return "command", f"server\n{job}"
    if job := __import__("hidden").parse(raw):
        return "command", f"hidden\n{job}"
    if job := __import__("trip").parse(raw):
        return "command", f"trip\n{job}"
    if job := __import__("crew").parse(raw):
        return "command", f"team\n{job}"
    if laptop.parse(t):
        return "laptop", t
    if windows.parse(t):
        return "windows", t
    if files.parse(raw):
        return "files", raw
    for kind, rule in RULES:
        if m := rule.search(t):
            rest = raw[m.start(1):m.end(1)] if m.groups() and m.group(1) and kind in (
                "song", "show", "circle", "click", "type", "open", "remember") else raw
            into = re.search(r"(^| )(στο|στη|στην|στον|στα|στισ|στουσ|σε|in|into|to) ", s.plain(rest))
            if kind == "song" and re.search(r"(αριστερα|δεξια|μπροστα|left|right)\W*$", s.plain(rest)):
                return "ask", text  # a place for a window
            if kind == "song" and re.search(r"βιντεο|video|youtube|γιουτουμπ|ταινια|επεισοδι|σειρα|movie|episode|trailer|τρειλερ|netflix|tik ?tok", s.plain(rest)):
                return "ask", text  # something to watch, not for Spotify
            if kind == "song" and into and re.match(r"(βαλε|put)", t) and "τραγουδι" not in t and "spotify" not in t:
                return "ask", text  # "put X in Y" is not music
            if kind == "song" and re.match(r"παιξε|play", t) and re.search(r"^(την?|τον|στο|στη|στην|εσυ|για|μαζι|εναντιον|the|your)\b|\b(κινηση\w*|σειρα|παρτιδα|γυρο|ξανα|παλι|ακομα|move|turn|again)\b", s.plain(rest)):
                return "ask", text  # a move in a game, not a title
            if kind == "type" and re.match(r"(εναν? |μια |μου )*(κωδικα|script|e-?mail|mail|ημειλ|μηνυμα|γραμμα|ποιημα|ιστορια|κειμενο|αρθρο|λιστα|προγραμμα που|συναρτηση που|prompt|εντολη)\b", s.plain(rest)):
                return "ask", text  # code to think of, not words to type
            if kind == "type" and into and (into.start() == 0 or re.search(r"[:,] | μετα ", s.plain(rest))):
                return "ask", text  # says where to write, or what comes after it
            if kind in ("show", "circle", "click", "open") and (len(rest.split()) > 5 or " και " in s.plain(rest)):
                return "ask", text  # more than one thing: needs thinking
            return kind, rest.strip(" .!;,·") if kind != "type" else rest.strip().removesuffix(".")
    return "ask", text


CARD = re.compile(r"καρτα\w*|απαντηση\w*|\bcard|answer")
LETTERS = re.compile(r"γραμματα|κειμενο|letters|text")


def look(t: str, fresh: bool) -> dict:
    """'κάνε την κάρτα πράσινη', 'κόκκινα γράμματα', 'πιο μεγάλα' -> the new look of the answer card. Without the word card only
    when a card is, or just was, on the screen, and only when the sentence says nothing else."""
    t = s.plain(t)
    if not re.match(r"(?:μπορεισ να |can you |please )?(κανε|βαλε|βαψε|αλλαξε|θελω|πιο|make|change|turn|μεγαλωσε|μικρυνε|\w+ (γραμματα|φοντο))", t):
        return {}
    rest = re.sub(r"\b(μπορεισ|να|can|you|please|κανε|κανετο|βαλε|βαψε|αλλαξε|θελω|το|τα|τη|την|του|τησ|τουσ|μου|σε|σου|and|πιο|πολυ|λιγο|χρωμα|φοντο|κι|και|αλλο|"
                  r"make|change|turn|it|the|a|of|to|in|color|colour|background|bigger|smaller|μεγαλ\w*|μικρ\w*)\b", " ", t)
    rest = LETTERS.sub(" ", CARD.sub(" ", rest))
    more = [w_ for w_ in re.findall(r"\w+", rest) if not card.color(w_)]
    if more or not fresh and not CARD.search(t):
        return {}
    new = {}
    if c := card.color(t):
        new["words" if LETTERS.search(t) and "φοντο" not in t and "background" not in t else "color"] = c
    if m := re.search(r"μεγαλ|bigger|μικρ|smaller", t):
        new["size"] = 1.35 if m[0] in ("μεγαλ", "bigger") else 1 / 1.35
    return new


def shut(t: str) -> str:
    """'κλείσε το Spotify' while it has no window: the name of the app, so nobody looks for something to press."""
    m = re.match(r"(?:κλεισε|τερματισε|κλεισ' το|close|quit|exit|kleise)(?: μου)?(?: (?:το|τη|την|τον|the|to))?(?: (?:εφαρμογη|προγραμμα|app))? ([\w .+-]{2,30})$", t)
    if not m or re.search(r"παραθυρ|πορτα|φωσ|φωτα|καρτελα|μικροφων|καμερα|οθον|υπολογιστ|σκηνη|μουσικ|ηχο|κινητο|window|tab|door|light", m[1]):
        return ""
    want = s.plain(app(m[1].strip()))
    for a in desk.fitting(want)[:3]:
        n = s.plain(a["Name"])
        if n == want or n.startswith(want + " ") or f" {want}" in f" {n}" and len(want) > 3:
            return a["Name"]
    return ""


def running(name: str) -> bool:
    """A program of that name works without a window, next to the clock for example."""
    want = re.sub(r"\W", "", s.plain(name))[:12]
    r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace", creationflags=QUIET, timeout=10)
    return any(re.sub(r"\W", "", s.plain(x.split('","')[0].strip('"').rsplit(".", 1)[0])).startswith(want) for x in r.stdout.splitlines() if x)


def app(name: str) -> str:
    return next((b for a, b in APPS.items() if a in s.plain(name)), name)


def control(h: int, spoken: str) -> tuple[list[int], dict]:
    """The control whose name is closest to the spoken words."""
    want = {re.sub(r"^(?:(?:το|τη|την|στο|the) )*(?:κουμπι|πληκτρο|εικονιδιο|button)(?: (?:του|της|για|με|που λεει))* (?=.)", "", s.plain(spoken))}
    want |= {a for a, b in SAME.items() if b in want} | {b for a, b in SAME.items() if a in want}
    best, items = [], s.controls(h)
    for c in items:
        n = s.plain(c["name"])
        if not n or c["type"] not in s.CLICKABLE | {"ListItem", "TreeItem", "DataItem"}:
            continue
        score = max(1.0 if w == n else 0.86 if len(w) > 3 and n.startswith(w) else 0.8 if len(w) > 3 and w in n
                    else difflib.SequenceMatcher(None, w, n).ratio() for w in want)
        if re.findall(r"\d+", n) != re.findall(r"\d+", s.plain(spoken)) and re.search(r"\d", spoken):
            continue  # "order 5" is not "order 45"
        best.append((score, c["type"] in s.CLICKABLE, c))
    best.sort(key=lambda b: b[:2], reverse=True)
    if not best or best[0][0] < 0.68:
        raise s.Stop(say(f"Δεν βρίσκω «{spoken}»", f"No '{spoken}' here"))
    c = best[0][2]
    if (why := s.risky(h, c, items)) and s.HARD.search(s.read(why)):
        x, y, _, _ = s.rect(h)
        s.draw([{"kind": "circle", "at": [c["rect"][0] + x, c["rect"][1] + y, *c["rect"][2:]],
                 "text": say("Αυτό πάτα το εσύ, αν το θέλεις", "Press this yourself, if you want it")}], 6)
        raise s.Stop(say(f"Το «{c['name'][:18]}» πάτα το εσύ", f"Press '{c['name'][:18]}' yourself"))
    if c["password"]:
        raise s.Stop(say("Τους κωδικούς τους γράφεις εσύ", "You type passwords"))
    x, y, w_, h_ = c["rect"]
    return [x + w_ // 2, y + h_ // 2], c


def song(name: str, spotify: bool = False) -> str:
    if title := already(re.sub(r"\s+(?:στο|on|in)\s+(?:spotify|σποτιφά[ιη])\W*$", "", name, flags=re.I), spotify):
        return title
    small = bool((h := spot.window()) and s.u.IsIconic(ctypes.c_void_p(h)))
    desk.open_app("spotify:search:" + name)
    end, h = time.time() + 30, None  # Spotify needs about 2 s to list its buttons
    time.sleep(1.5)
    want, before = s.plain(name).split()[0], None
    while time.time() < end:
        hs = [h for h in s.windows() if s.exe(h) == "spotify"]
        if hs:
            h = hs[0]
            try:
                cs = s.controls(h)
            except s.Stop:  # the page changed while it was read
                time.sleep(0.3)
                continue
            # the results of this search, not the page that was there before
            page = any(c["type"] in ("Document", "Group") and want in s.plain(c["name"]) and re.search("αναζητηση|search", s.plain(c["name"])) for c in cs)
            plays = [c for c in cs if c["type"] == "Button" and c["rect"][0] > 110 and c["rect"][1] > 100
                     and re.match(r"(αναπαραγωγη|play)\b", s.plain(c["name"])) and c["rect"][1] < s.rect(h)[3] - 110]
            titles = [c for c in cs if c["type"] == "Hyperlink" and c["rect"][1] > 100 and c["rect"][0] > 110]
            if page and plays and titles:
                first = min(plays, key=lambda c: c["rect"][1])
                if first["rect"] != before:  # still moving while it loads
                    before = first["rect"]
                    continue
                near = min(titles, key=lambda c: abs(c["rect"][1] - first["rect"][1]))
                x, y, ww, hh = first["rect"]
                s.run(h, [{"click": [x + ww - min(30, ww // 2) if ww < 80 else x + 30, y + hh // 2],
                           "say": say("Παίζω: ", "Playing: ") + near["name"][:24]}], 2, False, False)
                if small:  # it was minimised: it goes back there
                    time.sleep(.5)
                    s.u.ShowWindow(ctypes.c_void_p(h), 7)
                return near["name"]
        time.sleep(0.4)
    raise s.Stop(say("Δεν βρήκα το τραγούδι", "Song not found"))


# ---------- what the person reads when something goes wrong ----------
PLAIN = [(re.compile(a), b) for a, b in (
    (r"matches \d+ controls", ("Βλέπω δύο ίδια κουμπιά, πες μου ποιο", "Two buttons have this name, tell me which")),
    (r"no control called '([^']{1,24})", ("Δεν βρίσκω το «{}» εδώ", "I do not see “{}” here")),
    (r"could not read|UI Automation", ("Η σελίδα άλλαζε, πες το ξανά", "The page was changing, say it again")),
    (r"person took over|person is using", ("Δικό σου, σταμάτησα", "Yours, I stopped")),
    (r"another app came|another window covers|let the app come", ("Ένα άλλο παράθυρο μπήκε μπροστά", "Another window is in front")),
    (r"blocked the input", ("Τα Windows δεν με αφήνουν εδώ", "Windows does not let me in here")),
    (r"password", ("Τον κωδικό τον γράφεις εσύ", "You type the password")),
    (r"can be looked at but not used", ("Εδώ μόνο κοιτάω, δεν πατάω", "Here I only look")),
    (r"is disabled", ("Αυτό το κουμπί είναι ανενεργό", "That button is off")), (r"minimised", ("Το παράθυρο είναι κρυμμένο", "The window is hidden")),
    (r"did not appear", ("Δεν εμφανίστηκε, άργησε πολύ", "It did not appear")), (r"has no app", ("Δεν βρήκα αυτό το πρόγραμμα", "I did not find that app")),
    (r"did not answer|too many looks", ("Δεν τα κατάφερα, πες το αλλιώς", "I could not do it, say it another way")),
    (r"limit", ("Τελείωσε το όριο χρήσης του Claude. Με /τοπικό συνεχίζεις με δικό σου μοντέλο", "The Claude usage limit is reached. With /local you go on with a model of your own")))]


def human(text: str) -> str:
    """The short sentence for the person. What the program says to itself stays in the log."""
    for rule, words_ in PLAIN:
        if m := rule.search(text):
            return say(*words_).format(*m.groups())
    if GREEK and not re.search("[α-ωά-ώ]", text.lower()):
        return "Κάτι δεν πήγε καλά, πες το ξανά"
    if lang.OTHER and text == lang.tr(text):
        return say("Κάτι δεν πήγε καλά, πες το ξανά", "Something went wrong, say it again")
    return text


def tally(kind: str, sec: float, wrong: str = "") -> None:
    """What was asked for, by kind, how long it took and why it failed: to see later what needs work. No words of the person, no names."""
    try:
        s.STATE.mkdir(exist_ok=True)
        f = s.STATE / "results.txt"
        old = f.read_text(encoding="utf-8").splitlines()[-600:] if f.exists() else []
        wrong = re.sub(r"[«\"'“][^»\"'”]*[»\"'”]|\d+|\S*[\\/@]\S*", "…", wrong.split("\n")[0])[:90]
        f.write_text("\n".join([*old, f"{time.strftime('%m-%d %H:%M')} {kind} {sec:.1f} {'FAIL ' + wrong if wrong else 'ok'}"]) + "\n", encoding="utf-8")
    except OSError:
        pass


def note(what: str) -> None:
    """One line in a small file on this computer, to find out later why something stopped. Never the words of the person."""
    try:
        s.STATE.mkdir(exist_ok=True)
        f = s.STATE / "log.txt"
        old = f.read_text(encoding="utf-8").splitlines()[-200:] if f.exists() else []
        f.write_text("\n".join([*old, f"{time.strftime('%m-%d %H:%M:%S')} {what}"]) + "\n", encoding="utf-8")
    except OSError:
        pass


# ---------- live ----------
ROOM = re.compile(r"\b(?:πορτα|φωτα|συρταρι\w*|ψυγειο|τραπεζι|ντουλαπ\w*|κουρτιν\w*|χερια|ποδια|ποδι|φαγητο|νερο|ντουσ|"
                  r"door|fridge|drawer|curtains?|dinner|hands|gun)\b")


DRAUGHT = re.compile(r"(?:παραθυρ|window).*\b(?:κρυο|ζεστη|ρευμα|φασαρια|βροχη|αερα|κουνουπι\w*|cold|noise|rain)\b|\b(?:κρυο|ζεστη|ρευμα|φασαρια|cold|noise)\b.*(?:παραθυρ|window)")


TO_YOU = re.compile(r"\bθα \w+(?:ουμε|αμε|εισ|ασ|ετε|ατε)\b|\b(?:θελεισ|θεσ|εισαι|εχεισ|πασ|ερχεσαι|μπορεισ)\b|\b(?:are|do|will|shall|can) (?:you|we)\b")  # what people ask each other


def doubtful(kind: str, text: str, recent: bool) -> bool:
    """A sentence that looks like a direct command but may be said to a person: things of the room, or free words without a talk going on."""
    t = s.plain(text)
    return bool(ROOM.search(t)) or kind == "song" and not re.search(r"τραγουδ|μουσικ|παιξε|spotify|song|music|play", t) or kind in ("type", "show") and (not recent or bool(re.search(r"\bσου\b|\byour\b", t))) \
        or kind == "pal" and not recent and bool(TO_YOU.search(t))


class Shared:
    """One drop for the whole conversation, so every action does not start its own."""
    GREEK, WORDS = s.Companion.GREEK, s.Companion.WORDS

    def __init__(self):
        self.real = None
        self.lock = threading.Lock()

    hush = 0.0  # until then nothing of it is drawn: another program of the person is in front (it asks again and again, so this ends by itself)
    guest = False  # the job that runs was asked for by that program, which shows it in its own window

    def show(self, home: tuple[int, int] | None = None) -> None:
        if not self.out() and not self.guest:
            self.real = self.real or REAL(True, home)  # greet() writes the first words

    pet = None  # the creature: while it is on the screen it speaks, and the drop is only its hand

    def out(self) -> bool:
        return bool(self.pet and self.pet.out)

    def hand(self, on: bool) -> None:
        """The drop at the cursor, only while something is pressed or written."""
        if on and not self.real:
            if self.out():
                x, y = round(self.pet.x) + self.pet.w // 2, self.pet.y + self.pet.h - round(24 * self.pet.k)
            else:
                at = (ctypes.c_long * 2)()
                ctypes.windll.user32.GetCursorPos(at)
                x, y = at
            self.real = REAL(True, (x, y))
        elif not on and self.real:
            self.real.close()
            self.real = None

    def hide(self, home: tuple[int, int] | None = None) -> None:
        if self.out():
            self.pet.speak(say("Κλείνω, γεια!", "Bye!"))
        if self.real:
            if home:  # the button may have moved since
                self.real.send(home=home)
            self.real.tell("done", own=say("Κλείνω, γεια!", "Bye!"))
            self.real.close()
            self.real = None

    def ready(self) -> None:
        self.send(say="", mood="listen")  # no words: the moving dots say that it listens

    mood = "", 0.0  # the last mood and when, for the face of the creature
    phone = None  # the phone of the person reads the same words
    link = None  # another program of the person that asked for something (bridge.py, not in every copy)

    def loud(self, text: str, mood: str = "") -> None:
        if self.phone:
            self.phone.say(text, mood)
        if self.link:
            self.link.say(text)

    def send(self, **m) -> None:
        if m.get("say"):
            self.loud(m["say"], m.get("mood", ""))
        if m.get("mood"):
            self.mood = m["mood"], time.time()
        with self.lock:
            if self.out():
                if "say" in m:
                    self.pet.speak(m["say"])
            if self.out() or self.guest:
                if m.get("mood") in ("listen", "done", "stop"):
                    self.hand(False)
            if self.real:
                self.real.send(**m)

    def tell(self, word: str, detail: str = "", own: str = "") -> None:
        self.loud(own or say(*self.WORDS[word]) + (f": {detail}" if detail else ""), word)
        self.mood = word if word in ("done", "yours", "stop") else "work", time.time()
        with self.lock:
            if (self.out() or self.guest) and word not in ("done", "yours", "stop"):
                self.hand(True)
            if self.real:
                self.real.tell(word, detail, own)

    def close(self) -> None:
        pass


REAL = s.Companion


# Full commands that are safe to do at the first short pause, before the sentence is surely over.
OWN = {"home", "local", "openrouter", "server"}  # commands that may carry an address or a key: never kept, never told to a model
BESIDE = {"usage", "hidden", "trip", "help"}  # commands that do not wait for the running job
INSTANT = {"watch", "sound", "down", "up", "louder", "quieter", "mute", "play", "pause", "resume", "next", "previous", "again", "back", "copy", "undo", "clear", "close",
           "faster", "slower"}
# Other sentences go to Claude only when they sound like a request, so talk in the room stays in the room.
# What stays a fixed rule: the person's own yes, their memory, permissions and things that need the exact words.
HARMLESS = {"stop", "ask", "close", "pause", "quieter", "mute", "resume", "next", "previous", "louder",
            "unwind", "revert", "pet", "tone", "stage", "dev", "today", "slides", "board", "claps", "capture", "booth"}  # said mostly while something plays, or words that no film says: never held back for that
FIXED = INSTANT | {"skills", "command", "artifact", "cuts", "game", "engine", "board", "claps", "capture", "booth", "pal", "vault", "extras", "lang", "doctor", "stop", "ask", "links", "crowd", "eyes", "digits", "jobs", "daily", "dev", "today", "slides", "make", "closed", "send", "remember", "forget", "recall", "rights", "revert", "camera", "look", "explain", "clock", "timer", "off", "key", "unwind",
                   "type", "tone", "pet", "phone", "wait", "teach", "save", "paste", "screens", "tab", "stage", "playlist"}
REQUEST = re.compile(r"^(claude|κλοντ|κλωντ|κλωδ|κλοουντ)\b|^(?:ελα |ωραια |και |μπορεισ να |θελω να |τωρα |please |can you |could you )*"
                     r"(φτιαξε|δημιουργησε|ετοιμασε|συνοψισε|ελεγξε|συνεχισε|συγκρινε|μετρησε|βρεσ|κανε|δεσ|πεσ|διαβασε|γραψε|βαλε|βγαλε|αλλαξε|ανοιξε|κλεισε|στειλε|παιξε|παρε|πηγαινε|δειξε|"
                     r"εξηγησε|μεταφρασε|αντιγραψε|σβησε|επιλεξε|πατα|προσθεσε|υπολογισε|συμπληρωσε|ψαξε|μετακινησε|βοηθησε|κυκλωσε|"
                     r"φτιαξεισ|βρεισ|κανεισ|δεισ|πεισ|δειξεισ|φτιαξουμε|που |πωσ |τι |ποιο|ποσ|γιατι|make|create|check|find|do|look|tell|read|write|put|"
                     r"run|fix|delete|rename|start|τρεξε|ξεκινα|διορθωσε|μετονομασε|οργανωσε|τακτοποιησε|διεγραψε|διαγραψε|αντεγραψε|επαναφερε|"
                     r"change|open|show|explain|translate|select|click|add|where|how|what|which|why|move|fill|help)")


YES = re.compile(r"(?:ναι|ναι ναι|yes|yep|οκ|οκει|ok|okay|μαλιστα|βεβαια|αμε)(?:[ ,.]+(?:ρε|bro|φιλε|πατα ?το|πατησε ?το|στειλ\w* ?(?:το)?|στειλτο|βαλ\w* ?το|προχωρα|κανε ?το|σε παρακαλω|εννοειται|press it|send it))*$|(?:πατα ?το|πατησε ?το|στειλε ?το|στειλ ?το|στειλτο|πατα αποστολη|προχωρα|send it)$")
NO = re.compile(r"(?:οχι|no|nope|μη|μην|ακυρο|ακυρωσε ?το)\b.{0,20}$")


ASIDE = {"stage", "tone", "pet", "clock", "timer", "phone", "laptop", "sound"}  # these run beside a job of Claude
CHANGE = re.compile(r"\b(?:οχι|λαθοσ|αντι|αλλαξ\w*|αλλο|μην?|διορθωσ\w*|σβησ\w*|καλυτερα|εννοω|εννοουσα|περιμενε|no|wrong|instead|change|rather|wait)\b")


if lang.OTHER:  # its sentences are all for Claude, who also says whether they were meant for the computer
    REQUEST = re.compile("")
    if lang.CODE in lang.QUICK:
        halt, aye, nay = lang.QUICK[lang.CODE]
        RULES.insert(0, ("stop", re.compile(rf"^(?:{halt})\W*$")))
        YES, NO = re.compile(rf"(?:{aye})\W*$|{YES.pattern}"), re.compile(rf"(?:{nay})\W*$|{NO.pattern}")


def newest() -> float:
    return max(p.stat().st_mtime for p in Path(__file__).parent.iterdir() if p.suffix in (".py", ".ps1", ".html", ".js", ".json", ".txt"))


def whole() -> bool:
    """Every file can be read by Python: a half-written version must not take over."""
    try:
        for p in Path(__file__).parent.glob("*.py"):
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
        return True
    except (SyntaxError, ValueError, OSError):
        return False


def wake() -> None:
    """The icon on the Desktop brings the Claude window to the front, or starts the Claude app: the button lives there."""
    mine = [h for h in s.windows() if s.exe(h) == "claude" and s.title(h)]
    if not mine:
        return os.startfile("claude://")
    h = next((x for x in mine if s.title(x) == "Claude" or s.title(x).endswith("Claude")), mine[0])
    if s.u.IsIconic(ctypes.c_void_p(h)):
        s.u.ShowWindow(ctypes.c_void_p(h), 9)
    try:
        s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
    except s.Stop:
        pass


CODING = re.compile(r"vs ?code|\bκωδικ|\bcode\b|terminal|τερματικ|project|συναρτηση|function|\berror|σφαλμα|γραμμη|\bbug")


def draw(marks: list[dict], seconds: float) -> None:
    """Drawings from this process: they appear at once instead of after the start of another Python."""
    f = s.STATE / f"marks-v-{time.time_ns()}.json"
    f.write_text(json.dumps({"marks": marks, "for": seconds}), encoding="utf-8")
    threading.Thread(target=fx.show_marks, args=(str(f),), daemon=True).start()


class Live:
    """Microphone -> words -> action. Understanding and acting run side by side, so 'stop' is heard during an action."""

    def __init__(self, source: list[str] | None, minutes: float, button: bool = False, brain: bool = False):
        self.drop = Shared()
        s.Companion, s.draw, self.draw = (lambda on: self.drop), draw, draw
        s.Hands.IDLE = 0.15
        self.past: dict[int, list] = {}  # what can still be put back, by its number in the list of today
        self.ended: set[int] = set()
        self.small, self.turbo = Warm("small", 6), Warm("turbo", 14)
        self.t1, self.t2, self.hand = (Line(1) for _ in range(3))
        self.source, self.ears, self.button = source, None, button
        self.until = time.time() + minutes * 60
        self.last, self.esc, self.turn, self.speed, self.ready_at = time.time(), 0.0, 0, 3.0, 0.0
        self.keep = {"speed": 3.0, "remember": []}
        if KEEP.exists():
            self.keep |= json.loads(KEEP.read_text(encoding="utf-8"))
        self.speed, self.fresh, self.box, self.typed = self.keep["speed"], 0, None, queue.Queue()
        self.deck = card.Deck()
        self.deck.look = {a: tuple(b) if isinstance(b, list) else b for a, b in self.keep.get("card", {}).items()}
        self.panel = None
        self.rights(self.keep.get("agreed", {}))
        self.heard: dict[int, tuple] = {}
        self.on, self.face = False, None
        __import__("local").load(self)
        self.gauge = __import__("limits").Watch(self)
        self.reel = __import__("replay").Reel(self)
        self.door = __import__("arrivals").Door(self)
        self.far_ = __import__("away").Watch(self)
        self.arena = __import__("battle").Watch(self)
        self.brain = __import__("brain").Brain(self) if brain else None
        if self.brain and self.keep.get("effort"):
            __import__("brain").EFFORT = str(self.keep["effort"])
        if self.brain and re.fullmatch(r"[a-z0-9][a-z0-9.\[\]-]{1,60}", str(self.keep.get("model") or "")):
            self.brain.use(self.keep["model"])
        self.pen, self.pen_at = False, 0.0  # pen: the next words are for Claude Code in the project that is open
        self.strays: deque = deque(maxlen=12)
        self.busy, self.adds, self.side = False, queue.Queue(), Line(1)
        threading.Thread(target=desk.apps, daemon=True).start()

    # --- what the person allowed
    def allowed(self, what: str) -> bool:
        if what == "mic" and self.drop.link and self.drop.link.quiet:
            return False  # the other program listens now
        return not self.button or bool(self.keep.get("agreed", {}).get(what)) and (what != "mic" or can_hear())

    def rights(self, have: dict) -> None:
        s.NO_HANDS.difference_update(s.BROWSERS) if have.get("browsers") else s.NO_HANDS.update(s.BROWSERS)

    def permit(self) -> None:
        """Opens the window where the person chooses. The answer comes back through the same queue as typed words."""
        if self.panel and self.panel.poll() is None:
            return
        at = self.face and self.face.dot()
        p = self.panel = self.window(mode="agree", have=self.keep.get("agreed", {}), **({"at": at} if at else {}))
        threading.Thread(target=lambda: [self.typed.put(json.loads(x)) for x in p.stdout], daemon=True).start()

    @staticmethod
    def window(**o) -> subprocess.Popen:
        p = s.tie(subprocess.Popen([sys.executable, str(Path(__file__).with_name("panel.py")), "-"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=QUIET))
        try:
            p.stdin.write(json.dumps(o))
            p.stdin.close()
        except OSError:
            pass  # it ended at once: the answer is no
        p.stdin = None
        return p

    sight = meeting = tour = None  # /live, /meeting and /tour while they are on
    marked, clip, pointed = (0.0, 0, "", False), (0, 0.0), None  # words caught by the keys; the clipboard's number and when it changed; where the mouse last rested
    waits = None  # the clipboard's number when they were asked to press Ctrl+C
    fore = 0  # the last window of the person that was in front, not one of ClaudeDive's own
    given, way, watch, ptt = (0.0, []), None, None, 0.0  # dropped files; the way back of a command; the quiet thread; until when the words come from keys that were held

    def nudge(self, words: str) -> None:
        """A reminder nobody asked for: one card, no sound, never over work."""
        if not self.busy and self.face:
            self.deck.add(words, at=(lambda r: (r[0] + max(20, r[2] // 2 - 220), r[1] + 70))(s.rect(s.u.GetForegroundWindow())), start=self.face.dot(), hold=9)

    def dropped(self, paths: list) -> None:
        threading.Thread(target=self.take, args=(paths,), daemon=True).start()

    def take(self, paths: list) -> None:
        try:
            __import__("given").take(self, paths)
        except (s.Stop, OSError) as e:
            self.show(human(str(e)), "stop")

    def front(self) -> int:
        """The window the person is in, and no other: never the next one when this may not be read."""
        h = s.u.GetForegroundWindow() or 0
        if not h or s.ours(h) or s.title(h) == "screen-copilot":
            h = self.fore if self.fore and s.u.IsWindowVisible(ctypes.c_void_p(self.fore)) and not s.u.IsIconic(ctypes.c_void_p(self.fore)) else 0
        return h

    def catch(self, h: int) -> None:
        """Ctrl+Alt+W: the marked words are read while their window still has the keyboard, then the field opens."""
        import picked
        if not self.busy:
            s.HALT.clear()  # left from the last stop; nothing runs now
        try:
            words, write = picked.marked(self, h) if self.keep.get("agreed") else ("", False)
        except Exception as e:  # whatever it was, they get an answer
            words, write = "", False
            self.show(human(str(e)), "stop")
        self.marked = (time.time(), h, words, write)
        self.switch(True)
        self.to_box(focus=1)
        if words.strip():
            n = len(words.split())
            self.answer(say(f"Κρατάω {n} λέξεις που μάρκαρες. Τι να κάνω;\nΜετάφρασέ το · κάν' το πιο ευγενικό · πιο σύντομο · εξήγησέ το · απάντησέ του", f"I hold {n} words that you marked. What shall I do?\nTranslate it · make it more polite · shorter · explain it · reply to it"), hold=14)
        else:
            self.show(say("Δεν βρήκα μαρκαρισμένο κείμενο", "I found no marked text"), "stop")
    wish = None  # a command that waits for its words: (name, when)

    def agreed(self, have: dict) -> None:
        tv = have.get("tv") and not self.keep.get("agreed", {}).get("tv") and not self.keep.get("tv")
        self.keep["agreed"] = {**have, "date": time.strftime("%Y-%m-%d")}
        if self.watch and not have.get("recall"):
            self.watch.rows.clear()
        self.save()
        self.rights(have)
        if self.maker and self.maker.skills and not have.get("skills"):
            self.maker.forget()
        if have.get("screen"):
            threading.Timer(6, lambda: self.on and not self.busy and __import__("tour").offer(self)).start()
        if tv:
            def first() -> None:
                try:
                    __import__("tv").pair(self, True)
                except Exception as e:  # noqa: BLE001 - they get the words, not a broken program
                    if str(e):
                        self.show(human(str(e)), "stop")
            threading.Timer(1.2, first).start()
        if self.meeting and not have.get("mic"):  # no microphone, no notes: what was said until now is written
            threading.Thread(target=self.act, args=("command", "meeting\noff"), daemon=True).start()
        if not self.on:
            return self.switch(True)
        if not have["mic"] and self.ears:
            self.ears.p.kill()
            self.ears = None
            self.to_box(ear=False)
        elif self.allowed("mic") and not self.ears:
            self.hear()

    def sure(self, kind: str, name: str, where: str) -> bool:
        """The question before a file is deleted or a program starts."""
        return self.may(s.Ask("", name), 0, kind, where)

    def may(self, e: s.Ask, h: int, kind: str = "", where: str = "") -> bool:
        """Asks about one button. The person clicks yes, or says it for something that is in front of them, like sending an email.
        Deleting, programs and commands need the click: a word from a video in the room must not be enough."""
        if not self.face or not self.face.at:
            return False
        shown = f"{e.about}: {e.what}" if e.about else e.what
        turn, (x, y) = self.turn, self.face.at
        self.drop.send(say=say("Περιμένω το ναι σου", "Waiting for your yes"), mood="yours")
        here = lambda: self.window(mode="ask", what=shown, kind=kind, app=where or (s.title(h) if h else "Windows"), at=[x + self.face.w // 2, y - round(340 * self.face.k) if self.drop.out() and y > 400 * self.face.k else y + self.face.h + round(58 * self.face.k)])
        p = None if self.drop.link and self.drop.link.shows() else here()
        end, self.spoken, self.question = time.time() + (100 if kind == "link" else 600 if kind == "skill" else 35 + len(e.what) / 12), "", kind in ("", "page")
        link = self.drop.link  # the same question may be answered there with a click; here it stays open too
        if link:
            link.ask(shown, kind, where or (s.title(h) if h else "Windows"))
        try:
            while (p is None or p.poll() is None) and turn == self.turn and time.time() < end and not self.spoken and not (link and link.got):
                if p is None and not link.shows():
                    p = here()
                self.last = time.time()
                time.sleep(0.03)
        finally:
            self.question = False
            if link:
                link.closed()
        if p is None:
            trace("question answered there" if link.got else "question closed there")
            return turn == self.turn and link.got == "yes"
        if p.poll() is None and link and link.got:
            p.kill()
            return turn == self.turn and link.got == "yes"
        if p.poll() is None:
            p.kill()
            trace(f"question closed: {'said ' + self.spoken if self.spoken else 'stopped' if turn != self.turn else 'no answer'}")
            return turn == self.turn and self.spoken == "yes"
        answer = p.stdout.read()
        trace(f"question answered: {answer.strip() or 'nothing'}")
        return turn == self.turn and '"yes"' in answer

    @staticmethod
    def written(h: int) -> list:
        """What stands in the fields of a window now (never a password)."""
        import direct
        got = []
        def note(c):
            return c["type"] in ("Edit", "ComboBox", "CheckBox") and not c["password"]
        def keep(e, c):
            got.append((c["type"], c["name"], direct.read(e, c["type"])))
        try:
            direct.each(h, lambda c: False, None, every=(note, keep))
        except (s.Stop, OSError):
            return [time.time()]  # not readable: counts as changed
        return got

    def step(self, h: int, step: dict) -> None:
        """One step in a window. When it would send or delete, it goes on only after a yes for exactly that."""
        try:
            s.run(h, [step], self.speed, False, False)
        except s.Ask as e:
            self.edge(h, step)
            for left in (2, 1, 0):  # the yes is for what they saw: when the text or the receiver changed meanwhile, it is asked again
                before = self.written(h)
                if not self.may(e, h, "page" if "a text on a web page" in str(e) else "pay" if "a payment:" in str(e) else ""):
                    raise s.Stop(say("Εντάξει, δεν το πάτησα", "All right, not pressed"))
                if self.written(h) == before:
                    break
                trace("what was agreed to changed: asked again")
                if not left:
                    raise s.Stop(say("Αλλάζει συνέχεια, δεν το πάτησα", "It keeps changing, not pressed"))
                self.show(say("Άλλαξε κάτι, σε ξαναρωτάω", "Something changed, I ask again"), "yours")
            self.regret(e.what)
            if self.written(h) != before:
                raise s.Stop(say("Άλλαξε κάτι στο μεταξύ, δεν το πάτησα", "Something changed meanwhile, not pressed"))
            s.run(h, [{**step, "approved": e.what}], self.speed, False, False)

    GRACE = 3.0

    def regret(self, what: str) -> None:
        """"Send it... no, wait!" After a yes to something that is hard to undo there is a moment to take it back, longer while they speak."""
        if not s.RISKY.search(s.plain(what)):
            return
        turn, self.spoken, self.question, self.taking = self.turn, "", True, True
        end = time.time() + self.GRACE
        last = end + 5
        try:
            self.drop.send(say=say("Σε 3΄΄. Πες «όχι» αν άλλαξες γνώμη", "In 3 s. Say “no” to take it back"), mood="yours")
            while (now := time.time()) < end:
                if turn != self.turn or self.spoken == "no":
                    raise s.Stop(say("Εντάξει, δεν το πάτησα", "All right, not pressed"))
                if self.reading or self.ears and self.ears.talking:  # what they say now may be the no: it is read first
                    end = max(end, now + 1.8)
                if now > last:
                    raise s.Stop(say("Μιλούσες, οπότε δεν το πάτησα. Πες το ξανά", "You were speaking, so I did not press it. Say it again"))
                time.sleep(.05)
            if turn != self.turn or self.spoken == "no":
                raise s.Stop(say("Εντάξει, δεν το πάτησα", "All right, not pressed"))
        finally:
            self.question = self.taking = False

    def edge(self, h: int, step: dict) -> None:
        """A frame around the button that the question is about, so the person sees where it would press."""
        at = next((step[x] for x in ("click", "double", "right") if x in step), None)
        if at is None or not self.button:
            return
        try:
            r, c = s.locate(at, s.controls(h))
            r = c["rect"] if c else r
            x, y, _, _ = s.rect(h)
            if r[2] > 3 and r[3] > 3:
                threading.Thread(target=draw, args=([{"kind": "box", "at": [r[0] + x, r[1] + y, *r[2:]], "text": say("Αυτό εδώ;", "This one?")}], 7), daemon=True).start()
        except (s.Stop, OSError):
            pass

    def told(self, text: str) -> None:
        self.answer(text) if len(text) > 34 or "\n" in text else self.show(text, "done")

    def files(self, verb: str, a: dict) -> None:
        self.need_files()
        self.show(say("Ψάχνω τα αρχεία", "Looking in the files"), "work")
        self.told(files.do(verb, a, self.sure))

    def code(self, verb: str, text: str, name: str = "", folder: str = "") -> None:
        if not self.allowed("code"):
            raise s.Stop(say("Το VS Code είναι κλειστό. Γράψε «άδειες»", "VS Code is off. Type “permissions”"))
        here, self.pen = self.pen and verb == "draft", False
        self.told(coder.do(verb, text, self.sure, name, folder, here))

    links, linked_last = None, (0.0, "")
    slides = None

    def coding(self, how: str, rest: str) -> None:
        """The small jobs of a programmer, in the project that is open in VS Code."""
        import dev
        turn = self.turn
        going = lambda: turn == self.turn and not s.HALT.is_set()
        if how != "port" and not self.allowed("code"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «VS Code και Claude Code» και πες το ξανά", "Turn on “VS Code and Claude Code” and say it again"))
        self.show(say("Το κοιτάζω", "Looking"), "work")
        if how == "explain":
            text = dev.last[1] if time.time() - dev.last[0] < 900 else dev.pasted()
            if not text:
                return self.brain.ask("Read the error that is visible in this window (editor, terminal or page) and say in at most 45 words what caused it, with file and line, and how to fix it. "
                                      "Change nothing. When no error is visible, say that I should copy it and ask again.", turn)
            got = dev.why(text, going)
        else:
            got = dev.do(how, rest, self.sure, going)
        self.stay = time.time() + 20
        self.told(got)

    def today(self, how: str, rest: str) -> None:
        import today
        if how == "place":
            self.keep["place"] = rest[:40]
            self.save()
            return self.show(say("Το θυμάμαι", "I will remember"), "done")
        if how == "undo":
            return today.undo(self, int(rest))
        if how == "list":
            self.stay = time.time() + 20
            return self.answer(today.table(self))
        if not self.allowed("links"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «Συνδέσεις και αναζήτηση» και πες το ξανά", "Turn on “Connections and search” and say it again"))
        self.show(say("Ετοιμάζω την ενημέρωση", "Preparing your briefing"), "work")
        got = today.brief(self)
        self.linked_last, self.stay = (time.time(), got), time.time() + 30
        self.answer(got, hold=30)

    eyes = None
    maker = None

    def craft(self, how: str, text: str, turn: int, chosen: list | None = None) -> None:
        """ClaudeDive writes code itself, in its workshop. chosen: the skills the person named."""
        import maker
        if how == "close":
            if self.maker:
                self.maker.close()
            return self.show(say("Έκλεισα το εργαστήρι", "The workshop is closed"), "done")
        if not self.allowed("code"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «VS Code και Claude Code» και πες το ξανά", "Turn on “VS Code and Claude Code” and say it again"))
        self.maker = self.maker or maker.Maker(self)
        if how == "undo":
            return self.show(self.maker.undo(), "done")
        self.show(say("Το γράφω εγώ", "I write it myself"), "work")
        self.maker.open()
        import skills
        going, new = lambda: turn == self.turn, how == "new" or not self.maker.code
        text, bare = skills.without(text)
        choose = (lambda: chosen) if chosen else (lambda: skills.pick(text, skills.find(), going)) if new and not bare and self.allowed("skills") else None
        got = self.maker.make(text, new, going, choose)
        self.stay = time.time() + 10
        self.answer(got, hold=9)

    def skill(self, how: str, which: str, job: str, turn: int) -> None:
        """A job with a skill of the person: a page here in the workshop, everything else in Claude Code after a yes."""
        import maker
        import skills
        if how == "slash" and not (self.allowed("skills") and any(x.name.lower() == which.lower() for x in skills.find())) and (words := __import__("chain").plain_order(which, job)):
            kind, rest = meaning(words)  # "/spotify play jazz": a program, not a skill
            return self.brain.ask(words, turn) if kind == "ask" and self.brain else self.act(kind, rest)
        if how == "slash" and not (self.allowed("skills") and any(x.name.lower() == which.lower() for x in skills.find())) and (name := __import__("news").find(self, which)):
            return __import__("news").run(self, name, job)
        if not self.allowed("skills"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «Τα skills μου» στις άδειες και πες το ξανά", "Turn on “My skills” in the permissions and say it again"))
        have = skills.find()
        if how == "list" or not have:
            return self.answer(skills.table(have), hold=16)
        going = lambda: turn == self.turn
        plain = s.plain(job)
        if not job:
            raise s.Stop(say("Πες μου και τη δουλειά, όχι μόνο το skill", "Tell me the job too, not only the skill"))
        same = bool(re.fullmatch(r"(?:καν\w*|φτιαξ\w*|αλλαξ\w*|διορθωσ\w*|do|make|redo|change|improve)['’]?(?: (?:το|τα|it|this|that|αυτο|ξανα|παλι|again))*", plain))
        if same and not (self.maker and self.maker.on and self.maker.code):
            raise s.Stop(say("Πες μου και τη δουλειά, όχι μόνο το skill", "Tell me the job too, not only the skill"))
        page = same or (maker.parse(plain) or ("",))[0] == "new"
        if not which or re.fullmatch(r"μου|my|mine", s.plain(which)):
            if page:
                return self.craft("change" if same else "new", job, turn, skills.pick(job, have, going) or None)
            which = job
        self.show(say("Κοιτάω τα skills σου", "Looking at your skills"), "work")
        if how == "slash" and not any(x.name.lower() == which.lower() for x in have):  # "/" and then plain words
            which = job = f"{which} {job}".strip()
            page = (maker.parse(s.plain(job)) or ("",))[0] == "new"
        x = skills.named(which, have) or next(iter(skills.pick(f"{job}\nThe skill they mean: {which}", have, going, 1, False)), None)
        if not going():
            return
        if not x:
            raise s.Stop(say(f"Δεν βρήκα skill για «{which[:40]}»", f"I found no skill for “{which[:40]}”"))
        self.keep["skills_last"] = [x.name, *(n for n in self.keep.get("skills_last", []) if n != x.name)][:5]
        self.save()
        if page:
            return self.craft("change" if same else "new", job, turn, [x])
        if not self.allowed("code"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «VS Code και Claude Code» και πες το ξανά", "Turn on “VS Code and Claude Code” and say it again"))
        exe, words = __import__("jobs").exe(), " ".join(skills.order(x, job).split())
        if not self.sure("claude", words, str(coder.home())):
            raise s.Stop(say("Εντάξει, δεν το ξεκίνησα", "All right, not started"))
        at = coder.fresh(job)
        coder.window([exe, " ".join(coder.inside(at, words).split())], at)
        self.answer(say(f"Ξεκίνησε με το skill {x.name}. Ό,τι σε ρωτήσει, το απαντάς εσύ.", f"Started with the skill {x.name}. What it asks, you answer."))

    def wallpaper(self, arg: str, turn: int) -> None:
        """Paints a wallpaper with the graphics of the live scene."""
        import stage
        going, own = lambda: turn == self.turn, None
        try:
            if arg == "scene":
                if not (self.stage and self.stage.on):
                    raise s.Stop(say("Άνοιξε πρώτα τη σκηνή", "Open the visualizer first"))
                at = self.stage
            else:
                self.show(say("Ζωγραφίζω το φόντο", "Painting the wallpaper"), "work")
                at = own = stage.Stage()
                own.open(browser=False)
                if own.say(arg[5:]) != "done":
                    raise s.Stop(say("Πες μου τι να ζωγραφίσω", "Tell me what to paint"))
            d = Path.home() / "Pictures" / "ClaudeDive"
            d.mkdir(parents=True, exist_ok=True)
            f = at.still(d / time.strftime("wallpaper-%Y%m%d-%H%M%S.png"), going)
        finally:
            if own:
                own.close()
        windows.paper(str(f))
        self.back = lambda: windows.paper(windows.picture("back"))
        self.show(say("Νέο φόντο! «Βάλε το παλιό φόντο»", "New wallpaper! “Old wallpaper back”"), "done")

    def day(self, how: str, rest: str) -> None:
        """Reminders and questions at a time of the day."""
        import daily
        jobs = [j for j in self.keep.get("daily", []) if not daily.over(j, time.time())]
        if how == "list":
            return self.answer("\n".join(f"{i}. {daily.words(j)}" for i, j in enumerate(jobs, 1)) or say("Δεν έχεις προγραμματίσει κάτι", "Nothing is scheduled"), hold=14)
        if how == "drop":
            jobs = [] if rest == "all" else [j for i, j in enumerate(jobs, 1) if str(i) != rest]
            text = say("Το έσβησα", "Removed")
        else:
            days, at, what = rest.split("|", 2)
            if len(jobs) >= 20:
                raise s.Stop(say("Έχεις ήδη 20, σβήσε πρώτα κάποια", "There are 20 already, remove some first"))
            jobs.append({"days": days, "at": at, "what": what[:500], "born": time.time() - 61})
            text = daily.words(jobs[-1])
        self.keep["daily"] = jobs
        self.save()
        self.told(text)

    def choices(self, which: str) -> list:
        try:
            return __import__("engines").options(self, which) if which in __import__("commands").CHOICES and (which != "continue" or self.allowed("code")) else []
        except (s.Stop, OSError):
            return []

    def routine(self, text: str, turn: int, job: str = "") -> None:
        """/routine: in any words. Without words the list of what is there."""
        import daily
        import papers
        if not text and not job:
            self.wish = ("routine", time.time())
            return self.day("list", "")
        if job:
            pass
        elif how := daily.parse(text):
            if how[0] != "add":
                return self.day(*how)
            job = how[1]
        else:
            self.show(say("Το προγραμματίζω", "Scheduling it"), "work")
            job = daily.understand(text, lambda: turn == self.turn)
            if job and turn == self.turn:  # free words can be understood wrongly: the person sees the day, the hour and the job first
                days, at, w = job.split("|", 2)
                if not self.sure("routine", daily.words({"days": days, "at": at, "what": ""}) + "\n" + w, "ClaudeDive"):
                    raise s.Stop(say("Εντάξει, δεν το προγραμμάτισα", "All right, not scheduled"))
        if turn != self.turn:
            return
        if job and self.meaning(job.split("|", 2)[-1])[0] in ("booth", "eyes", "camera"):
            self.here()
        if not job:
            raise s.Stop(say("Πες μου και πότε, π.χ. κάθε μέρα στις 9", "Tell me when too, like every day at 9"))
        what = job.split("|", 2)[2]
        need = [x for x in ("links", "files") if not self.allowed(x)] if papers.kind(what) else [] if self.allowed("links") or not daily.question(what) else ["links"]
        if need:
            self.permit()
            raise s.Stop(say("Άνοιξε «Συνδέσεις» και «Αρχεία» στις άδειες και πες το ξανά", "Turn on “Connections” and “Files” in the permissions and say it again"))
        self.day("add", job)
        if papers.kind(what):
            self.answer(say(f"Έγινε: {daily.words(self.keep['daily'][-1])}\nΘα γράψω αρχείο {papers.kind(what).upper()} στην επιφάνεια εργασίας, ClaudeDive\\Routines. Πρέπει να είναι ανοιχτός ο υπολογιστής και το ClaudeDive. Αν ανοίξει ως τρεις ώρες μετά, το κάνω τότε.",
                            f"Done: {daily.words(self.keep['daily'][-1])}\nI will write a {papers.kind(what).upper()} file on the desktop, ClaudeDive\\Routines. The computer and ClaudeDive have to be on. If they come on up to three hours later, I do it then."), hold=18)

    def report(self, what: str) -> str:
        """The answer to a job at a set time. It has a Claude of its own that can only read."""
        import coder
        import links
        import papers
        kind, one = papers.kind(what), links.Links(self)
        one.alone = True
        try:
            if not kind:
                return one.ask(what, self.turn)
            got = one.ask(f"For a file: {what}\nThe file itself is written by the program: give only its text, no word about the file. Up to 900 words. When there are several things of a kind, one per line with | between the parts and a first line that names the parts; "
                          "for mails: Answer? (yes, no) | From | Subject | What they want | What to answer, those that need an answer first, and nothing invented. Other lines plain.", self.turn, 240, 12_000)
            if not got:
                return ""
            f = papers.save(kind, re.sub(r"\s+", " ", what)[:46], got, coder.home() / "Routines")
            n = max(0, len(papers.cells(got)) - 1)
            return say(f"Έτοιμο το αρχείο, {n} γραμμές:\n{f}", f"The file is ready, {n} lines:\n{f}")
        finally:
            one.stop()

    def due(self) -> None:
        """Called by the main loop. What is due is said on a card; a question is answered first."""
        import daily
        now = time.time()
        for j in self.keep.get("daily", []):
            if not daily.due(j, now):
                continue
            j["last"] = time.strftime("%Y-%m-%d")
            self.save()

            def tell(j=j) -> None:
                text = re.sub(r"^(?:θυμισε|πεσ|θύμισέ|θύμισε|πες|remind|tell)(?: (?:μου|me))? ?", "", j["what"], flags=re.I)
                try:
                    if (__import__("today").parse(text) or ("",))[0] == "brief" and self.allowed("links"):
                        text = "\n" + __import__("today").brief(self)
                    elif self.allowed("links") and (daily.question(j["what"]) or __import__("papers").kind(j["what"]) and self.allowed("files")):
                        text = self.report(j["what"]) or text
                except (s.Stop, OSError):
                    text = say("Δεν το βρήκα τώρα: ", "I could not look it up: ") + text
                self.drop.show(self.face and self.face.dot())
                self.stay = time.time() + 30
                self.linked_last = (time.time(), text)
                ctypes.windll.user32.MessageBeep(0x40)
                self.answer(f"{j['at']} · {text}", hold=30)
            threading.Thread(target=tell, daemon=True).start()

    @staticmethod
    def wipe() -> None:
        """Takes the drawings off the screen."""
        (s.STATE / "clear").write_text("x")
        time.sleep(0.2)

    def numbers(self, how: str, n: str = "") -> None:
        """Numbers over the buttons of the window, and a click on one of them."""
        import digits
        if how == "hide":
            digits.ON.clear()
            self.wipe()
            return self.show(say("Τους έσβησα", "Gone"), "done")
        if how == "show":
            self.wipe()
            got = digits.show(self.target())
            if not got:
                raise s.Stop(say("Δεν βρήκα κουμπιά σε αυτό το παράθυρο", "I found no buttons in this window"))
            return self.show(say(f"Πες έναν αριθμό, 1 ως {got}", f"Say a number, 1 to {got}"), "listen")
        h = digits.ON["h"]
        try:
            at = digits.place(int(n))
        except s.Stop:
            digits.ON.clear()
            self.wipe()
            raise s.Stop(say("Το παράθυρο άλλαξε, πες ξανά «δείξε αριθμούς»", "The window changed, say “show numbers” again"))
        digits.ON.clear()
        self.wipe()
        self.step(h, {how: at})

    def job(self, how: str, words: str = "") -> None:
        """Claude Code in the background: start, look, open."""
        import jobs
        if not self.allowed("code"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «VS Code και Claude Code» και πες το ξανά", "Turn on “VS Code and Claude Code” and say it again"))
        if how == "list":
            self.show(say("Το κοιτάζω", "Looking"), "work")
            return self.answer(jobs.table(), hold=14)
        if how == "start":
            sid, at = jobs.start(words, self.sure)
            if sid:
                threading.Thread(target=jobs.follow, args=(sid, lambda got: self.answer(got, hold=14), lambda: True), daemon=True).start()
            return self.show(say(f"Ξεκίνησε: {at.name}", f"Started: {at.name}"), "done")
        self.show(jobs.show(words) if how == "open" else jobs.cloud(words, self.sure) if how == "cloud" else jobs.app(), "done")

    def eye(self, how: str, text: str, turn: int) -> None:
        """The live camera: open, close, look, play, take a photo, wait for something."""
        going = lambda: turn == self.turn
        if how == "close":
            if self.eyes:
                self.eyes.close()
            return self.show(say("Έκλεισα την κάμερα", "The camera is off"), "done")
        if not self.allowed("eyes"):
            if how == "ask" and self.allowed("camera"):
                return self.photo(text)
            self.permit()
            raise s.Stop(say("Άνοιξε το «Ζωντανή κάμερα» και πες το ξανά", "Turn on “Live camera” and say it again"))
        self.eyes = self.eyes or __import__("eyes").Eyes(self)
        if not self.eyes.on:
            self.here()
            self.show(say("Ανοίγω την κάμερα", "Opening the camera"), "work")
            self.eyes.open()
            if how == "open" and self.keep.get("look_on") and self.allowed("memory"):  # they asked it to notice what is new on them
                self.pal = self.pal or __import__("pal").Pal(self)
                self.eyes.nap(1.5, going)
                self.pal.look("", quiet=True)
            if how != "open":
                self.eyes.nap(0.8, going)  # the light settles
        if how == "open":
            return self.show(say("Σε βλέπω! Ρώτα με κάτι", "I see you! Ask me something"), "done")
        if how == "photo":
            self.eyes.photo(going)
            return self.show(say("Είναι στις Εικόνες, ClaudeDive", "It is in Pictures, ClaudeDive"), "done")
        if how.startswith("wait:"):
            self.eyes.wait(how[5:], lambda got: self.answer(got, hold=12))
            return self.show(say("Θα σου πω μόλις το δω", "I will tell you when I see it"), "done")
        got = self.eyes.game(going) if how == "game" else self.eyes.question(text, going)
        self.stay = time.time() + 12
        self.answer(got or say("Δεν το είδα καλά, δείξ' το μου ξανά", "I did not see it well, show me again"), hold=min(24, 7 + len(got) / 12))

    def signed(self, hand: str) -> None:
        """A hand sign held in front of the live camera. A thumb never answers the question before sending, deleting or paying: that stays a click or a word."""
        if not self.eyes:
            return
        if hand == "Open_Palm":
            if self.busy:
                self.halt()
                return self.show(say("Σταμάτησα", "Stopped"), "stop")
            how = "resume" if self.palmed or playing() is False else "pause"
            self.palmed = how == "pause"
            self.eyes.tell(note=say("Παύση", "Pause") if self.palmed else say("Συνέχεια", "Go on"))
            self.hand.submit(self.do, self.turn, how, "", "", time.time(), True)
        elif hand == "Thumb_Down":
            self.spoken = "no"  # a no is always safe
            self.asked_until = 0.0
            self.eyes.tell(note=say("Όχι", "No"))
            self.deck.clear()
        elif hand == "Thumb_Up":
            asked, self.asked_until = time.time() < self.asked_until, 0.0
            self.eyes.tell(note=say("Ναι", "Yes") if asked else say("Εντάξει", "All right"))
            self.deck.clear()
            if asked and self.brain:
                self.hand.submit(self.do, self.turn, "ask", say("ναι", "yes"), say("ναι", "yes"), time.time(), True)
        elif hand == "Victory" and not self.busy:
            self.hand.submit(self.do, self.turn, "eyes", "photo|", "", time.time(), True)
            return
        else:
            return
        threading.Timer(1.4, lambda: self.eyes and self.eyes.tell(note="")).start()

    palmed, asked_until, stuck = False, 0.0, None

    def linked(self, text: str) -> str:
        """An answer from the connections of the person's Claude account or from the web."""
        if not self.allowed("links"):
            self.permit()
            raise s.Stop(say("Άνοιξε το «Συνδέσεις και αναζήτηση» και πες το ξανά", "Turn on “Connections and search” and say it again"))
        self.links = self.links or __import__("links").Links(self)
        self.show(say("Το κοιτάζω", "Looking"), "work")
        got = self.links.ask(text, self.turn) or say("Δεν βρήκα κάτι", "I found nothing")
        self.linked_last = (time.time(), got)
        return got

    def chat(self, how: str, text: str) -> None:
        """A new chat in the Claude app with these words. Claude's own link puts them in, so they never land in another chat.
        What the person typed here is sent at once; what the microphone heard waits for a yes."""
        self.drop.send(say=say("Το γράφω στο Claude", "Writing it to Claude"), mood="work")

        def send(wait: float) -> tuple[int, dict | None]:
            """The send button. It is there only when the box has words in it."""
            end = time.time() + wait
            while True:
                h = next((x for x in s.windows() if s.exe(x) == "claude" and s.title(x).endswith("Claude")), 0)
                b = next((c for c in s.controls(h) if c["name"] in ("Send message", "Αποστολή μηνύματος") and c["enabled"]), None) if h else None
                if b or time.time() > end:
                    return h, b
                time.sleep(0.2)
        os.startfile("claude://claude.ai/new")
        time.sleep(1.2)
        if send(0)[1]:
            raise s.Stop(say("Έχεις ήδη κείμενο εκεί, στείλε το ή σβήσ' το πρώτα", "There is already text there, send or clear it first"))
        os.startfile("claude://claude.ai/new?q=" + quote(text[:6000]))
        h, button = send(12)
        if not button:
            raise s.Stop(say("Δεν άνοιξε νέα συνομιλία", "No new chat opened"))
        if how == "draft":
            return self.show(say("Έτοιμο, το στέλνεις εσύ", "Ready, you send it"), "done")
        if not self.by_hand and not self.direct and not self.may(s.Ask("", say("Αποστολή: ", "Send: ") + text[:60]), h):
            raise s.Stop(say("Εντάξει, δεν το έστειλα", "All right, not sent"))
        s.NO_HANDS.discard("claude")  # for this one button
        try:
            s.run(h, [{"click": button["name"], "approved": True}], self.speed, False, False)
        finally:
            s.NO_HANDS.add("claude")

    def post(self, to: str = "") -> None:
        mail = [x for x in dict.fromkeys([self.target(), *self.around()]) if s.exe(x) not in ("code", "cursor", "windsurf", "claude")
                and re.search(r"mail|outlook|thunderbird|yahoo|proton", s.plain(s.exe(x) + " " + s.title(x)))]
        self.aim = next((x for x in mail if self.senders(x)), 0)  # the email may be on the other monitor
        if not self.aim:
            raise s.Stop(say("Δεν βρήκα ανοιχτό email για αποστολή", "I did not find an open email to send"))
        self.last_h = self.aim
        self.send_there(to)

    @staticmethod
    def senders(h: int) -> list[dict]:
        return [c for c in s.controls(h) if c["type"] == "Button" and c["enabled"] and re.match(r"(αποστολη|send)\b(?! (?:feedback|σχολ))", s.plain(c["name"]).strip())]

    def send_there(self, to: str) -> None:
        """Presses the one send button of the email that is open. The person just said so in plain words, which is the yes."""
        h = self.target()

        def find() -> list[dict]:
            return self.senders(h)
        there = find()
        if len(there) != 1:
            raise s.Stop(say("Δεν βρήκα ανοιχτό email για αποστολή", "I did not find an open email to send") if not there else
                         say("Έχεις πάνω από ένα email ανοιχτό, κλείσε τα άλλα", "More than one email is open, close the others"))
        x, y, *_ = there[0]["rect"]
        if more := next((c["name"] for c in s.controls(h) if abs(c["rect"][0] - x) < 700 and y - 700 < c["rect"][1] < y and re.fullmatch(r"(?:\+ ?)?\d+ (?:ακόμα|ακόμη|more|others?)", c["name"].strip())), ""):
            # a folded list of people: nobody can see who else gets it, and a wrong one hides there
            raise s.Stop(say(f"Δεν το έστειλα: στους παραλήπτες γράφει «{more}». Άνοιξέ το να δούμε ποιος είναι", f"Not sent: the recipients say “{more}”. Open it and see who that is"))
        if to:  # the person named somebody: it must be who the open email goes to
            x, y, *_ = there[0]["rect"]
            near = {a for c in s.controls(h) if abs(c["rect"][0] - x) < 700 and y - 700 < c["rect"][1] < y for a in re.findall(r"[\w.+-]+@[\w.-]+", c["name"])}
            if not any(difflib.SequenceMatcher(None, latin(s.plain(to)), latin(a.lower())).ratio() >= 0.7 for a in near) \
                    and not self.may(s.Ask("", there[0]["name"].split("(")[0].strip()), h):
                raise s.Stop(say("Εντάξει, δεν το έστειλα", "All right, not sent"))
        self.drop.send(say=say("Το στέλνω", "Sending it"), mood="work")
        x, y, wide, high = there[0]["rect"]  # its middle: the corner of a round button is not the button
        s.run(h, [{"click": [x + wide // 2, y + high // 2], "approved": True}], self.speed, False, False)
        end = time.time() + 5
        while time.time() < end:
            time.sleep(0.4)
            if not find():
                return self.show(say("Στάλθηκε", "Sent"), "done")
        self.answer(say("Πάτησα «Αποστολή», αλλά το email είναι ακόμα ανοιχτό. Δες τι γράφει.", "I pressed Send, but the email is still open. Look at what it says."))

    meaning = staticmethod(meaning)  # for brain.py: this file may run as the program itself, so it cannot be imported again
    thought = False  # the last request went to Claude
    naming = False  # it has just asked what to call the person
    talked = 0.0  # when the person last asked for something; after that plain talk is for us too
    by_hand = False  # the request was typed, not heard
    direct = False  # the person's own words were clear without Claude having to think
    other = ""  # what the quick model heard, when it differs
    quick: dict[int, str] = {}
    question, spoken = False, ""  # a yes/no window is open, and what the person said to it
    newest, waiting = 0, 0  # the last piece of speech, and how many finished ones wait their turn
    part, part_at, part_turn = "", 0.0, 0  # the beginning of a request that the person has not finished

    def need_files(self) -> None:
        if not self.allowed("files"):
            raise s.Stop(say("Αρχεία και Windows είναι κλειστά. Γράψε «άδειες»", "Files and Windows are off. Type “permissions”"))

    def system(self, what: str, arg: str) -> None:
        """Windows itself. Lenovo's own app is opened and its check button is pressed; installing stays with the person."""
        self.need_files()
        if what == "vantage":
            desk.open_app("Lenovo Commercial Vantage")
            h, spot, end = 0, "", time.time() + 25
            while not spot and time.time() < end:
                time.sleep(0.5)
                if h := next((x for x in s.windows() if s.title(x) == "Lenovo Commercial Vantage" and not s.u.IsIconic(x)), 0):
                    spot = next((c["id"] for c in s.controls(h) if c["id"] in ("check-for-update", "su_check_again")), "")
            if not spot:
                raise s.Stop(say("Δεν βρήκα το κουμπί ελέγχου στο Vantage", "No check button in Vantage"))
            self.step(h, {"click": spot, "say": say("Έλεγχος για ενημερώσεις", "Check for updates")})
            threading.Thread(target=self.vantage, args=(h,), daemon=True).start()
            return self.show(say("Ψάχνει, θέλει 1-2 λεπτά", "Checking, 1-2 minutes"), "work")
        if what == "updates":
            self.show(say("Ψάχνω, θέλει μισό λεπτό", "Looking, half a minute"), "work")
        self.told(windows.do(what, arg, self.target() if what == "window" else 0))

    def vantage(self, h: int) -> None:
        """Waits beside everything else and puts the answer of Vantage on a card. It only reads."""
        end = time.time() + 240
        while time.time() < end and s.u.IsWindow(h):
            time.sleep(3)
            items = [] if s.u.IsIconic(h) else s.controls(h)
            if b := next((c for c in items if c["id"] == "su_check_again" or re.search(r"install|download", c["id"])), None):
                x, y = b["rect"][:2]
                told = [c["name"] for c in items if c["type"] == "Text" and abs(c["rect"][0] - x) < 60 and y - 330 < c["rect"][1] < y]
                return self.answer("Vantage: " + ("\n".join(told[:3])[:280] or say("τελείωσε, δες το παράθυρο", "done, look at its window")), h=h)

    def hello(self, text: str) -> None:
        """Something was connected. Not in a game or in a meeting, where others may see the screen."""
        if self.on and not self.meeting and __import__("modes").now(self) != "gaming":
            self.deck.add(text, start=self.face and self.face.dot(), hold=4)

    def answer(self, text: str, target: list | None = None, h: int = 0, **more) -> None:
        """Words on a card that flies out of the button; with a target it draws an arrow to it."""
        self.asked_until = time.time() + 25 if text.rstrip().endswith((";", "?", "\u037e")) else 0.0  # a thumb up may answer it
        self.drop.loud(text)
        if self.drop.guest and self.drop.link and self.drop.link.wish and not target:
            return None  # the program that asked shows the answer
        if target:
            return self.deck.add(text, target=target, start=self.face and self.face.dot())
        x, y, w_, _ = s.rect(h or s.u.GetForegroundWindow())
        self.deck.add(text, at=(x + max(20, w_ // 2 - 220), y + 70), start=self.face and self.face.dot(), **more)

    def player_button(self, what: str) -> None:
        """Buttons of a player without a key of their own. They hide, so the mouse moves over the video first."""
        h = watch.page()
        if not h or not self.brain:
            raise s.Stop(say("Δεν βλέπω βίντεο", "I see no video"))
        self.aim = self.last_h = h
        x, y, w_, hh = s.rect(h)
        for d in (0, 12, 24):
            s.u.SetCursorPos(x + w_ // 2 + d, y + hh // 2 + d)
            time.sleep(.08)
        time.sleep(.5)
        want = {"next": "Press the button for the next episode.", "before": "Go to the previous episode (the episodes button, then that episode).", "skip": "Press the skip button (Παράλειψη) that is on the video now; if there is none, say so.",
                "ad": "Press the button that skips the advertisement (Παράλειψη) if it is there now; if not, say when it will be."}.get(what, self.saying)
        self.brain.ask(want + " (The video itself is black in the picture because it is protected; the buttons are at its bottom: pause, 10 back, 10 on, sound, the title, then next episode (a triangle with a bar), all episodes (stacked cards), subtitles and sound language (speech bubble), speed (dial), full screen. Click by place.)", self.turn)

    leaving = None  # (when, turn) to stop listening because a film plays
    going = False  # a film was just started: full screen when it plays

    playing = ""  # its title
    subs = None  # the last subtitles of the film that plays
    joke = ""

    def funny(self, kind: str) -> None:
        """Now and then, so that it stays funny."""
        if time.time() - self.keep.get("joked", 0) > 900:
            self.keep["joked"] = int(time.time())
            self.answer(scene.joke(kind))

    def begin_film(self) -> None:
        """The film plays: full screen, a joke, and then quiet, so that the film is heard well and not taken for orders."""
        h = watch.started()
        if not h:
            return
        watch.big(h, lambda h, steps: s.run(h, steps, 3, False, False))
        self.follow(True)
        self.answer((self.joke or scene.joke("film")) + say("\nΓια να μου μιλήσεις: Ctrl+Alt+D", "\nTo talk to me: Ctrl+Alt+D"), h=h)
        self.leaving = time.time() + 8, self.turn  # the main loop closes the talk: two threads at it end the program

    def follow(self, new: bool = False) -> None:
        """Keeps the last subtitles while Netflix is open, for "I did not get it"."""
        if self.subs and self.subs.is_alive():
            if not new:
                return
            self.subs.over = True
        if new or any("netflix" in s.plain(s.title(h)) for h in s.windows() if s.exe(h) in spot.BROWSERS):
            self.subs = scene.Subtitles(self.playing)
            self.subs.start()

    def explain(self, text: str) -> None:
        """What just happened in the film, from its last subtitles. The film waits meanwhile."""
        h = watch.page()
        if not h or not self.brain:
            return self.brain and self.brain.ask(text, self.turn)
        if any(p[2] == "True" for p in watch.player("pause")):
            self.back = lambda: self.act("watch", "resume")
        subs = self.subs or scene.Subtitles()
        if "netflix" in s.plain(s.title(h)) and not subs.rows:  # the film is black in a picture: without subtitles there is only guessing
            return self.answer(say("Δεν έχω δει υπότιτλους από αυτή τη σκηνή. Πες «πήγαινε 30 δευτερόλεπτα πίσω», δες τη με υπότιτλους και ξαναρώτα με.",
                                   "I have no subtitles of this scene. Say \"go back 30 seconds\", watch it with subtitles and ask me again."))
        f = s.STATE / "explain.jpg"
        try:
            subs.sheet(h).save(f, quality=88)
            self.brain.photo(f, text, self.turn, f"The person watches a film or series{': ' + subs.title if subs.title else ''}. The picture has its last subtitles (read the left column down, then the right one) and under them the "
                             "window now; the film itself may be black, it is protected. Explain simply what just happened, in at most 45 words, from these subtitles and from what you know for sure about this title up to this scene. "
                             "Speak only about this film, never about another window or an earlier order. No spoilers of what comes later. If the subtitles are too few to know, say so honestly and offer to go back 30 seconds.")
        finally:
            f.unlink(missing_ok=True)

    def offer(self, title: str, why: str, at: list | None, h: int, joke: str = "") -> None:
        self.joke, self.playing, s.film = joke, title, title
        self.film, self.film_at, self.film_xy = title, time.time(), at
        self.answer(f"{title}: {why}".rstrip(": .!") + say(". Το έχεις δει;", ". Have you seen it?"), h=h)

    # --- waiting for something, and lessons
    lookers: list = []
    lesson = None

    def wait_for(self, how: str, what: str) -> str:
        import lookout
        self.lookers = [x for x in self.lookers if x.is_alive()]
        if how == "off":
            for x in self.lookers:
                x.stop()
            self.lookers = []
            return say("Εντάξει, δεν περιμένω άλλο", "All right, I stop waiting")
        if len(self.lookers) >= 3:
            raise s.Stop(say("Περιμένω ήδη τρία πράγματα", "I already wait for three things"))
        h = self.target()
        if s.exe(h) in s.SECRET:
            raise s.Stop(say("Αυτό το παράθυρο δεν το κοιτάω", "I do not look at this window"))

        def tell(text: str) -> None:
            note("waiting ended")
            self.drop.show(self.face and self.face.dot())
            ctypes.windll.user32.MessageBeep(0x40)
            self.answer(text)
        self.lookers.append(lookout.Lookout(self, h, what, tell))
        self.lookers[-1].start()
        return say("Το κοιτάω και θα σου πω", "I keep an eye on it")

    cutting = None  # the film that is edited now
    cut_at = 0.0

    def edit(self, order: str) -> str:
        import cuts
        import shutil
        busy = self.cutting and self.cutting.is_alive()
        if order == "stop":
            if not busy:
                raise s.Stop(say("Δεν κάνω μοντάζ τώρα", "I am not editing now"))
            self.cutting.stop()
            return say("Σταμάτησα το μοντάζ", "I stopped the editing")
        if busy:
            raise s.Stop(say("Κάνω ήδη ένα μοντάζ", "I am editing a video already"))
        if not self.allowed("files"):
            raise s.Stop(say("Δεν έχω άδεια για τα αρχεία", "I may not touch files"))
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise s.Stop(say("Για μοντάζ χρειάζεται το ffmpeg. Τρέξε ξανά την εγκατάσταση", "Editing needs ffmpeg. Run the setup again"))

        def step(text: str) -> None:
            if not self.busy:
                self.drop.send(say=text[:34], mood="work")

        def done(text: str, f) -> None:
            note("editing ended")
            self.drop.show(self.face and self.face.dot())
            self.answer(text)
            if f:
                self.back, self.cut_at = (lambda: [__import__("files").recycle(x) for x in (f, f.with_suffix(".srt")) if x.exists()]), time.time()
                subprocess.Popen(f'explorer.exe /select,"{f}"')
        self.cutting = cuts.Edit(order, step, done)
        self.cutting.start()
        return say("Μοντάζ: ", "Editing: ") + self.cutting.f.name[:24]

    def game_says(self, see: str, text=None) -> None:
        """What the player sees, in the words beside the creature."""
        self.drop.send(say=" ".join(str(text or see).split())[:34], mood="work")

    def play(self, order: str) -> None:
        import play
        if not self.allowed("screen"):
            raise s.Stop(say("Δεν έχω άδεια για την οθόνη", "I may not use the screen"))
        turn, h = self.turn, self.target()
        self.drop.send(say=say("Παίζω. Άγγιξε κάτι και σταματάω", "Playing. Touch anything to stop"), mood="work")
        self.player = play.Player(self, h, order)
        if text := self.player.run(lambda: turn == self.turn):
            self.answer(text)

    def teach(self, how: str, name: str, turn: int) -> str:
        import teach
        if how == "on":
            if not self.allowed("memory"):
                raise s.Stop(say("Δεν έχω άδεια να θυμάμαι", "I may not remember"))
            if self.lesson:
                self.lesson.off = True
            self.lesson = teach.Lesson(name, lambda: (setattr(self, "lesson", None), self.answer(say("Πέρασαν 5 λεπτά, σταμάτησα να κοιτάω", "Five minutes passed, I stopped watching"))))
            self.lesson.start()
            return say("Κοιτάω. Στο τέλος πες «αυτό ήταν»", "Watching. Say \"that's it\" at the end")
        lesson, self.lesson = self.lesson, None
        if not lesson:
            return say("Δεν κοιτούσα κάτι", "I was not watching anything")
        words = lesson.lesson(name)
        if not lesson.steps:
            return say("Δεν είδα κανένα κλικ", "I saw no click")
        self.brain.ask(words, turn, lesson.sheet())
        return ""

    # --- the phone
    far = False
    mixed = False  # the phone added words to the job that runs

    def here(self) -> None:
        """The camera is never opened from the phone: somebody else could sit in front of it."""
        if FAR.get() or self.mixed:
            raise s.Stop(say("Την κάμερα την ανοίγεις μόνο από τον υπολογιστή", "The camera opens only at the computer"))


    def from_phone(self, m: dict) -> None:
        """Runs in the main loop, like the words of the field."""
        if self.drop.link and isinstance(m.get("text"), str) and self.drop.link.mine(m["text"]):
            return
        if "halt" not in m and not self.on:
            if self.button and "agreed" not in self.keep:
                self.drop.loud(say("Άνοιξέ με πρώτα μία φορά στον υπολογιστή", "Open me once on the computer first"), "stop")
                return self.drop.link and self.drop.link.done()
            self.far = True
            try:
                self.switch(True)
            finally:
                self.far = False
        before = self.fresh
        origin = FAR.set(True)
        try:
            self.mixed = self.mixed or self.busy and "text" in m
            self.from_box(m)
        finally:
            FAR.reset(origin)
        if self.drop.link and self.fresh == before:  # it was done on the spot, or added to what runs
            self.drop.link.done()

    def phone(self, how: str) -> str:
        """Connects or forgets the phone. A new code every time, so an old phone is out."""
        import phone
        if old := self.drop.phone:
            self.drop.phone = None
            old.stop()
        self.keep.pop("phone", None)
        self.keep["phone_away"] = how == "away"  # through their own server, or only in the home network
        self.save()
        if how == "off":
            return say("Το κινητό αποσυνδέθηκε", "The phone is disconnected")
        if not self.phone_on(key := __import__("secrets").token_hex(32)):
            return say("Δεν βρήκα δίκτυο σπιτιού για να συνδεθώ", "I found no home network")
        self.keep["phone"] = key
        self.save()
        self.code_ = s.tie(phone.show(self.drop.phone.url()))
        return say("Σκάναρε τον κωδικό με το κινητό σου", "Scan the code with your phone")

    code_ = None

    def phone_on(self, key: str) -> bool:
        import phone

        def seen() -> None:
            if self.code_ and self.code_.poll() is None:
                self.code_.kill()
            note("a phone is connected")
        put = lambda m: self.typed.put({"phone": m})
        at = (self.keep.get("server") or {}).get("url") if self.keep.get("phone_away") else ""
        p = phone.Away(key, put, seen, at) if at else phone.Phone(key, put, seen)
        self.drop.phone = p if p.start() else None
        return bool(self.drop.phone)

    # --- on and off
    def listen(self) -> None:
        if not self.ears or not self.ears.is_alive():
            self.ears = Ears(self.source or ["-f", "dshow", "-audio_buffer_size", "30", "-i", f"audio={microphone()}"])
            self.ears.start()

    def switch(self, on: bool) -> None:
        if on == self.on:
            return
        if on and self.button and "agreed" not in self.keep:
            return self.permit()
        note("open" if on else f"closed after {time.time() - self.last:.0f} s of silence")
        self.on, self.last = on, time.time()
        self.drop.guest = bool(on and self.far and self.drop.link and self.drop.link.wish)
        if on and self.face:
            self.face.place(True)
        self.talked = time.time() if on else 0.0
        if on:
            for pool, model in ((self.t1, self.small), (self.t2, self.turbo)) if can_hear() else ():
                pool.submit(model.ask, bytes(3200))  # load now, not at the first sentence
            free = __import__("local").ON or not __import__("limits").held()  # while they save their limit no Claude is started
            if self.brain and free:
                self.brain.warm()
            if self.allowed("links") and self.button and not __import__("local").ON and free:  # the connections need some seconds: they start now, not at the first question
                self.links = self.links or __import__("links").Links(self)
                threading.Thread(target=self.links.warm, daemon=True).start()
            if not self.drop.guest:
                self.type_box()
            self.follow()
            if self.allowed("mic") and not self.far:  # nobody opens the microphone of the room from another place
                self.hear()
            else:
                self.to_box(ear=False)
            self.drop.show(self.face and self.face.dot())
            if not self.drop.guest:
                threading.Thread(target=self.greet, daemon=True).start()
        else:
            if self.eyes:
                self.eyes.close()
            self.quiet(False)
            self.halt()
            self.gauge.close()
            if self.box:
                self.box.stdin.close()
                self.box = None
            if self.ears:
                self.ears.open = False
            if self.button and self.ears:  # with a button the microphone is really off between conversations
                self.ears.p.kill()
                self.ears = None
            self.drop.hide(self.face and self.face.dot())
        out("LISTENING" if on else "CLOSED")

    def deaf(self, ears) -> None:
        if self.ears is ears and ears:
            self.ears.p.kill()
            self.ears = None
            self.to_box(ear=False)
            self.quiet(False)

    def quiet(self, on: bool) -> None:
        """The music goes down while the microphone is open, and back up after."""
        try:
            duck.down() if on else duck.up()
        except (OSError, ValueError) as e:
            note(f"volume {type(e).__name__}")

    def hear(self) -> None:
        try:
            self.listen()
            self.ears.open = True
            self.to_box(ear=True)
            self.quiet(True)
        except s.Stop:  # typing works without a microphone
            if not self.button:
                raise
            self.to_box(ear=False)

    def type_box(self) -> None:
        """The field under the button, for typing instead of speaking."""
        if not self.face or not self.face.at:
            return
        p = self.box = s.tie(subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("box.py")), json.dumps([*self.face.at, self.face.w, self.face.h, self.face.k])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=QUIET))
        threading.Thread(target=lambda: [self.typed.put(json.loads(x)) for x in p.stdout], daemon=True).start()

    one = threading.Lock()  # the list of skills comes from a thread of its own

    def to_box(self, **m) -> None:
        if p := self.box:
            try:
                with self.one:
                    p.stdin.write(json.dumps(m) + "\n")
                    p.stdin.flush()
            except (OSError, ValueError):
                self.box = None

    def from_box(self, m: dict) -> None:
        self.last = time.time()
        if "off" in m:
            note("the x of the field")
            return self.switch(False)
        if "agree" in m:
            return self.agreed(m["agree"])
        if "skills" in m:  # "/" in the field: they are read only now, and only with the permission
            read = lambda: self.to_box(skills=__import__("skills").short(self.keep.get("skills_last", [])) if self.allowed("skills") else False)
            return threading.Thread(target=read, daemon=True).start()
        if "find" in m:
            seek = lambda: self.to_box(find=m["find"], found=__import__("skills").search(str(m["find"])[:200]) if self.allowed("skills") else [])
            return threading.Thread(target=seek, daemon=True).start()
        if "options" in m:
            give = lambda: self.to_box(options=m["options"], rows=self.choices(str(m["options"])))
            return threading.Thread(target=give, daemon=True).start()
        if "rights" in m:
            return self.permit()
        if "text" not in m and "halt" not in m:
            return
        if "halt" not in m and str(m["text"]).count("/") > 1 and len(line := self.several(str(m["text"]))) > 1:
            self.fresh += 1
            self.hand.submit(self.chain, line, self.turn)
            return self.show(say("Μετά από αυτό που κάνω", "After what I do now") if self.busy else say(f"{len(line)} δουλειές, μία μία", f"{len(line)} jobs, one by one"), "work")
        if "halt" not in m and self.pausing(str(m["text"])):
            return None
        kind, rest = ("stop", "") if "halt" in m else meaning(m["text"])
        if kind == "stop":
            self.halt()
            __import__("hidden").stop()
            self.unwatch()
            return self.show(say("Σταμάτησα", "Stopped"), "stop")
        if kind == "faster" and __import__("crew").hurry():
            return self.show(say("Χοπ χοπ χοπ!", "Chop chop!"), "work")
        if kind in ("faster", "slower"):  # also while something runs: the next step is already in the new speed
            return self.act(kind, rest)
        if self.busy and kind == "command":  # a command is never words for the job that runs: its text may be an address or a key
            if rest.split("\n")[0] in BESIDE:
                threading.Thread(target=contextvars.copy_context().run, args=(self.aside, kind, rest), daemon=True).start()
                return None
            self.hand.submit(self.do, self.turn, kind, rest, m["text"], time.time(), True)
            return self.show(say("Μετά από αυτό που κάνω", "After what I do now"), "work")
        if self.busy and kind not in INSTANT:
            self.adds.put((m["text"], True))
            return self.drop.send(say=say("Το είδα, το αλλάζω", "Got it, changing it"), mood="work")
        self.fresh += 1
        self.hand.submit(self.do, self.turn, kind, rest, m["text"], time.time(), True)

    hold = False  # the job that runs waits, because the person wants to do something themselves

    def pausing(self, text: str, typed: bool = True) -> bool:
        """"Wait a moment, I want to change something" and "go on", while ClaudeDive works in a window."""
        if not (self.busy and self.brain and getattr(self.brain, "flow", None)):
            return False
        now = __import__("stream").held(text.strip().lstrip("/"))
        if now is None and self.hold and __import__("retry").goes(text.strip().lstrip("/")):  # "go on, but leave the last": it goes on, and the words are added to it
            self.adds.put((text.strip().lstrip("/")[:2000], typed))  # first the words, then the job moves again
            self.hold = False
            self.drop.send(say=say("Συνεχίζω", "Going on"), mood="work")
            return True
        if now is None or now is False and not self.hold:
            return False
        self.hold = now
        self.drop.send(say=say("Περιμένω", "I wait") if now else say("Συνεχίζω", "Going on"), mood="yours" if now else "work")
        return True

    went = True  # how the last job ended

    def several(self, text: str) -> list[str]:
        names = [x.name for x in __import__("skills").find()] if self.allowed("skills") else []
        return __import__("chain").split(text, names)

    def chain(self, line: list[str], turn: int) -> None:
        """The commands of one line, one after the other. "Stop" ends them all; one that fails does not."""
        chain = __import__("chain")
        most, bad = chain.MOST, []
        asks = [(p, job) for p in line[:most] if (job := chain.for_helper(p))][:chain.HELPERS] if self.brain and len(line) > 1 else []
        helpers = chain.Helpers(self, [job for _, job in asks], turn) if asks else None  # they work while the hands do the rest
        for p in [x for x in line[:most] if x not in [p for p, _ in asks]]:
            if turn != self.turn:
                break
            self.went = True
            self.do(turn, *meaning(p), p, time.time(), True)
            if not self.went:
                bad.append(p)
        if helpers:
            if turn == self.turn:
                self.show(say("Περιμένω τα ζωάκια", "Waiting for the creatures"), "work")
            bad += helpers.end()
        if turn == self.turn and (bad or len(line) > most):
            self.answer((say("Δεν έγινε: ", "Not done: ") + ", ".join(x[:40] for x in bad) + ". " if bad else "") + (say(f"Κάνω ως {most} μαζί, γράψε τις υπόλοιπες ξανά.", f"I do up to {most} at once, write the others again.") if len(line) > most else ""), hold=12)

    def aside(self, kind: str, rest: str) -> None:
        """Something small next to the running job."""
        try:
            self.act(kind, rest)
        except Exception as e:  # noqa: BLE001 - one bad word must not end the conversation
            self.show(human(str(e) or "error"), "stop")

    which = (0.0, 0, "")  # when ClaudeDive asked for a song, the window and the playlist that is open

    def polite(self, formal: str, friend: str, english: str) -> str:
        """With the name they chose; "κύριε" and "κυρία" are spoken to in the plural."""
        name = self.keep.get("name") or ""
        t = say(formal if re.match(r"κυρι", s.plain(name)) else friend, english)
        return f"{name[0].upper() + name[1:]}, {t}" if name else t[0].upper() + t[1:]

    def song_reply(self, kind: str, rest: str, text: str) -> tuple[str, str, str] | None:
        """The words after "shall I put a song on?". None: it is answered. Only a clear wish starts music."""
        t = " ".join(re.sub(r"[^\w ]", " ", s.plain(text)).split())
        at, h, name = self.which
        self.which = (0.0, 0, "")
        if re.fullmatch(r"(?:οχι|ασ το|αστο|τιποτα|no|nope|oxi)(?: \w+){0,2}", t):
            self.show(say("Εντάξει", "All right"), "done")
            return None
        if re.fullmatch(r"(?:ναι|οκ|ok|βεβαια|αμε|yes|yeah|nai)(?: (?:θελω|βαλε|παρακαλω|ενα|μου|τραγουδι))*", t):
            self.which = (time.time(), h, name)
            self.answer(self.polite("ποιο τραγούδι να βάλω; Πείτε «όποιο να 'ναι» και ξεκινάω την playlist.", "ποιο τραγούδι να βάλω; Πες «όποιο να 'ναι» και ξεκινάω την playlist.", "which song? Say “any” and I start the playlist."), None, h)
            return None
        if re.search(r"\b(?:οποιο|οτι θεσ|ο τι θεσ|οτι θελεισ|τυχαι\w*|ξεκινα την|any|whatever|opoio)\b", t):
            import playlist
            self.show(say("Παίζει η playlist", "The playlist plays") if playlist.runs(playlist.seen(h), name) or playlist.start(h, name) else say("Δεν ξεκίνησε", "It did not start"), "done")
            return None
        if m := re.match(r"\s*(?:ναι|οκ|ok|yes|nai)[\s,.]+(?=\S)", text, re.I):
            text = text[m.end():]
            kind, rest = meaning(text)
        want = rest if kind == "song" else text if kind == "ask" and len(t.split()) < 7 else ""
        if want:
            import playlist
            self.drop.send(say=say("Το ψάχνω εδώ", "Looking here"), mood="work")
            if title := playlist.play(h, want):
                self.show(say("Παίζω: ", "Playing: ") + title[:24], "done")
                return None
        if kind == "ask":
            text += "\n(You just asked which song to put on from Spotify. If this names a song, an artist or a mood: {\"do\": \"παίξε TITLE ARTIST\"}.)"
            rest = text
        return kind, rest, text

    pal = None  # the friendly side, once it was spoken to
    stage = None  # the live scene, while it is on
    # what still goes to ClaudeDive itself while the scene is on; everything else is painted
    BESIDE = {"links", "stop", "close", "stage", "sound", "louder", "quieter", "mute", "next", "previous", "pause", "resume", "play", "laptop", "pet", "tone", "phone", "clock", "timer", "rights", "forget", "remember", "wait", "video", "watch", "web", "screens", "playlist"}

    def paint(self, kind: str, text: str, turn: int) -> bool:
        """True when the words were for the scene."""
        t = s.plain(text)
        if not self.stage or not self.stage.on or kind == "song" and re.match(r"(?:παιξε|play)\b", t) and not re.search(r"ουραν|αστερ|φωτ", t):
            return False
        import stage
        if kind == "revert" or re.fullmatch(r"(?:γυρνα (?:το )?πισω|πισω|οπωσ (?:ηταν|πριν)|αναιρεση|undo)\W*", t):
            self.show(say("Όπως ήταν πριν", "As it was") if self.stage.undo() else say("Αυτή είναι η αρχή", "This is the start"), "done")
            return True
        if kind in self.BESIDE and not stage.quick(t):
            return False
        self.drop.send(say="", mood="work")
        did = self.stage.say(text)
        if did == "pass" and turn == self.turn and (self.by_hand or kind != "ask" or REQUEST.search(t) or not self.moment()):
            return False  # while a song plays, its own words must not start a job on the computer
        out(f"  (scene: {did})")
        self.drop.send(say="", mood="listen")
        return True

    board = None  # words, a list or a diagram over the screen
    clap = ""  # what a clap does, until they say otherwise or it is switched off

    def panel_(self):
        self.board = self.board or __import__("board").Board(self)
        return self.board

    def clapped(self, turn: int) -> None:
        """'Every time I clap, ...': like a sentence of theirs, but never the yes to sending, deleting or paying."""
        if self.clap and self.on and not self.busy:
            text = self.clap
            self.do(turn, *self.meaning(text), text, time.time())

    def unwatch(self) -> None:
        """"Stop" also ends the live watching. Notes of a meeting go on: they end with their own word, or with the microphone."""
        if self.sight:
            self.sight.off, self.sight.goal = True, ""

    def halt(self) -> None:
        self.turn += 1  # whatever waits is dropped, whatever runs stops
        self.deck.clear()
        s.HALT.set()

    # --- understanding
    @staticmethod
    def clear(pcm: bytes) -> bytes:
        """A voice far from the microphone is made louder before it is read."""
        x = np.frombuffer(pcm, np.int16).astype(np.float32)
        x -= x.mean()
        top = float(np.percentile(np.abs(x), 99)) + 1
        return np.clip(x * min(12.0, 9000 / top), -32768, 32767).astype(np.int16).tobytes() if top < 6000 else pcm

    def reply(self, pcm: bytes) -> None:
        """What the person says while a question of ClaudeDive is open. Only a short, clear yes or no counts, read by the exact model."""
        try:
            text = s.plain(self.turbo.ask(pcm)).strip(" .,!;·").replace("'", " ").replace("’", " ")
        except BaseException:
            if self.taking:
                self.spoken = "no"
            raise
        finally:
            self.reading -= 1
        trace(f"answer to the question: {text}")
        if YES.match(text):
            self.spoken = self.spoken if self.taking and self.spoken == "no" else "yes"
        elif NO.match(text) or self.taking and re.search(r"\w", text):  # in the moment after a yes, any other word takes it back
            self.spoken = "no"

    reading, taking = 0, False

    loud, level = {}, 0.0  # how loud each sentence was, and the one that is understood now

    noise = 0.0  # until when the room counts as loud: only words that begin with the name are for ClaudeDive
    stay = 0.0  # until when an answer stays on the screen whatever the room says

    def stray(self, text: str) -> None:
        """Words that were no request. Several of them in a short time mean people or music around."""
        now = time.time()
        if self.stage and self.stage.on or self.pen:  # singing and dictating are not noise
            return
        self.strays.append(now)
        if len([x for x in self.strays if now - x < 75]) >= 4:
            if now > self.noise and not self.busy:
                self.show(say("Έχει φασαρία. Πες πρώτα «Claude», ή γράψε", "It is loud here. Say “Claude” first, or type"), "listen")
            self.noise = now + 240  # quiet for four minutes: as usual again
            note("loud room: only words that begin with the name")

    hinted = 0.0  # when it last said that it was not sure who was meant

    def unsure(self, i: int, text: str, why: str) -> None:
        """Nothing is done with these words. The reason goes to the log, and the person hears of it now and then, or it looks broken."""
        note(f"left alone: {why}")
        if len(text.split()) > 1 and (not i or self.loudly(i, .7)) and time.time() - self.hinted > 40 and not self.busy:
            self.hinted = time.time()
            self.show(say("Για μένα; Πες πρώτα «Claude»", "For me? Say “Claude” first"), "listen")

    def loudly(self, i: int, part: float) -> bool:
        """As near as the person usually speaks. True also while that is not known yet."""
        usual, level = self.keep.get("voice", []), self.loud.get(i, 0.0)
        return len(usual) < 5 or not level or level >= part * sorted(usual)[len(usual) // 2]

    def moment(self) -> str:
        """Why the words that were just heard may not be for ClaudeDive. "" when nothing speaks against it."""
        usual, why = self.keep.get("voice", []), []
        if len(usual) >= 5 and self.level and self.level < 0.4 * sorted(usual)[len(usual) // 2]:
            why.append("the voice was much quieter than the person usually is, so perhaps far away")
        try:
            if any(st == 1 for name, st, _ in spot.sessions() if name in spot.BROWSERS):
                why.append("a video plays on this computer, the words may be its own")
        except OSError:
            pass
        return "; ".join(why)

    pieces: dict = {}  # (sentence, where it ended) -> the words of that part, already read

    def piece(self, at: tuple, pcm: bytes) -> None:
        """Words while the person still speaks: they are shown, and a program that was named comes to the front. Nothing else is done before the sentence is whole."""
        if self.question or self.reading or not self.on:
            return
        self.reading = True
        self.t1.submit(self.sofar, at, self.clear(pcm), self.turn)

    reading = False

    def sofar(self, at: tuple, pcm: bytes, turn: int) -> None:
        most = self.small.size * 2
        try:
            text = heard(self.small.ask(pcm[-most:]))  # of a long sentence only its end is shown
        finally:
            self.reading = False
        if turn != self.turn or not self.on or not self.allowed("mic"):  # taken back while it was read
            return
        self.pieces = {} if len(pcm) > most else {at: text}
        if not text or time.time() < self.noise and not called(text):
            return
        if not self.busy and not self.moment():
            self.drop.send(say=text if len(text) <= 34 else "…" + text[-33:].split(" ", 1)[-1], mood="listen")
        if self.pieces:
            self.lead(text)

    def early(self, i: int, pcm: bytes, spoke: float) -> None:
        x = np.abs(np.frombuffer(pcm, np.int16).astype(np.float32))
        note(f"heard {len(x) / RATE:.1f} s, voice {np.percentile(x, 95):.0f}, room {np.percentile(x, 15):.0f}")
        self.loud[i] = float(np.percentile(x, 95))
        self.loud.pop(i - 20, None)
        pcm = self.clear(pcm)
        if self.question:
            self.reading += 1  # from now on, not only when it is its turn
            self.t2.submit(self.reply, pcm)
            return
        self.newest = i
        self.heard[i] = (self.t1.submit(self.understand, i, pcm, spoke), spoke)
        self.heard.pop(i - 20, None)

    def passed(self, i: int) -> bool:
        """It was only a breath: the person went on, and a longer piece of the same sentence has come."""
        return self.newest > i and i not in self.ended

    LEAD = re.compile(r"(?:claude,? )?(?:ανοιξε|μπεσ|πηγαινε|open|go to)(?: μου)?(?: (?:το|τη|την|στο|στη|στην|the))? (.{2,24}?) (?:και|να|and|to)\b")

    def lead(self, text: str) -> None:
        """'Άνοιξε το Excel και…': the program comes to the front at the first breath, while the rest is still being said. Only a program that is installed, and only that."""
        m = self.LEAD.match(s.plain(text))
        if not m or self.busy or self.far or not self.on or time.time() < self.noise or self.moment() or time.time() - self.__dict__.get("led", 0.0) < 8:
            return
        want = s.plain(app(m[1].strip()))
        if any(s.plain(a["Name"]) == want for a in desk.fitting(want)[:3]):
            self.led = time.time()
            threading.Thread(target=self.ahead, args=(want,), daemon=True).start()

    @staticmethod
    def ahead(name: str) -> None:
        try:
            desk.open_app(name)
        except (s.Stop, OSError):
            pass  # the whole sentence comes in a moment and does it again

    def words_of(self, i: int, pcm: bytes) -> str:
        end = time.time() + 0.9  # the exact model starts when the pause is longer than one inside a sentence, so no work piles up
        while time.time() < end and i not in self.ended and not self.passed(i) and not (self.ears and self.ears.id == i and self.ears.still >= 45):
            time.sleep(0.02)
        return "" if self.passed(i) else self.turbo.ask(pcm)

    def heard_out(self, i: int) -> None:
        """This sentence is done with. The microphone may be closed by now, when the keys were let go."""
        if ears := self.ears:
            ears.used = i

    def understand(self, i: int, pcm: bytes, spoke: float):
        if self.passed(i):
            return None
        t0 = time.time()
        same = self.pieces.get(self.ears.ends.get(i)) if self.ears else None  # read already, in the gap before this pause
        text = self.quick[i] = same if same else heard(self.small.ask(pcm))
        self.quick.pop(i - 20, None)
        self.lead(text)
        kind, rest = meaning(text)
        if kind in ("ask", "song") and (guess := misheard(text)):
            kind, rest = guess, text
        trace(f"quick {time.time() - t0:.1f} s [{kind}] {text}")
        out(f"heard in {time.time() - t0:.2f} s: {kind}")
        known = kind == "stop" or kind == "open" and self.there(rest) or kind == "command" and rest.startswith("tv\n")  # said near the microphone, these do no harm
        if time.time() < self.noise and not called(text) and not (known and self.loudly(i, .8)):
            self.heard_out(i)
            self.stray(text)
            self.unsure(i, text, "loud room, without the name")
            return None
        if kind == "stop":
            self.halt()
            __import__("hidden").stop()
            self.unwatch()
            self.heard_out(i)
            out("STOPPED by voice")
            self.show(say("Σταμάτησα", "Stopped"), "stop")
            return None
        if kind in ("faster", "slower"):
            self.heard_out(i)
            self.act(kind, rest)
            return None
        if kind in INSTANT:
            self.heard_out(i)
            self.level = self.loud.get(i, 0.0)
            self.hand.submit(self.do, self.turn, kind, rest, text, spoke)
            return None
        if len(pcm) < 6 * RATE * 2 and kind in ("click", "show", "circle", "open", "save", "paste") and self.exact(kind, rest):
            return text
        if kind in ("ask", "song") and not self.busy and self.ears and self.ears.still >= 30:  # they did not just take a breath: what can begin already, begins: nothing is done before the exact words are there
            if self.stage and self.stage.on:
                self.stage.begin(text)
            elif self.brain and kind == "ask":
                self.side.submit(self.brain.prepare)
        return self.t2.submit(self.words_of, i, pcm)  # names and sentences need the exact model

    @staticmethod
    def there(name: str) -> bool:
        """Exactly the name of a program that is installed."""
        try:
            return s.plain(app(name)) in {s.plain(a["Name"]) for a in desk.apps()}
        except (s.Stop, OSError):
            return False

    def exact(self, kind: str, rest: str) -> bool:
        """The quick model's words name exactly one thing that is there."""
        if kind in ("save", "paste"):
            return True
        if kind == "open":
            return s.plain(app(rest)) in {s.plain(a["Name"]) for a in desk.apps()}
        want = s.plain(rest)
        return any(s.plain(c["name"]) == want for c in s.controls(self.target()))

    def simple(self, kind: str, rest: str, text: str) -> bool:
        """A short sentence that says exactly one known thing runs at once. Everything else is understood by Claude."""
        if kind in FIXED or not self.brain:
            return True
        if len(text.split()) > 6:
            return False
        try:
            return self.exact(kind, rest) if kind in ("open", "click", "show", "circle") else kind in ("web", "window", "laptop", "windows")
        except (s.Stop, OSError):
            return False

    def added(self, turn: int, first, i: int) -> None:
        """Words that come while Claude works: they change the running job instead of waiting for its end."""
        try:
            text = first.result()
            if text is None:
                return
            text = text.result() if isinstance(text, Future) else text
            text = heard(text or self.quick.get(i, ""))
        except Exception as e:
            return note(f"error {type(e).__name__} in added")
        if turn != self.turn or not re.search("[a-zα-ωά-ώ]", text.lower()):
            return
        kind, rest = meaning(text)
        if kind == "command" and rest.split("\n")[0] in BESIDE:
            return self.aside(kind, rest)
        if kind in ASIDE:  # it has nothing to do with the running job: both go on
            try:
                return self.act(kind, rest)
            except Exception as e:
                note(f"error {type(e).__name__} in added")
                return self.show(human(str(e) or "error"), "stop")
        if not called(text) and (not self.loudly(i, .55) or not REQUEST.search(s.plain(text)) and not CHANGE.search(s.plain(text)) and not re.match(r"(?:και|επισησ|and|also)\b", s.plain(text))):
            self.stray(text)
            return trace("talk in the room while a job runs: left alone")
        if self.pausing(text, False):
            return None
        t, job = s.plain(text), s.plain(self.brain.goal.split("\n")[0]) if self.brain and getattr(self.brain, "goal", "") else ""
        if len(t.split()) < 2 and not CHANGE.search(t) or difflib.SequenceMatcher(None, t, job).ratio() > .62:
            return trace("said again, or nothing new: the job goes on")
        self.adds.put((text, False))
        self.drop.send(say=say("Σε άκουσα, το αλλάζω", "Heard you, changing it") if CHANGE.search(t) else say("Σε άκουσα, συνεχίζω", "Heard you, going on"), mood="work")

    LIMITS = re.compile(r"\b(?:αλλα|χωρισ|μονο|εκτοσ|but|not|don.?t|never|without|only|except|nicht|ohne|aber|pas|sans|mais|sin|pero|non|senza|nao|sem)\b")  # words that belong to the job before them

    @staticmethod
    def changes(text: str) -> bool:
        return bool(CHANGE.search(s.plain(text)) or Live.LIMITS.search(s.plain(text)))  # "but do not send it" stops the answer that is on its way

    def more(self) -> str:
        """What the person said meanwhile, for the job that runs."""
        out = []
        while not self.adds.empty():
            text, typed = self.adds.get()
            out.append(text + ("" if typed else " (heard by a microphone; if it is plainly talk with somebody else, ignore it)"))
        return "\n".join(out)

    def final(self, i: int) -> None:
        if i in self.heard:
            self.fresh += 1
            self.ended.add(i)
            if self.busy:
                self.side.submit(self.added, self.turn, self.heard.pop(i)[0], i)
                return
            self.waiting += 1
            self.hand.submit(self.finish, self.turn, *self.heard.pop(i), i)

    def finish(self, *a) -> None:
        self.waiting -= 1
        try:
            self.finish_it(*a)
        except Exception as e:  # nothing the person said may end in silence
            note(f"error {type(e).__name__} in finish")
            self.show(say("Κάτι δεν πήγε καλά, πες το ξανά", "Something went wrong, say it again"), "stop")

    def finish_it(self, turn: int, first, spoke: float, i: int = 0) -> None:
        try:
            text = first.result()
            if text is None:
                return None  # already done from the quick words
            text = text.result() if isinstance(text, Future) else text
            text = text or self.quick.get(i, "")
        except Exception as e:
            note(f"error {type(e).__name__} in understand: {str(e)[:80]}")  # never in silence: once a module that failed to load made it deaf
            self.show(say("Κάτι δεν πήγε καλά μέσα μου", "Something broke inside me"), "stop")
            return out(f"NOT DONE: {type(e).__name__}: {e}")
        if not re.search("[a-zα-ωά-ώ]", text.lower()):  # other alphabets: the model lost its way
            text = self.quick.get(i, "")
        before, self.part = self.part if time.time() - self.part_at < 30 and turn == self.part_turn else "", ""
        text = f"{before} {text}".strip()
        if not text:
            trace("nothing was heard")
            if self.button and turn == self.turn:
                self.show(say("Δεν το άκουσα καλά, πες το ξανά", "I did not catch that, say it again"), "stop")
            return None
        text, other = heard(text), self.quick.get(i, "")
        kind, rest = meaning(text)
        if kind in ("ask", "song", "stop") and (guess := misheard(text)):
            kind, rest = guess, text
        if kind == "ask" and len(text) < 600:  # people stop and go on: the pieces are one request
            end = time.time() + 12
            while time.time() < end and not self.waiting and self.ears and self.ears.open and self.ears.talking:
                time.sleep(0.03)
            if self.waiting and turn == self.turn:
                self.part, self.part_at, self.part_turn = text, time.time(), turn
                return None
        if kind in ("ask", "song") and not before and other:  # the quick model sometimes hears a plain command better
            k2, r2 = meaning(other)
            if k2 in ("window", "tab", "web", "newcode", "screens", "clock", "timer", "laptop", "windows"):
                kind, rest, text = k2, r2, other
        if kind in ("ask", "song") and not called(text) and not REQUEST.search(s.plain(text)):
            self.stray(text)
        self.other = other if not before and s.plain(other) != s.plain(text) else ""
        trace(f"exact {time.time() - spoke:.1f} s after the last word [{kind}] {text}")
        self.level = self.loud.get(i, 0.0)
        self.do(turn, kind, rest, text, spoke)
        trace(f"done {time.time() - spoke:.1f} s after the last word", True)

    # --- acting
    film_xy = None  # where its picture is
    film, film_at = "", 0.0  # the title that was just offered
    back = None  # how to put back the last thing, when that is simple
    hand_at = 0.0  # when the person typed last
    aim = 0  # the window this request is about, when it is not the one in front
    last_h = 0  # where the last work was done
    saying = ""

    @staticmethod
    def seen(h: int) -> bool:
        """The middle of this window can be seen, on any monitor."""
        if not h or not s.u.IsWindowVisible(ctypes.c_void_p(h)) or s.u.IsIconic(ctypes.c_void_p(h)):
            return False
        x, y, wide, tall = s.rect(h)
        s.u.WindowFromPoint.restype = s.u.GetAncestor.restype = ctypes.c_void_p
        for fx_, fy in ((.5, .5), (.3, .3), (.7, .7), (.25, .75)):
            if s.u.GetAncestor(ctypes.c_void_p(s.u.WindowFromPoint(s.w.POINT(int(x + wide * fx_), int(y + tall * fy)))), 2) == h:
                return True
        return False

    def around(self) -> list[int]:
        """Every window the person can see now, on all monitors, that may be used; the one of the last work first."""
        found = [h for h in s.windows() if s.exe(h) not in s.SECRET | s.NO_HANDS | {"explorer", "code", "cursor", "windsurf"} and s.title(h) and self.seen(h)]
        return sorted(found, key=lambda h: h != self.last_h)

    def opened(self) -> list[int]:
        """Every window that may be read, also one behind others. A minimised one draws nothing."""
        return [h for h in s.windows() if s.exe(h) not in s.SECRET | s.NO_HANDS | {"explorer", "code", "cursor", "windsurf"} and s.title(h) and not s.u.IsIconic(h)
                and (s.exe(h) not in s.BROWSERS or self.allowed("browsers"))]

    def hidden(self) -> list[int]:
        """The minimised windows that may be used: they are open, so nothing is opened a second time."""
        return [h for h in s.windows() if s.exe(h) not in s.SECRET | s.NO_HANDS | {"explorer", "code", "cursor", "windsurf"} and s.title(h) and s.u.IsIconic(h)
                and (s.exe(h) not in s.BROWSERS or self.allowed("browsers"))]

    def private(self, exe: str) -> bool:
        """Programs whose windows are painted over in a picture of a whole monitor."""
        return not exe or exe in s.SECRET | s.NO_HANDS or exe in ("code", "cursor", "windsurf") and not self.allowed("code")

    def target(self) -> int:
        h = s.u.GetForegroundWindow()
        if self.aim and s.u.IsWindowVisible(ctypes.c_void_p(self.aim)) and not s.u.IsIconic(ctypes.c_void_p(self.aim)):
            return self.aim
        if h and s.exe(h) in ("code", "cursor", "windsurf") and self.allowed("code"):
            # people leave the editor in front and speak about what is on the other monitor
            if not CODING.search(self.saying) and (other := self.around()):
                return other[0]
            return h  # to look at; what is written goes through coder.py
        if not h or s.title(h) == "screen-copilot" or s.control(h) or s.exe(h) in s.SECRET | s.NO_HANDS:
            others = [w for w in s.windows() if s.exe(w) not in s.SECRET | s.NO_HANDS | {"explorer"} and not s.u.IsIconic(w)]
            if not others and (small := self.hidden()):  # everything is minimised: the one they speak about, else the last one
                others = sorted(small, key=lambda x: not (s.plain(s.exe(x)) in self.saying or any(len(w_) > 3 and w_ in self.saying for w_ in re.findall(r"\w+", s.plain(s.title(x))))))[:1]
                s.Hands.front(SimpleNamespace(h=others[0], pid=s.pid_of(others[0])))
                time.sleep(.4)
            if not others:
                raise s.Stop(say("Άνοιξε πρώτα το πρόγραμμα", "Open the app first"))
            h = others[0]
        return h

    before = None  # the last command that makes sense twice

    def act(self, kind: str, rest: str) -> None:
        with s.by_person(self.direct):
            return self.act_now(kind, rest)

    def act_now(self, kind: str, rest: str) -> None:
        many = 12 if re.search(r"τερμα|πολυ|τελοσ|αρχη|bottom|top", s.plain(rest)) else 2 if "λιγ" in s.plain(rest) else 5
        step = None
        if kind == "revert":
            if self.did and (not self.back or self.did_now):
                return self.unwind()
            if not self.back:
                return self.brain.ask(rest, self.turn) if self.brain else None
            back, self.back = self.back, None
            back()
            return self.show(say("Όπως ήταν πριν", "As it was"), "done")
        if kind == "unwind":
            return self.unwind()
        if kind not in ("watch", "clear", "look", "clock", "recall", "faster", "slower", "again"):
            self.back = None  # only the very last thing is put back
        if kind == "again":
            if not self.before:
                raise s.Stop(say("Δεν έχω κάτι να ξανακάνω", "Nothing to repeat"))
            return self.act(*self.before)
        if kind not in ("faster", "slower"):
            self.before = (kind, rest) if kind in ("down", "up", "undo", "louder", "quieter", "next", "click") else None
        if kind in ("remember", "forget", "recall"):
            return self.memory(kind, rest)
        if kind in ("faster", "slower"):
            self.speed = self.keep["speed"] = min(6.0, max(0.5, self.speed * (1.8 if kind == "faster" else 1 / 1.8)))
            self.save()
            self.show(say("Πιο γρήγορα", "Faster") if kind == "faster" else say("Πιο αργά", "Slower"), "work")
        elif kind == "playlist":
            import playlist
            how, _, want = rest.partition("|")
            self.drop.send(say=say("Ένα λεπτό", "One moment"), mood="work")
            did, name, h = playlist.visit(how, want)
            if h and how == "go":
                if s.u.IsIconic(ctypes.c_void_p(h)):
                    s.u.ShowWindow(ctypes.c_void_p(h), 9)
                s.u.SetForegroundWindow(ctypes.c_void_p(h))
            if did == "none":
                return self.show(say("Δεν βρίσκω αυτή την playlist", "I cannot find that playlist"), "stop")
            if did == "there":
                self.which = (time.time(), h, name)
                return self.answer(self.polite(f"είστε ήδη στην {'αγαπημένη σας playlist' if not want else 'playlist ' + name}. Θέλετε να βάλω κάποιο τραγούδι από αυτά;",
                                               f"είσαι ήδη στην {'αγαπημένη σου playlist' if not want else 'playlist ' + name}. Θέλεις να βάλω κάποιο τραγούδι από αυτά;",
                                               f"you are already in {'your favourite playlist' if not want else name}. Shall I put one of these songs on?"), None, h)
            self.show({"went": say("Ορίστε η playlist", "Here is the playlist"), "plays": say("Παίζει ήδη", "It plays already"), "started": say("Παίζει η playlist", "The playlist plays")}[did], "done")
        elif kind == "song":
            self.drop.send(say=say("Το βάζω", "Putting it on"), mood="work")
            rest = song(rest, bool(re.search(r"spotify|σποτιφα[ιη]", s.plain(self.saying))))
            self.funny("song")
        elif kind == "watch":
            if rest == "what":
                h = watch.page()
                name = re.sub(r"^\(\d+\) | - YouTube.*$| - Google Chrome$", "", s.title(h)) if h else ""
                return self.show(name[:60] or say("Δεν παίζει κάτι", "Nothing is playing"), "done")
            press = lambda h, steps: s.run(h, steps, 3, False, False)
            if rest == "full" and not watch.page():
                return self.show(monitors.act("max", self.target()), "done")  # no video: the window itself
            said, back = watch.do(rest, press) if rest not in ("ask", "before", "ad") else ("", "")
            if not said:  # a button that has to be seen
                return self.player_button(rest)
            self.show(said, "done")
            self.back = (lambda: self.act("watch", back)) if back else None
            self.follow()
        elif kind == "explain":
            self.explain(rest)
        elif kind == "video":
            self.drop.send(say=say("Το βάζω στο YouTube", "Putting it on YouTube"), mood="work")
            video(rest)
            self.funny("video")
        elif kind == "film":
            old = [x for x in s.windows() if s.exe(x) == "msedge" and s.plain(s.title(x)) == "netflix"]  # one Netflix window, not a pile of them
            browse(SEARCH["netflix"] + quote(rest))
            h = beside("netflix", old)
            for x in old if h else []:
                s.u.PostMessageW(ctypes.c_void_p(x), 0x10, 0, 0)
            time.sleep(4)  # the pictures of the titles
            if not h:
                raise s.Stop(say("Το Netflix δεν άνοιξε", "Netflix did not open"))
            note(f"film page {s.title(h)} {s.rect(h)}")
            self.aim = self.last_h = h
        elif kind == "web":
            self.drop.send(say=say("Ανοίγω τη σελίδα", "Opening the page"), mood="work")
            if "/fbx" in rest or "/logos/" in rest:
                s.game = time.time() + 1800
            browse(*rest.split(" "))
        elif kind == "window":
            what, h = rest.split()
            h = int(h) or (self.target() if what not in ("minall", "restall", "again") else 0)
            if what == "close" and s.exe(h) in ("code", "claude", "cursor") and not self.may(s.Ask("", "Χ " + s.title(h)[:40]), h):
                raise s.Stop(say("Εντάξει, το άφησα ανοιχτό", "All right, left open"))
            self.show(monitors.act(what, h), "done")
            if what in ("min", "minall"):
                self.back = lambda: monitors.act("again" if what == "min" else "restall", 0)
        elif kind == "tab":
            h = self.target()
            s.run(h, [{"keys": rest, "approved": rest}], self.speed, False, False)
        elif kind == "clock":
            days = "Δευτέρα Τρίτη Τετάρτη Πέμπτη Παρασκευή Σάββατο Κυριακή".split() if GREEK else "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
            now = time.localtime()
            self.answer(say(f"Είναι {time.strftime('%H:%M', now)}, {days[now.tm_wday]} {now.tm_mday}/{now.tm_mon}", f"It is {time.strftime('%H:%M', now)}, {days[now.tm_wday]} {now.tm_mday}/{now.tm_mon}"))
        elif kind == "timer":
            n, unit, about = rest.split("|")
            size = NUMBER.get(n) or float(n)
            wait = size * (1 if re.match("δευτ|sec", unit) else 3600 if re.match("ωρ|hour", unit) else 60)

            def ring() -> None:
                self.drop.show(self.face and self.face.dot())
                self.answer(say("Ώρα! ", "Time! ") + (about or say("Πέρασαν ", "It has been ") + f"{n} {unit}"))
                for _ in range(3):
                    ctypes.windll.user32.MessageBeep(0x40)
                    time.sleep(0.7)
            clock = threading.Timer(wait, ring)
            clock.daemon = True
            clock.start()
            self.show(say(f"Θα σου πω σε {n} {unit}", f"I tell you in {n} {unit}")[:34], "done")
        elif kind == "off":
            if not self.may(s.Ask("", say("Κλείσιμο του υπολογιστή", "Shut down") if rest == "off" else say("Επανεκκίνηση", "Restart")), 0, "command", say("Ό,τι δεν έχεις αποθηκεύσει μπορεί να χαθεί", "Unsaved work may be lost")):
                raise s.Stop(say("Εντάξει, μένει ανοιχτός", "All right, it stays on"))
            subprocess.Popen(["shutdown", "/s" if rest == "off" else "/r", "/t", "5"], creationflags=QUIET)
        elif kind == "screens":
            self.drop.send(say=say("Αλλάζω οθόνες", "Moving windows"), mood="work")
            self.show(monitors.do(*monitors.parse(s.plain(rest)), self.target()), "done")
            if monitors.parse(s.plain(rest))[0] == "swap":
                self.back = lambda: monitors.do("swap", "", "", 0)
        elif kind == "newcode":
            self.drop.send(say=say("Ανοίγω νέο VS Code", "Opening a new VS Code"), mood="work")
            coder.studio(None)
        elif kind == "send":
            m = SEND.match(s.plain(rest).rstrip(" .!;,·").replace("'", " ").replace("’", " ").replace("  ", " "))
            return self.post(re.sub(r"^ \w+ (?:(?:τον|την|το) )?", "", m["to"]) if m and m["to"] else "")
        elif kind == "key":
            step = {"keys": rest}
        elif kind == "closed":
            return self.show(say(f"Χωρίς παράθυρο, τρέχει πίσω: {rest}", f"No window, runs behind: {rest}") if running(rest) else say(f"Είναι ήδη κλειστό: {rest}", f"Already closed: {rest}"), "done")
        elif kind == "make":
            return self.craft(*rest.split("|", 1), self.turn)
        elif kind == "command":
            return __import__("commands").do(self, *rest.split("\n", 1), self.turn)
        elif kind == "skills":
            return self.skill(*rest.split("\n", 2), self.turn)
        elif kind == "dev":
            return self.coding(*rest.split("|", 1))
        elif kind == "today":
            return self.today(*rest.split("|", 1))
        elif kind == "slides":
            self.slides = self.slides or __import__("slides").Slides(self)
            return self.told(self.slides.begin())
        elif kind == "daily":
            if rest.startswith("add|") and __import__("papers").kind(rest.split("|", 3)[3]):  # one that writes a file looks at the permissions first
                return self.routine("", self.turn, rest[4:])
            return self.day(*rest.split("|", 1))
        elif kind == "digits":
            return self.numbers(*rest.split())
        elif kind == "jobs":
            return self.job(*rest.split("|", 1))
        elif kind == "eyes":
            return self.eye(*rest.split("|", 1), self.turn)
        elif kind == "links":
            if rest == "again":
                got = self.linked_last[1] if time.time() - self.linked_last[0] < 1800 else say("Δεν έχω κάποια απάντηση να δείξω", "There is no answer to show")
            else:
                got = self.linked(rest)
            self.stay = time.time() + 30  # words from the room do not wipe it
            return self.answer(got, hold=min(40, 12 + len(got) / 12))
        elif kind == "crowd":
            self.noise = time.time() + (1800 if rest == "on" else -1)
            self.strays.clear()
            return self.show(say("Εντάξει, ακούω μόνο ό,τι ξεκινά με «Claude»", "All right, I listen only to what begins with “Claude”") if rest == "on"
                             else say("Ωραία, σε ακούω πάλι κανονικά", "Good, I listen as usual again"), "done")
        elif kind == "chat":
            return self.chat(*rest.split(" ", 1))
        elif kind == "then":
            name, rest = rest.split("\n", 1)
            self.act("open", name)
            want, end = desk.find_app(name)[0]["Name"], time.time() + 8
            while time.time() < end and s.plain(want) not in s.plain(s.title(s.u.GetForegroundWindow())):
                time.sleep(0.1)
            time.sleep(0.4)  # the text field takes the keyboard a moment after the window
            kind, rest = meaning(rest)
            if kind == "type" and s.exe(s.u.GetForegroundWindow()) == "notepad":
                self.step(self.target(), {"keys": "ctrl+n"})  # a page of its own: never into, or over, a note that is already there
                time.sleep(0.5)
            return self.brain.ask(rest, self.turn) if kind == "ask" and self.brain else self.act(kind, rest)
        elif kind == "open":
            try:
                desk.open_app(app(rest))
            except s.Stop as e:  # no app: a file, folder or shortcut with exactly this name
                if "has no app" not in str(e) or not self.allowed("files") or not (f := [x for x in files.find(rest) if s.plain(x.stem) == s.plain(rest) or s.plain(x.name) == s.plain(rest)]):
                    raise s.Stop(say(f"Δεν βρήκα «{rest[:20]}»", f"I did not find “{rest[:20]}”")) if "has no app" in str(e) else e from None
                self.files("open", {"name": str(f[0])})
        elif kind in ("pause", "resume"):
            if playing() is not (kind == "resume"):  # one key does both, so it is pressed only when it changes something
                press = lambda what: spot.track(what) or desk.media("play", 1)
                press("pause" if kind == "pause" else "play")
                self.back = lambda: press("play" if kind == "pause" else "pause")
            self.show(say("Σταμάτησα τη μουσική", "Music paused") if kind == "pause" else say("Η μουσική συνεχίζει", "Music goes on"), "done")
        elif kind in ("next", "previous") and (now := spot.track(kind, bool(re.search(spot.THING, rest)))):
            self.show(now[:60], "done")
            self.back = lambda: spot.track("previous" if kind == "next" else "next")
        elif kind in desk.MEDIA:
            desk.media(kind, 4 if kind in ("louder", "quieter") else 1)
            if other := {"louder": "quieter", "quieter": "louder", "next": "previous", "mute": "mute"}.get(kind):
                self.back = lambda: desk.media(other, 4 if kind in ("louder", "quieter") else 1)
        elif kind == "rights":
            return self.permit()
        elif kind == "camera":
            return self.photo(rest)
        elif kind == "sound":
            how = spot.parse_other(rest) or spot.parse(rest) or spot.parse_plain(rest)
            last, at = self.__dict__.get("sound", (None, 0.0))
            if spot.parse_other(rest):
                way = spot.other
            elif spot.parse(rest):
                way = spot.change
            elif re.search(spot.COMPUTER, " " + rest):
                way = None
            else:  # no program named: the one whose sound was changed just now
                way = last if time.time() - at < 600 else None
            self.sound = way, time.time()
            if said := way and way(how):
                was = way.was
                self.show(said, "done")
                self.back = lambda: way(str(was))
            elif way and re.search(r"spotify|σποτιφα[ιη]", rest):
                raise s.Stop(say("Το Spotify δεν είναι ανοιχτό", "Spotify is not open"))
            else:  # nothing of its own to change: the sound of the computer
                if how[0] in "+-":
                    desk.media("louder" if how[0] == "+" else "quieter", 4)
                else:
                    laptop.do("volume", how)
                self.show(say("Έγινε στον ήχο του υπολογιστή", "Done on the computer's sound"), "done")
        elif kind == "doctor":
            return self.doctor(rest)
        elif kind == "engine":
            if rest != "?":
                self.keep["model"] = rest
                self.save()
                self.brain.use(rest)
                threading.Thread(target=self.brain.warm, daemon=True).start()
            self.show(say("Δουλεύω με το ", "I work with ") + self.brain.quick.capitalize(), "done")
        elif kind == "lang":
            lang.choose(rest)
            self.keep["lang"] = rest
            self.anew = self.on
            self.born = 0.0
            self.show(lang.OWN[rest], "done")
        elif kind == "laptop":
            what, arg = laptop.parse(rest)
            if (what, arg) in (("wifi", "off"), ("airplane", "on"), ("sleep", "")) and not self.may(s.Ask("", what.title()), 0):
                raise s.Stop(say("Εντάξει, δεν το άλλαξα", "All right, not changed"))
            if what == "key":
                return self.step(self.target(), {"keys": arg})
            self.told(laptop.do(what, arg))
        elif kind == "windows":
            what, arg = windows.parse(rest)
            if what == "paper" and (arg == "scene" or arg.startswith("make ")):
                return self.wallpaper(arg, self.turn)
            was = "light" if what == "theme" and windows.read("apps") == 1 else "dark"
            self.system(what, arg)
            if what == "theme" and was != arg:
                self.back = lambda: self.system("theme", was)
        elif kind == "code":
            self.code(*coder.parse(rest))
        elif kind == "files":
            self.files(*files.parse(rest))
        elif kind == "wait":
            self.drop.tell("done", own=self.wait_for(*rest.split("|", 1)))
        elif kind == "teach":
            if words := self.teach(*rest.split("|", 1), self.turn):
                self.drop.tell("done", own=words)
        elif kind == "phone":
            self.drop.tell("done", own=self.phone(rest))
        elif kind == "board":
            how, _, words = rest.partition("|")
            b = self.panel_()
            if how == "write":
                b.write(words)
            elif how == "clear" or words == "off" and not b.sketch:
                b.close()
            elif words == "on":
                b.start()
                self.show(say("Ακούω και ζωγραφίζω", "I listen and draw"), "done")
            else:
                b.sketch = False  # the diagram stays until it is sent away
                self.show(say("Τέλος. «Σβήσε τον πίνακα» για να φύγει", "Done. “Clear the board” takes it away"), "done")
        elif kind == "claps":
            how, _, words = rest.partition("|")
            if how == "on":  # a clap later would no longer know that the phone asked for it
                self.here()
            self.clap = words if how == "on" else ""
            self.show(say("Με κάθε παλαμάκι: ", "With every clap: ") + words if self.clap else say("Τα παλαμάκια δεν κάνουν τίποτα πια", "Claps do nothing any more"), "done")
        elif kind == "pal":
            how, _, said = rest.partition("\n")
            if how.startswith("look"):
                self.here()
            self.pal = self.pal or __import__("pal").Pal(self)
            if self.pal.do(how, said, self.turn) == "order":
                return self.brain.ask(said, self.turn) if self.brain else None
        elif kind == "artifact":
            __import__("artifacts").do(self, *rest.split("\n", 1))
        elif kind == "extras":
            __import__("extras").do(self, rest)
        elif kind == "vault":
            __import__("vault").do(self, rest)
        elif kind == "booth":
            if not self.allowed("booth"):
                self.permit()
                raise s.Stop(say("Άνοιξε το «Photo Booth Pro» στις άδειες και πες το ξανά", "Turn on “Photo Booth Pro” in the permissions and say it again"))
            self.here()
            self.show(__import__("booth").do(self, rest), "done")
        elif kind == "cuts":
            self.show(self.edit(rest), "work")
        elif kind == "game":
            self.play(rest)
        elif kind == "capture":
            self.show(__import__("capture").do(rest, self.target() if rest.startswith("film") else 0), "done")
        elif kind == "stage":
            import stage
            if rest == "close":
                if self.stage and self.stage.on:
                    self.stage.close()
                    return self.show(say("Έκλεισα τη σκηνή", "The visualizer is closed"), "done")
                return self.show(say("Δεν είναι ανοιχτή", "It is not open"), "done")
            self.stage = self.stage or stage.Stage()
            self.stage.open("here" in rest)
            self.back = self.stage.close
            self.show(say("Πες ή τραγούδα τι να ζωγραφίσω", "Say or sing what to paint"), "done")
        elif kind == "pet":
            self.creature(__import__("pet").parse(s.plain(rest)) or ["come"])
        elif kind == "tone":
            part = tone.where(s.plain(rest))
            new, was = next(iter(part.values())) if part else tone.parse(s.plain(rest)), (self.keep.get("tone", []), self.keep.get("pet_color", []))
            if new == ["now"]:
                new = [min(tone.PAIRS, key=lambda n: sum((a - b) ** 2 for a, b in zip(tone.PAIRS[n][1], fx.tint("listen", time.time())[1])))]

            def wear(names: list, skin: list) -> None:  # the creature and the drop are one body: both change
                self.keep["tone"], self.keep["pet_color"] = names, skin
                self.save()
            part = part or {"pet": new, "other": new}
            wear(part.get("other", was[0]), (part["pet"] or ["all"]) if "pet" in part else was[1])
            self.back = lambda: wear(*was)
            self.show(say("Έγινε, άλλαξα χρώμα", "Done, new colour") if len(part) == 1 or part["pet"] != part["other"] else say("Όλα τα χρώματα", "All colours") if not new else say("Έγινε, μόνο αυτό", "Done, only this one") if len(new) == 1 else say("Έγινε, μόνο αυτά", "Done, only these"), "done")
        elif kind == "look":
            self.deck.change(**{a: min(2.0, max(0.75, b * self.deck.look.get("size", 1.0))) if a == "size" else b for a, b in look(rest, True).items()})
            self.keep["card"] = self.deck.look
            self.save()
        elif kind == "clear":
            self.deck.clear()
            (s.STATE / "clear").write_text("x")
        elif kind in ("down", "up"):
            step = {"scroll": -many if kind == "down" else many}
        elif kind in KEYS:
            step = {"keys": KEYS[kind]}
        elif kind == "type":
            step = {"type": rest}
            if direct.not_ours(self.target(), self.saying, self.ours):  # never into a document of the person, unless they say "here"
                self.step(self.target(), {"keys": "ctrl+n"})
                time.sleep(1.6 if s.exe(self.target()) == "winword" else 0.6)
        else:
            h = self.target()
            at, c = control(h, rest)
            step = {"click": at, "say": f"{say(*REAL.WORDS['click'])}: {c['name'][:26]}"} if kind == "click" \
                else {"circle" if kind == "circle" else "box": c["rect"], "text": c["name"][:40], "for": 6}
        if step:
            if s.exe(self.target()) in ("code", "cursor", "windsurf"):
                raise s.Stop(say("Εδώ πες μου: «πες στο Claude Code να…», «τρέξε npm …» ή «γράψε κώδικα που…»", "Here say: “tell Claude Code to…”, “run npm …” or “write code that…”"))
            self.step(self.target(), step)
            if kind == "type" and s.exe(h := self.target()) in direct.DOCS:
                time.sleep(0.1)
                self.ours[h] = direct.flat(direct.page(h) or "")
        out(f"DID: {kind} {rest}".rstrip())

    did, did_now, ours = [], False, {}  # what the last job changed, each with its way back

    def unwind(self) -> None:
        """Puts back everything the last job changed, the newest first, and names what cannot be put back."""
        jobs, self.did, self.back = self.did, [], None
        if not jobs:
            return self.show(say("Δεν έχω κάτι να γυρίσω", "Nothing to put back"), "stop")
        good, left = 0, []
        if self.brain:
            self.brain.known().wrong()
        for name, way in reversed(jobs):
            if s.HALT.is_set():
                raise s.Stop("stopped by voice")
            try:
                done = bool(way and way())
            except (s.Stop, OSError):
                done = False
            good += done
            if not done:
                left.append(name)
        if not left:
            return self.show(say("Όλα όπως ήταν πριν", "All as it was"), "done")
        names = ", ".join(f"«{n}»" for n in dict.fromkeys(left[:5]))
        self.told((say(f"Γύρισα {good}. ", f"Put back {good}. ") if good else "") + say(f"Αυτά δεν γυρίζουν μόνα τους: {names}", f"These do not go back by themselves: {names}"))

    def save(self) -> None:
        if self.keep.get("vault"):
            __import__("vault").sync(self)
        KEEP.write_text(json.dumps(self.keep, ensure_ascii=False, indent=1), encoding="utf-8")

    called = False  # the person asked for the creature

    @staticmethod
    def dive(x: int, y: int, word: str = "") -> None:
        """The creature jumps into its pool. A program of its own, so it is still seen when this one has ended."""
        if not fx.calm() and (word != "bye" or splash()):
            subprocess.Popen([sys.executable, str(Path(__file__).with_name("dive.py")), str(x), str(y), *([word] if word else [])], creationflags=QUIET,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def creature(self, what: list[str]) -> None:
        """What was asked of the creature, in the words of pet.parse."""
        import pet
        if what[:1] == ["away"]:
            return self.send_away(what[1])
        if what == ["come"] and time.time() < self.keep.get("pet_away", 0):
            return self.call_back()
        self.keep["pet_away"], pet.AWAY = 0, False
        if what == ["hide"]:
            self.keep["pet"] = False
            if self.drop.pet:
                self.drop.pet.go()
        else:
            self.keep["pet"] = True
            if what[0] in ("sit", "walk"):
                self.keep["pet_sit"] = self.drop.pet.rest(what[1]) if what[0] == "sit" and self.drop.pet else None
                self.keep["pet_walk"] = what[0] == "walk"
                if self.drop.pet:
                    self.drop.pet.go()
            elif what != ["come"]:
                self.keep["pet_color"] = [] if what == ["own"] else what
            self.called = bool(self.keep.get("pet_walk")) and not self.drop.out()
        self.save()
        self.show(say("Πίσω στο κουμπί", "Back to the button") if what == ["hide"] else say("Κάθομαι εδώ", "Sitting here") if what[0] == "sit" else say("Έρχεται", "Coming") if what[0] in ("come", "walk") else say("Έγινε, άλλαξα χρώμα", "Done, new colour"), "done")

    def send_away(self, how: str) -> None:
        """The creature is gone for today (until five in the morning) or until it is called. ClaudeDive goes on: button, keys and icon work."""
        import pet
        t = time.localtime()
        self.keep["pet_away"] = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + (t.tm_hour >= 5), 5, 0, 0, 0, 0, -1)) if how == "today" else 9e12
        pet.AWAY = True
        self.save()
        if self.drop.pet and self.drop.pet.out:
            self.dive(*self.face.dot(), "later")
            if fx.calm():
                self.drop.pet.go()
            else:
                self.drop.pet.hold = time.time() + 0.45  # until the dive has its first picture
        self.show(say("Τα λέμε αύριο!", "See you tomorrow!") if how == "today" else say("Κρύβομαι. Πες «έλα πίσω»", "Hiding. Say “come back”"), "done")

    def call_back(self) -> None:
        import pet
        at = self.keep.get("pet_sit") or [s.u.GetSystemMetrics(0) - 160, s.u.GetSystemMetrics(1) - 160]
        self.dive(int(at[0]) + 40, int(at[1]) + 30)
        self.keep["pet_away"], pet.AWAY, self.keep["pet"] = time.time() + (0 if fx.calm() else 2.9), False, True  # it comes out when the water is still again
        self.save()
        self.show(say("Γύρισα!", "I am back!"), "done")

    def doctor(self, complaint: str) -> None:
        import doctor
        self.show(say("Εξετάζω τον εαυτό μου", "Examining myself"), "work")
        if __import__("report").asked(complaint):
            return self.answer(doctor.paper(say), hold=25)
        found = doctor.examine(say)
        told = doctor.tell(found, say)
        if not complaint and not any(x[0] == "bad" for x in found):
            return self.answer(told)
        self.answer(told if any(x[0] != "ok" for x in found) else say("Δεν βρήκα κάτι χαλασμένο. Θα το δει το Claude Code", "I found nothing broken. Claude Code will look at it"))
        order = doctor.hand(found, complaint)
        if not order[0] or not self.sure("claude", say("Διόρθωσε το ClaudeDive. Η αναφορά είναι στο doctor.md", "Repair ClaudeDive. The findings are in doctor.md"), str(doctor.HERE.parent)):
            raise s.Stop(say("Εντάξει, δεν το άνοιξα", "All right, not opened"))
        doctor.before()  # a copy, so that a repair can be taken back
        coder.window(order, doctor.HERE.parent)
        self.show(say("Το Claude Code το κοιτάει", "Claude Code is looking at it"), "done")
    plug, ring = 0.0, None
    anew, born = False, 0.0  # it starts again by itself, open: another language was chosen

    def greet(self) -> None:
        """Says hello on the label, by the hour and with the name the person chose. The first time it asks for that name."""
        turn, name = self.turn, self.keep.get("name", "")
        day = 5 <= time.localtime().tm_hour < 12
        hello = say("Καλημέρα" if day else "Καλησπέρα", "Good morning" if day else "Good evening") + (f" {name}" if name else "") + "!"
        self.naming = not name
        time.sleep(0.3)
        words = ((hello, 2.2), (say("Πώς θες να σε λέω;", "What shall I call you?") if not name else say("Τι θες να κάνουμε σήμερα;", "What shall we do today?"), 0))
        if self.pen:
            self.naming, words = False, ((say("Τι να γράψω στο Claude Code;", "What shall I write there?"), 4),)
        for text, wait in words:
            if self.on and turn == self.turn:
                self.drop.send(say=text[:34], mood="listen")
            end = time.time() + wait
            while time.time() < end and self.on and turn == self.turn:
                time.sleep(0.03)

    def call(self, text: str) -> bool:
        """'λέγε με bro', or the answer to 'Πώς θες να σε λέω;'. True when a name was taken."""
        asked, self.naming = self.naming, False
        m = re.match(r"(?:(?:να )?με λεσ|λεγε με|φωναζε με|να με φωναζεισ|θελω να με λεσ|call me)\s+(.{2,24})$", s.plain(text).strip(" .!"))
        if m:
            name = text.strip(" .!")[m.start(1):m.end(1)]
        elif asked and len(text.split()) <= 3 and meaning(text)[0] == "ask" and not REQUEST.search(s.plain(text)) and not re.search(r"[;?]", text):
            name = text.strip(" .!")
        else:
            return False
        self.keep["name"] = name[:24]
        self.save()
        self.show(say(f"Χάρηκα, {name}!", f"Nice to meet you, {name}!"), "done")
        return True

    def lately(self, text: str) -> None:
        """Keeps the last requests on this computer, so it knows tomorrow what was done today. Nothing that looks secret."""
        text = text.split("\n")[0].strip()[:100]
        if self.allowed("memory") and text and not s.hush(text) and not re.search(r"κωδικ|password|\bpin\b|iban|καρτα[σ]? (?:μου|τραπεζ)|αφμ|\d{6,}", s.plain(text)):
            self.keep["recent"] = [*self.keep.get("recent", []), f"{time.strftime('%d/%m %H:%M')} {text}"][-15:]
            self.save()

    def memory(self, kind: str, rest: str) -> None:
        if self.keep.get("vault"):
            __import__("vault").sync(self)
            if kind == "forget":
                __import__("vault").forget(self)
        known = self.keep["remember"]
        if kind == "recall":
            return self.answer("\n".join([*known, *(x[12:] for x in self.keep.get("recent", [])[-5:])]) or say("Δεν θυμάμαι κάτι ακόμα", "Nothing yet"))
        if kind == "remember" and not self.allowed("memory"):
            raise s.Stop(say("Η μνήμη είναι κλειστή. Γράψε «άδειες»", "Memory is off. Type “permissions”"))
        self.keep["remember"] = [*known, rest[:200]][-30:] if kind == "remember" else []
        if kind == "forget":
            for x in ("look", "look_on", "habits", "rules"):
                self.keep.pop(x, None)
            self.keep["recent"], self.keep["apps"], self.keep["routines"], self.keep["known"], self.keep["menus"], self.keep["voice"] = [], {}, {}, [], {}, []
        self.save()
        if self.brain:
            self.brain.stop()  # it starts again with the new rules
        self.show(say("Το θυμάμαι", "I will remember") if kind == "remember" else say("Τα ξέχασα όλα", "All forgotten"), "done")

    def photo(self, text: str) -> None:
        """One photo after a visible 3-2-1, one answer on a card, and the photo is gone."""
        self.here()
        if not self.allowed("camera"):
            raise s.Stop(say("Η κάμερα είναι κλειστή. Γράψε «άδειες»", "The camera is off. Type “permissions”"))
        if not self.brain:
            raise s.Stop("only with --brain")
        f = s.STATE / f"photo-{time.time_ns()}.jpg"
        try:
            s.camera(f, 0)
            self.show(say("Το διαβάζω", "Reading it"), "work")
            self.brain.photo(f, text, self.turn)
        finally:
            f.unlink(missing_ok=True)

    def pause_over(self, turn: int, h: int) -> bool:
        """The person took the mouse. True when they let go and nothing else changed, so the work can go on."""
        new, end = self.fresh, time.time() + 25
        self.drop.send(say=say("Δικό σου, περιμένω", "Yours, I wait"), mood="yours")
        while time.time() < end and turn == self.turn and new == self.fresh and self.on:
            if (s.k.GetTickCount() - s.Hands.last_input()) & 0xFFFFFFFF > 1800:
                if self.target() != h:
                    return False  # they went on to something else
                self.drop.send(say=say("Συνεχίζω", "Going on"), mood="work")
                return True
            time.sleep(0.05)
        return False

    def show(self, text: str, mood: str) -> None:
        self.drop.send(say=text[:34], mood=mood)
        self.ready_at = time.time() + 1.4

    def do(self, turn: int, kind: str, rest: str, text: str, spoke: float, typed: bool = False) -> None:
        if turn != self.turn:
            return
        s.HALT.clear()
        self.mixed = False
        self.by_hand = typed
        typed = typed or time.time() < self.ptt  # the keys were held while it was said: that is meant for ClaudeDive, but it is still not typed
        self.way = None
        __import__("once").USED.clear()
        self.hand_at = time.time() if typed else self.hand_at
        if self.pen and (time.time() - self.pen_at > 120 or kind in FIXED - {"ask", "type", "look"}):
            self.pen = False
        if self.pen:
            kind, rest = "ask", text
            text = (f"{text}\n(These words are for Claude Code in the project that is open in VS Code. Answer with exactly one line "
                    "{\"code\": \"draft\", \"text\": \"...\"}: the same wish as a clear, complete prompt in their language, with nothing they did not say. No folder, no other step.)")
        elif not self.simple(kind, rest, text):
            kind, rest = "ask", text
        if not typed and DRAUGHT.search(s.plain(text)):
            return note("left alone: a window of the room")
        if time.time() - self.which[0] < 40:
            if not (now := self.song_reply(kind, rest, text)):
                return
            kind, rest, text = now
        far = "" if typed else self.moment()
        if not typed and self.brain and kind not in HARMLESS and not (kind == "watch" and rest == "pause") and (far or doubtful(kind, text, time.time() - self.talked < 40)):
            kind, rest = "ask", text  # a film or somebody in the room may have said it: Claude decides
        if self.brain and re.match(r"(οχι|λαθοσ|δεν ηθελα|αναιρεσ|no\b|wrong)", s.plain(text)):
            self.brain.known().wrong()
        if kind in ("ask", "undo") and self.back and time.time() - self.cut_at < 180 and re.fullmatch(r"(?:claude )?(?:αναιρεσε|αναιρεση|ακυρωσε|undo)(?: (?:το|it))?\W*", s.plain(text)):
            kind = "revert"  # the last thing was an edited video, not something in this window
        if kind in ("ask", "undo") and any(way for _, way in self.did) and re.fullmatch(r"(?:claude )?(?:αναιρεσε|αναιρεση|παρ(?:ε)? το πισω|γυρνα το πισω|γυρισε το πισω|undo)(?: το| αυτο| it| that)?", s.plain(text).split("\n")[0].strip(" .!;,")):
            kind, rest = "unwind", text  # its own last job, which the undo of the program may not know
        self.direct = kind != "ask"
        self.did_now = kind == "ask" or self.did_now and kind in ("revert", "unwind")
        self.aim, self.saying = 0, s.plain(text)
        cut = self.brain and self.brain.unfinished  # "go on" is about the job that was cut, not about the music
        if (self.thought and time.time() - self.talked < 90 or cut and kind == "resume" and time.time() - cut[3] < 1800) and (kind == "resume" and re.fullmatch(r"(συνεχισε|continue)\W*", s.plain(text)) or kind == "again" and not self.before):
            kind, rest = "ask", text  # go on with what we were doing, not with the music
        if self.film and time.time() - self.film_at < 300:  # the answer to "have you seen it?"
            said, title = " ".join(s.plain(text).strip(" .,!;·?").replace("'", " ").split()), self.film
            if NEW.match(said):
                self.film = ""
                self.going = True
                kind, rest = "ask", f"I have not seen {title}. Its page is open now. Press its play button (Αναπαραγωγή / Play, the white one) by its place in the picture. If the page of {title} did not open, click its picture and look again. If Netflix asks who is watching, only tell me to choose."
                h = next((h for h in s.windows() if s.exe(h) == "msedge" and "netflix" in s.plain(s.title(h))), 0)
                if h and self.film_xy:
                    self.drop.send(say=say("Το βάζω", "Putting it on"), mood="work")
                    try:
                        s.run(h, [{"click": self.film_xy}], self.speed, False, False)
                        time.sleep(2.5)
                    except s.Stop as e:
                        note(f"film {str(e)[:60]}")
            elif SEEN.match(said):
                self.film = ""
                self.keep["seen"] = [*self.keep.get("seen", []), title][-80:]
                self.save()
                kind, rest = "ask", f"I have already seen {title}. Offer another one of the same kind that you can see in this Netflix page and that is not in this list: {', '.join(self.keep['seen'])}. Scroll down and look when none is left."
            if kind == "ask" and not self.film:
                text, typed = rest, True
                self.aim = next((h for h in s.windows() if s.exe(h) == "msedge" and "netflix" in s.plain(s.title(h))), 0)
        if self.tour and __import__("tour").reply(self, text):
            return
        given = self.given[1] and (kind in ("ask", "cuts", "files", "pal", "explain") or kind == "command" and rest.startswith("text\n") or kind in ("open", "show") and s.plain(rest).strip() in ("το", "τα", "it", "them"))  # other commands are not about the file
        if self.wish and kind != "command":  # "/create" and then, in a sentence of its own, what for
            if time.time() - self.wish[1] < 90 and kind in ("ask", "make", "skills", "pal", "code", "web") and not text.lstrip().startswith("/"):
                kind, rest = "command", f"{self.wish[0]}\n{text}"
            self.wish = None
        if kind == "ask" and self.keep.get("tv") and self.allowed("tv") and (tv := __import__("tv")).about(text) and (how := tv.guess(self, text)):
            kind, rest = "command", f"tv\n{how}"  # said in a way that no rule knows
        if kind == "ask" and self.pal and self.pal.waits(text):  # the answer to what it asked a moment ago
            kind, rest = "pal", "more\n" + text
        elif kind == "ask" and self.pal and self.pal.goes_on(text):  # still the same talk
            kind, rest = "pal", "chat\n" + text
        elif kind == "pal" and not typed and rest.startswith("chat") and time.time() - self.talked > 60 and not re.search(r"claude|κλο[νυ]?ν?τ|κλωντ", s.plain(text)):
            kind, rest = "ask", text  # heard, without the name and out of nowhere: the check for talk in the room comes first
        elif kind != "pal" and self.pal:
            self.pal.until = 0
        if kind == "ask" and self.subs and self.subs.is_alive() and scene.ASKS.search(s.plain(text)):
            kind, rest = "explain", text
        if kind not in ("stop", "close"):
            self.thought = kind == "ask"
        if kind in ("ask", "song", "type") and look(text, self.deck.fresh()):
            kind, rest = "look", text
        elif kind in ("ask", "camera", "recall") and (typed or time.time() > self.stay or called(text)):
            self.deck.clear()
        self.ready_at = 0
        self.to_box(busy=True)
        try:  # a request that hangs leaves the line of code where it hangs in a file, nothing else
            if not self.stuck:
                s.STATE.mkdir(exist_ok=True)
                self.stuck = (s.STATE / "stuck.txt").open("w", encoding="utf-8")
            faulthandler.dump_traceback_later(180, file=self.stuck)
        except (OSError, ValueError):
            pass
        try:
            if kind == "close":
                return self.switch(False)
            if self.slides and self.slides.on and (how := __import__("slides").quick(s.plain(text))):
                got = self.slides.do(how)
                return self.show(got, "done") if got else None
            if self.board and self.board.on:
                if self.board.sketch and kind not in ("board", "stop", "close", "unwind", "sound", "louder", "quieter", "mute", "pause", "rights"):
                    return self.board.hear(text)
                if time.time() - self.board.at < 600 and self.board.state.get("kind") != "map" and kind != "revert" and (how := __import__("board").look(s.plain(text))):
                    return self.board.change(how)
            if self.stage and self.stage.on and self.paint(kind, text, turn):
                return
            if kind == "ask":
                if not typed and not self.button and not REQUEST.search(s.plain(text)):  # with the button the person opened it to talk to it
                    if time.time() - self.talked > 45 or len(text.split()) > 16:
                        return out("(talk, not a request)")
                    text += "\n(If it is clearly said to somebody else, answer {\"say\": \"\"}.)"
                if not typed and not REQUEST.search(s.plain(text)) and time.time() - self.hand_at < 15:
                    return self.unsure(0, text, "talk while the person types")
                if not typed:
                    text += self.brain.heard(far, time.time() - self.talked < 40) if self.brain else ""
                if not typed:
                    text += f"\n(Heard by a microphone that writes {lang.NAME} badly: a word that makes no sense is another word that sounds like it. \"κλοντ\", \"κλοντίνα\" is Claude, \"VS Cone\" is VS Code."
                    text += (f" A second hearing of the same words: \"{self.other}\"" if self.other else "") + ")"
                self.talked = time.time()
                self.drop.send(say="", mood="work")  # only its own answers are written, not what the person said
                if not self.brain:
                    return out(f"ASK: {text}")
            if self.call(text):
                return
            if kind == "command" and rest.split("\n")[0] == "resume" and self.brain and (cut := self.brain.unfinished) and time.time() - cut[3] < 1800:  # a job like any other: it can be stopped, changed and gone on with again
                more = rest.partition("\n")[2].strip()
                kind, text = "ask", lang.say("συνέχισε", "go on") + (", " + more if more else "")
            if kind != "command" and self.keep.get("home") and (scene := __import__("home").find(self, text)):
                kind, rest = "command", f"home\n{scene}"
            if given and __import__("given").handle(self, text.split("\n")[0], turn):
                __import__("today").note(self, "command", text, rest)
                return tally("given", time.time() - spoke)
            wish = text
            for left in (2, 1, 0):
                h = self.target() if kind in ("ask", "click", "type", "down", "up", *KEYS) else 0
                try:
                    self.last_h = h or self.last_h
                    self.busy = kind in ("ask", "links", "eyes", "make", "skills", "command")
                    self.brain.ask(wish, turn) if kind == "ask" else self.act(kind, rest)
                    if self.going:
                        self.going = False
                        self.begin_film()
                    break
                except s.Stop as e:  # a simple command is repeated only if nothing of it was done
                    if kind in ("circle", "show", "click", "open", "song", "files", "then", "send") and e.code != 3 and left and self.brain \
                            and re.search("Δεν (?:βρ|έχ|υπάρχ)|No '|did not find|no control called|matches|has no app", str(e)):
                        kind = "ask"  # the quick rule did not get it: Claude thinks about what the person means
                        wish = f"{text}\n(The quick way did not work: {str(e)[:120]}. Think what the person really means.)"
                        continue
                    if e.code != 3 or not left or not h or kind != "ask" and "nothing was done" not in str(e) or not self.pause_over(turn, h):
                        raise
                    if kind == "ask" and self.brain and (cut := self.brain.unfinished) and time.time() - cut[3] < 60:  # with all their words and what is done already
                        wish = lang.say("συνέχισε", "go on")
                        continue
                    wish = ("The person took the mouse for a moment and let go. Look at the new picture, keep what is already there and finish "
                            f"the request: {text}")
            if kind not in ("stop", "close", "recall", "remember", "forget", "rights") and not (kind == "command" and rest.split("\n")[0] in OWN):
                self.lately(text)
                __import__("today").note(self, kind, text, rest)
                if kind == "ask" and self.brain and (seen := getattr(self.brain.proof, "report", None)) and seen.blind and (told := seen.words()):
                    self.drop.send(say=told.split(" ✓")[0][:160], mood="done") if self.brain.proof.held else self.answer(told, hold=9)
                if self.tour and rest.split("\n")[0] != "tour":
                    __import__("tour").after(self)
                tally(kind, time.time() - spoke)
                if kind not in ("pal", "ask") and (offer := __import__("pal").often(self, kind, text)):
                    self.answer(offer, hold=14)
            if not typed and self.level and (kind != "ask" or self.did_now and self.brain and self.brain.job):  # it was the person: this is how loud they are
                self.keep["voice"] = [*self.keep.get("voice", []), round(self.level)][-20:]
                self.save()
            out(f"  ({time.time() - spoke:.2f} s after the last word)")
        except s.Stop as e:
            self.went = False
            tally(kind, time.time() - spoke, str(e) or "stopped")
            if str(e):
                told = human(str(e)) if human(str(e)) != str(e) else str(e).split(": ", 1)[-1]
                self.show(told.split("\n")[0], "yours" if e.code == 3 else "stop")
                if kind == "ask" and e.code != 3 and self.brain and (cut := self.brain.unfinished) and time.time() - cut[3] < 5 and turn == self.turn:
                    done = sum(not re.match(r'\{"(?:say|look|wait|until)"|seen: ', x) for x in cut[1])
                    self.answer(told + "\n" + __import__("retry").stopped(done)) if done else None
                elif "\n" in told or len(told) > 34 and (kind in ("files", "windows") or re.search("[α-ω]", told)):
                    self.answer(told)
                out(f"NOT DONE: {text} ({e})")
        except Exception as e:  # one bad sentence must not end the conversation
            self.went = False
            tally(kind, time.time() - spoke, type(e).__name__)
            self.show(human(str(e) or "error"), "stop")
            where = e.__traceback__
            while where.tb_next:
                where = where.tb_next
            note(f"error {type(e).__name__} in {Path(where.tb_frame.f_code.co_filename).name}:{where.tb_lineno}")
            out(f"NOT DONE: {type(e).__name__}: {e}")
        finally:
            faulthandler.cancel_dump_traceback_later()
            self.busy = False
            cut = self.brain.unfinished if kind == "ask" and self.brain else None
            late = self.more()
            if late and cut and time.time() - cut[3] < 5 and (turn != self.turn or self.changes(late) or not REQUEST.search(s.plain(late))):  # what was said while it stopped belongs to it, for "continue"
                self.brain.unfinished = (__import__("retry").more(cut[0], late), *cut[1:])
            elif late and turn == self.turn:  # said in the very last moment
                FAR.set(FAR.get() or self.mixed)
                self.hand.submit(self.do, turn, "ask", late, late, time.time(), "(heard by a microphone" not in late)
            self.to_box(busy=False)
            if self.drop.link:
                self.drop.link.done()
            self.ready_at = self.ready_at or time.time() + 0.7

    # --- the loop
    def loop(self, start_open: bool = False) -> None:
        if self.button:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateMutexW.restype, k.CloseHandle.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
            only = k.CreateMutexW(None, False, "screen-copilot-button")
            if ctypes.get_last_error() == 183:
                k.OpenEventW.restype = ctypes.c_void_p
                if ring := k.OpenEventW(2, False, "screen-copilot-icon"):  # the one that runs opens and listens
                    k.SetEvent(ctypes.c_void_p(ring))
                else:
                    wake()
                return out("the button is already there")
            k.CreateEventW.restype = ctypes.c_void_p
            self.ring = ctypes.c_void_p(k.CreateEventW(None, False, False, "screen-copilot-icon"))
            k.GetTickCount64.restype = ctypes.c_uint64
            if PRESSED and k.GetTickCount64() > 180000:  # not when the computer just started: then nobody pressed anything
                k.SetEvent(self.ring)
        __import__("pet").AWAY = time.time() < self.keep.get("pet_away", 0)
        face = self.face = __import__("pet").One(self, __import__("button").Face()) if self.button else None
        if not self.button:
            self.listen()
        out("READY: " + ("the button in the Claude window" if self.button else "two claps") + " or Ctrl+Alt+D; Esc twice ends")
        if start_open:
            self.switch(True)
        if self.keep.get("phone"):
            self.phone_on(self.keep["phone"])
        try:
            self.drop.link = __import__("bridge").start(self) if self.button else None
        except (ImportError, OSError, ValueError):  # the usual case: ClaudeDive on its own
            pass
        held, ending, spot, softer = False, 0.0, None, 0.0
        self.drop.hush = time.time() + 20 if "--quiet" in sys.argv else 0.0
        self.born, look_at = newest(), time.time() + 5
        if lang.OTHER:  # texts that nobody translated yet: once, in the background
            threading.Thread(target=lang.build, args=(lang.CODE,), daemon=True).start()
        self.quiet(False)  # if it was closed by force the last time
        if self.button:
            self.watch = __import__("recall").Watch(self)
            self.watch.start()
            if __import__("modes").now(self) == "gaming":
                self.drop.hush = time.time() + 12 * 3600
        catch, down, rest, quiet, seen = False, 0.0, (0, 0, 0.0), None, 0
        while time.time() < self.until or self.button:
            kind, x = "", None
            pause = 0.015 if face and (self.on or face.pet.lively) else 0.03
            try:
                kind, x = self.ears.q.get(timeout=pause if face else 0.05) if self.ears else (time.sleep(pause), None)
            except queue.Empty:
                if self.button and self.ears and not self.ears.is_alive():
                    self.ears = None
                    if self.on and not self.source and time.time() - self.plug > 8:  # a headset was pulled out or plugged in: the one Windows uses now
                        self.plug = time.time()
                        time.sleep(.6)
                        self.hear()
                        if self.ears:
                            continue
                    self.to_box(ear=False)  # no microphone: typing goes on
                    self.show(say("Δεν έχω μικρόφωνο", "No microphone"), "stop")
                elif self.ears and not self.ears.is_alive() and not ending:
                    self.drop.send(say=say("Δεν έχω μικρόφωνο", "No microphone"), mood="stop")
                    time.sleep(1.5)
                    raise s.Stop("the microphone stopped")
            if self.ring and k.WaitForSingleObject(self.ring, 0) == 0:  # the icon was pressed
                if not self.keep.get("pet", True) and not (face and face.at):
                    threading.Thread(target=wake, daemon=True).start()  # with the button alone: it lives in the Claude window
                if self.drop.guest:
                    self.switch(False)
                self.switch(True)
            if s.u.GetAsyncKeyState(0x1B) & 1 and self.on | (not self.button):
                if s.Hands.last_input() == s.Hands.mine:
                    continue  # this Esc was pressed by ClaudeDive itself, in some app
                if time.time() - self.esc < 1:
                    if not self.button:
                        break
                    self.switch(False)
                self.esc = time.time()
            if self.leaving and time.time() > self.leaving[0]:
                if self.on and self.turn == self.leaving[1]:
                    self.switch(False)
                self.leaving = None
            keys = all(s.u.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x44))  # Ctrl+Alt+D; with Space the Claude app opens its own box
            if keys and not held or face and face.step(self.on and not self.drop.guest):
                if self.drop.guest:  # it was only working for the other program: now the person calls it
                    self.switch(False)
                self.switch(not self.on)
                if keys and self.on:
                    down = time.time()
                    self.to_box(focus=1)  # typing works at once, like in a search field
            if down and not keys:
                if time.time() - down > .7 and self.on and self.ears:  # held while speaking: the microphone closes with the keys
                    self.ptt = time.time() + 9
                    quiet = (time.time() + 1.3, self.ears)
                down = 0.0
            if quiet and time.time() > quiet[0]:  # here and not in a thread of its own: the loop uses the microphone too
                self.deaf(quiet[1])
                quiet = None
            words_ = all(s.u.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x57))  # Ctrl+Alt+W: the marked words
            if self.button and catch and not words_ and not any(s.u.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x57)):  # when the keys are up again, or Ctrl+C would arrive as Ctrl+Alt+C
                self.hand.submit(self.catch, catch)
                catch = False
            if words_ and not catch and s.exe(at_ := s.u.GetForegroundWindow() or 0) not in ("photoshop", "illustrator", "indesign") and not s.ours(at_):  # there these keys close every file
                catch = at_
            if (at_ := s.u.GetForegroundWindow() or 0) != seen:
                seen = at_
                if at_ and s.exe(at_) and not s.ours(at_) and s.title(at_) != "screen-copilot":
                    self.fore = at_
            if (n := s.u.GetClipboardSequenceNumber()) != self.clip[0]:
                self.clip = (n, time.time() if self.clip[0] else 0.0)
            p_ = s.w.POINT()
            s.u.GetCursorPos(ctypes.byref(p_))
            if (p_.x, p_.y) != rest[:2]:
                rest = (p_.x, p_.y, time.time())
            elif self.button and .4 < time.time() - rest[2] < .6 and s.exe(over := __import__("point").under(p_.x, p_.y)) and not s.ours(over):
                self.pointed = (p_.x, p_.y, time.time(), over)
            held = keys
            while not self.typed.empty():
                m = self.typed.get()
                if "mic" in m and self.drop.link and self.ears:  # the microphone belongs to the other program now
                    self.ears.p.kill()
                    self.ears = None
                    self.to_box(ear=False)
                    self.quiet(False)
                elif "mic" not in m:
                    self.from_phone(m["phone"]) if "phone" in m else self.from_box(m)
            if face and face.at and self.box and face.at != spot:
                spot = face.at
                self.to_box(at=[*spot, face.w, face.h, face.k])
            if kind == "clap" and self.clap and self.on:
                self.last = time.time()
                self.hand.submit(self.clapped, self.turn)
            elif kind == "clap" and self.button:
                pass  # claps are for the mode without a button; a song has claps too
            elif kind == "clap":
                if x == 2 and not self.on:
                    self.switch(True)
                elif self.on and time.time() - self.last > 1:
                    self.switch(False)
            elif kind == "level":
                self.drop.send(level=round(x, 2))
                if self.stage:
                    self.stage.voice = max(self.stage.voice, min(1.0, x))
                if face:
                    face.level = x
                    self.to_box(level=round(x, 2))
            elif kind == "part":
                self.last = time.time()
                self.piece(*x)
            elif kind == "early":
                self.last = time.time()
                self.early(*x, self.last - 0.2)
            elif kind == "final":
                self.final(x)
            elif kind == "end" and self.source:  # a real microphone also ends when it is closed, and that is not the end of the program
                ending = time.time() + 5  # a test file ended: let the last sentence finish
            if ending and time.time() > ending:
                break
            if self.ready_at and time.time() > self.ready_at:
                self.ready_at = 0
                if self.on:
                    self.drop.ready()
            if not self.on and self.small.p and time.time() - self.last > 300:  # give the memory back
                self.small.stop()
                self.turbo.stop()
                if self.links:
                    self.links.stop()
                if self.brain:
                    self.brain.stop()
            if self.on and self.ears and self.ears.open and time.time() > softer:  # a program that started to play in the meantime
                softer = time.time() + 1.5
                self.quiet(True)
            if self.on and time.time() - self.last > (900 if self.stage and self.stage.on or self.maker and self.maker.on or self.eyes and self.eyes.waiting else 300 if self.eyes and self.eyes.on else 120) and not self.lesson:  # nobody spoke for two minutes
                self.switch(False)
            if face and face.quit:
                if at := face.dot() or (face.pet.out or face.at) and face.at:
                    self.dive(*at, "bye")
                    time.sleep(0 if fx.calm() else 0.45)  # until the dive has its first picture
                    face.pet.go()
                break
            self.reel.tick()
            if self.on:
                try:
                    self.gauge.tick()
                    self.door.tick()
                    self.far_.tick()
                    self.arena.tick()
                except (OSError, ValueError, OverflowError) as e:  # a small window that does not open must not end the program
                    note(f"error {type(e).__name__} in the ticks")
            if self.button and time.time() > look_at:  # its own files changed: the new version takes over in a quiet moment
                look_at = time.time() + 5
                self.due()
                if self.on and not __import__("local").ON and __import__("limits").stale():
                    __import__("limits").AT[0] = time.time()
                    threading.Thread(target=__import__("engines").mine, args=("ok",), daemon=True).start()
                if self.on and not self.busy and time.time() - self.keep.get("update_looked", 0) > 86_400 and __import__("modes").now(self) != "gaming":
                    self.keep["update_looked"] = time.time()  # first, so that it is asked once and not every few minutes
                    self.save()
                    threading.Thread(target=__import__("update").look, args=(self,), daemon=True).start()
                    if self.brain:
                        threading.Thread(target=lambda: (__import__("engines").check(self), __import__("news").look(self)), daemon=True).start()
                if self.anew and self.on and not self.busy and time.time() - self.ready_at > 0:  # another language: closed for a moment, open again with it
                    self.switch(False)
                if newest() > self.born and (time.time() - newest() > 60 or not self.born) and self.idle():
                    self.born = newest()
                    if whole():
                        note("new version: starting again")
                        k.CloseHandle(only)
                        subprocess.Popen([sys.executable, *(x for x in sys.argv if x != "--open"), *(["--open"] if self.anew else [])], env={**os.environ, "CLAUDEDIVE_AGAIN": "1"}, creationflags=QUIET, close_fds=True)
                        break
        self.close()

    def idle(self) -> bool:
        """Nothing is open, running or waited for."""
        return not (self.on or self.busy or self.sight or self.meeting or self.tour or self.board and self.board.on or self.maker and self.maker.on or self.lesson or self.stage and self.stage.on or self.panel and self.panel.poll() is None or any(x.is_alive() for x in self.lookers)) and time.time() - self.last > 20

    def close(self) -> None:
        if self.watch:
            self.watch.off = True
        if self.sight:
            self.sight.off, self.sight.goal = True, ""
        if self.meeting:
            self.meeting.stop()
        if self.pal:
            self.pal.close()
        if self.maker:
            self.maker.close()
        if self.eyes:
            self.eyes.close()
        if self.stage:
            self.stage.close()
        if self.board:
            self.board.close()
        if self.on:
            self.switch(False)
        if self.panel and self.panel.poll() is None:
            self.panel.kill()
        if self.ears:
            self.ears.p.kill()
        self.small.stop()
        self.turbo.stop()
        if self.links:
            self.links.stop()
        if self.brain:
            self.brain.stop()
        out("OFF: the microphone is closed")
        time.sleep(1.2)


def hear(seconds: float) -> None:
    friend = s.Companion(True)
    try:
        mic = microphone()
        friend.tell("wait", own=say("Μικρόφωνο σε 2", "Microphone in 2"))
        time.sleep(2)
        friend.tell("wait", own=say("Μίλα τώρα", "Speak now"))
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-f", "dshow", "-i", f"audio={mic}", "-t", str(seconds), "-ac", "1",
                              "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True, creationflags=QUIET,
                             stdin=subprocess.DEVNULL).stdout
        friend.tell("wait", own=say("Καταλαβαίνω…", "Understanding…"))
        text = words(pcm, "turbo")
        out(f"heard: {text or 'nothing'}")
        friend.tell("done", own=text[:40])
        time.sleep(1)
    finally:
        friend.close()


def main() -> int:
    if sys.stdout is None:  # started by the shortcut, without a console; nothing that was said is written anywhere
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    c = p.add_subparsers(dest="cmd", required=True)
    c.add_parser("hear").add_argument("seconds", type=float)
    a = c.add_parser("live")
    a.add_argument("--open", action="store_true")
    a.add_argument("--minutes", type=float, default=30)
    a.add_argument("--brain", action="store_true", help="a fast Claude does what is not a simple command")
    a.add_argument("--button", action="store_true", help="no claps: a button in the Claude window opens the microphone")
    a.add_argument("--quiet", action="store_true", help="started by another program: no opening scene, and hidden until that program says otherwise")
    a.add_argument("--file", help="a sound file instead of the microphone, for testing")
    o = p.parse_args()
    paths()
    s.STATE.mkdir(exist_ok=True)
    try:
        if o.cmd == "hear":
            hear(min(60, o.seconds))
        else:
            import system
            threading.Thread(target=system.facts, daemon=True).start()  # what this computer has, before it is needed
            live = Live(["-re", "-i", o.file] if o.file else None, min(60, o.minutes), o.button, o.brain or o.button)
            try:
                live.loop(o.open)
            finally:
                live.small.stop()
                live.turbo.stop()
        return 0
    except s.Stop as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        return 0


def fell(kind, e, where) -> None:
    """An end nobody asked for leaves its reason in the log."""
    while where and where.tb_next:
        where = where.tb_next
    note(f"FELL {kind.__name__}: {e} at {Path(where.tb_frame.f_code.co_filename).name}:{where.tb_lineno}" if where else f"FELL {kind.__name__}: {e}")
    sys.__excepthook__(kind, e, None)


if __name__ == "__main__":
    sys.excepthook = fell
    threading.excepthook = lambda a: fell(a.exc_type, a.exc_value, a.exc_traceback)
    sys.exit(main())
