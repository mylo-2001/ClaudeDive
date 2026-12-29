"""The creature on the desktop, with presses of the mouse made here: tap, drag, menu, bubble, island. Pictures go to the folder given.
Linux: real presses through XTEST. Mac: events put into the queue of the program, so it needs no permission; the way from a real mouse to the queue is the system's."""
import pathlib
import subprocess
import sys
import time

OUT = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else str(pathlib.Path(__file__).resolve().parents[2] / "app" / "scripts"))
import fx  # noqa: E402
import mate  # noqa: E402
import veil  # noqa: E402

said, wrong = [], 0
mate.Mate.tell = staticmethod(lambda **x: said.append(x))
one = mate.Mate(None)
real = fx.cursor
at = [real()]


def ok(what: str, good) -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, flush=True)


def turn(seconds: float, each=lambda: None) -> None:
    end = time.time() + seconds
    while time.time() < end:
        now = time.time()
        one.hear()
        one.figure(now), one.mouse(now), one.speak(now), one.island(now, .03)
        if one.petals and (got := one.petals.step()):
            one.petals = None
            said.append({"k": "menu", "what": got})
        each()
        time.sleep(.03)


def mouse(kind: str, x: float, y: float, on=None) -> None:
    at[0] = veil.Point(round(x), round(y))
    if veil.MAC:
        import AppKit
        on = on or one.layer
        f, k = on.win.frame(), on.k
        n = {"down": 1, "up": 2, "menu": 3}[kind]
        p = AppKit.NSMakePoint(x / k - f.origin.x, veil.top() - y / k - f.origin.y)
        veil.app().postEvent_atStart_(AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(n, p, 0, 0, on.win.windowNumber(), None, 0, 1, 1.0), False)
    else:
        from Xlib import X
        from Xlib.ext import xtest
        d = veil.wire()
        xtest.fake_input(d, X.MotionNotify, x=round(x), y=round(y))
        xtest.fake_input(d, X.ButtonRelease if kind == "up" else X.ButtonPress, 3 if kind == "menu" else 1)
        if kind == "menu":
            xtest.fake_input(d, X.ButtonRelease, 3)
        d.sync()


def picture(name: str) -> None:
    subprocess.run(["screencapture", "-x", str(OUT / f"{name}.png")] if veil.MAC else ["import", "-window", "root", str(OUT / f"{name}.png")], check=False)


def middle() -> tuple[float, float]:
    return one.x + one.n / 2, one.y + one.n / 2


if veil.MAC:
    fx.cursor = lambda: at[0]  # the real pointer of the test computer stays where it is
turn(2)
picture("creature1")
mouse("down", *middle()), turn(.15), mouse("up", *middle()), turn(.3)
ok("a press is a tap", said == [{"k": "tap", "open": True}])
said.clear()
one.q.put({"on": True, "mood": "listen"}), turn(.8, lambda: one.q.put({"level": .7}))
picture("creature2")
ok("the island is there while it listens", one.isle)
one.q.put({"on": False, "mood": "work"}), one.q.put({"say": "«Φτιάξε μου ένα μικρό site για τον φούρνο μου, με ωράριο και χάρτη»"}), turn(.8)
picture("creature3")
ok("the bubble is there, the island is gone", one.bubble and not one.isle)
x, y = middle()
mouse("down", x, y), turn(.15), mouse("up", x - 300 * one.k, y - 260 * one.k), turn(.3)
ok("dragged to where it was let go", said and said[-1]["k"] == "sit" and abs(middle()[0] - x + 300 * one.k) < 4 and abs(middle()[1] - y + 260 * one.k) < 4)
ok("the bubble came along", one.bubble and abs(one.bx + one.bw / 2 - middle()[0]) < 4)
said.clear()
mouse("menu", *middle()), turn(1.1)
picture("creature4")
ok("the menu is open, the bubble is gone", one.petals and not one.bubble)
if one.petals:
    p = one.petals
    a, b = p.spot(len(sys.modules["petmenu"].ITEMS) - 1)
    mouse("down", p.x + a + p.W * p.k / 2, p.y + b + 20 * p.k, p.layer), turn(1)
ok("its last entry ends the program", said and said[-1] == {"k": "menu", "what": "quit"})
one.q.put(None)
ok("the end of the input ends it", not one.hear())
print("wrong:", wrong)
raise SystemExit(bool(wrong))
