"""Linux and Mac: what counts as a yes. The real App.sure() with a stand-in for the creature that shows the question. Needs no screen.
python tests/unix/yes.py FOLDER_OF_SCRIPTS"""
import sys
import threading
import time
from types import SimpleNamespace as N

sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import queue  # noqa: E402

import unix  # noqa: E402

bad = 0


def ask(name, want, act=None, text="Shall I press “Send”?", late=None):
    global bad
    a = unix.App.__new__(unix.App)
    a.__dict__.update(GRACE=.6, count=0, asked={}, long={}, win=N(gone=True), waves=N(pet=lambda **k: None, here=lambda: True), tell=lambda x: None)
    unix.server.JOBS.clear()
    unix.server.JOBS["1"] = {"state": "works"}
    if act:
        threading.Timer(.2, lambda: act(a)).start()
    if late:
        threading.Timer(.5, lambda: late(a)).start()
    got = a.sure(text)
    ok = got is want and not a.asked and not a.long
    bad += not ok
    print("ok   " if ok else "WRONG", name, "" if ok else (got, a.asked, a.long))


def put(x):
    return lambda a: a.asked[a.count].put(x)


def stop(a):
    unix.server.JOBS["1"].update(state="stopped")


ask("yes", True, put(True))
ask("no", False, put(False))
for odd in ("yes", 1, {"yes": True}, None):  # only a real yes of ours counts, never something that looks like one
    ask(f"{odd!r} is not a yes", False, put(odd))
ask("yes, and then a no in the moment after it", False, put(True), late=lambda a: a.back_("no"))
ask("yes, and the job is stopped in the moment after it", False, put(True), late=stop)
real = queue.Queue.get
queue.Queue.get = lambda q, block=True, timeout=None: real(q, block, .3 if timeout == 120 else timeout)
ask("nobody answers", False)
queue.Queue.get = real
print("wrong:", bad)
sys.exit(bool(bad))
