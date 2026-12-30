"""Words while the person still speaks, and /live with the stream: without a microphone, a speech model or a screen. python tests/unix/parts.py [app/scripts]"""
import json
import os
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[2] / "app" / "scripts"))
sys.argv = ["x"]
import numpy as np  # noqa: E402

fake = Path(tempfile.mkdtemp())
(fake / "pywhispercpp").mkdir()
(fake / "pywhispercpp/__init__.py").write_text("")
(fake / "pywhispercpp/model.py").write_text('''
import types, time, sys
class Model:
    def __init__(self, *a, **k): time.sleep(.2); print("a line of the library", flush=True)
    def transcribe(self, x, language="", extract_probability=False): time.sleep(.15); print("noise", flush=True); return [types.SimpleNamespace(probability=.8 if extract_probability else float("nan"), text=" ".join(["word"] * max(1, int(len(x) / 16000 * 2))))]
''')
os.environ["PYTHONPATH"] = str(fake)
import ear  # noqa: E402
import talks  # noqa: E402

bad = 0


def ok(what: str, good: bool, more="") -> None:
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


def speech(*parts):
    """(seconds, loud) as pieces of 30 ms, at the speed of speaking."""
    r = np.random.default_rng(1)
    for long, loud in parts:
        for _ in range(int(long / .03)):
            time.sleep(.03)
            yield (r.normal(0, 3000 if loud else 40, 480)).astype(np.int16).tobytes()


def speak(*parts):
    seen, t0 = [], time.time()
    p = ear.Parts(Path("x"), "en", lambda t: seen.append((time.time() - t0, t)))
    try:
        pcm = ear.sentence(threading.Event(), source=speech(*parts), parts=p)
        ended = time.time()
        return p.whole(pcm), seen, time.time() - ended, ended - t0, p
    finally:
        p.reader.close()


if ear.INTEL:  # its library is another one and wants the real model: CD_VOICE=1 reads real speech there
    print("--    the stand-in for the speech model is not for this processor")
else:
    said, seen, late, long, p = speak((.6, 0), (2.4, 1), (.15, 0), (1.5, 1), (.15, 0), (1.2, 1), (1.6, 0))
    ok("words come while the person speaks", len(seen) >= 1 and seen[0][0] < long - 2, seen)
    ok("the whole sentence is what counts", len(said.split()) >= len(seen[-1][1].split()) and len(said.split()) > len(seen[0][1].split()), (said, seen))
    ok("and what was read in the last gap is not read again", late < .1, late)
    ok("and nothing of it is shown after the end", all(t <= long + .05 for t, _ in seen), (seen, long))
    said, seen, late, long, p = speak((.5, 0), (1.2, 1), (1.6, 0))
    ok("a short sentence is read once", not seen and not p.got and bool(said))
    ok("and how sure the model is comes with it", said.sure == .8, getattr(said, "sure", None))
p = ear.Parts(Path("x"), "en", lambda t: None)
p.reader.p.kill()
try:
    p.whole(b"\0\0" * 16000)
    ok("a reader that ended is told", False)
except ear.Trouble as e:
    ok("a reader that ended is told", str(e) == "read")

slow = ear.Parts(Path("x"), "en", lambda t: None)  # a reader that never starts to read: the pipe is full
slow.reader.p.kill()
slow.reader.p = __import__("subprocess").Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=-1, stdout=-1)
began = time.time()
try:
    slow.reader.ask(bytes(800_000), 1.5)
    ok("a reader that hangs is given up", False)
except ear.Trouble:
    ok("a reader that hangs is given up", time.time() - began < 5 and not slow.reader.lock.locked())

# ---------- /live
from PIL import Image, ImageDraw  # noqa: E402


def screen(n: int):
    im = Image.new("RGB", (900, 600), "white")
    ImageDraw.Draw(im).rectangle((40 + 200 * (n % 4), 80, 200 + 200 * (n % 4), 300), fill=("black", "red", "blue", "green")[n % 4])
    return im


state = {"n": 0, "none": False, "taken": 0}


def picture():
    state["taken"] += 1
    return None if state["none"] else screen(state["n"])


class Says:
    def __init__(self, *lines):
        self.lines, self.got = list(lines), []

    def ask(self, text, pics, going, wait):
        self.got.append((time.time(), text, len(pics)))
        time.sleep(.2)
        return self.lines.pop(0) if self.lines else '{"see": "x", "say": ""}'


def later(*steps):
    def go():
        for after, n in steps:
            time.sleep(after)
            state["n"] = n
    threading.Thread(target=go, daemon=True).start()


