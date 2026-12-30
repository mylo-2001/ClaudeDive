"""/server and /news on Linux and Mac: a real server of ClaudeDive on this computer, with a stand-in for Claude: python far.py <scripts>."""
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

here = pathlib.Path(sys.argv[1]).resolve()
bin_ = pathlib.Path(tempfile.mkdtemp())
shutil.copy(pathlib.Path(__file__).resolve().parent / "claude", bin_ / "claude")
(bin_ / "claude").chmod(0o755)
os.environ["PATH"] = f"{bin_}{os.pathsep}{os.environ['PATH']}"  # the stand-in, also when this test runs alone
sys.path.insert(0, str(here))
sys.argv = ["x"]
import unix  # noqa: E402

wrong, asked = 0, []


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
deck.load(server)
for _ in range(2):
    threading.Thread(target=server.worker, daemon=True).start()
box: dict = {}
keys = sys.modules["keys"]
keys.read, keys.write, keys.forget = lambda n: box.get(n, ""), box.__setitem__, lambda n: box.pop(n, None)
deck.HOST.sure = lambda t: asked.append(t) or True
rights = {"code": True}
deck.HOST.right = lambda n: rights.get(n, False)
deck.HOST.rights = lambda: None


def go(text: str, wait: float = 60) -> tuple[str, str]:
    try:
        x = unix.sort(text)
        j = unix.begin(x["kind"], x["text"], [], whole=x.get("whole", ""))
    except (unix.Stop, server.Stop) as e:
        return "refused", str(e)
    end = time.time() + wait
    while j["state"] in ("waits", "works") and time.time() < end:
        time.sleep(.05)
    return j["state"], j["text_out"]


# ---------- the server
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
data = tempfile.mkdtemp()
env = {**os.environ, "CLAUDEDIVE_DATA": data, "CLAUDEDIVE_SCRIPTS": str(here), "HOST": "127.0.0.1", "PORT": str(port), "PYTHONDONTWRITEBYTECODE": "1"}
main = here.parent.parent / "server" / "server.py"
token = subprocess.run([sys.executable, str(main), "key"], env=env, capture_output=True, text=True, timeout=60).stdout.strip()
p = subprocess.Popen([sys.executable, str(main)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    end = time.time() + 30
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(.2)
    ok("without a server it says how to begin", "http" in go("/server make a site")[1])
    keys.window = lambda where, going=lambda: True: box.__setitem__(where, "wrong") or True
    ok("a wrong key is not kept", go(f"/server http://127.0.0.1:{port}")[0] == "failed" and not box and not deck.Live.keep.get("server"))
    keys.window = lambda where, going=lambda: True: box.__setitem__(where, token) or True
    got = go(f"/server http://127.0.0.1:{port}")
    ok("it connects", got[0] == "done" and deck.Live.keep.get("server"), got)
    ok("the address was asked", any(f"127.0.0.1:{port}" in x for x in asked))
    ok("the key is in no file", token and not any(token in f.read_text(errors="replace") for d in {unix.KEEP, server.DATA} for f in d.rglob("*.json")))
    ok("the state", go("/server")[0] == "done")
    got = go("/server what is two and two")
    ok("a job goes up", got[0] == "done" and deck.Live.keep["server"]["open"], got)
    import away

    told: list = []

    class Quiet(deck.Live):
        def answer(self, text, hold=0):
            told.append(text)
    w = away.Watch(Quiet(server, {"id": "", "state": "works", "now": ""}))
    end = time.time() + 60
    while not told and time.time() < end:
        w.news()
        time.sleep(1)
    ok("its answer comes back once", len(told) == 1 and "not installed" not in told[0] and not deck.Live.keep["server"]["open"], told)
    w.news()
    ok("and is not told again", len(told) == 1)
    ok("a password is not sent", go("/server my password is hunter22 log in")[0] in ("failed", "refused"))
    ok("the phone way is said to be for Windows", "Windows" in go("/server phone")[1])
    ok("it is forgotten with its key", go("/server forget")[0] == "done" and not box and not deck.Live.keep.get("server"))
finally:
    p.terminate()
    p.wait(10)

# ---------- what is new in Claude
import engines  # noqa: E402
import news  # noqa: E402

M = [{"value": "haiku", "displayName": "Haiku 5.5"}, {"value": "opus", "displayName": "Opus 5.6", "supportedEffortLevels": ["low", "high"]}]
C = [{"name": "deep-research", "description": "Looks things up"}, {"name": "clear", "description": "x"}, {"name": "__inner", "description": "x"}, {"name": "../evil", "description": "x"}]
engines.mine = lambda message="": {"models": M, "commands": C, "version": "2.1.0", "limits": {}}
live, said = Quiet(server, {"id": "", "state": "works", "now": ""}), told
live.keep.pop("claude", None)
told.clear()
news.look(live)
ok("the first look only remembers", not told and live.keep["claude"]["commands"] == {"deep-research": "Looks things up"}, (told, live.keep.get("claude")))
M.append({"value": "claude-mythos-6", "displayName": "Mythos 6", "supportedEffortLevels": ["low", "giant"]})
C.append({"name": "paint", "description": "Paints\na picture"})
news.look(live)
ok("a new model and a new command are told", len(told) == 1 and "Mythos 6" in told[0] and "/paint" in told[0], told)
news.look(live)
ok("only once", len(told) == 1)
M.pop()
news.look(live)
M.append({"value": "claude-mythos-6", "displayName": "Mythos 6", "supportedEffortLevels": ["low", "giant"]})
news.look(live)
ok("what goes and comes back is no news", len(told) == 1, told)
ok("a family that did not exist is found by its name", (engines.find("mythos", M) or {}).get("value") == "claude-mythos-6" and engines.find("use mythos 6", M) and not engines.find("gpt", M))
live.brain.quick = "claude-mythos-6"
ok("a new level of thinking is offered", [r[2] for r in engines.options(live, "effort")] == ["low", "giant"], engines.options(live, "effort"))
ran: list = []
import coder  # noqa: E402

coder.window = lambda order, at: ran.append((order, at))
asked.clear()
got = go("/paint a red boat")
ok("a new command of Claude Code works here at once, after a yes", got[0] == "done" and ran and ran[0][0][-1] == "/paint a red boat" and asked and "/paint a red boat" in asked[0], (got, ran, asked))
ran.clear()
deck.HOST.sure = lambda t: False
ok("without a yes nothing starts", go("/paint a red boat")[0] == "failed" and not ran)
deck.HOST.sure = lambda t: True
rights["code"] = False
ok("without the permission neither", go("/paint a boat")[0] == "failed" and not ran)
rights["code"] = True
ok("a word that nobody knows is said to be unknown", "/nonsense" in go("/nonsense")[1] and not ran)
ok("what only means something inside a talk is left out", not news.find(live, "clear") and not news.find(live, "__inner") and not news.find(live, "../evil"))
got = go("/news")
ok("the list", "Mythos 6" in got[1] and "/deep-research" in got[1] and "2.1.0" in got[1], got)
ok("marked text by a slash", deck.parse("/text shorter")[0] == "text")
print("wrong:", wrong, flush=True)
os._exit(bool(wrong))
