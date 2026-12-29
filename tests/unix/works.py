"""Claude Code in a terminal of its own, the clipboard, connections, a table from a window and Remote Control. Claude is a stand-in that writes down what it was asked.
python tests/unix/works.py <app/scripts>"""
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

real, home = pathlib.Path.home(), pathlib.Path(os.path.realpath(tempfile.mkdtemp()))
os.environ["HOME"] = str(home)
os.environ["CLAUDEDIVE_LANG"] = "en"
os.environ["CLAUDE_CODE_MARK"] = "from-the-program-around"
(home / "bin").mkdir()
seen = home / "seen.txt"
stand = home / "bin" / "claude"
stand.write_text(f"""#!{sys.executable}
import json, os, sys, time
a = sys.argv[1:]
open({str(seen)!r}, "a").write(json.dumps({{"a": a, "at": os.getcwd(), "mark": os.environ.get("CLAUDE_CODE_MARK", ""), "tty": sys.stdout.isatty()}}) + "\\n")
if a[:1] == ["agents"]: print("[]")
elif a[:1] == ["remote-control"]:
    import subprocess; subprocess.Popen(["sleep", "77"], start_new_session=True); time.sleep(60)
elif a[:2] == ["mcp", "add"]:
    f = os.path.expanduser("~/.claude.json"); json.dump({{"mcpServers": {{a[-2]: {{"type": "http", "url": a[-1]}}}}}}, open(f, "w"))
elif "--input-format" in a:
    rules = open(a[a.index("--system-prompt-file") + 1], encoding="utf8").read()
    for line in sys.stdin:
        m = json.loads(line)
        if m.get("type") != "user": continue
        c = m["message"]["content"]
        pic = not isinstance(c, str) and any(x.get("type") == "image" for x in c)
        if "uses the person's connections" in rules:
            print(json.dumps({{"type": "control_request", "request_id": "1", "request": {{"subtype": "can_use_tool", "tool_name": "mcp__claude_ai_Gmail__send_message", "input": {{"to": "nobody@example.com", "body": "Hello"}}}}}}), flush=True)
            s = "answer: " + json.loads(sys.stdin.readline())["response"]["response"]["behavior"]
        else: s = json.dumps({{"rows": [["Name", "Price"], ["Tea", 2.5], ["=1+1", 3]]}} if pic else {{"none": 1}})
        print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": s}}), flush=True)
""")
stand.chmod(0o755)
os.environ["PATH"] = f"{home / 'bin'}:{os.environ['PATH']}"
sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import unix  # noqa: E402

wrong, asked, tasks, yes = 0, [], [], [True]


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else str(more)[:600], flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
import works  # noqa: E402

threading.Thread(target=server.worker, daemon=True).start()
deck.HOST.sure = lambda t: (asked.append(t), yes[0])[1]
deck.HOST.task = lambda *a: tasks.append(a)
deck.HOST.rights = lambda: None


def go(text: str) -> tuple[str, str]:
    asked.clear()
    try:
        x = unix.sort(text)
        j = unix.begin(x["kind"], x["text"], [], whole=x.get("whole", ""))
    except unix.Stop as e:
        return "refused", str(e)
    end = time.time() + 40
    while j["state"] in ("waits", "works") and time.time() < end:
        time.sleep(.05)
    return j["state"], j["text_out"]


def last(word: str) -> dict:
    end = time.time() + 6
    while time.time() < end:
        for x in reversed([json.loads(x) for x in (seen.read_text().splitlines() if seen.exists() else [])]):
            if any(word in y for y in x["a"]):
                return x
        time.sleep(.1)
    return {"a": [], "at": "", "mark": "?", "tty": None}


# without a real terminal: the order is run at once, with the same file and the same second program
term = next((n for n, _ in works.ROOMS if shutil.which(n)), "") if not works.MAC else "Terminal"
shown = bool(term and (works.MAC or os.environ.get("DISPLAY")))
real_window = works.window


