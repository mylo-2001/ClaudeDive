"""Folders, programs, sound, tour, undo and language on Linux and Mac, with real files in a home folder of its own.
python tests/unix/around.py <app/scripts>    It opens and closes one small program (xeyes or TextEdit) when there is one."""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time

real, home = pathlib.Path.home(), pathlib.Path(os.path.realpath(tempfile.mkdtemp()))
os.environ["HOME"] = str(home)
os.environ["CLAUDEDIVE_LANG"] = "en"
for x in ("Downloads", "Desktop", "Documents", "Documents/Invoices", ".secret"):
    (home / x).mkdir()
sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import unix  # noqa: E402

wrong, asked, yes = 0, [], [True]


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
threading.Thread(target=server.worker, daemon=True).start()
deck.HOST.sure = lambda t: (asked.append(t), yes.pop(0) if len(yes) > 1 else yes[0])[1]


def go(text: str) -> tuple[str, str]:
    try:
        x = unix.sort(text)
        j = unix.begin(x["kind"], x["text"], [], whole=x.get("whole", ""))
    except unix.Stop as e:
        return "refused", str(e)
    end = time.time() + 40
    while j["state"] in ("waits", "works") and time.time() < end:
        time.sleep(.05)
    return j["state"], j["text_out"]


down = home / "Downloads"
names = ("a.pdf", "b.png", "c.png", "notes.txt", "x.part", "Pictures 1.zip")
for n in names:
    (down / n).write_text(n)
yes[:] = [False]
r = go("tidy my downloads")
ok("a no moves nothing", r[0] == "failed" and sorted(p.name for p in down.iterdir()) == sorted(names) and "Before" in asked[-1], (r, asked))
yes[:] = [True]
r = go("/tidy downloads")
ok("it sorts the folder", r[0] == "done" and (down / "PDF/a.pdf").read_text() == "a.pdf" and (down / "Pictures/c.png").exists() and (down / "x.part").exists(), (r, list(down.rglob("*"))))
r = go("put it back")
ok("and puts it back", r[0] == "done" and sorted(p.name for p in down.iterdir()) == sorted(names), (r, list(down.iterdir())))
ok("only once", go("undo")[0] == "failed")
import once  # noqa: E402
real_ask, once.ask = once.ask, lambda *a, **k: '{"pattern": "Trip {n}", "order": "name"}'
r = go("rename all photos in downloads to Trip 1")
ok("many files get new names", r[0] == "done" and (down / "Trip 01.png").read_text() == "b.png" and (down / "Trip 02.png").read_text() == "c.png" and (down / "a.pdf").exists() and "Trip 01.png" in asked[-1], (r, list(down.iterdir())))
r = go("put it back")
ok("and their old ones again", r[0] == "done" and sorted(p.name for p in down.iterdir()) == sorted(names), (r, list(down.iterdir())))
once.ask = real_ask
(home / "Documents/Invoices/i.pdf").write_text("i")
r = go("tidy the folder invoices")
ok("a folder by its name", r[0] == "done" and (home / "Documents/Invoices/PDF/i.pdf").exists(), r)
(home / "Documents/away").symlink_to("/tmp")
for bad in ("tidy the folder secret", "tidy the folder away", "tidy the folder nothing like that"):
    ok(f"not {bad!r}", go(bad)[0] in ("failed", "refused"))
(down / "package.json").write_text("{}")
ok("a project is left alone", go("/tidy downloads")[0] == "failed" and (down / "a.pdf").exists())

r = go("/computer")
ok("what runs", r[0] == "done" and "% CPU" in r[1] and "GB" in r[1], r)
r = go("what sounds play")
r = go("/computer mixer")
ok("the mixer answers", r[0] in ("done", "failed") and "Traceback" not in r[1], r)
import nearby  # noqa: E402

ok("the system is never ended", not any(map(nearby.can, ("systemd", "gnome-shell", "Finder", "WindowServer", "python3.13", "Dock", "Xorg"))) and nearby.can("firefox") and nearby.can("Spotify"))
order = ["open", "-n", "-a", "TextEdit"] if nearby.MAC else [shutil.which("xeyes")] if shutil.which("xeyes") else None
if order and (nearby.MAC or os.environ.get("DISPLAY")):
    name = "TextEdit" if nearby.MAC else "xeyes"
    p = subprocess.Popen(order, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "HOME": str(real)})
    time.sleep(5 if nearby.MAC else 2)
    there = lambda: subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0
    asked.clear()
    yes[:] = [False]
    r = go(f"kill {name}")
    ok("a no leaves the program open", r[0] == "failed" and there() and asked, (r, asked))
    yes[:] = [True]
    r = go(f"kill {name}")
    time.sleep(1)
    p.poll()
    ok("a yes closes it", r[0] == "done" and not there(), (r, asked))
    p.poll() is None and p.kill()  # nothing of the test stays open
else:
    print("--    no program to close here")

r = go("/tour")
ok("the tour begins", r[0] == "done" and r[1].startswith("1/5"), r)
ok("next goes on", go("next")[1].startswith("2/5") and go("next")[1].startswith("3/5"))
ok("end closes it", go("end")[0] == "done" and deck.Live.tour is None)
again = []
deck.HOST.again = lambda: again.append(1)
r = go("/language")
ok("it says which language", "English" in r[1] and "Français" in r[1], r)
ok("a fixed language is told", go("/language french")[0] == "failed" and not again)
del os.environ["CLAUDEDIVE_LANG"]
r = go("/language french")
import lang  # noqa: E402

ok("another language, and it opens again", r[0] == "done" and again == [1] and lang.chosen() == "fr", r)

# ---------- a new version, from a file made here
import io  # noqa: E402
import zipfile  # noqa: E402

import commands  # noqa: E402
import update  # noqa: E402

root = pathlib.Path(sys.path[0]).resolve().parents[1]


def made(version: str, evil: bool = False) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for f in [*(root / "app").rglob("*"), root / "server" / "server.py"]:
            if f.is_file() and "__pycache__" not in f.parts:
                data = f.read_bytes()
                if f.name == "unix.py":
                    data = data.replace(f'VERSION = "{unix.VERSION}"'.encode(), f'VERSION = "{version}"'.encode())
                z.writestr("ClaudeDive-x/" + f.relative_to(root).as_posix(), data)
        if evil:
            z.writestr("ClaudeDive-x/app/../../../evil.txt", "x")
    return b.getvalue()


commands.facts = lambda url: {"tag_name": "v99.0.0", "body": "- something new"}
ran, run = [], subprocess.run


def stand_in(order_, *a, **k):
    if "--yes" in order_:
        ran.append(order_)
        return subprocess.CompletedProcess(order_, 0, "  ✓ Done", "")
    return run(order_, *a, **k)


commands.fetch = lambda *a: made("1.0.0")
r = go("/update")
ok("a wrong version is refused", r[0] == "failed" and not ran and "99.0.0" in asked[-1], r)
commands.fetch = lambda *a: made("99.0.0", evil=True)
subprocess.run = stand_in
r = go("/update")
subprocess.run = run
ok("the right one is given to its installer", r[0] == "done" and len(ran) == 1 and ran[0][1].endswith("unix_setup.py") and len(again) == 2, (r, ran))
ok("nothing lands outside", not list(home.rglob("evil.txt")) and not (home.parent / "evil.txt").exists())
update.VERSION = "99.0.0"
ok("nothing newer", "newest" in go("/update")[1])
print("wrong:", wrong, flush=True)
shutil.rmtree(home, ignore_errors=True)
os._exit(bool(wrong))
