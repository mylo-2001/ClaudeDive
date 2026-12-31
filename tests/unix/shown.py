"""What ClaudeDive shows on Linux and the Mac without its large window: the field with the list, a question with yes and no, the stroll, its own pointer, the hand-drawn marks,
the 97% warning, the porthole of the hidden browser and /replay. Pictures go to the folder given.
Linux: real presses and keys through XTEST. Mac: events put into the queue of the program; what runs in a process of its own is only shown and ended there."""
import base64
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import time

import numpy as np
OUT, APP = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2] if len(sys.argv) > 2 else str(pathlib.Path(__file__).resolve().parents[2] / "app" / "scripts")
sys.path.insert(0, APP)
sys.argv = ["shown"]
import fx  # noqa: E402
import mate  # noqa: E402
import surf  # noqa: E402
import veil  # noqa: E402
import waves  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

said, wrong = [], 0
mate.Mate.tell = staticmethod(lambda **x: said.append(x))
one, at = mate.Mate(None), [veil.Point(300, 300)]


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


def until(good, wait: float = 12, each=lambda: time.sleep(.05)) -> bool:
    end = time.time() + wait
    while time.time() < end:
        if good():
            return True
        each()
    return bool(good())


def turn(seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        now = time.time()
        dt, one.then = min(.1, now - one.then), now
        one.hear()
        one.figure(now), one.mouse(now), one.stroll(now, dt), one.beside(now), one.speak(now), one.island(now, dt)
        time.sleep(.01)


def picture(name: str) -> None:
    subprocess.run(["screencapture", "-x", str(OUT / f"{name}.png")] if veil.MAC else ["import", "-window", "root", str(OUT / f"{name}.png")], check=False)


def wire():
    from Xlib import display
    wire.d = getattr(wire, "d", None) or display.Display()
    return wire.d


def move(x: float, y: float) -> None:
    at[0] = veil.Point(round(x), round(y))
    if not veil.MAC:
        from Xlib import X
        from Xlib.ext import xtest
        xtest.fake_input(wire(), X.MotionNotify, x=round(x), y=round(y))
        wire().sync()


def click(x: float, y: float, on=None, kinds=("down", "up")) -> None:
    move(x, y)
    for kind in kinds:
        if veil.MAC:
            import AppKit
            f, k = on.win.frame(), on.k
            p = AppKit.NSMakePoint(x / k - f.origin.x, veil.top() - y / k - f.origin.y)
            veil.app().postEvent_atStart_(AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_({"down": 1, "up": 2}[kind], p, 0, 0, on.win.windowNumber(), None, 0, 1, 1.0), False)
        else:
            from Xlib import X
            from Xlib.ext import xtest
            xtest.fake_input(wire(), X.ButtonPress if kind == "down" else X.ButtonRelease, 1)
            wire().sync()


def real(x: float, y: float) -> None:
    """A press of the mouse itself, for a window of another process. The Mac counts in points."""
    if not veil.MAC:
        return click(x, y)
    import Quartz as q
    p, was = (x / veil.scale(), y / veil.scale()), q.CGEventGetLocation(q.CGEventCreate(None))
    for kind in (q.kCGEventMouseMoved, q.kCGEventLeftMouseDown, q.kCGEventLeftMouseUp):
        q.CGEventPost(q.kCGHIDEventTap, q.CGEventCreateMouseEvent(None, kind, p, q.kCGMouseButtonLeft))
        time.sleep(.12)
    print("--    the pointer went from", tuple(round(v) for v in was), "to", tuple(round(v) for v in p))


def write(text: str) -> None:
    """Keys: letters, / and the two with a name."""
    names = {"\r": ("Return", 36), "\x1b": ("Escape", 53)}
    for c in text:
        if veil.MAC:
            import AppKit
            for kind in (10, 11):
                veil.app().postEvent_atStart_(AppKit.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(kind, AppKit.NSMakePoint(0, 0), 0, 0, (one.field or one.pane).type.win.windowNumber(), None, c, c, False, names.get(c, ("", 0))[1]), False)
        else:
            from Xlib import X, XK
            from Xlib.ext import xtest
            code = wire().keysym_to_keycode(XK.string_to_keysym(names[c][0] if c in names else {"/": "slash", " ": "space"}.get(c, c)))
            xtest.fake_input(wire(), X.KeyPress, code), xtest.fake_input(wire(), X.KeyRelease, code)
            wire().sync()
        turn(.06)


if veil.MAC:
    fx.cursor = lambda: at[0]  # the real pointer of the test computer stays where it is

# ---------- the field at the creature
one.q.put({"rows": [["model", "Which Claude answers", "model", False], ["web", "A job on web pages", "web", True], ["window", "The large window", "window", False]], "field": True})
turn(1.5)
write("how far")
picture("shown1")
ok("letters arrive in the field", one.field and one.field.type.text == "how far", one.field and one.field.type.text)
write("\r")
turn(.6)
ok("Return sends them and closes the field", {"k": "text", "text": "how far"} in said and not one.field, said)
one.q.put({"field": True})
turn(1.2)
write("/w")
turn(.6)
picture("shown2")
ok("the list shows what fits", one.field and [r[0] for r in one.field.menu.rows] == ["web", "window"], one.field and one.field.menu.rows)
write("\x1b\x1b")
turn(.8)
ok("Escape closes the list and the field", not one.field)

# ---------- a question
one.q.put({"ask": "Shall I press “Send”?", "id": 7})
turn(.25)


def answer(name: str, a=None) -> None:
    a = a or one.ask[1]
    x1, y1, x2, y2 = a.at[name] if hasattr(a, "at") else a.boxes()[name]
    if veil.MAC:
        f = a.layer.win.frame()
        x, y = f.origin.x * a.layer.k, (veil.top() - f.origin.y - f.size.height) * a.layer.k
    else:
        g = a.layer.win.get_geometry()
        x, y = g.x, g.y
    click(x + (x1 + x2) / 2, y + (y1 + y2) / 2, a.layer)


answer("yes")
turn(.2)
ok("a press that came too early does not count", not [x for x in said if x["k"] == "answer"])
turn(.8)
picture("shown3")
answer("yes")
turn(.4)
ok("yes is yes, for this question", {"k": "answer", "id": 7, "yes": True} in said)
one.q.put({"ask": "word " * 400, "id": 8})
turn(.5)
ok("a question that does not fit is given to the window", {"k": "long", "id": 8} in said and not one.ask)

# ---------- the card at the creature: permissions, a long answer, a code
ROWS = [{"id": n, "on": n == "mic", "name": f"Permission {n}", "about": "What it means, in one or two lines that are long enough to need a second one."} for n in ("look", "hands", "mic", "tv", "skills", "booth", "pet", "effects", "splash", *(f"more{i}" for i in range(21)))]  # also a very large screen needs a second page
one.q.put({"pane": {"id": "rights", "title": "What you allow", "rows": ROWS}})
turn(1.2)
picture("shown6")
ok("the permissions are a card of several pages", one.pane and len(one.pane.pages) > 1)
answer("on:look", one.pane)
turn(.4)
ok("a press on a switch turns it on", {"k": "pane", "id": "rights", "row": "look", "on": True} in said, said[-2:])
answer("next", one.pane)
turn(.4)
ok("the next page comes", one.pane and one.pane.page == 1)
answer("close", one.pane)
turn(.8)
ok("the x closes it", not one.pane)
one.q.put({"pane": {"id": "fill-3", "title": "Code of the TV", "about": "Type what the TV shows.", "fill": True, "secret": True}})
turn(1.4)
write("web")
turn(.3)
picture("shown7")
write("\r")
turn(.8)
ok("a code is given back once and the card closes", {"k": "pane", "id": "fill-3", "text": "web"} in said and not one.pane, said[-2:])
one.q.put({"pane": {"id": "answer", "title": "An answer", "text": "A line that says something useful about the trip. " * 14}})
turn(1.0)
picture("shown8")
ok("a long answer is a card too", one.pane and one.pane.id == "answer")
one.q.put({"pane": {"id": "answer", "end": True}})
turn(.8)
ok("and it can be taken away", not one.pane)
move(300, 200)
x = one.x
one.loved = 0
one.q.put({"walk": True})
turn(4)
calm = __import__("fx").calm()  # a system that shows no animations: then it stays where it is
ok("it strolls along the edge" if not calm else "it stands still where the system wants no motion", (abs(one.x - x) > 5) != calm, f"{one.x - x:.0f}")
one.q.put(None)
one.hear()

# ---------- without a screen: places in a picture, the limits, the reel
import deck  # noqa: E402
import talks  # noqa: E402
import unix  # noqa: E402
box = lambda *v: talks.spot(list(v), (1000, 500))
ok("a place in a picture", box(100, 100, 200, 50) == (.1, .2, .2, .1) and not any((box(-5, 0, 10, 10), box(0, 0, 0, 5), box(900, 0, 300, 10), box(0, 0, 1000, 500), box(True, 1, 2, 3), box("1", 1, 2, 3), box(1, 2, 3), talks.spot("x", (9, 9)))))
got = unix.pointed('Press Send.\n{"box": [100, 100, 200, 50], "word": "Send"}', (1000, 500))
ok("the place leaves the answer", got == ("Press Send.", (.1, .2, .2, .1), "Send"), got)
ok("other answers stay whole", unix.pointed("One.\nTwo.", (9, 9))[0] == "One.\nTwo." and unix.pointed('One.\n{"box": 1', (9, 9))[0] == "One." and unix.pointed('A\n{"box": [1,1,2,2], "word": "password: hunter22x"}', (9, 9))[2] == "")
unix.KEEP = pathlib.Path(tempfile.mkdtemp())
deck.install(unix.KEEP)
import limits  # noqa: E402
import shown  # noqa: E402
deck.load(unix.server)
row = lambda full: {"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": {"five_hour": {"utilization": full, "resetsAt": time.time() + 3600}}}}
surf.HEARD[0](row(.96))
ok("96% is no reason to ask", limits.worst() is None)
surf.HEARD[0](row(.973))
ok("97% is", limits.worst() and limits.worst()[0] == "five_hour")
live = deck.Live(unix.server, {"id": "me", "state": "works"})
unix.server.JOBS["1234567890-abcdef01"] = {"id": "1234567890-abcdef01", "kind": "ask", "state": "works", "text": "x", "now": "", "born": 1, "files": []}
limits.hold(live, time.time() + 600)
ok("stop ends the other jobs", unix.server.JOBS["1234567890-abcdef01"]["state"] != "works", unix.server.JOBS["1234567890-abcdef01"]["state"])
try:
    unix.server.start([], "", unix.KEEP)
    ok("and nothing new begins", False)
