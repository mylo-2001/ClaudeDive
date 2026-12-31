"""It plays a real small game (game.py) with real keys; Claude is a stand-in that always gives the same plan. Above all: when it must not press."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

APP, OUT = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, APP)
sys.argv = ["gamer"]
import deck  # noqa: E402
deck.install(pathlib.Path(tempfile.mkdtemp()))
import gamer  # noqa: E402
import play  # noqa: E402
import screen as s  # noqa: E402

wrong, home = 0, pathlib.Path(tempfile.mkdtemp())
here = pathlib.Path(__file__).resolve().parent


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


class Mind:
    # On a Mac the title bar, 28 to 32 points high, is a part of the picture: everything lies lower there
    PLAN = {"see": "a runner", "do": [{"key": "d", "at": 0, "for": .3}, {"point": [320, 100], "at": .1}, {"mouse": "left", "at": .3, "for": .1}], "reflex": [{"box": [175, 305 + 34 * gamer.MAC, 45, 25], "if": "dark", "part": .2, "key": "space", "for": .08, "rest": .3}]}

    def __init__(self, i, model):
        self.i, self.busy, self.n, self.took = i, False, 0, .4

    def look(self, jpeg, text):
        self.busy, self.at, self.n = True, time.time(), self.n + 1
        (OUT / "game-seen.jpg").write_bytes(jpeg)

    def answer(self):
        if self.busy and time.time() - self.at > .4:
            self.busy = False
            return json.loads(json.dumps(self.PLAN))
        return None

    stop = lambda self: None


play.Mind = Mind
d = gamer.reader()


STARTED = []
sys.excepthook = lambda *a: (sys.__excepthook__(*a), print("wrong: it broke", flush=True), [p.kill() for p in STARTED], os._exit(1))


def start(title):
    f = home / f"{title.replace(' ', '')}.json"
    p = subprocess.Popen([os.environ.get("CD_TK", sys.executable), str(here / "game.py"), str(f), title], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    STARTED.append(p)
    end = time.time() + 20
    while time.time() < end:
        if title == "Notice" and f.exists():  # it has no frame, so it is in no list of windows
            time.sleep(.5)
            return p, 0, lambda: json.loads(f.read_text() or "{}")
        for h in d.windows():
            if title in d.title(h):
                time.sleep(1)
                return p, h, lambda: json.loads(f.read_text() or "{}")
        time.sleep(.3)
    return p, 0, lambda: {}


private = lambda h: "Password" in d.title(h)


def played(h, seconds, meanwhile=lambda hold: None, minds=2):
    q = gamer.Player(SimpleNamespace(game_says=lambda *a: None), h, "60|haiku|", private, minds)
    got, begin = [], time.time()

    def go():
        try:
            got.append(q.run(lambda: time.time() - begin < seconds))
        except (s.Stop, gamer.Stop) as e:
            got.append("Stop: " + str(e))
    t = threading.Thread(target=go)
    t.start()
    time.sleep(3)
    meanwhile(getattr(q, "hold", None))
    t.join(seconds + 15)
    return (got or ["it did not end"])[0], q


# ---------- where it never plays
class Named:
    def __init__(self, app, title):
        self.a, self.t = app, title
    exe, title = lambda self, h: self.a, lambda self, h: self.t


for app, title, may in (("firefox", "Snake", 0), ("google-chrome", "2048", 0), ("soffice.bin", "Untitled", 0), ("code", "game.py", 0), ("cs2", "Counter", 0), ("java", "Minecraft Password", 0), ("supertux2", "SuperTux", 1), ("dosbox", "Prince", 1)):
    gamer.EYES[:] = [Named(app, title)]
    try:
        gamer.fits(1, lambda h: "Password" in title)
        did = 1
    except gamer.Stop:
        did = 0
    ok(f"{app}: {'plays' if may else 'does not play'}", did == may)
gamer.EYES.clear()

def around():
    """Who opened each window, when a game on a Mac stopped by itself."""
    if gamer.MAC:
        from backends.mac import desktop as md
        for r in list(md._rows())[:12]:
            print("--      ", r.get("kCGWindowOwnerName"), "|", r.get("kCGWindowName"), "| layer", r.get("kCGWindowLayer"), "| at", md._bounds(r), "|", d.exe(int(r["kCGWindowNumber"])), flush=True)
        subprocess.run(["screencapture", "-x", str(OUT / "stopped.png")], timeout=20)


p, h, now = start("Small Runner")
ok("the game is there", h, [d.title(x) for x in d.windows()])
if h:
    begun = []
    why, q = played(h, 26 if gamer.MAC else 11, lambda hold: begun.append(now()["hit"]))  # what met it before the first answer does not count
    x = now()
    print("--   ", why, {k: v if not isinstance(v, list) else (len(v), v[:4]) for k, v in x.items()}, "pictures a second", round(q.frames / (26 if gamer.MAC else 11)))
    if why:
        around()
    ok("it jumps when the block comes", x["jumps"] >= 2 and x["passed"] >= 2, x)
    ok("and is not hit", x["hit"] - begun[0] <= 3, (begun, x["hit"]))
    ok("it holds and lets go", x["keys"].count("d") and x["ups"].count("d"), x["ups"][:9])
    ok("it clicks where it was told", any(abs(a - 320) < 12 and abs(b - 100) < 34 for a, b in x["clicks"]), x["clicks"][:5])
    ok("it ends because we said so, not because it took its own keys for ours", why == "", why)
    time.sleep(1.5)  # a busy computer still hands over the last keys
    y = now()
    if not gamer.MAC:
        from Xlib import display
        print("--    keys that are down:", [i * 8 + b for i, v in enumerate(display.Display().query_keymap()) for b in range(8) if v >> b & 1])
    time.sleep(1.5)
    z = now()
    ok("afterwards nothing is pressed", len(z["keys"]) == len(y["keys"]) and len(z["clicks"]) == len(y["clicks"]), (len(x["keys"]), len(y["keys"]), len(z["keys"])))
    ok("and every key was let go", len(z["ups"]) >= len(z["keys"]) or not gamer.MAC and z["ups"][-1:] == z["keys"][-1:], (len(z["keys"]), len(z["ups"]), z["keys"][-3:], z["ups"][-3:]))

    if not gamer.MAC:  # the same keys, as if they came from the keyboard of the person
        why, _ = played(h, 12, lambda hold: hold.ours.clear())
        ok("a key of the person ends it", why == play.say("Δικό σου", "It is yours"), why)
    notes = []

    def message(hold):
        notes.append(start("Notice"))
    n = len(now()["clicks"])
    why, _ = played(h, 12, message)
    p3, h3, now3 = notes[0]
    ok("the message lies over the place of the click", p3.poll() is None and now3().get("clicks") == [], now3())
    print("--   ", why, "clicks in the game before and after:", n, len(now()["clicks"]))
    ok("a message over the game is not clicked", not now3()["clicks"], (why, now3()))
    p3.kill()
    time.sleep(.6)
    other = []
    before = []

    def cover(hold):
        o = start("Letter")
        other.append(o)
        end = time.time() + 6
        while time.time() < end and next(iter(d.windows()), None) != o[1]:
            time.sleep(.2)
        print("--    in front:", [d.title(x) for x in d.windows()][:3])
        around()
        before.append(len(now()["keys"]))
    why, _ = played(h, 30 if gamer.MAC else 14, cover)
    p2, h2, now2 = other[0]
    ok("another window in front ends it", why.startswith(play.say("Σταμάτησα", "I stopped")), why)
    ok("and nothing was written there", not now2()["keys"] and not now2()["clicks"], now2())
    for _ in range(3):  # a click of the game may have brought it to the front again: then it is not covered
        if next(iter(d.windows()), None) != h:
            break
        other.append(start("Letter"))
        time.sleep(3)
    first = [d.title(x) for x in d.windows()][:2]
    ok("a covered game is not played", first[:1] == ["Letter"] and played(h, 10)[0].startswith("Stop"), first)
    p2.kill()
p.kill()
[x.kill() for x in STARTED]
print("wrong:", wrong, flush=True)
os._exit(0)
