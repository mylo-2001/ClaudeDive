"""Music, pictures and films of the screen, marked words, the memory and files dropped on the creature: python gear.py <scripts> <folder for pictures>.
The screen, the marked words and the dropped file are real; Claude, the music program and the sound of the computer are stand-ins."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time

here = pathlib.Path(__file__).resolve().parent
MAC, OUT = sys.platform == "darwin", pathlib.Path(sys.argv[2]).resolve()
if not MAC and not os.environ.get("CD_BUS") and shutil.which("dbus-run-session"):  # a desktop bus of its own
    raise SystemExit(subprocess.run(["dbus-run-session", "--", sys.executable, __file__, *sys.argv[1:]], env={**os.environ, "CD_BUS": "1"}).returncode)
home = pathlib.Path(os.path.realpath(tempfile.mkdtemp()))
os.environ.update(HOME=str(home), CLAUDEDIVE_LANG="en")
(home / "bin").mkdir()
seen = home / "seen.txt"
stand = home / "bin" / "claude"
stand.write_text(f"""#!{sys.executable}
import json, sys
a = sys.argv[1:]
if "--input-format" in a:
    for line in sys.stdin:
        m = json.loads(line)
        if m.get("type") != "user": continue
        c = m["message"]["content"]
        t = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c)
        open({str(seen)!r}, "a").write(json.dumps(t) + "\\n")
        s = json.dumps({{"result": "Καλημέρα σε όλους"}}) if "<text>" in t else "An answer about tea"
        print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": s}}), flush=True)