def direct(order, at) -> None:
    f = deck.KEEP / "work" / "w.json"
    f.write_text(json.dumps({"order": [str(x) for x in order], "at": str(at), "mark": works.starting()}))
    subprocess.Popen([sys.executable, works.__file__, str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)


import coder  # noqa: E402

coder.window = works.window = direct

ok("closed until it is allowed", go("/plan a small shop")[0] == "failed" and not seen.exists())
unix.keep(code=True, links=True, look=True)
yes[0] = False
r = go("/plan a small shop")
ok("a no starts nothing", r[0] == "failed" and asked and not last("--permission-mode")["a"] and not list((home / "ClaudeDive").glob("*")), (r, asked))
yes[0] = True
r, x = go("/plan a small shop; rm -rf $HOME `id`"), None
x = last("shop")
ok("the plan opens in a new folder", r[0] == "done" and x["a"][:2] == ["--permission-mode", "plan"] and "/ClaudeDive/" in x["at"] and "$HOME `id`" in x["a"][-1], (r, x))
ok("without the marks of the program around", x["mark"] == "", x)
r = go("/goal all tests pass in 5 turns")
x = last("/goal")
ok("the goal has its limit", r[0] == "done" and "stop after 5 turns" in x["a"][-1], (r, x))
r = go("tell claude code to make a clock")
ok("said in words", r[0] == "done" and "clock" in last("clock")["a"][-1] and "clock" in asked[0], (r, asked))

old = home / ".claude/projects/x"
old.mkdir(parents=True)
(home / "shop").mkdir()
ident = "12345678-1234-1234-1234-123456789abc"
(old / f"{ident}.jsonl").write_text(json.dumps({"type": "user", "cwd": str(home / "shop"), "message": {"content": "the bakery page"}}, separators=(",", ":")) + "\n")
os.utime(old / f"{ident}.jsonl", (time.time() - 4000,) * 2)
r = go("/continue")
ok("the conversations are listed", r[0] == "done" and "1. the bakery page" in r[1], r)
r = go("/continue 1")
ok("one goes on", r[0] == "done" and last("--resume")["a"][-1] == ident and last("--resume")["at"] == str(home / "shop"), (r, last("--resume")))

works.copied = lambda: "nothing of note"
r = go("/fix")
ok("without a copied error it says so", r[0] == "failed", r)
works.copied = lambda: "Traceback (most recent call last):\nValueError: bad"
r = go("/fix")
x = last("shows an error")
ok("the copied error is given", r[0] == "done" and "ValueError" in asked[0] and "error.txt" in x["a"][-1], (r, asked, x))

r = go("/mcp notion")
ok("a connection", r[0] == "done" and "https://mcp.notion.com/mcp" in asked[0] and last("login")["a"] == ["mcp", "login", "notion"], (r, asked))
ok("no address with a key", go("/mcp https://user:pw@evil.example/mcp")[0] == "failed" and go("/mcp x http://10.0.0.1/mcp")[0] == "failed")
yes[0] = False
r = go("what mail do I have today")
ok("sending through a connection waits for a yes", "deny" in r[1] and "nobody@example.com" in asked[0], (r, asked))
yes[0] = True
ok("and goes after it", "allow" in go("with notion send my notes")[1])
unix.keep(links=False)
ok("without the permission the words go another way", (deck.parse("with notion send my notes") or ("",))[0] != "links")

r = go("/hidden find three hotels in Rome")
ok("a job out of sight", r[0] == "done" and tasks[-1] == ("web", "find three hotels in Rome", False), (r, tasks))
from PIL import Image  # noqa: E402
import io  # noqa: E402

b = io.BytesIO()
Image.new("RGB", (300, 200), "white").save(b, "PNG")
deck.HOST.picture = lambda most: b.getvalue()
shown_files = []
os.startfile = shown_files.append
r = go("/table")
ok("a table from the window", r[0] == "done" and len(shown_files) == 1 and pathlib.Path(shown_files[0]).stat().st_size > 500, (r, shown_files))

r = go("/remote off")
ok("remote is off", r[0] == "done" and "already" in r[1], r)
r = go("/remote")
ok("remote opens", r[0] == "done" and len(works.running()) == 1 and "phone" in asked[0], (r, asked))
ok("only one", "already on" in go("/remote")[1])
rules = (home / "ClaudeDive/Remote/CLAUDE.md").read_text()
ok("its number is written down", json.loads(works.note().read_text())["pid"] == works.running()[0])
real_run = works.subprocess.run
works.subprocess.run = lambda o, *a, **k: subprocess.CompletedProcess(o, 0, "", "") if o[0] == "ps" and "args=" in " ".join(o) else real_run(o, *a, **k)
ok("found without the list of programs", len(works.running()) == 1)
works.subprocess.run = real_run
app = unix.App(lambda x: told.append(x))
told = []
app.hear({"k": "right", "id": "code", "on": False})
end_ = time.time() + 9
while works.running() and time.time() < end_:
    time.sleep(.2)
ok("the permission taken back ends it", not works.running() and not unix.setting("code"), told)
ok("with what it had started", subprocess.run(["pgrep", "-fx", "sleep 77"], capture_output=True).returncode != 0)
unix.keep(code=True)
works.note().write_text("{broken")
ok("not known is not off", go("/remote off")[0] == "failed")
works.note().unlink()
go("/remote")
works.note().write_text("{broken")
r = go("/remote off")
ok("a broken note does not keep it open", r[0] in ("done", "failed") and works.state()[1] and not works.state()[0] and subprocess.run(["pgrep", "-fx", "sleep 77"], capture_output=True).returncode != 0, r)
works.note().unlink(missing_ok=True)
go("/remote")
works.subprocess.run = lambda o, *a, **k: subprocess.CompletedProcess(o, 1, "", "") if o[0] == "ps" and "ppid=" in " ".join(o) else real_run(o, *a, **k)
r = go("/remote off")
works.subprocess.run = real_run
ok("when its children cannot be listed it ends and does not call that sure", r[0] == "failed" and not works.state()[0], r)
subprocess.run(["pkill", "-fx", "sleep 77"])
works.note().unlink(missing_ok=True)
go("/remote off")
stand_in = works.window
def late(order, at):  # the permission goes while the window opens
    works.remote_off()
    stand_in(order, at)
works.window = late
r = go("/remote")
works.window = stand_in
time.sleep(2)
ok("called off while it opens, it never starts", r[0] == "failed" and not works.state()[0], r)
def switched(order, at):
    stand_in(order, at)
    unix.keep(code=False)
works.window = switched
r = go("/remote")
works.window = stand_in
ok("the permission goes just after: it is closed again", r[0] == "failed" and works.state() == ([], True), (r, works.state()))
unix.keep(code=True)
go("/remote")
os.environ["TZ"], os.environ["LC_ALL"] = "Asia/Tokyo", "C"
works.subprocess.run = lambda o, *a, **k: subprocess.CompletedProcess(o, 0, "", "") if o[0] == "ps" and "args=" in " ".join(o) else real_run(o, *a, **k)
ok("another time zone does not hide it", len(works.running()) == 1)
works.subprocess.run = real_run
ok("its rules", "never pay" in rules and "screen-copilot" not in rules)
r = go("/remote off")
ok("and closes", r[0] == "done" and not works.running(), r)

if shown:  # now a real window of a terminal
    seen.unlink()
    try:
        real_window([works.exe(), "real", "a b; echo $HOME"], home / "shop")
        x = last("real")
        ok(f"a real window ({term})", x["a"] == ["real", "a b; echo $HOME"] and x["tty"] and x["at"] == str(home / "shop") and x["mark"] == "", x)
    except unix.Stop as e:
        ok(f"a real window ({term})", False, e)
    for n in subprocess.run(["pgrep", "-f", "works.py"], capture_output=True, text=True).stdout.split():
        if int(n) not in (os.getpid(), os.getppid()):  # this test has the same name
            try:
                os.kill(int(n), 15)
            except OSError:
                pass
else:
    print("--    no terminal window can be shown here")
if works.MAC or works.board() and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    import importlib
    fresh = importlib.reload(works)
    fresh.copy("Καλημέρα, ένα")
    ok("the clipboard", fresh.copied() == "Καλημέρα, ένα", fresh.copied())
left = [f.name for f in (deck.KEEP / "work").glob("window-*")]
ok("no order stays on the disk", not left, left)
ok("the folder of the settings is private", stat.S_IMODE((deck.KEEP / "work").stat().st_mode) == 0o700)
print("wrong:", wrong, flush=True)
shutil.rmtree(home, ignore_errors=True)
os._exit(bool(wrong))
