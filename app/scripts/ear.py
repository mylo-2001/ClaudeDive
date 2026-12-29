"""Linux and Mac: hears one sentence after a press of the microphone button and writes it into the field. On Windows voice.py listens.

The microphone is open only from the press until the silence after the sentence. The sound stays in memory, is read on this computer and thrown away.
ear.py write MODEL LANGUAGE is the process that reads it: it gets the sound on its input and gives the words back."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

# numpy is loaded only where sound is read: the installer uses this file before anything is downloaded
MAC, RATE = sys.platform == "darwin", 16000
NONE = MAC and platform.machine() == "x86_64"  # nobody offers the speech part ready-made for Intel Macs, and nothing is compiled on the computer of the person
PARTS = ["pywhispercpp==1.5.3"] + (["sounddevice==0.5.6"] if MAC else [])
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin"  # the same as on Windows
SHA, SIZE = "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb", 190_085_487
NOISE = re.compile(r"^\W*$|^[\[(*♪].*|υπότιτλοι|authorwave|subtitles|thank(s| you) for watching|^thank you\.?$|amara\.org|untertitel|sous-titr|subt[íi]tulos|sottotitoli|legendas|see you in the next (video|one)|субтитр", re.I)
WAIT, QUIET, LONGEST = 8.0, 1.3, 60.0  # seconds: until the first word, after the last one, all together
SPOKEN = 7  # pieces of 30 ms with a voice; a knock or a cough is shorter


class Trouble(Exception):
    """'none' no microphone, 'closed' it gives no sound, 'nothing' nobody spoke, 'parts' and 'model' not downloaded, 'space', 'read' the reading failed."""


def missing(model: Path) -> list[str]:
    parts = ["pywhispercpp"] + (["sounddevice"] if MAC else [])
    return [*(["parts"] if any(importlib.util.find_spec(p) is None for p in parts) else []), *([] if model.is_file() and model.stat().st_size == SIZE else ["model"])]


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
    if shutil.disk_usage(model.parent).free < SIZE * 2:
        raise Trouble("space")
    new, seen, n = model.with_suffix(".part"), hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(URL, timeout=30) as r, open(new, "wb") as f:  # noqa: S310 - a fixed address
            while b := r.read(1 << 18):
                n += len(b)
                if n > SIZE or not going():
                    raise Trouble("model")
                seen.update(b)
                f.write(b)
                how(n / SIZE)
        if seen.hexdigest() != SHA:
            raise Trouble("model")
        os.replace(new, model)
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
        import queue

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


def sentence(stop: threading.Event, level=lambda x: None, source=None) -> bytes:
    """One sentence. It ends by itself after a silence; stop ends it at once and keeps what was said."""
    import numpy as np
    all_, floor, talk, first, last, n, sound = [], None, 0, 0.0, 0.0, 0, False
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
        if talk >= SPOKEN and t - last > QUIET or t > LONGEST or talk < SPOKEN and t > WAIT:
            break
    stop.set()
    if not sound:
        raise Trouble("closed")
    if talk < SPOKEN:
        raise Trouble("nothing")
    pcm = b"".join(all_)  # without the silence around it: from silence the model makes up words
    return pcm[max(0, int((first - .5) * RATE)) * 2:int((last + .5) * RATE) * 2]


def words(pcm: bytes, model: Path, language: str, wait: float = 90) -> str:
    """Read in a process of its own: its memory is free again afterwards, and a crash there ends nothing here."""
    if why := missing(model):
        raise Trouble(why[0])
    try:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "write", str(model), language], input=pcm, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=wait)
        found = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        raise Trouble("read") from None
    text = " ".join(x.strip() for x in found if isinstance(x, str) and not NOISE.search(x.strip()))
    if not text or len(text) > 12 + 30 * len(pcm) / 2 / RATE:  # nobody speaks that fast: the model made it up
        raise Trouble("nothing")
    return re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()[:4000]


def write(model: str, language: str) -> None:
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # the library writes its own lines; only the words go out
    import numpy as np
    from pywhispercpp.model import Model
    x = np.frombuffer(sys.stdin.buffer.read(), np.int16).astype(np.float32) / 32768
    top = float(np.percentile(np.abs(x), 99)) + 1e-4 if len(x) else 1
    x = np.clip(x * min(12, .27 / top), -1, 1) if top < .18 else x  # a voice far from the microphone
    x = np.concatenate([x, np.zeros(max(RATE // 2, RATE * 5 // 4 - len(x)), np.float32)])  # shorter than a second is not read at all
    cores = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 4  # more threads than cores wait for each other
    m = Model(model, n_threads=max(1, min(6, cores - 1)), print_progress=False, print_realtime=False)
    found = m.transcribe(x, language=language) if language != "auto" else m.transcribe(x, language="auto")
    out.write(json.dumps([s.text for s in found], ensure_ascii=False) + "\n")
    out.flush()


if __name__ == "__main__" and sys.argv[1:2] == ["write"]:
    write(*sys.argv[2:4])
