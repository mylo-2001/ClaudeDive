"""A window with words in it for the test: each line that comes in is written there and marked; an empty one marks nothing. python marks.py TITLE"""
import sys
import threading
import tkinter as tk

t = tk.Tk()
t.title(sys.argv[1]), t.geometry("420x160+60+60")
x = tk.Text(t)
x.pack()


def put(line: str) -> None:
    x.delete("1.0", "end")
    x.insert("1.0", line)
    if line:
        x.tag_add("sel", "1.0", "end-1c")
    else:
        t.selection_clear()
    print("there", flush=True)


def read() -> None:
    for line in sys.stdin:
        t.after(0, put, line.rstrip("\n"))


threading.Thread(target=read, daemon=True).start()
t.mainloop()
