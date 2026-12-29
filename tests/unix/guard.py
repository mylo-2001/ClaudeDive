"""What ClaudeDive notices by itself: modes, memory of the screen, while you were away, greetings, themes. No window is opened; the reader of windows is a stand-in.
python tests/unix/guard.py <app/scripts>"""
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

home = pathlib.Path(os.path.realpath(tempfile.mkdtemp()))
os.environ["HOME"], os.environ["CLAUDEDIVE_LANG"] = str(home), "en"
sys.path.insert(0, sys.argv[1])
sys.argv = ["x"]
import unix  # noqa: E402

wrong, said, pets, again = 0, [], [], []


def ok(what: str, good, more="") -> None:
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else str(more)[:500], flush=True)


unix.private()
unix.private(unix.server.DATA)
unix.ready()
deck, server = unix.deck, unix.server
import guard  # noqa: E402
import recall  # noqa: E402

threading.Thread(target=server.worker, daemon=True).start()
allow = {"look": True, "recall": True}
deck.HOST.right, deck.HOST.rights, deck.HOST.sure = lambda n: bool(allow.get(n)), lambda: None, lambda t: True
deck.HOST.pet, deck.HOST.again = pets.append, lambda: again.append(1)


def go(text: str) -> tuple[str, str]:
    try:
        x = unix.sort(text)
        if x["kind"] not in server.KINDS:
            return "kind", x["kind"]
        j = unix.begin(x["kind"], x["text"], [], whole=x.get("whole", ""))
    except unix.Stop as e:
        return "refused", str(e)
    end = time.time() + 40
    while j["state"] in ("waits", "works") and time.time() < end:
        time.sleep(.05)
    return j["state"], j["text_out"]


class Windows:
    all = {1: ("Tea prices - Shop", "firefox", ["Green tea 4 euro", "my password is hunter2", "pay 4111 1111 1111 1111"])}

    def windows(self):
        return list(self.all)

    def title(self, h):
        return self.all[h][0]

    def exe(self, h):
        return self.all[h][1]

    def names(self, h):
        return (self.all[h][1],)


idle, secret = [0.0], ("bank", "private")
closed = lambda t, app, names: any(x in t.lower() for x in secret)
guard.still = lambda: idle[0]
w = guard.Guard(SimpleNamespace(keep=deck.Live.keep, hello=said.append), Windows, closed, lambda n: bool(allow.get(n)), said.append, None)
w.door.tick = lambda: None
w.words = lambda h, title: Windows.all[h][2]
deck.HOST.guard = w

now = time.time()
w.look(now)
ok("it remembers a window", len(w.rows) == 1 and "Green tea" in w.rows[0]["text"], list(w.rows))
ok("a password and a card number are left out", "hunter2" not in w.rows[0]["text"] and "4111" not in w.rows[0]["text"], w.rows[0]["text"])
Windows.all = {2: ("My bank - accounts", "firefox", ["balance 900"])}
w.look(now + 40)
ok("a closed window is not remembered", len(w.rows) == 1)
kept = w.words
def swap(h, title):  # the page changes while it is read
    Windows.all = {2: ("My bank - accounts", "firefox", [])}
    return ["words of the new page"]
Windows.all, w.words = {2: ("News", "firefox", [])}, swap
w.look(now + 80)
ok("words of a page that changed meanwhile are thrown away", len(w.rows) == 1, list(w.rows))
w.words = kept
import once  # noqa: E402
real = once.ask
once.ask = lambda *a, **k: '{"n": 0, "say": "It was the tea shop"}'
r = go("/seen the page about tea")
ok("/seen finds it", r[0] == "done" and "tea shop" in r[1], r)
ok("in plain words too", unix.sort("what was that page I saw half an hour ago")["kind"] == "tool", unix.sort("what was that page I saw half an hour ago"))
w.look(now + 3 * 3600)
ok("after two hours it is gone", not w.rows)
Windows.all = {3: ("Tea", "firefox", ["x"])}
w.look(now + 3 * 3600 + 40)
allow["recall"] = False
r = go("/seen the page about tea")
ok("without the permission it says where to turn it on", r[0] == "failed" and "Memory" in r[1], r)
w.look(now + 3 * 3600 + 44)
ok("taking the permission back empties the memory", not w.rows)
allow["recall"] = True
Windows.all = {3: ("Tea", "firefox", ["x"])}
def slow(h, title):  # the switch goes off and on again while a window is being read
    w.forget()
    return ["old words"]
w.words = slow
w.look(now + 3 * 3600 + 90)
ok("words that were being read when it was switched off are thrown away", not w.rows, list(w.rows))
w.words = kept
bar = [{"kind": "button", "name": n} for n in ("Back", "Forward", "Reload", "Bookmark", "Menu")] + [{"kind": "field", "name": "Address"}]
ok("an ordinary Chrome window counts as open", w.open_("Tea - Google Chrome", bar))
ok("a private one does not, by its bar", not w.open_("Tea - Google Chrome", bar + [{"kind": "button", "name": "Incognito"}]))
ok("nor by its full name", not w.open_("Tea - Google Chrome (Incognito)", bar) and not w.open_("Tea - Google Chrome (Ανώνυμη περιήγηση)", bar))
ok("a browser that shows no bar counts as private", not w.open_("Tea - Google Chrome", []))
Windows.all = {4: ("Medical results - Google Chrome", "google-chrome", [])}
w.words = lambda h, title: guard.Guard.words(w, h, title)
Windows.pid_of, Windows.rect = lambda self, h: 999999, lambda self, h: (0, 0, 9, 9)
w.look(now + 3 * 3600 + 130)
Windows.all = {4: ("Medical results", "konqueror", [])}
w.look(now + 3 * 3600 + 170)
import hands  # noqa: E402


