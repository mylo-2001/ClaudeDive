"""Inside a Wayland session: python wayland.py APP OUT. What ClaudeDive may do there, what it says about the rest, and the picture that the person chooses."""
import os
import pathlib
import subprocess
import sys
import tempfile
import time

APP, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, str(APP))
os.environ["HOME"] = tempfile.mkdtemp()
import deck  # noqa: E402
deck.install(pathlib.Path(tempfile.mkdtemp()))
import portal  # noqa: E402
import unix  # noqa: E402
from backends.linux.pick import desktop as d  # noqa: E402
wrong = 0


def ok(what: str, good: bool, saw="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else saw, flush=True)


def said(work) -> str:
    try:
        return f"(no stop: {work()!r})"
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__}: {e}"


form = subprocess.Popen(["/usr/bin/python3", str(pathlib.Path(__file__).with_name("form.py")), str(OUT / "did.json")], env={**os.environ, "GDK_BACKEND": "wayland"}, stderr=subprocess.DEVNULL)
try:
    end = time.time() + 20
    while time.time() < end and not any("Customer" in w["title"] for w in unix.windows(True)):
        time.sleep(.5)
    seen = unix.windows(True)
    print("--   ", type(d).__name__, d.capabilities(), seen)
    ok("this is the Wayland part", type(d).__name__ == "Wayland")
    ok("it finds the window of a program", any("Customer" in w["title"] for w in seen), seen)
    ok("the desktop itself is not offered", not any(w["app"] in ("gnome-shell", "plasmashell") for w in seen), seen)
    ok("for a picture the person chooses", [w["id"] for w in unix.windows()] == [unix.CHOOSE], unix.windows())
    ok("nobody guesses which window is in front", len(d.stack()) == 0 or d.focus(d.stack()[0]) == d.stack()[0], d.stack())
    import gamer
    h = next(w["id"] for w in seen if "Customer" in w["title"])
    ok("a game says plainly why not", "Wayland" in said(lambda: gamer.fits(h, lambda *a: False)), said(lambda: gamer.fits(h, lambda *a: False)))
    p = subprocess.Popen([sys.executable, str(APP / "talkkey.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)  # it lives as long as its line in
    word = p.stdout.readline().strip()
    p.kill()
    ok("no key is promised that would not work", word == "taken", word)
    import veil
    ok("its creature and effects can be shown", veil.ready())
    if os.environ.get("CHOSEN"):  # a desktop with a real portal; the choosing is done by a stand-in for the person's mouse
        t = time.time()
        try:
            im = portal.picture(wait=40)
            im.save(OUT / "chosen.png")
            ok("the chosen part comes as a picture", f"{im.width}x{im.height}" == os.environ["CHOSEN"], im.size)
        except portal.Trouble as e:
            ok("the chosen part comes as a picture", False, e)
        print("--    seconds:", round(time.time() - t, 1))
        pathlib.Path(os.environ["NO"]).touch()
        ok("a no is a no", "Trouble" in said(lambda: portal.picture(wait=20)), said(lambda: portal.picture(wait=5)))
    else:
        t = time.time()
        why = said(lambda: portal.picture(wait=8))
        ok("without a portal it says so and does not hang", "Trouble" in why and time.time() - t < 45, why)
finally:
    form.kill()
print("wrong:", wrong, flush=True)
os._exit(0)
