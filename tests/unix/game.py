"""A small game for the test: a dark block comes from the right, Space jumps. python game.py STATE.json TITLE"""
import json
import os
import pathlib
import sys
import tkinter as tk

to, title = pathlib.Path(sys.argv[1]), sys.argv[2]
t = tk.Tk()
t.title(title), t.geometry("640x400+200+120")
if title == "Notice":  # a message that comes over the game, without a frame and without the keyboard
    t.geometry("220x130+410+170"), t.overrideredirect(True), t.attributes("-topmost", True)
c = tk.Canvas(t, width=640, height=400, bg="#f4f1ea", highlightthickness=0)
c.pack()
me, block = c.create_rectangle(100, 300, 130, 340, fill="#d97757"), c.create_rectangle(700, 300, 730, 340, fill="#111111")
c.create_line(0, 340, 640, 340, fill="#888888")
x = {"keys": [], "ups": [], "clicks": [], "moves": 0, "jumps": 0, "hit": 0, "passed": 0}
air, at, STEP = 0, 700.0, float(os.environ.get("CD_STEP", 7))


def down(e):
    global air
    x["keys"].append(e.keysym)
    if e.keysym == "space" and not air:
        air = 26
        x["jumps"] += 1


def tick():
    global air, at
    at -= STEP
    if at < -40:
        at, x["passed"] = 700.0, x["passed"] + 1
    y = 300 - (90 if air > 4 else 40 if air else 0)
    air = max(0, air - 1)
    c.coords(me, 100, y, 130, y + 40), c.coords(block, at, 300, at + 30, 340)
    if 70 < at < 130 and y > 265:
        x["hit"] += 1
    new = to.with_suffix(".new")
    new.write_text(json.dumps(x)), new.replace(to)
    t.after(20, tick)


t.bind("<KeyPress>", down), t.bind("<KeyRelease>", lambda e: x["ups"].append(e.keysym))
t.bind("<Button-1>", lambda e: x["clicks"].append([e.x, e.y])), t.bind("<Motion>", lambda e: x.update(moves=x["moves"] + 1))
t.lift(), t.attributes("-topmost", True)
if title != "Notice":
    t.after(300, lambda: t.attributes("-topmost", False)), t.after(400, t.focus_force)
tick()
t.mainloop()
