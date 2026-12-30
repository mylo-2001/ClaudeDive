"""Whole jobs in programs that show no buttons to the system, from one program to another. Claude is a stand-in that knows where things are. python anyapp.py app/scripts OUT"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

APP, OUT = str(pathlib.Path(sys.argv[1]).resolve()), pathlib.Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, APP)
sys.argv = ["anyapp"]
os.environ["HOME"] = tempfile.mkdtemp()  # programs that are "installed" here leave nothing behind
home = pathlib.Path(os.environ["HOME"])
wrong = 0

BOARD = r'''
import sys, tkinter as tk
name, log, x = sys.argv[1], open(sys.argv[2], "a", encoding="utf8", buffering=1), int(sys.argv[3])
r = tk.Tk(className=name.replace(" ", "")); r.title(name); r.geometry(f"520x300+{x}+80")
c = tk.Canvas(r, width=520, height=200, bg="white", highlightthickness=0); c.place(x=0, y=0)
for n, (a, t) in enumerate((("#cde", "New"), ("#fcc", "Delete"), ("#cfc", "Export"))):
    c.create_rectangle(20 + n * 160, 20, 160 + n * 160, 70, fill=a); c.create_text(90 + n * 160, 45, text=t, font=("Helvetica", 16))
mark = c.create_text(260, 140, text="", font=("Helvetica", 20))
def press(e):
    t = ("New", "Delete", "Export")[max(0, min(2, (e.x - 20) // 160))] if 20 <= e.y <= 70 else "-"
    print(name, "press", t, file=log); c.itemconfig(mark, text=t + " was pressed")
c.bind("<Button-1>", press)
f = tk.Text(r, font=("Helvetica", 16)); f.place(x=20, y=210, width=480, height=70)
def text(was=[""]):
    t = f.get("1.0", "end-1c")
    if t != was[0]: was[0] = t; print(name, "text", t, file=log)
    r.after(60, text)
text(); r.lift(); r.focus_force(); r.mainloop()
'''
CLAUDE = r'''
import sys, json, re, pathlib
rules, notes = open(sys.argv[1], encoding="utf8").read(), open(sys.argv[2], "a", encoding="utf8", buffering=1)
at_field = False
shared = pathlib.Path(sys.argv[2]).with_name("field")
for line in sys.stdin:
    c = json.loads(line)["message"]["content"]
    t = " ".join(x.get("text", "") for x in c); pics = sum(x["type"] == "image" for x in c)
    if "red ring" in rules:
        kind = "eye"; at_field = shared.exists(); s = json.dumps([{"words": "", "does": "field" if at_field else "plain"}] * pics)
    else:
        kind = "picture" if "You see its picture" in rules else "list"
        wish = t.split("<wish>")[1].split("</wish>")[0]; past = t.split("</wish>")[1].split("<windows>")[0]
        here = next((m[1] for m in re.finditer(r"^\d+\. (.*?) \(.*\(here\)$", t, re.M)), "?")
        size = re.search(r"picture is (\d+) x (\d+)", t); w, h = (int(size[1]), int(size[2])) if size else (520, 300)
        k = w / 520; top = h - 300 * k
        at = lambda x, y: [round(x * k), round(top + y * k)]
        if "guess" in wish: o = {"done": "Which one? " + past.strip()} if "windows fit" in past else {"do": [{"app": "Report"}]}
        elif "refuse" in wish: o = {"done": "Left. " + past.strip()} if "refused" in past else {"do": [{"app": "Second board"}]}
        elif "erase" in wish: o = {"done": "Left. " + past.strip()} if "refused" in past else {"do": [{"click": at(250, 45), "on": "Delete"}]}
        elif here.startswith("Second"):
            o = {"done": "Both are done."} if "done: type" in past else {"say": "Writing", "do": [{"click": at(200, 240), "on": "field"}, {"type": "Καλημέρα 42"}], "tip": "The field is at the bottom of the window"}
        elif here.startswith("Fresh"): o = {"done": "The new program works."} if "done: click" in past else {"do": [{"click": at(90, 45), "on": "New"}]}
        elif "Fresh" in wish: o = {"done": "Not there. " + past.strip()} if "no program" in past or "no window" in past else {"do": [{"app": "Fresh board"}]}
        else: o = {"do": [{"app": "Second board"}]} if "done: click" in past else {"say": "Pressing New", "do": [{"click": at(90, 45), "on": "New"}]}
        shared.write_text("") if any("type" in x for x in o.get("do", [])) else shared.unlink(missing_ok=True)
        s = json.dumps(o)
        print(json.dumps({"kind": kind, "here": here, "past": past.strip()[:300], "answer": o}, ensure_ascii=False), file=notes)
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": s}), flush=True)
'''
TK = os.environ.get("CD_TK", sys.executable)  # pretend programs need tkinter, which the own Python of ClaudeDive may not have


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


import deck  # noqa: E402
import unix  # noqa: E402

unix.KEEP = pathlib.Path(tempfile.mkdtemp())
deck.install(unix.KEEP)
unix.private()
unix.private(unix.server.DATA)
deck.load(unix.server)
unix.keep(hands=True, look=True, film=True, memory=True)
(OUT / "board.py").write_text(BOARD, encoding="utf8")
(OUT / "mind.py").write_text(CLAUDE, encoding="utf8")
log, notes = OUT / "boards.txt.log", OUT / "mind.log"
log.write_text("")
notes.write_text("")


def start(args, rules, at, model=""):
    f = pathlib.Path(tempfile.mkstemp()[1])
    f.write_text(rules, encoding="utf8")
    return subprocess.Popen([sys.executable, str(OUT / "mind.py"), str(f), str(notes)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


unix.server.start = start
asked, answer = [], [False, False]
unix.SURE[0] = lambda q: (asked.append(q), answer[0] or answer[1] and "does not show" in q)[1]  # the second: only the question about the picture
some = []


def board(name: str, x: int) -> None:
    some.append(subprocess.Popen([os.environ.get("CD_TK", sys.executable), str(OUT / "board.py"), name, str(log), str(x)]))
    end = time.time() + 20
    while not any(w["title"] == name for w in unix.windows(True)) and time.time() < end:
        time.sleep(.3)
    time.sleep(.6)


def job(wish: str, title: str, yes: bool = False) -> tuple[str, str, float]:
    h = next((w["id"] for w in unix.windows(True) if w["title"] == title), 0)
    if not h:
        return f"no window {title}: {unix.windows(True)}", "", 0
    j = {"id": f"{len(asked)}-{time.time_ns()}", "kind": "do", "state": "works", "text": wish, "window": h, "now": "", "born": time.time(), "files": []}
    unix.server.JOBS[j["id"]] = j
    answer[0], before, t0 = yes, len(log.read_text("utf8")), time.time()
    asked.clear()
    try:
        said = unix.work(j)
    except Exception as e:  # noqa: BLE001 - the others still run
        said = f"{type(e).__name__}: {e}"
        if type(e).__name__ != "Stop":
            __import__("traceback").print_exc()
    j["state"] = "done"
    time.sleep(.5)
    return said, log.read_text("utf8")[before:], time.time() - t0


try:
    board("First board", 40)
    board("Second board", 640)
    said, did, _ = job("Press New in the first board", "First board")
    ok("before the first picture of such a program it asks, and a no holds", len(asked) == 1 and not did and "no picture" in said, (said, did, asked))
    answer[1] = True
    said, did, took = job("Press New in the first board, then write Καλημέρα 42 in the second board", "First board", yes=True)
    ok(f"one job in two programs ({took:.1f} s)", "First board press New" in did and "Second board text Καλημέρα 42" in did and said == "Both are done.", (said, did, asked))
    ok("both were named, so only their pictures are asked, once each", len(asked) == 2 and all("does not show" in q for q in asked), asked)
    ok("it remembers how the program works", any("bottom of the window" in t for v in deck.Live.keep.get("apps", {}).values() for t in v), deck.Live.keep.get("apps"))
    if not unix.MAC:
        was = os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
        said, did, _ = job("Press New in the first board, then write Καλημέρα 42 in the second board", "First board")
        ok(f"also without the service that lists buttons (it was {'there' if was else 'not there'} before)", "First board press New" in did and said == "Both are done.", (said, did, asked))
        if was:
            os.environ["DBUS_SESSION_BUS_ADDRESS"] = was
    said, did, _ = job("refuse: do something there", "First board")
    ok("a program that was not named waits for a yes", len(asked) == 2 and "refused" in said and not did, (said, did, asked))
    said, did, _ = job("erase it", "First board")
    ok("Delete is asked and not pressed", len(asked) == 2 and "Delete" not in did and "refused" in said, (said, did, asked))
    board("Report May", 80)
    board("Report June", 600)
    said, did, _ = job("guess: open the report", "First board")
    ok("two windows with that name: it does not guess", "2 windows fit" in said and not did, (said, did))
    if unix.MAC:
        at = home / "Applications/Fresh board.app/Contents"
        (at / "MacOS").mkdir(parents=True)
        (at / "Info.plist").write_text('<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleExecutable</key><string>go</string><key>CFBundleIdentifier</key><string>test.fresh.board</string><key>CFBundleName</key><string>Fresh board</string><key>CFBundlePackageType</key><string>APPL</string></dict></plist>')
        go = at / "MacOS/go"
        go.write_text(f'#!/bin/sh\nexec "{TK}" "{OUT / "board.py"}" "Fresh board" "{log}" 300\n')
        go.chmod(0o755)
    else:
        at = home / ".local/share/applications"
        at.mkdir(parents=True)
        (at / "fresh-board.desktop").write_text(f'[Desktop Entry]\nType=Application\nName=Fresh board\nExec={TK} {OUT / "board.py"} "Fresh board" {log} 300\n')
    said, did, took = job("Open Fresh board and press New", "First board")
    ok(f"a program that was installed a moment ago ({took:.1f} s)", "Fresh board press New" in did and said == "The new program works.", (said, did, asked))
    begun, shown = [], []
    a = unix.App.__new__(unix.App)
    a.waves, a.tell, a.strict, a.dry = __import__("types").SimpleNamespace(pet=lambda **k: None), shown.append, False, False
    was, unix.begin = unix.begin, lambda *b, **k: begun.append(k["window"])
    a.into("Second board", "in the Second board press New")
    ok("a program that is named is found without a list", begun == [w["id"] for w in unix.windows(True) if w["title"] == "Second board"] and not shown, (begun, shown))
    a.into("Report", "press New in the Report")
    ok("two that fit: the person chooses", len(begun) == 1 and len(shown) == 1 and sorted(w["title"] for w in shown[0]["all"]) == ["Report June", "Report May"], shown)
    unix.begin = was
    unix.keep(look=False)
    said, did, _ = job("Press New in the first board", "First board")
    ok("without the permission to look it does nothing", not did and "picture" in said, (said, did))
    subprocess.run(["screencapture", "-x", str(OUT / "end.png")] if unix.MAC else ["import", "-window", "root", str(OUT / "end.png")], check=False)
finally:
    for p in some:
        p.kill()
    subprocess.run(["pkill", "-f", "Fresh board"], check=False)
print("wrong:", wrong, flush=True)
os._exit(bool(wrong))
