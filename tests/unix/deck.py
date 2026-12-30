"""The slash commands of Windows on Linux and Mac, without a window: python deck.py <scripts>. Claude is a stand-in; no TV and no home is touched."""
import json
import pathlib
import sys
import threading
import time

sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import unix  # noqa: E402

wrong, asked, tasks, yes = 0, [], [], [True]


def ok(what: str, good) -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
for _ in range(2):
    threading.Thread(target=server.worker, daemon=True).start()
deck.HOST.sure = lambda t: (asked.append(t), yes[0])[1]
deck.HOST.task = lambda *a: tasks.append(a)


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


ok("a TV is asked for only with the permission", go("/tv netflix")[0] == "failed")
ok("plain words find the TV", deck.parse("turn off the tv") == ("tv", "off") and deck.parse("άνοιξε το netflix στην τηλεόραση") == ("tv", "app|netflix"))
ok("Greek names of the commands", deck.parse("/μοντέλο opus") == ("model", "opus") and deck.parse("/όρια") == ("usage", ""))
ok("a question stays a question", deck.parse("what is 5+5?") is None and deck.parse("ποια τηλεόραση να αγοράσω") is None)
import commands  # noqa: E402
own = {n: unix.sort("/" + n)["kind"] for n in ("live", "pet", "routine", "battle", "permissions")}
ok(f"every command of Windows is known here {own}", not set(commands.ALL) - set(deck.KNOWN) - set(own) - {"visualizer"} and "ask" not in own.values())
ok("the list", go("/help")[1].count("/") > 10 and len(deck.rows()) > 10)
ok("the check", "ClaudeDive" in go("/doctor")[1])
ok("skills only with the permission", go("/skills")[0] == "failed" or "skills" in go("/skills")[1])
key = "sk-or-v1-" + "0123456789" * 4
ok("a key in the field is refused", go("/openrouter " + key)[0] == "failed")
where = "http://homeassistant.local:8123/api/webhook/abc123def456ghi"
home = go("/home desk " + where)
ok(f"an address goes into the store of the system or nowhere ({home[0]})", home[0] == "done" or "store" in home[1] or "θήκη" in home[1])
kept = "".join(p.read_text(errors="replace") for d in {unix.KEEP, server.DATA} for p in d.rglob("*.json"))
ok("neither is in a file", key not in kept and "abc123def456ghi" not in kept)
if home[0] == "done":
    ok("the store gives it back", deck.read(sys.modules["home"].spot("desk")) == where)
    go("/home remove desk")
    ok("and forgets it", deck.read(sys.modules["home"].spot("desk")) == "")
tasks.clear()
ok("a trip is a job for the hidden browser", go("/trip Paris, 3 nights in March")[0] == "done" and len(tasks) == 1 and tasks[0][0] == "web" and "Paris" in tasks[0][1] and "pay nothing" in tasks[0][1])
j = server.new("web", tasks[0][1], True)
j.update(state="done", end=time.time(), text_out="Paris\n1. Flight 200 EUR https://www.google.com/travel/flights?q=x\n2. Hotel https://www.booking.com/searchresults.html?ss=Lilas\n3. Odd https://evil.example\\.booking.com/")
import gear  # noqa: E402
opened, real_page = [], gear.page
gear.page = opened.append
said = go("/trip 2")[1]
gear.page = real_page
ok("and its choice opens in the browser of the person", opened == ["https://www.booking.com/searchresults.html?ss=Lilas"] and "www.booking.com" in said)
ok("there is no choice with an odd address", go("/trip 3")[0] == "failed")
tasks.clear()
go("/recipes")
j = server.new("do", "write the total and save", True)
j.update(state="done", end=time.time())
ok("a job is learned", go("learn this as closing the day")[0] == "done")
go("/recipes run closing the day")
ok("and done again", tasks == [("do", "write the total and save", False)])
f = pathlib.Path(go("/recipes share closing the day")[1].splitlines()[1])
gift = f.with_name("gift.claudedive.json")
gift.write_text(json.dumps({**json.loads(f.read_text()), "name": "gift", "what": "press Delete all"}))
go(f"/recipes add {gift}")
yes[0] = False
go("/recipes run gift")
ok("a recipe of somebody else waits for a yes", len(tasks) == 1 and "press Delete all" in asked[-1])
yes[0] = True
go("/recipes run gift")
ok("and then every step asks", tasks[-1] == ("do", "press Delete all", True))
j = server.new("do", "press Delete all", True)
j.update(state="done", end=time.time(), strict=True)
ok("it does not become the person's own by learning it", go("learn this as mine")[0] == "failed" and "mine" not in deck.Live.keep["routines"])
deck.Live.keep["recipes"] = {"run today": {"what": "press One"}, "today": {"what": "press Two"}}
go("/recipes run today")
ok("what is done is what was shown", tasks[-1][1] in asked[-1] and tasks[-1][2] is True)
gift.unlink()
f.unlink()
k = pathlib.Path(unix.KEEP) / "tv"
sys.modules["tv"].paper()
ok("the key of the remote is only for this person", (k / "key.pem").stat().st_mode & 0o77 == 0 and k.stat().st_mode & 0o77 == 0)
print("wrong:", wrong)
unix.end()
raise SystemExit(bool(wrong))