for _ in range(3):  # a third of a second is short: a computer that is busy with other things may miss it once
    state["n"] = 0
    talk, told = Says('{"see": "a window", "say": ""}', '{"see": "an error", "say": "Press Save again", "box": [40, 80, 160, 220]}', '{"see": "done", "say": "", "end": true}'), []
    later((1.6, 1), (.35, 2), (2.5, 3))
    t0 = time.time()
    out = talks.watch({"now": ""}, picture, talk, lambda: time.time() - t0 < 20, lambda *a: told.append(a), "Now")
    if talk.got[1][2] >= 2:
        break
ok("it looks when something changed", len(talk.got) == 3, talk.got)
ok("what came and went goes along", talk.got[1][2] >= 2 and "small pictures" in talk.got[1][1], talk.got[1])
ok("it says what helps, with its place", told and told[0][0] == "Press Save again" and told[0][1], told)
ok("and it is the answer", out == "Press Save again", out)
state["n"] = 0
seen_at, turns = [], []


class Sees(Says):
    def ask(self, text, pics, going, wait):
        import io
        if Image.open(io.BytesIO(pics[-1])).convert("RGB").getpixel((520, 200))[2] > 150 and turns[-1][1]:
            seen_at[-1] = seen_at[-1] or time.time() - turns[-1][1]
        return super().ask(text, pics, going, wait)


def sudden():  # a window appears just after the n-th picture was taken, and then nothing moves
    im = picture()
    if threading.current_thread() is threading.main_thread():
        turns[-1][0] -= 1
        if not turns[-1][0]:
            state["n"], turns[-1][1] = 2, time.time()
            time.sleep(.3)
    return im


for n in (1, 2, 3):
    state["n"] = 0
    turns.append([n, 0.0])
    seen_at.append(0.0)
    t0 = time.time()
    talks.watch({"now": ""}, sudden, Sees(), lambda: time.time() - t0 < 5 and not seen_at[-1], lambda *a: None, "Now")
ok("what comes while a picture is made is seen soon", all(0 < x < 4 for x, t in zip(seen_at, turns) if t[1]) and turns[1][1], (seen_at, turns))
state["n"] = 0
talk, t0 = Says(), time.time()
later((1.2, 1), (.35, 2))
talks.watch({"now": ""}, picture, talk, lambda: time.time() - t0 < 4, lambda *a: None, "Now", lambda: False)
ok("without the yes to a series of pictures only one goes", len(talk.got) > 1 and all(n == 1 for _, _, n in talk.got), talk.got)
state.update(n=0, none=True)
talk, t0 = Says(), time.time()
talks.watch({"now": ""}, picture, talk, lambda: time.time() - t0 < 2.5, lambda *a: None, "Now")
ok("a private window never goes to Claude", not talk.got)
# ---------- the creature grows out of nothing
import crab  # noqa: E402

fell = 0
for i in range(1, 140):
    for face in ("", "done", "cat", "bunny"):
        for t in (0.0, .13, .4, .77):
            try:
                crab.figure(ImageDraw.Draw(Image.new("RGBA", (120, 120))), 60, 60, i / 60, (210, 110, 80, 255), face, i % 2 == 0, t, False)
            except ValueError:
                fell += 1
ok("the creature is drawn at every size", not fell, fell)

# ---------- a circle beside its window
import unix  # noqa: E402


class Desk:
    at, order = (100, 100, 400, 300), [7]

    def rect(self, h):
        return self.at if h == 7 else (0, 0, 2000, 2000)

    def stack(self):
        return self.order

    def windows(self):  # without the protected ones
        return [7]


class Drawn:
    def __init__(self):
        self.lines, self.stdin = [], self

    def poll(self):
        return None

    def flush(self):
        pass

    def write(self, x):
        self.lines.append(json.loads(x))


d, p = Desk(), Drawn()
t = threading.Thread(target=unix.beside, args=(d, 7, [150, 150, 40, 20], p, 9), daemon=True)
t.start()
for at, order in (((130, 90, 400, 300), [7]), ((130, 90, 400, 300), [8, 7]), ((130, 90, 500, 300), [7])):
    time.sleep(.3)
    d.at, d.order = at, order
t.join(2)
ok("the circle goes along, hides under a protected window and ends at another size", p.lines == [{"move": [30, -10], "see": True}, {"move": [30, -10], "see": False}, {"end": True}], p.lines)
print("wrong:", bad)
sys.exit(bool(bad))
