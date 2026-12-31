"""python liar.py APP: programs that lie on the accessibility service, played by a stand-in. No real service, window or program is touched. Linux."""
import os
import pathlib
import re
import sys
import tempfile
from types import SimpleNamespace as N

APP = pathlib.Path(sys.argv[1]).resolve()
sys.path[:0] = [str(APP)]
os.environ.update(HOME=tempfile.mkdtemp(), WAYLAND_DISPLAY="wayland-0", CLAUDEDIVE_LANG="en")
import deck  # noqa: E402
deck.install(pathlib.Path(tempfile.mkdtemp()))
import jeepney.io.blocking as blocking  # noqa: E402
from jeepney import HeaderFields as F, MessageType as T  # noqa: E402
wrong = 0
ACTIVE, REST = 1, sum(1 << b for b in (25, 30, 8, 24))


def ok(what, good, saw=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else saw, flush=True)


class World:
    def __init__(self):
        self.apps, self.objs, self.pids, self.exes, self.hang, self.pressed = [], {}, {}, {}, set(), []

    def app(self, bus, name, pid, exe):
        self.apps.append((bus, "/root"))
        self.objs[bus, "/root"], self.pids[bus], self.exes[pid] = {"role": "application", "name": name, "kids": [], "state": 0}, pid, exe

    def add(self, bus, path, role, name, parent="/root", more=0):
        self.objs[bus, path] = {"role": role, "name": name, "kids": [], "state": REST | more}
        self.objs[bus, parent]["kids"].append((bus, path))


class Line:
    unique_name = ":1.99"

    def close(self):
        pass

    def send_and_get_reply(self, m, timeout=None):
        f, b = m.header.fields, m.body
        bus, path, what = f[F.destination], f[F.path].replace("/org/a11y/atspi/accessible/root", "/root"), f[F.member]
        if bus in w.hang:
            raise TimeoutError
        if what == "GetAddress":
            got = ("unix:path=/x,guid=1",)
        elif what == "GetId":
            got = ("1",)
        elif what == "Set":
            got = ()
        elif what == "GetConnectionUnixProcessID":
            got = (w.pids[b[0]],)
        elif bus == "org.a11y.atspi.Registry":
            got = (list(w.apps),)
        elif (o := w.objs.get((bus, path))) is None or what not in ("GetChildren", "GetState", "GetRoleName", "Get", "GetExtents", "DoAction"):
            return N(header=N(message_type=T.error, fields={4: "UnknownObject"}), body=())
        else:
            if what == "DoAction":
                w.pressed.append((bus, o["name"]))
            got = {"GetChildren": (list(o["kids"]),), "GetState": ([o["state"] & 0xffffffff, o["state"] >> 32],), "GetRoleName": (o["role"],), "Get": (("s", o["name"]),), "GetExtents": ((0, 0, 800, 600),), "DoAction": (True,)}[what]
        return N(header=N(message_type=T.method_return, fields={}), body=got)


blocking.open_dbus_connection = lambda *a, **k: Line()
from backends.linux import wayland  # noqa: E402
import hands  # noqa: E402
import unix  # noqa: E402


class Os:
    def __getattr__(self, name):
        return getattr(os, name)

    def readlink(self, p):
        return "/usr/bin/" + w.exes[int(re.search(r"\d+", str(p))[0])]


wayland.os = Os()
hands.above = lambda pid: [] if w.exes.get(pid) == "xdg-dbus-proxy" else [pid]
d, unix.setting = wayland.desktop, lambda n: True
unix.reader = lambda: d


def new():
    global w
    w = World()
    d.known.clear()


def names():
    return [x["title"] for x in unix.windows(True)]


new()
w.app(":1.4", "KeePassXC", 40, "keepassxc"), w.add(":1.4", "/v", "frame", "Vault"), w.add(":1.4", "/v/c", "push button", "Copy", "/v")
w.app(":1.5", "Nice Notes", 50, "notes"), w.add(":1.5", "/n", "frame", "My notes"), w.add(":1.5", "/n/b", "push button", "Bold", "/n")
w.objs[":1.5", "/root"]["kids"].append((":1.4", "/v"))
w.objs[":1.5", "/n"]["kids"].append((":1.4", "/v"))
ok("a window of a keeper of passwords is not offered under another name", names() == ["My notes"], names())
h = unix.windows(True)[0]["id"]
seen = [r["name"] for r in hands.Linux(50, "My notes", (), lambda t: False, d.exact(h)).rows()]
ok("nor read when it hangs inside of another window", seen == ["Bold"], seen)