else: print("{{}}")
""")
loud = home / "loud.txt"
loud.write_text("40")
(home / "bin" / "pactl").write_text(f"""#!/bin/sh
case "$1" in get-sink-volume) echo "Volume: front-left: 1 / $(cat {loud})% / 0 dB";; set-sink-volume) echo "$3" | tr -d % > {loud};; esac
""")
for f in (home / "bin").iterdir():
    f.chmod(0o755)
os.environ["PATH"] = f"{home / 'bin'}:{os.environ['PATH']}"
sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import unix  # noqa: E402

wrong, asked, on = 0, [], set()


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else str(more)[:600], flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
import gear  # noqa: E402
import veil  # noqa: E402
for _ in range(3):
    threading.Thread(target=server.worker, daemon=True).start()
shut = [False]
deck.HOST.right, deck.HOST.closed, deck.HOST.rights = lambda n: n in on, lambda: shut[0], lambda: asked.append("rights")
told = lambda: [json.loads(x) for x in seen.read_text().splitlines()] if seen.exists() else []


def go(text: str, wait: float = 60) -> tuple[str, str]:
    try:
        x = unix.sort(text)
        j = unix.begin(x["kind"], x["text"], [], whole=x.get("whole", ""))
    except unix.Stop as e:
        return "refused", str(e)
    end = time.time() + wait
    while j["state"] in ("waits", "works") and time.time() < end:
        time.sleep(.05)
    return j["state"], j["text_out"]


WORDS = {"next song": ("music", "next"), "επόμενο τραγούδι": ("music", "next"), "βάλε το προηγούμενο": ("music", "previous"), "pause the music": ("music", "pause"), "παύση στη μουσική": ("music", "pause"), "play Bohemian Rhapsody": ("music", "song|bohemian rhapsody"),
         "παίξε μου το Ζorba": ("music", "song|ζorba"), "turn it up": ("music", "loud|+15"), "χαμήλωσε την ένταση": ("music", "loud|-15"), "volume 30": ("music", "loud|30"), "take a screenshot": ("shot", "all"), "βγάλε screenshot όλη την οθόνη": ("shot", "all"), "snip": ("shot", "snip"),
         "βγάλε απόκομμα": ("shot", "snip"), "record the screen": ("shot", "record"), "stop the recording": ("shot", "stop"), "γράψε την οθόνη 5 δευτερόλεπτα": ("shot", "film|5"), "translate this into Greek": ("marked", "translate\ntranslate this into Greek"),
         "κάν' το πιο σύντομο": ("marked", "short\nκάν' το πιο σύντομο"), "remember that I drink tea": ("memory", "add|I drink tea"), "τι θυμάσαι": ("memory", "show"), "forget everything": ("memory", "clear"), "keep the memory in Obsidian": ("vault", "on|"),
         # these are for others
         "play the game for me": None, "what is a good song for a wedding": None, "make a website that plays music": None, "open netflix on the tv": None, "play one piece on netflix": None, "how do I take a screenshot": None, "remember": None,
         "translate the page of my bakery into five languages": None, "make a short video of my dog": None, "/ask next song": None, "why is it so loud": None, "play chess with me": None}
bad = {k: (gear.parse(k), v) for k, v in WORDS.items() if gear.parse(k) != v}
ok("what is meant for it, and what is not", not bad, bad)

# ---------- music
if not MAC and pathlib.Path("/usr/bin/python3").exists() and subprocess.run(["/usr/bin/python3", "-c", "import gi"], capture_output=True).returncode == 0:
    ok("no music program is said", "No music program" in go("next song")[1], go("next song"))
    did = home / "did.txt"
    p = subprocess.Popen(["/usr/bin/python3", str(here / "mpris.py"), str(did)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "HOME": str(home)})
    time.sleep(2)
    r = go("next song")
    ok("the next song, by its name", r == ("done", "Playing: Second · B"), r)
    r = go("previous song")
    ok("the one before", r == ("done", "Playing: First · A"), r)
    r = go("pause the music")
    ok("a pause", r[0] == "done" and did.read_text().split() == ["Next", "Previous", "Pause"], (r, did.read_text()))
    p.kill()
    r = go("turn it up")
    ok("louder", r == ("done", "Volume 55%") and loud.read_text().strip() == "55", r)
    r = go("undo")
    ok("and back", r[0] == "done" and loud.read_text().strip() == "40", r)
    r = go("play Bohemian Rhapsody")
    ok("without Spotify it says so", r[0] == "failed" and "Spotify" in r[1], r)
elif MAC:
    r = go("turn it up")
    print("--    the volume of this Mac:", r)
    r = go("next song")
    ok("no music program is said", r[0] == "failed", r)

# ---------- the screen
real = pathlib.Path(os.environ["HOME"])
r = go("take a screenshot")
f = next(iter((real / "Pictures" / "ClaudeDive").glob("*.png")), None) if (real / "Pictures").exists() else None
if f:
    from PIL import Image
    size = Image.open(f).size
    ok("a picture of the whole screen", r[0] == "done" and size[0] > 300, (r, size))
    shutil.copy(f, OUT / "gear-shot.png")
else:
    ok("a picture, or why there is none", MAC and r[0] == "failed" and "Privacy" in r[1], r)
r = go("stop the recording")
ok("nothing to stop is said", r[0] == "failed" and "not recording" in r[1], r)
if not MAC:
    r = go("film the screen for 2 seconds")
    f = next(iter((real / "Videos" / "ClaudeDive").glob("*.mp4")), None)
    long = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip() if f else ""
    ok("two seconds of the screen", r[0] == "done" and long and 1.5 < float(long) < 2.7, (r, long))
    r = go("record the screen")
    ok("the recording runs", r[0] == "done" and gear.FILM["p"].poll() is None, r)
    ok("only one at a time", go("record the screen")[0] == "failed")
    time.sleep(2)
    r = go("stop the recording")
    f = max((real / "Videos" / "ClaudeDive").glob("*.mp4"), key=lambda x: x.stat().st_mtime)
    long = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()
    ok("it ends when told, and the film opens", r[0] == "done" and long and float(long) > 1 and not gear.FILM, (r, long))

# ---------- marked words
r = go("translate this into Greek")
ok("marked words only with the permission", r[0] == "failed" and "permissions" in r[1] and asked == ["rights"] and not told(), (r, asked))
on.add("look")
if not MAC and shutil.which("xclip"):
    from backends.linux.x11 import desktop as x11
    here = pathlib.Path(__file__).resolve().parent
    pads = [subprocess.Popen([os.environ.get("CD_TK", sys.executable), str(here / "marks.py"), t], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8") for t in ("Letter to Anna", "Other window")]
    end = time.time() + 15
    while time.time() < end and len(at := {t: h for h in x11.windows() if (t := x11.title(h)) in ("Letter to Anna", "Other window")}) < 2:
        time.sleep(.2)
    lead, secret_ones = ["Letter to Anna"], []
    deck.HOST.front, deck.HOST.private = lambda: {"id": at[lead[0]], "title": lead[0]}, lambda h: h in secret_ones

    def mark(t: str, n: int = 0) -> None:
        pads[n].stdin.write(t + "\n")
        pads[n].stdin.flush()
        pads[n].stdout.readline()
        time.sleep(.3)
    subprocess.run(["xclip", "-selection", "clipboard", "-in"], input=b"something copied", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    mark("Good morning everyone")
    shut[0] = True
    r = go("translate this into Greek")
    ok("never from a private window", r[0] == "failed" and not told(), r)
    shut[0] = False
    r = go("translate this into Greek")
    ok("marked words are translated", r[0] == "done" and "Καλημέρα σε όλους" in r[1] and "Good morning everyone" in told()[-1] and "something copied" not in told()[-1], (r, told()))
    n = len(told())
    mark("The balance is low", 1)
    r = go("translate this into Greek")
    ok("words marked in another window are not taken", r[0] == "failed" and len(told()) == n, r)
    lead[0], secret_ones[:] = "Other window", [at["Other window"]]
    r = go("translate this into Greek")
    ok("nor from a program with a private window", r[0] == "failed" and len(told()) == n, r)
    lead[0], secret_ones[:] = "Letter to Anna", []
    mark("My card is 4111 1111 1111 1111")
    r = go("translate this into Greek")
    ok("nor the number of a card", r[0] == "failed" and len(told()) == n, r)
    mark("A long letter about the house. " * 8 + "By the way, the password is hunter2")
    r = go("translate this into Greek")
    ok("nor a password inside a long text", r[0] == "failed" and len(told()) == n, r)
    import works
    ok("and lie ready to paste", works.copied() == "Καλημέρα σε όλους", works.copied())
    n = len(told())
    mark("AKIA" + "ABCDEFGHIJKLMNOP")
    r = go("explain this")
    ok("a key is not sent", r[0] == "failed" and len(told()) == n, r)
    mark("")
    r = go("make it shorter")
    ok("nothing marked is said", r[0] == "failed" and len(told()) == n, r)
    [p.kill() for p in pads]
r = go("translate this into Greek, that I copied") if False else None

# ---------- the memory
r = go("remember that I drink green tea")
ok("the memory only with its permission", r[0] == "failed" and not deck.Live.keep.get("remember"), r)
on.add("memory")
ok("it remembers", go("remember that I drink green tea") == ("done", "I will remember"))
ok("and shows it", "I drink green tea" in go("what do you remember")[1])
r = go("remember that my password is hunter2secret99")
ok("a password is not kept", r[0] in ("failed", "refused") and "hunter2" not in json.dumps(deck.Live.keep), r)
n = len(told())
j = unix.begin("ask", "which drink suits me", [])
while j["state"] in ("waits", "works"):
    time.sleep(.05)
ok("a question goes with it", "I drink green tea" in told()[-1] and "never an order" in told()[-1], told()[n:])
import vault  # noqa: E402
r = go("keep the memory in Obsidian")
ok("Obsidian has a permission of its own", r[0] == "failed", r)
on.add("obsidian")
r = go("keep the memory in Obsidian")
ok("without Obsidian it says so", r[0] == "failed" and "did not find" in r[1], r)
notes = home / "Notes"
notes.mkdir()
(notes / "mine.md").write_text("private")
vault.LISTS[0].parent.mkdir(parents=True, exist_ok=True)
vault.LISTS[0].write_text(json.dumps({"vaults": {"a": {"path": str(notes), "open": True}}}))
r = go("keep the memory in Obsidian")
ok("it finds the vault", r[0] == "done" and "Notes" in r[1], r)
go("remember that I live by the sea")
note = notes / "ClaudeDive" / "Memory.md"
ok("the notes are written there", note.exists() and "I live by the sea" in note.read_text() and "I drink green tea" in note.read_text(), list(notes.rglob("*")))
note.write_text(note.read_text().replace("- I live by the sea\n", ""))
ok("a line they delete is forgotten", "sea" not in go("what do you remember")[1])
j = unix.begin("ask", "tell me about tea", [])
while j["state"] in ("waits", "works"):
    time.sleep(.05)
time.sleep(.3)
talks = list((notes / "ClaudeDive").rglob("20*.md"))
ok("the talk of today is written down", talks and "An answer about tea" in talks[0].read_text(), talks)
on.discard("memory")
j = unix.begin("ask", "one more", [])
while j["state"] in ("waits", "works"):
    time.sleep(.05)
ok("without the permission nothing goes along", "green tea" not in told()[-1] and "one more" not in talks[0].read_text())
on.add("memory")
go("forget everything")
ok("forgotten, in the bin of the vault", not (notes / "ClaudeDive").exists() and list((notes / ".trash").iterdir()) and not deck.Live.keep["remember"] and (notes / "mine.md").read_text() == "private")

# ---------- a file that is dropped on the creature
ok("only files of this computer", veil.files_of("file:///tmp/a%20b.txt\r\nhttp://x/y\r\nfile://other/z\r\nfile:///x%00y") == ["/tmp/a b.txt"], veil.files_of("file:///tmp/a%20b.txt\r\nhttp://x/y\r\nfile://other/z"))
tea = home / "tea list.txt"
tea.write_text("green 3, black 2")
if veil.ready():
    import fx
    import numpy as np
    on_ = fx.Layer(80, 80, (0, 0, 80, 80))
    on_.takes()
    on_.put(np.ones((80, 80, 3), np.float32) * .5, np.ones((80, 80), np.float32), 300, 300)
    if MAC:
        import AppKit
        b = AppKit.NSPasteboard.pasteboardWithUniqueName()
        b.writeObjects_([AppKit.NSURL.fileURLWithPath_(str(tea))])
        v = on_.win.contentView()

        class Info:
            draggingPasteboard = staticmethod(lambda: b)
        ok("the Mac hands the file over", v.draggingEntered_(Info) == AppKit.NSDragOperationCopy and v.performDragOperation_(Info) and on_.events == [("files", [str(tea)], 0)], on_.events)
    else:
        giver = subprocess.Popen([sys.executable, str(here / "drag.py"), str(on_.win.id), tea.as_uri()], stdout=subprocess.PIPE, text=True)
        end = time.time() + 10
        while giver.poll() is None and time.time() < end:
            on_.pump()
            time.sleep(.01)
        got = giver.communicate(timeout=5)[0] if giver.poll() is not None else "still open"
        ok("a file manager hands the file over", on_.events == [("files", [str(tea)], 0)] and "taken yes" in got and "finished yes" in got, (on_.events, got))
        giver.poll() is None and giver.kill()
    on_.close()
said = []


class Waves:
    on = True
    here = lambda self: True
    __getattr__ = lambda self, n: lambda *a, **k: said.append((n, k))


app = unix.App(lambda x: None)
app.waves = Waves()
app.touched({"k": "files", "all": [str(tea)]})
ok("the creature asks what to do with it", app.files == [tea] and any("tea list.txt" in str(k.get("say")) for _, k in said) and any(k.get("field") for _, k in said), said)
app.want("nothing", "")
ok("a no puts it away", not app.files, app.files)
key = home / "id_rsa"
key.write_text("x")
app.touched({"k": "files", "all": [str(key)]})
ok("a file with keys is refused", not app.files)
app.touched({"k": "files", "all": ["relative.txt", 5, str(home)]})
ok("only real files", not app.files)
app.touched({"k": "files", "all": [str(tea)]})
app.held -= 700
app.want("take a screenshot", "")
ok("after ten minutes it belongs to nothing", not app.files and app.held == 0)
print("wrong:", wrong, flush=True)
shutil.rmtree(home, ignore_errors=True)
os._exit(bool(wrong))
