"""The key that is held to speak, pressed for real. python talkkey.py app/scripts OUT"""
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

MAC, wrong = sys.platform == "darwin", 0


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


p = subprocess.Popen([sys.executable, str(Path(sys.argv[1]) / "talkkey.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
q: queue.Queue = queue.Queue()
threading.Thread(target=lambda: [q.put((x.strip(), time.time())) for x in p.stdout], daemon=True).start()


def words(wait=1.0):
    out, end = [], time.time() + wait
    while time.time() < end:
        try:
            out.append(q.get(timeout=.05))
        except queue.Empty:
            pass
    return out


if MAC:
    import Quartz as Q
    src = Q.CGEventSourceCreate(Q.kCGEventSourceStateHIDSystemState)

    def key(code, down, flags):
        e = Q.CGEventCreateKeyboardEvent(src, code, down)
        Q.CGEventSetFlags(e, flags)
        Q.CGEventPost(Q.kCGHIDEventTap, e)
        time.sleep(.03)
    both = Q.kCGEventFlagMaskControl | Q.kCGEventFlagMaskAlternate

    def combo(hold, main=2):
        key(59, True, Q.kCGEventFlagMaskControl), key(58, True, both), key(main, True, both)
        time.sleep(hold)
        key(main, False, both), key(58, False, Q.kCGEventFlagMaskControl), key(59, False, 0)
else:
    from Xlib import XK, X, display
    from Xlib.ext import xtest
    d = display.Display()

    def combo(hold, main=XK.XK_space):
        some = [d.keysym_to_keycode(k) for k in (XK.XK_Control_L, XK.XK_Alt_L, main)]
        for c in some:
            xtest.fake_input(d, X.KeyPress, c)
        d.sync()
        time.sleep(hold)
        for c in reversed(some):
            xtest.fake_input(d, X.KeyRelease, c)
        d.sync()
first = words(6)
ok("the system gives the key", [w for w, _ in first] == ["ready"], first)
combo(1.5)
got = words()
ok("held: one down and one up, also while the key repeats itself", [w for w, _ in got] == ["down", "up"], got)
ok("it knows how long", len(got) == 2 and 1.3 < got[1][1] - got[0][1] < 1.9, got)
combo(.08)
got = words()
ok("pressed for a moment", [w for w, _ in got] == ["down", "up"] and got[1][1] - got[0][1] < .3, got)
combo(.1, 3 if MAC else XK.XK_f)
ok("other keys are not told to it", not (got := words()), got)
p.stdin.close()
time.sleep(1)
ok("it ends with its parent", p.poll() is not None)
p.kill()
print("wrong:", wrong, flush=True)