except unix.server.Stop as e:
    ok("and nothing new begins", "/usage" in str(e) or "/όρια" in str(e), e)
limits.say_so(live, "continue")
ok("until the person goes on", not limits.held())
r = shown.Reel()
r.grab = lambda: Image.new("RGB", (400, 300), (int(time.time() * 90) % 255, 20, 20))
r.start()
time.sleep(1.2)
r.step({"type": ""}), r.step({"click": "password: hunter22x"}), r.step({"click": "Send"}, "no")
r.stop()
time.sleep(.6)
n = len(r.frames)
time.sleep(.6)
ok("the reel records only while it works", 1 < n == len(r.frames), n)
ok("and keeps no secret words", len(r.steps) == 3 and "hunter" not in json.dumps(list(r.steps)) and "Send" in r.steps[-1][1])
for may in (False, True):
    try:
        shown.again(waves.Waves(False), may, r)
        ok("no replay without permission or effects", False)
    except shown.Stop:
        pass

# ---------- each in a process of its own
w = waves.Waves(True)
ok("see-through windows work", w.on)


def page(i: int, size=(1280, 860)) -> bytes:
    im = Image.new("RGB", size, (245, 245, 240))
    ImageDraw.Draw(im).rectangle((100 + i * 60, 300, 300 + i * 60, 380), fill=(210, 90, 60))
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