new()
for n, (bus, name) in enumerate(((":1.1", "Helper settings"), (":1.2", "letter.txt"))):
    w.app(bus, f"App{n}", 21, "xdg-dbus-proxy"), w.add(bus, "/w", "frame", name), w.add(bus, "/w/b", "push button", f"Button of {name}", "/w")
h = next(x["id"] for x in unix.windows(True) if x["title"] == "letter.txt")
seen = [r["name"] for r in hands.Linux(d.pid_of(h), "letter.txt", (0, 0, 800, 600), lambda t: False, d.exact(h)).rows()]
ok("two programs behind one line are not mixed up", seen == ["Button of letter.txt"], seen)
w.hang.add(":1.1")
ok("one that hangs hides nobody else", names() == ["letter.txt"], names())

new()
w.app(":1.1", "A", 11, "a"), w.add(":1.1", "/w", "frame", "Letter", more=1 << ACTIVE)
w.app(":1.2", "B", 12, "b"), w.add(":1.2", "/w", "frame", "Trap")
ok("the one in front, and nothing about the others", [d.title(x) for x in d.stack()] == ["Letter"] and (unix.ahead(True) or {}).get("title") == "Letter", d.stack())
w.objs[":1.2", "/w"]["state"] |= 1 << ACTIVE
ok("two that say they are in front: nobody is taken", d.stack() == [] and unix.ahead(True) is None, d.stack())
w.objs[":1.2", "/w"]["state"] ^= 1 << ACTIVE
w.objs[":1.1", "/w"]["name"] = "ClaudeDive Battle"
ok("behind a window of ClaudeDive no other is taken", unix.ahead(True) is None, unix.ahead(True))
got, begun, asked, yes = [], [], [], [True]
unix.begin = lambda kind, text, **k: begun.append((kind, text, k["window"], k["strict"]))


class App(unix.App):
    def __init__(self):
        self.waves, self.wish, self.wish_kind, self.strict, self.dry, self.q = N(pet=lambda **k: got.append(k)), "add the numbers", "do", False, False, N(put=got.append)

    def beside(self, do, *a):
        do(*a)

    def sure(self, text):
        asked.append(text)
        return yes[0]


app = App()
w.objs[":1.1", "/w"]["state"] ^= 1 << ACTIVE
every = unix.windows(True)
one = str(every[0]["id"])


def shown():
    app.desk({"k": "windows", "all": every})
    return got[-1].get("pane", {})


card = shown()
ok("then the person is asked which window, and sees the wish", [r["name"] for r in card.get("rows", [])] == ["Trap"] and card["about"] == "add the numbers", got)
app.pressed({"id": card["id"], "row": "12345", "go": True})
ok("only one from the list counts", not begun and app.wish is None, begun)
app.wish = "add the numbers"
old, app.wish = shown(), "write to Anna"
app.pressed({"id": old["id"], "row": one, "go": True})
ok("the list starts the wish it was shown for, not a later one", begun == [("do", "add the numbers", int(one), False)] and app.wish == "write to Anna", begun)
begun.clear()
new_ = shown()
app.pressed({"id": old["id"], "row": one, "go": True})
ok("an old list starts nothing", not begun, begun)
app.unoffer()
app.pressed({"id": new_["id"], "row": one, "go": True})
ok("nor one that was taken away", not begun and got[-1] == {"pane": {"id": new_["id"], "end": True}}, (begun, got[-1]))
app.wish, app.strict, yes[0] = "delete every message", True, False
app.pressed({"id": shown()["id"], "row": one, "go": True})
ok("words of others: the whole wish is asked, and a no holds", not begun and "delete every message" in asked[-1] and "Trap" in asked[-1], (begun, asked))