class Reach:  # a program whose window has another title than the one the reader of windows gives
    page, name, bars = False, "Inbox - my bank", []

    def __init__(self, *a):
        pass

    def title(self):
        return self.name

    def rows(self):
        return self.bars

    def close(self):
        pass


both = hands.Mac, hands.Linux
hands.Mac = hands.Linux = Reach
Windows.all = {4: ("Notes", "gedit", [])}
ok("the real title counts, for every program", w.words(4, "Notes") is None)
Reach.name, Reach.page = "Notes", True
ok("a program that shows a web page must show an ordinary bar", w.words(4, "Notes") is None)
Reach.page, Reach.bars = False, [{"kind": "text", "name": "milk and bread", "value": "", "role": "text", "secret": False}]
ok("an ordinary program is read", w.words(4, "Notes") == ["milk and bread"], w.words(4, "Notes"))
def breaks(self):
    raise LookupError


Reach.rows, plain_rows = breaks, Reach.rows
ok("a window that was opened and could not be read is not kept", w.words(4, "Notes") is None)
Reach.rows, Reach.bars = plain_rows, bar
Windows.all = {4: ("News", "firefox.real", [])}
Windows.names = lambda self, h: ("Tor Browser",)
ok("Tor is always private", w.words(4, "News") is None and w.front() == (0, "", "") and w.windows()[4][0] == "")
Windows.names = lambda self, h: (self.all[h][1],)
Windows.all = {4: ("News - Mozilla Firefox (Navigation privee)", "firefox", [])}
foreign = ("Tajne - Mozilla Firefox (Tryb prywatny)", "Тест — Mozilla Firefox — Приватный просмотр", "Test - Mozilla Firefox Gizli Gezinti", "テスト — Mozilla Firefox プライベートブラウジング", "Test")
ok("in languages that nobody listed, too", all(guard.shy(x, "firefox") for x in foreign) and not guard.shy("Tea - Shop — Mozilla Firefox", "firefox") and not guard.shy("Mozilla Firefox", "firefox"))
ok("a private Firefox in another language", w.words(4, Windows.all[4][0]) is None and w.windows()[4][0] == "")
hands.Mac, hands.Linux = both
ok("a Chrome that cannot be read is not remembered, not even its title", not w.rows, list(w.rows))
w.words = kept
ok("nothing of it is on the disk", not any(b"Green tea" in f.read_bytes() for f in home.rglob("*") if f.is_file()))

idle[0], t = 600.0, now + 4 * 3600
Windows.all = {1: ("Notes", "gedit", [])}
w.look(t)
Windows.all = {1: ("Notes", "gedit", []), 8: ("Secret page failed - Google Chrome", "google-chrome", []), 5: ("Build failed", "xterm", []), 6: ("My bank", "firefox", [])}
w.look(t + 3)
idle[0] = 0
w.look(t + 6)
time_ = recall.time.time
recall.time.time = lambda: t + 10
r = go("/missed")
recall.time.time = time_
ok("/missed says what appeared", r[0] == "done" and (guard.MAC or "Build failed" in r[1]) and "My bank" not in r[1] and "Secret page" not in r[1], r)

r = go("/mode focus")
ok("/mode focus", r[0] == "done" and "Focus" in r[1] and deck.Live.keep["mode"]["name"] == "focus", r)
Windows.all = {7: ("Cats - YouTube", "firefox", [])}
said.clear()
w.look(t + 100)
w.look(t + 125)
w.look(t + 130)
ok("it reminds once when you drift away", len(said) == 1 and "drifted" in said[0], said)
r = go("/mode gaming")
ok("/mode gaming sends the creature away", r[0] == "done" and pets[-1:] == [False], (r, pets))
r = go("/mode focus + no such program xyz")
ok("what a mode opens is kept", deck.Live.keep["modes"]["focus"] == ["no such program xyz"], r)
r = go("/mode focus")
ok("a program that is not there is named", "no such program xyz" in r[1], r)
ok("without the program that starts others nothing breaks", guard.launch("no such") is False)
ok("a command is never run as a program", not guard.launch("xterm -e touch x") and not guard.launch("../../bin/sh"))
r = go("/mode off")
ok("/mode off brings it back", r[0] == "done" and pets[-1] is True and "mode" not in deck.Live.keep, r)

r = go("/speed turbo")
ok("/speed", r[0] == "done" and deck.Live.keep["speed"] == 6.0, r)
ok("a wrong speed says which there are", "turbo" in go("/speed banana")[1])
go("/hello off")
ok("/hello off", deck.Live.keep.get("hello") is False)
go("/hello on")
ok("/hello on", deck.Live.keep.get("hello") is not False)

import tone  # noqa: E402
r = go("/theme night")
ok("/theme changes the colours and opens again", r[0] == "done" and again and json.loads(tone.KEEP.read_text())["skin"]["set"] == "night", r)
ok("/look with a theme word means the same", go("/look night")[0] == "done" and len(again) == 2)
ok("/look with a question still means a window", unix.sort("/look what does this mean")["kind"] == "look", unix.sort("/look what does this mean"))
scene = guard.mac() if guard.MAC else guard.linux()
ok("what is connected can be read", isinstance(scene, dict) and all("|" in v for v in scene.values()), scene)
w.gone = 0
guard.still = real_still = __import__("importlib").reload(guard).still
try:
    ok("how long nobody touched anything", 0 <= real_still() < 1e7, "")
except Exception as e:  # noqa: BLE001
    ok("how long nobody touched anything", False, repr(e))
once.ask = real
print("wrong:", wrong, flush=True)
os._exit(bool(wrong))
