"""The real mouse and keyboard in a program that shows no buttons to the system. python finger.py app/scripts OUT"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

APP = r'''
import sys, tkinter as tk
log = open(sys.argv[1], "a", encoding="utf8", buffering=1)
say = lambda *a: print(*a, file=log)
r = tk.Tk(); r.title("Strange program"); r.geometry("640x420+120+90")
c = tk.Canvas(r, width=640, height=300, bg="white", highlightthickness=0); c.place(x=0, y=0)
def box(x, y, w, name, col):
    c.create_rectangle(x, y, x + w, y + 40, fill=col, tags=name); c.create_text(x + w / 2, y + 20, text=name, tags=name)
box(30, 30, 120, "New", "#cde"); box(180, 30, 120, "Send", "#fcc"); box(330, 30, 60, "Clip", "#cfc")
where = lambda e: next((t for t in ("New", "Send", "Clip") for b in [c.bbox(t)] if b[0] <= e.x <= b[2] and b[1] <= e.y <= b[3]), "-")
c.bind("<Button-1>", lambda e: say("press", where(e), e.x, e.y)); c.bind("<Double-Button-1>", lambda e: say("double", where(e)))
for n in (2, 3): c.bind(f"<Button-{n}>", lambda e: say("right", where(e)))
c.bind("<ButtonRelease-1>", lambda e: say("release", e.x, e.y))
r.bind_all("<MouseWheel>", lambda e: say("wheel", "down" if e.delta < 0 else "up")); r.bind_all("<Button-5>", lambda e: say("wheel down")); r.bind_all("<Button-4>", lambda e: say("wheel up"))
f = tk.Text(r, font=("Helvetica", 16)); f.place(x=30, y=310, width=560, height=90)
def text():
    t = f.get("1.0", "end-1c")
    if t != text.was: text.was = t; say("text", repr(t))
    r.after(60, text)
text.was = ""; text()
f.bind("<Control-b>", lambda e: say("combo b") or "break"); f.bind("<Command-b>" if sys.platform == "darwin" else "<Control-B>", lambda e: say("combo b") or "break")
r.lift(); r.focus_force(); say("ready"); r.mainloop()
'''


def main() -> None:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    (out / "strange.py").write_text(APP, encoding="utf8")
    log = out / "strange.log"
    log.write_text("")
    import tempfile

    import deck
    deck.install(Path(tempfile.mkdtemp()))
    import finger
    import gamer
    import touch
    wrong = 0

    def check(name: str, ok, more="") -> None:
        nonlocal wrong
        wrong += not ok
        print("ok   " if ok else "WRONG", name, "" if ok else more, flush=True)
    app = subprocess.Popen([os.environ.get("CD_TK", sys.executable), str(out / "strange.py"), str(log)])
    hand = None
    try:
        d, h, end = gamer.reader(), 0, time.time() + 25
        while not h and time.time() < end:
            time.sleep(.5)
            h = next((x for x in d.windows() if d.pid_of(x) == app.pid), 0)
        check("the window is found", h)
        time.sleep(1)
        im = lambda: d.picture(h).convert("RGB")
        first = im()
        first.save(out / "strange.png")
        x0, y0, w, t = d.rect(h)
        top = t - 420  # the bar of the title belongs to the window on a Mac
        print("window", (x0, y0, w, t), "picture", first.size, flush=True)
        at = lambda x, y: [round(x * first.width / w), round((y + top) * first.height / t)]
        hand = finger.hand(h)
        hand.ready()
        asked = []
        eye = lambda shots: json.dumps([{"words": "", "does": "field" if writes[0] else "plain"}] * len(shots))
        writes = [False]
        work = touch.Touch(hand, eye, lambda q: asked.append(q) or False, lambda: None)

        def go(name: str, steps: list, want, no=()) -> None:
            before = len(log.read_text("utf8"))
            t0 = time.time()
            try:
                got = work.do(steps, im(), im, lambda: d.rect(h))
            except Exception as e:  # noqa: BLE001 - the others still run
                got = [f"{type(e).__name__}: {e}"]
            took = time.time() - t0
            time.sleep(.6)
            end = time.time() + 5  # a slow test computer draws late; what must not come still has its time to come
            while time.time() < end and not all(x in log.read_text("utf8")[before:] for x in want):
                time.sleep(.1)
            new = log.read_text("utf8")[before:]
            check(f"{name} ({took:.1f} s)", all(x in new for x in want) and not any(x in new for x in no), (got, new[-500:]))
            hand.back()
        go("click", [{"click": at(90, 50), "on": "New"}], ["press New"])
        go("double click", [{"double": at(360, 50), "on": "Clip"}], ["double Clip"])
        go("right click", [{"right": at(90, 50), "on": "New"}], ["right New"])
        go("Send is asked and not pressed", [{"click": at(240, 50), "on": "Send"}], [], ["press Send"])
        check("the question came", len(asked) == 1, asked)
        go("drag", [{"drag": [*at(360, 50), *at(500, 200)], "on": "Clip"}], ["press Clip", "release 500 200"])
        go("scroll", [{"scroll": [*at(300, 200), 3]}], ["wheel down"], ["wheel up"])
        writes[0] = True
        go("write", [{"click": at(200, 350), "on": "field"}, {"type": "Hello, World! 50% (a@b) καλημέρα ώρα ñ €"}], ["Hello, World! 50% (a@b) καλημέρα ώρα ñ €"])
        go("keys", [{"keys": f"{touch.MOD}+b"}], ["combo b"])
        go("delete a letter", [{"keys": "backspace"}, {"type": "X"}], ["ñ X"])
        writes[0] = False
        go("Delete is asked too", [{"click": at(90, 50), "on": "Delete everything"}], [], ["press New"])
        over = subprocess.Popen([os.environ.get("CD_TK", sys.executable), "-c", f"import tkinter as tk; r=tk.Tk(); r.overrideredirect(True); r.geometry('200x120+{x0 + 40}+{y0 + top + 10}'); r.configure(bg='red'); r.attributes('-topmost', True); r.mainloop()"])
        time.sleep(2.5)
        before = len(log.read_text("utf8"))
        try:
            got = work.do([{"click": at(90, 50), "on": "New"}], im(), im, lambda: d.rect(h))
        except Exception as e:  # noqa: BLE001
            got = [f"stopped: {e}"]
        time.sleep(.5)
        check("nothing is pressed through another window", "press" not in log.read_text("utf8")[before:], got)
        over.kill()
    finally:
        hand and hand.end()
        app.kill()
    print("wrong:", wrong, flush=True)


main()