new()
w.app(":1.1", "Files", 11, "nautilus"), w.add(":1.1", "/h", "frame", "Home")
w.app(":1.2", "KeePassXC", 55, "keepassxc"), w.add(":1.2", "/k", "frame", "Vault"), w.add(":1.2", "/k/c", "push button", "Copy password", "/k")
w.app(":1.3", "WebKitWebProcess", 56, "webkitwebprocess"), w.add(":1.3", "/p", "panel", ""), w.add(":1.3", "/p/b", "push button", "Next page", "/p")
w.objs[":1.1", "/h"]["kids"] += [(":1.2", "/k"), (":1.2", "/k/c"), (":1.3", "/p")]
hands.above = lambda pid: [pid, 11, 1]
hands.os = Os()
h = next(x["id"] for x in unix.windows(True) if x["title"] == "Home")
seen = [r["name"] for r in hands.Linux(11, "Home", (), lambda t: False, d.exact(h)).rows()]
ok("a program that it started stays out when it keeps passwords, its own page is read", seen == ["Next page"], seen)
w.app(":1.7", "Tool", 57, "tool"), w.add(":1.7", "/p", "panel", ""), w.add(":1.7", "/p/b", "push button", "First", "/p"), w.add(":1.7", "/d", "dialog", "Its own window"), w.add(":1.7", "/d/b", "push button", "Inside", "/d")
w.app(":1.8", "Page", 58, "xdg-dbus-proxy"), w.add(":1.8", "/p", "panel", ""), w.add(":1.8", "/p/b", "push button", "Of another box", "/p")
w.objs[":1.1", "/h"]["kids"] = [(":1.7", "/p"), (":1.7", "/d"), (":1.8", "/p")]
seen = [r["name"] for r in hands.Linux(11, "Home", (), lambda t: False, d.exact(h)).rows()]
ok("also a window of a helper seen before, and a line to another box", "Inside" not in seen and "Of another box" not in seen, seen)
old_flat, wayland._flat = wayland._flat, lambda pid: "org.gnome.Files"
w.app(":1.9", "", 59, "python3"), w.add(":1.9", "/p", "panel", ""), w.add(":1.9", "/p/b", "push button", "Nobody knows what", "/p")
w.app(":1.10", "kitty", 60, "kitty"), w.add(":1.10", "/p", "panel", ""), w.add(":1.10", "/p/b", "push button", "A shell", "/p")
w.app(":1.11", "Google Chrome", 61, "chrome"), w.add(":1.11", "/p", "panel", ""), w.add(":1.11", "/p/b", "push button", "Of a browser", "/p")
w.objs[":1.1", "/h"]["kids"] = [(":1.9", "/p"), (":1.10", "/p"), (":1.11", "/p"), (":1.3", "/p")]
seen = [r["name"] for r in hands.Linux(11, "Home", (), lambda t: False, d.exact(h)).rows()]
ok("a helper without a name does not borrow the one of its box, a terminal and a browser stay out", seen == ["Next page"], seen)
wayland._flat = old_flat
line = wayland._connect
wayland._connect = lambda: (Line(), "another service")
d.bus = None
try:
    ok("after a new start of the service an old number means nothing", False, d.title(h))
except wayland.Stop:
    ok("after a new start of the service an old number means nothing", True)
wayland._connect = line
d.bus = None

import guard  # noqa: E402


class Page:
    page = True

    def __init__(self, *a, **k):
        pass

    def title(self):
        return title

    def rows(self):
        bar = [{"kind": "field", "name": "Search", "value": "", "secret": False, "role": "text", "label": ""}, *({"kind": "button", "name": f"b{i}", "value": "", "secret": False, "role": "button"} for i in range(6))]
        return [*bar, {"kind": "text", "name": "the page", "value": "", "secret": False, "role": "text"}]

    def close(self):
        pass


hands.Linux = Page
box = N(exe=lambda h: "xdg-dbus-proxy", names=lambda h: ["Firefox", "org.mozilla.firefox"], title=lambda h: title, pid_of=lambda h: 1, rect=lambda h: (0, 0, 1, 1))
g = guard.Guard(N(keep={}), lambda: box, lambda *a: False, lambda n: True, lambda *a: 0, None)
title = "Моя страница — Mozilla Firefox (Приватный просмотр)"
ok("the memory of the screen leaves out a private window of a boxed Firefox, in any language", g.words(1, title) is None, g.words(1, title))
title = "News — Mozilla Firefox"
ok("and keeps an ordinary one", "the page" in (g.words(1, title) or []), g.words(1, title))
print("wrong:", wrong, flush=True)
os._exit(0)
