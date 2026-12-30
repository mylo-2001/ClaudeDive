"""Listening all the time on Linux and Mac, without a microphone or a speech model. python tests/unix/always.py [app/scripts]"""
import json
import pathlib
import sys
import tempfile
import threading
import time
import types

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path(__file__).resolve().parents[2] / "app" / "scripts"))
sys.argv = ["x"]
import ear  # noqa: E402
import numpy as np  # noqa: E402
import unix  # noqa: E402

bad = 0


def ok(what: str, good, more="") -> None:
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


def until(good, wait: float = 5) -> bool:
    end = time.time() + wait
    while time.time() < end and not good():
        time.sleep(.02)
    return bool(good())


def sound(*parts):
    r = np.random.default_rng(2)
    for long, loud in parts:
        for _ in range(int(long / .03)):
            yield r.normal(0, loud, 480).astype(np.int16).tobytes()


got = list(ear.ever(threading.Event(), sound((3, 40), (1.2, 3000), (2, 40), (.06, 6000), (12, 40), (2, 2500), (3, 40))))
long = [len(x) / 32000 for x in got]
ok("two sentences are cut out, a knock is not one", len(got) == 2 and 1.2 < long[0] < 2.6 and 2 < long[1] < 3.4, long)
ok("silence for ten minutes keeps nothing", list(ear.ever(threading.Event(), sound((600, 40)))) == [])
may, n = [True], [0]


def counted():
    for b in sound((3, 40), (4, 3000), (30, 40)):
        n[0] += 1
        may[0] = n[0] < 150
        yield b


ok("taken back in the middle of a sentence, nothing of it comes and the sound ends", list(ear.ever(threading.Event(), counted(), lambda: may[0])) == [] and n[0] < 175, n)
for said, want in (("Claude, open the calculator", "open the calculator"), ("Κλοντ άνοιξε το Spotify", "άνοιξε το Spotify"), ("Hey Claude what time is it?", "what time is it?"), ("Cloud, stop", "stop"), ("Claude.", ""),
                   ("I told him that Claude is good", None), ("open the calculator", None), ("Θα σε πάρω αύριο", None), ("The clouds are nice", None), ("Cloud storage is full", None), ("I saw Claudia", None), ("Claudia is here", None), ("OK Claude, stop", "stop"), ("Γεια σου Κλοντ, τι ώρα είναι;", "τι ώρα είναι;")):
    ok(f"{said!r}", ear.named(said) == want, ear.named(said))

unix.KEEP = pathlib.Path(tempfile.mkdtemp())
unix.deck.install(unix.KEEP)  # the program does this first too
a = unix.App.__new__(unix.App)
a.ear, a.open, a.deaf, a.one, a.calls, a.loud, a.win, a.over = threading.Event(), threading.Event(), False, threading.Lock(), threading.Event(), False, None, False
shown, sent, wants, heard, closed, stopped = [], [], [], [], [], []
here = [True]
a.waves = types.SimpleNamespace(pet=lambda **k: shown.append(k), here=lambda: here[0])
a.tell, a.want = sent.append, lambda *x: wants.append(x[0])
gone = [""]
unix.ear.missing = lambda m: gone[0]


sure = [.9]


class Reader:
    def __init__(self, *a):
        pass

    def ask(self, pcm):
        return ear.Heard(pcm, sure[0])

    def close(self):
        closed.append(1)


def ever(stop, going, each=None, tail=None):
    while not stop.is_set() and going():
        if heard:
            x = heard.pop(0)
            if isinstance(x, Exception):
                raise x
            yield x
        time.sleep(.02)