k = 1 if veil.MAC else veil.scale()
w.point(600 * k, 420 * k)
ok("the pointer says when it is there", w.arrived.is_set() or until(w.arrived.is_set))
w.mark([{"kind": "circle", "at": [200, 500, 160, 50], "text": "Press here"}, {"kind": "arrow", "at": [420, 620, 520, 560]}], 30)
eye = w.hole()
eye("Looking at the prices", (300, 340), page(0))
g = w.show("gauge")
w.say(g, {"k": .97, "head": "97% of the 5-hour limit", "about": "Starts again 18:00", "ask": "Stop here?", "stop": "Stop", "go": "Go on", "until": time.time() + 500})
time.sleep(6 if veil.MAC else 3)
w.point(700 * k, 300 * k)
picture("shown4")
drawn, arrow = w.drawn, w.arrow
ok("marks, porthole and warning are there", all(p.poll() is None for p in (drawn, g, arrow)))


def whole(name: str) -> tuple:
    """The rows of the screen that the warning (above) and the porthole (below) take: a part may not stay away."""
    im = np.asarray(Image.open(OUT / f"{name}.png").convert("RGB")).sum(2) > 25
    rows = lambda a, b: [int(v) + a for v in np.where(im[a:b, 960:1240].any(1))[0][[0, -1]]]
    return rows(0, 300), rows(400, 716)


if not veil.MAC:  # there the desktop has a picture of its own behind them
    up, low = whole("shown4")
    ok("the warning is whole", up[1] - up[0] >= 128, up)
    ok("the porthole is whole", low[1] - low[0] >= 198, low)


def differs(a: str, b: str, box) -> bool:
    f = 1 if not veil.MAC else Image.open(OUT / f"{a}.png").width / veil.work_area(*at[0])[2]
    x, y = (Image.open(OUT / f"{n}.png").convert("RGB").crop([round(v * f) for v in box]) for n in (a, b))
    from PIL import ImageChops
    return max(v[1] for v in ImageChops.difference(x, y).getextrema()) > 60


