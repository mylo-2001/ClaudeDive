"""Linux and Mac: hears one sentence after a press, or sentence after sentence while the person allows it. On Windows voice.py listens.

After a press the microphone is open until the silence after the sentence. The sound stays in memory, is read on this computer and thrown away.
ear.py write MODEL LANGUAGE is the process that reads it: it gets the sound on its input and gives the words back."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import itertools
import json
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path

from rules import plain

# numpy is loaded only where sound is read: the installer uses this file before anything is downloaded
MAC, RATE = sys.platform == "darwin", 16000
PATIENT = 240 if MAC and platform.machine() == "x86_64" else 90  # seconds for one sentence; an old Intel Mac may need more than one minute
INTEL = MAC and platform.machine() == "x86_64"  # whisper.cpp is not offered ready-made for Intel Macs, and nothing is compiled on the computer of the person: another reader of the same model, see intel.py
PARTS = (["ctranslate2==4.9.5"] if INTEL else ["pywhispercpp==1.5.3"]) + (["sounddevice==0.5.6"] if MAC else [])
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin"  # the same as on Windows
SHA, SIZE = "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb", 190_085_487
FILES = [("", URL, SHA, SIZE)]  # name beside the model ("" is the model itself), address, fingerprint, size
if INTEL:
    URL = "https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
    FILES = [("intel/config.json", URL + "config.json", "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828", 2370),
             ("intel/vocabulary.txt", URL + "vocabulary.txt", "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913", 459_861),
             ("intel/model.bin", URL + "model.bin", "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671", 483_546_902)]
ALL = sum(x[3] for x in FILES)
NOISE = re.compile(r"^\W*$|^[\[(*♪].*|υπότιτλοι|authorwave|subtitles|thank(s| you) for watching|^thank you\.?$|amara\.org|untertitel|sous-titr|subt[íi]tulos|sottotitoli|legendas|see you in the next (video|one)|субтитр", re.I)
WAIT, QUIET, LONGEST = 8.0, 1.3, 60.0  # seconds: until the first word, after the last one, all together
SPOKEN = 7  # pieces of 30 ms with a voice; a knock or a cough is shorter


class Trouble(Exception):
    """'none' no microphone, 'closed' it gives no sound, 'nothing' nobody spoke, 'parts' and 'model' not downloaded, 'space', 'read' the reading failed."""


def missing(model: Path) -> list[str]:
    parts = ["ctranslate2" if INTEL else "pywhispercpp"] + (["sounddevice"] if MAC else [])
    there = all((at := model.parent / name if name else model).is_file() and at.stat().st_size == size for name, _, _, size in FILES)
    return [*(["parts"] if any(importlib.util.find_spec(p) is None for p in parts) else []), *([] if there else ["model"])]


def fetch(model: Path, how=lambda part: None, going=lambda: True) -> None:
    """After a yes. Only ready-made parts, and a model whose fingerprint is known."""
    if "parts" in missing(model):
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-input", "--only-binary", ":all:", *PARTS],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=model.parent.parent)
        importlib.invalidate_caches()
        if r.returncode or "parts" in missing(model):
            raise Trouble("parts")
    if "model" not in missing(model):
        return
    model.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(model.parent).free < ALL * 2:
        raise Trouble("space")
    new, before = model.with_suffix(".part"), 0
    try:
        for name, url, sha, size in FILES:
            at, seen, n = model.parent / name if name else model, hashlib.sha256(), 0
            at.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(url, timeout=30) as r, open(new, "wb") as f:  # noqa: S310 - a fixed address
                while b := r.read(1 << 18):
                    n += len(b)
                    if n > size or not going():
                        raise Trouble("model")
                    seen.update(b)
                    f.write(b)
                    how((before + n) / ALL)
            if seen.hexdigest() != sha:
                raise Trouble("model")
            os.replace(new, at)
            before += size
    except OSError:
        raise Trouble("model") from None
    finally:
        new.unlink(missing_ok=True)


def recorder() -> list[str]:
    """Linux: the program that is there gives the sound of the chosen microphone."""
    for name, rest in (("parec", ["--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=30", "--client-name=ClaudeDive"]),
                       ("arecord", ["-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1"]),
                       ("pw-record", ["--raw", "--format", "s16", "--rate", str(RATE), "--channels", "1", "-"])):
        if at := shutil.which(name):
            return [at, *rest]
    if at := shutil.which("ffmpeg"):
        return [at, "-v", "error", "-f", "pulse", "-i", "default", "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"]
    raise Trouble("none")


def pieces(stop: threading.Event, longest: float = LONGEST, order: list[str] | None = None):
    """The sound of the microphone, 30 ms at a time. It is closed when this ends, however it ends."""
    n = RATE * 30 // 1000
    if MAC:
        import sounddevice
        q: queue.Queue = queue.Queue()
        try:
            with sounddevice.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=n, callback=lambda data, *_: q.put(bytes(data))):
                while not stop.is_set():
                    try:
                        yield q.get(timeout=3)
                    except queue.Empty:
                        raise Trouble("closed") from None
        except sounddevice.PortAudioError:
            raise Trouble("none") from None
        return
    p = subprocess.Popen(order or recorder(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    late = threading.Timer(longest + 5, p.kill)  # a microphone that gives nothing must not hold us
    late.daemon = True
    late.start()
    killer = threading.Thread(target=lambda: (stop.wait(), p.poll() is None and p.terminate()), daemon=True)
    killer.start()
    got = False
    try:
        while b := p.stdout.read(n * 2):
            got = True
            if stop.is_set():
                return
            yield b
        if not got and not stop.is_set():
            raise Trouble("none")
    finally:
        late.cancel()
        stop.set()
        p.poll() is None and p.kill()
        p.wait()


def sentence(stop: threading.Event, level=lambda x: None, source=None, parts=None, tail=None) -> bytes:
    """One sentence. It ends by itself after a silence; stop ends it at once and keeps what was said. parts: a Parts that shows the words meanwhile."""
    import numpy as np
    all_, floor, talk, first, last, n, sound, given = [], None, 0, 0.0, 0.0, 0, False, 0.0
    cut = lambda after: b"".join(all_)[max(0, int((first - .5) * RATE)) * 2:int((last + after) * RATE) * 2]
    for b in source or pieces(stop):
        x = np.frombuffer(b[:len(b) // 2 * 2], np.int16).astype(np.float32)
        loud = float(np.sqrt((x * x).mean())) if len(x) else 0.0
        sound = sound or bool(x.any())
        all_.append(b)
        n += len(x)
        t = n / RATE
        if loud:  # a microphone that is just waking up gives pure zeros, and they say nothing about the room
            floor = loud if floor is None else min(loud, floor * 1.004 + .05)  # the room; it follows slowly when it gets louder
        if loud > max(180.0, (floor or 0) * 3):
            talk, first, last = talk + 1, first or t, t
        level(min(1.0, loud / 5000))
        if parts and talk >= SPOKEN and last - first > 1.8 and last - given > .8 and .05 < t - last < .3:  # a small gap between two words; a short sentence is over sooner than a part is read
            given = last
            parts.piece(last, cut(.2))
        if talk >= SPOKEN and t - last > QUIET or t > LONGEST or talk < SPOKEN and t > WAIT:
            break
    stop.set()
    if not sound:
        raise Trouble("closed")
    if talk < SPOKEN:
        raise Trouble("nothing")
    if parts:
        parts.end = last
    if tail is not None:
        tail[:] = [max(0.0, n / RATE - last - .5)]  # the silence that is cut off below
    return cut(.5)  # without the silence around it: from silence the model makes up words


def ever(stop: threading.Event, source=None, going=lambda: True, each=lambda b: None, tail=None):
    """Sentence after sentence while the microphone stays open. What is no voice is forgotten after half a second. going: asked three times a second, also in silence and in the middle of a sentence.
    each: gets every piece of sound, for the claps and the scene. tail: gets how many seconds ago the sentence that comes ended."""
    import numpy as np

    def allowed(some):
        for n, b in enumerate(some):
            if stop.is_set() or n % 11 == 0 and not going():
                stop.set()
                return
            each(b)
            yield b
    source, before, floor = allowed(source or pieces(stop, 1e7)), deque(maxlen=17), None
    for b in source:
        x = np.frombuffer(b[:len(b) // 2 * 2], np.int16).astype(np.float32)
        loud = float(np.sqrt((x * x).mean())) if len(x) else 0.0
        if loud:
            floor = loud if floor is None else min(loud, floor * 1.004 + .05)
        before.append(b)
        if loud <= max(180.0, (floor or 0) * 3):
            continue
        try:
            got = sentence(threading.Event(), source=itertools.chain(list(before), source), tail=tail)
            if stop.is_set():  # half a sentence, and it is not wanted any more
                return
            yield got
        except Trouble as e:
            if str(e) != "nothing":
                raise
        before.clear()


HELLO = re.compile(r"(?:(?:hey|hi|ok|okay|hello|yo|and|so|well|ε|ει|ελα|γεια σου|γεια|ωραια|λοιπον|οκ|οκει|και|ρε|salut|bonjour|dis|hallo|hola|oye|ciao|ehi|oi|ola)[\s,.!]+){0,2}")


def named(text: str) -> str | None:
    """What comes after "Claude", or None when it does not begin with the name. The microphone often writes it wrong, but a word that also means something else needs the pause after it."""
    low = plain(text)
    if len(low) != len(text):  # letters that became two: the places would not agree
        text = low
    m = re.compile(r"(\w+)(\W*)").match(low, HELLO.match(low).end())
    if not m:
        return None
    x, pause = m[1], bool(re.search(r"[,.!?:;…-]", m[2])) or m.end() == len(low)
    sure = re.fullmatch(r"claude|κλ(?:ο|ω|ου|οου|αου|αο|ογ)ν?(?:τ|δ|ντ|θ)", x)
    if sure or pause and (re.fullmatch(r"claud\w{0,2}|cloud|clod\w?|klaud\w?|κλ(?:ο|ω|ου|οου|αου|αο|ογ)ν?(?:τ|δ|ντ|θ)\w{0,2}", x) or len(x) > 4 and max(difflib.SequenceMatcher(None, x, n).ratio() for n in ("claude", "κλοουντ", "κλαουντ")) > .8):
        return text[m.end():].lstrip(" ,.!;:-–…")
    return None


def words(pcm: bytes, model: Path, language: str, wait: float = PATIENT) -> str:
    """Read in a process of its own: its memory is free again afterwards, and a crash there ends nothing here."""
    if why := missing(model):
        raise Trouble(why[0])
    try:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "write", str(model), language], input=pcm, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=wait)
        found = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        raise Trouble("read") from None
    return tidy(found, pcm)


UNSURE = .5


class Heard(str):
    """What was said, with how sure the model is of it, 0 to 1. Without a number it is not sure."""
    sure = 0.0

    def __new__(cls, text: str, sure: float = 0.0):
        it = super().__new__(cls, text)
        it.sure = sure if 0 <= sure <= 1 else 0.0
        return it


def tidy(found: list, pcm: bytes) -> str:
    text = " ".join(x.strip() for x in found if isinstance(x, str) and not NOISE.search(x.strip()))
    if not text or len(text) > 12 + 30 * len(pcm) / 2 / RATE:  # nobody speaks that fast: the model made it up
        raise Trouble("nothing")
    said, marks = [x for x in found if isinstance(x, str) and not NOISE.search(x.strip())], [x for x in found if isinstance(x, float)]
    return Heard(re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()[:4000], min(marks) if len(marks) == len(said) and marks else 0.0)


class Reader:
    """The model, loaded while the person still speaks and thrown away after the sentence."""

    def __init__(self, model: Path, language: str):
        self.lock, self.q = threading.Lock(), queue.Queue()
        self.p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "stay", str(model), language], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=lambda: ([self.q.put(x) for x in self.p.stdout], self.q.put(b"")), daemon=True).start()

    def ask(self, pcm: bytes, wait: float = PATIENT) -> str:
        with self.lock:
            late = threading.Timer(wait, self.p.kill)  # a full pipe has no time limit of its own
            late.daemon = True
            late.start()
            try:
                self.p.stdin.write(len(pcm).to_bytes(4, "little") + pcm)
                self.p.stdin.flush()
                found = json.loads(self.q.get(timeout=wait).decode("utf-8"))
            except (OSError, ValueError, queue.Empty):
                self.close()  # a late answer would be taken for the next one
                raise Trouble("read") from None
            finally:
                late.cancel()
        return tidy(found, pcm)

    def close(self) -> None:
        self.p.poll() is None and self.p.kill()
        try:
            self.p.stdin.close()
        except OSError:
            pass


class Parts:
    """Words while the person still speaks. They are only shown; what counts is the whole sentence."""

    def __init__(self, model: Path, language: str, show, reader: Reader | None = None):
        self.reader, self.show, self.end, self.got, self.busy = reader or Reader(model, language), show, 0.0, {}, None

    def piece(self, at: float, pcm: bytes) -> None:
        if self.busy and self.busy[1].is_alive():
            return

        def go() -> None:
            try:
                self.got[at] = self.reader.ask(pcm)
            except Trouble:
                return
            self.end or self.show(self.got[at])
        t = threading.Thread(target=go, daemon=True)
        self.busy = at, t
        t.start()

    def whole(self, pcm: bytes) -> str:
        if self.busy and self.busy[0] == self.end:
            self.busy[1].join(PATIENT)
        return self.got.get(self.end) or self.reader.ask(pcm)


def stay(model: str, language: str) -> None:
    out, read = quiet(model, language)
    while len(n := sys.stdin.buffer.read(4)) == 4:
        out.write(json.dumps(read(sys.stdin.buffer.read(int.from_bytes(n, "little"))), ensure_ascii=False) + "\n")
        out.flush()


def write(model: str, language: str) -> None:
    out, read = quiet(model, language)
    out.write(json.dumps(read(sys.stdin.buffer.read()), ensure_ascii=False) + "\n")
    out.flush()


def quiet(model: str, language: str) -> tuple:
    """(where the words go, what reads a sound). The library writes its own lines; only the words go out."""
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    if INTEL:
        import intel
        intel.load(Path(model).parent / "intel")
        return out, lambda pcm: intel.read(sound(pcm), Path(model).parent / "intel", language, NOISE.search)
    from pywhispercpp.model import Model
    cores = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 4  # more threads than cores wait for each other
    m = Model(model, n_threads=max(1, min(6, cores - 1)), print_progress=False, print_realtime=False)

    def heard(pcm: bytes) -> list:
        some = m.transcribe(sound(pcm), language=language, extract_probability=True)
        return [*(s.text for s in some), *(p if (p := float(getattr(s, "probability", 0) or 0)) == p else 0.0 for s in some if not NOISE.search(s.text.strip()))]  # one number for each part that counts
    return out, heard


def sound(pcm: bytes):
    import numpy as np
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    top = float(np.percentile(np.abs(x), 99)) + 1e-4 if len(x) else 1
    x = np.clip(x * min(12, .27 / top), -1, 1) if top < .18 else x  # a voice far from the microphone
    return np.concatenate([x, np.zeros(max(RATE // 2, RATE * 5 // 4 - len(x)), np.float32)])  # shorter than a second is not read at all


if __name__ == "__main__" and sys.argv[1:2] in (["write"], ["stay"]):
    {"write": write, "stay": stay}[sys.argv[1]](*sys.argv[2:4])