unix.ear.Reader, unix.ear.ever = Reader, ever
unix.server.stop = stopped.append
unix.server.JOBS.update({"7": {"kind": "ask", "state": "works"}, "8": {"kind": "ask", "state": "done"}})
put = lambda **k: unix.server.write(unix.KEEP / "settings.json", json.dumps(k))
put(mic=True)
fell = []
threading.excepthook = lambda x: fell.append(repr(x.exc_value))
t = threading.Thread(target=a.attend, daemon=True)
t.start()
time.sleep(.7)
ok("closed until it is allowed", not closed and not any("awake" in x and x["awake"] for x in shown))
gone[0] = "model"
a.hear({"k": "right", "id": "always", "on": True})
ok("without the model it can not be turned on", unix.settings().get("always") is not True and any("note" == x.get("k") for x in sent))
gone[0] = ""
a.hear({"k": "right", "id": "always", "on": True})
ok("the light goes on with the microphone", until(lambda: {"awake": True} in shown))
heard.append("see you tomorrow at the office")
time.sleep(.4)
ok("talk with others is forgotten", not wants and not any("office" in str(x) for x in shown + sent))
heard.append("Claude, find the invoice")
ok("what is said to Claude is done", until(lambda: wants == ["find the invoice"]), wants)
heard.append("Claude")
ok("only the name: it asks", until(lambda: any(x.get("mood") == "listen" for x in shown)))
heard.append("what time is it")
ok("and takes the next sentence", until(lambda: wants[-1:] == ["what time is it"]), wants)
heard.append("and buy some milk")
time.sleep(.4)
ok("but not the one after it", len(wants) == 2, wants)
doubts, answer = [], [False]
a.sure = lambda q: (doubts.append(q), answer[0])[1]
sure[0], n = .2, len(wants)
heard.append("Claude, delete the voice")
ok("what was not heard well is asked first", until(lambda: len(doubts) == 1) and "delete the voice" in doubts[0])
time.sleep(.3)
ok("and without a yes nothing is done", len(wants) == n, wants[n:])
answer[0] = True
heard.append("Claude, delete the invoice")
ok("with a yes it is done", until(lambda: wants[-1:] == ["delete the invoice"]), wants)
sure[0] = .9
del wants[n:]
long = b"x" * 64000
a1, a2, a3, a4 = ear.tidy(["Open", " Spotify", .91, .42], long), ear.tidy(["hello there"], long), ear.tidy(["one", "two", .9], long), ear.tidy(["hello", float("nan")], long)
ok("the recogniser says how sure it is", a1 == "Open Spotify" and a1.sure == .42)
ok("without a number for each part it is not sure", a2.sure == a3.sure == a4.sure == 0)
with a.one:
    heard.append("Claude, not this one")
    time.sleep(.4)
ok("while it was pressed the other ear counts", len(wants) == 2, wants)
heard.append("Claude stop")
ok("stop ends what runs", until(lambda: stopped == ["7"]), stopped)
heard.append(ear.Trouble("none"))
ok("a microphone that is gone is told and tried again", until(lambda: any(x.get("mood") == "stop" for x in shown)) and t.is_alive())
a.hear({"k": "right", "id": "always", "on": False})
a.hear({"k": "right", "id": "always", "on": True})
n = len(closed)
heard.append("Claude, stop listening")
ok("stop listening closes it", until(lambda: unix.settings().get("always") is False and len(closed) > n) and until(lambda: shown[-1:] == [{"awake": False}] or {"awake": False} in shown[-2:]), shown[-3:])
a.hear({"k": "right", "id": "always", "on": True})
time.sleep(.6)
n = len(wants)
heard.append("Claude, open the calculator")
until(a.calls.is_set)
a.hear({"k": "right", "id": "always", "on": False})
time.sleep(2.4)
ok("the switch also takes back what was shown and has not begun", len(wants) == n, wants[n:])
a.hear({"k": "right", "id": "always", "on": True})
time.sleep(.6)
here[0], n = False, len(closed)
ok("without the creature on the screen the microphone closes", until(lambda: len(closed) > n))
here[0] = True
time.sleep(.6)
a.hear({"k": "right", "id": "mic", "on": False})
ok("the microphone switch closes this one too", unix.settings().get("always") is False and a.open.is_set())
a.over = True
t.join(3)
ok("it ends with the program, without an error", not t.is_alive() and not fell, fell)
print("wrong:", bad)
sys.exit(bool(bad))