try:  # the window under the circle moved, and then another one came over it
    for name, line in (("shown4b", {"move": [60, 130], "see": True}), ("shown4c", {"move": [60, 130], "see": False})):
        drawn.stdin.write(json.dumps(line) + "\n")
        drawn.stdin.flush()
        time.sleep(2 if veil.MAC else 1)
        picture(name)
    old, new = (190, 490, 370, 520), (250, 662, 430, 690)
    ok("a circle goes with its window", differs("shown4", "shown4b", old))
    ok("and hides under another one", differs("shown4b", "shown4c", new))
except OSError as e:
    ok("a circle goes with its window", False, e)
if not veil.MAC:
    a = veil.work_area(*at[0])
    q = veil.scale()
    click(a[2] - (limits.W + 18) * q + 168 * q, a[1] + (18 + 103) * q)
    ok("Stop at 97% says stop", g.stdout.readline().strip() == "stop")
else:
    w.shut(g)
eye(mood="done")
w.mark([], 0), w.lift()
ok("each ends without an error when it is over", until(lambda: all(p.poll() is not None for p in (drawn, g, arrow))) and not any(p.returncode for p in (drawn, g, arrow)), [p.returncode for p in (drawn, g, arrow)])

frames = [[i * .6, base64.b64encode(page(i, (900, 600))).decode()] for i in range(8)]
o = {"frames": frames, "steps": [[.5, "wrote", ""], [1.8, "pressed: Save", ""], [3.2, "pressed: Send", "It was not done"]], "to": str(pathlib.Path(tempfile.mkdtemp()) / "Replays")}
p = w.show("player")
w.say(p, o)
time.sleep(5 if veil.MAC else 3)
picture("shown5")
ok("the replay plays", p.poll() is None)
if not veil.MAC:
    waves.stand_in()
    from player import Player
    a, q = veil.work_area(*at[0]), veil.scale()
    one_ = Player(o, q, False, ((a[2] - a[0]) / q, (a[3] - a[1]) / q))
    X, Y, b = (a[0] + a[2] - one_.W * q) / 2, (a[1] + a[3] - one_.H * q) / 2, one_.boxes()
    mid = lambda n: (X + (b[n][0] + b[n][2]) / 2 * q, Y + (b[n][1] + b[n][3]) / 2 * q)
    click(*mid("save"))
    ok("it is kept only after a press on Save", until(lambda: list(pathlib.Path(o["to"]).glob("*.gif"))))
    click(X + 100 * q, Y + 25 * q, None, ("down",)), time.sleep(.3), move(X + 60 * q, Y + 45 * q), time.sleep(.3), click(X + 60 * q, Y + 45 * q, None, ("up",)), time.sleep(.4)
    X, Y = X - 40 * q, Y + 20 * q
    click(*mid("close"))
else:
    w.shut(p)
ok("it moves with the mouse and closes", until(lambda: p.poll() is not None) and p.returncode == 0)
import center  # noqa: E402
facts, got, shown_ = {"version": "1.9.0", "newer": "", "own": False, "models": [["Opus", "opus", False], ["Haiku", "haiku", True]], "efforts": [["Low", "low", True], ["High", "high", False]],
                      "limits": [["5 hours", .4, "18:00"], ["Week", .9, "3 Jan"]], "rights": [3, 16], "jobs": [[2, "10:00", "Make a page for the bakery", "done"], [1, "09:10", "Rename the photos", "stopped"]]}, [], []


def runs():
    shown_.append(w.show("center", pipe=True))
    return shown_[-1]


center.open_(runs, lambda ask_: facts, got.append)
time.sleep(6 if veil.MAC else 4)
picture("shown6")
p = shown_[0]
ok("the Control Center is open", p.poll() is None)
a, q = veil.work_area(*at[0]), veil.scale()
q = min(q, (a[2] - a[0]) / (center.W + 2 * center.E), (a[3] - a[1]) / (560 + 2 * center.E))
c = center.Center(q, False)
c.hear(facts)
X, Y = (a[0] + a[2] - (center.W + 2 * center.E) * q) / 2, max(a[1], (a[1] + a[3] - (c.H + 2 * center.E) * q) / 2)
mid = lambda n: (X + (center.E + c.spots[n][0] + c.spots[n][2] / 2) * q, Y + (center.E + c.spots[n][1] + c.spots[n][3] / 2) * q)
real(*mid("/model haiku")), time.sleep(.5)
ok("what is chosen already orders nothing", not got, got)
real(*mid("/model opus"))
ok("a press on a model is a command, and it stays open", until(lambda: got == ["/model opus"], 5) and p.poll() is None, got)
facts = {**facts, "models": [["Opus", "opus", True], ["Haiku", "haiku", False]]}
time.sleep(3)
picture("shown7")
real(*mid("/history 2 again"))
ok("do it again is a command, and it closes", until(lambda: got[1:] == ["/history 2 again"], 5) and until(lambda: p.poll() is not None), got)
w.off()
print("wrong:", wrong)
raise SystemExit(bool(wrong))
