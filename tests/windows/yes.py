"""Windows: what counts as a yes. The real Live.may() with a stand-in for the window that asks.
python tests/windows/yes.py"""
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as N

sys.path.insert(0, str(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "app" / "scripts"))
sys.argv = ["x"]
import voice  # noqa: E402

bad = 0


class Window:
    def __init__(self, answer, after):
        self.end, self.out, self.dead = time.time() + after, answer, False
        self.stdout = N(read=lambda: self.out)

    def poll(self):
        return 0 if self.dead or time.time() > self.end else None

    def kill(self):
        self.dead = True


def ask(name, want, answer="", after=99.0, kind="", act=None, face=True, long=True):
    global bad
    e = voice.s.Ask("", "Send")
    live = voice.Live.__new__(voice.Live)
    live.__dict__.update(turn=1, spoken="", question=False, last=0, reading=0, taking=False, on=True, face=N(at=(5, 5) if face else None, w=60, h=60, k=1, pet=N(out=False, k=1)), drop=N(out=lambda: False, send=lambda **k: None, link=None, pet=N(out=False, k=1)))
    live.window = lambda **k: Window(answer, after)
    live.answer = lambda *a, **k: None
    if act:
        threading.Timer(.25, lambda: act(live)).start()
    clock = voice.time.time
    if not long:  # nobody answers: the clock of the program runs a hundred times faster
        t0 = clock()
        voice.time.time = lambda: t0 + (clock() - t0) * 100
    try:
        got = live.may(e, 0, kind, "Test")
    except Exception as x:  # noqa: BLE001
        got = repr(x)
    finally:
        voice.time.time = clock
    ok = got is want or got == want
    bad += not ok
    print("ok   " if ok else "WRONG", name, "" if ok else got)


def say(word):
    return lambda live: setattr(live, "spoken", word)


for kind in ("", "delete", "command", "pay"):
    k = kind or "a button"
    ask(f"{k}: yes was pressed", True, '{"answer": "yes"}', .2, kind)
    ask(f"{k}: no was pressed", False, '{"answer": "no"}', .2, kind)
    ask(f"{k}: the window was closed", False, "", .2, kind)
    ask(f"{k}: something else came out of the window", False, "yes", .2, kind)
    ask(f"{k}: stopped while it asks", False, act=lambda live: setattr(live, "turn", 2), kind=kind)
    ask(f"{k}: yes, but it was stopped before", False, '{"answer": "yes"}', .5, kind, act=lambda live: setattr(live, "turn", 2))
    ask(f"{k}: nobody answers", False, kind=kind, long=False)
    ask(f"{k}: a no was said", False, act=say("no"), kind=kind)
ask("a button: a yes was said", True, act=say("yes"))
for kind, heard in (("", True), ("page", True), ("delete", False), ("command", False), ("claude", False), ("kill", False), ("pay", False)):
    state = []  # deleting, programs, commands and paying want the click: words in the room are not listened to at all
    ask(f"{kind or 'a button'}: words are {'heard' if heard else 'not heard'}", False, '{"answer": "no"}', .5, kind, act=lambda live: state.append(live.question))
    bad += state != [heard]
    print("ok   " if state == [heard] else "WRONG", "   listening:", state)
ask("no place to ask", False, '{"answer": "yes"}', .1, face=False)
print("wrong:", bad)
sys.exit(bool(bad))
