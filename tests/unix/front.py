"""Which window is meant when the person says "do this": the one in front, never the one behind a private one. python tests/unix/front.py [app/scripts]"""
import queue
import sys
import types
from pathlib import Path

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[2] / "app" / "scripts"))
sys.argv = ["x"]
import unix  # noqa: E402

bad = 0


def ok(what: str, good: bool) -> None:
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, flush=True)


class Desk:
    def __init__(self, *titles, protected=()):
        self.t, self.p = dict(enumerate(titles, 1)), protected

    def capabilities(self):
        return types.SimpleNamespace(screenshots=True, window_list=True, missing=())

    def stack(self):
        return list(self.t)

    def windows(self):
        return [h for h in self.t if h not in self.p]

    def title(self, h):
        return self.t[h]

    def exe(self, h):
        return "gedit"

    def names(self, h):
        return ["gedit"]

    def readable(self, h):
        pass


def front(*titles, **more):
    d = Desk(*titles, **more)
    unix.reader = lambda: d
    return unix.ahead(True)


ok("the front window", (front("Letter", "Notes") or {}).get("id") == 1)
ok("our own window does not count", (front("ClaudeDive", "Letter") or {}).get("id") == 2)
ok("a file about ClaudeDive in an editor is not skipped for the next one", front("ClaudeDive plan - editor", "Letter") is None)
ok("a bank in front: nothing behind it is taken", front("My bank - Online banking", "Letter") is None)
ok("a protected program in front: nothing behind it is taken", front("Vault", "Letter", protected=(1,)) is None)


class App(unix.App):
    def __init__(self, yes):
        self.q, self.wish, self.wish_kind, self.strict, self.said, self.asks = queue.Queue(), "do it", "do", False, [], []
        self.waves = types.SimpleNamespace(pet=lambda **x: self.said.append(x), here=lambda: True)
        self.sure = lambda t: (self.asks.append(t), yes)[1]
        self.beside = lambda f, *a: f(*a)


def meant(yes=True, strict=False, *titles):
    a = App(yes)
    a.strict = strict
    front(*titles)
    a.desk({"k": "windows", "all": unix.windows(True)})
    return a, None if a.q.empty() else a.q.get()


a, got = meant(True, False, "Letter", "Notes")
ok("the wish goes to the front window", got == {"k": "window", "id": 1} and not a.asks)
a, got = meant(True, False, "My bank - Online banking", "Letter")
ok("with a private one in front nothing starts", got is None and a.wish is None)
a, got = meant(True, True, "Letter")
ok("a wish that others wrote asks with the name of the window", got == {"k": "window", "id": 1} and len(a.asks) == 1 and "Letter" in a.asks[0])
a, got = meant(False, True, "Letter")
ok("and a no is a no", got is None and a.wish is None)
print("wrong:", bad)
sys.exit(bool(bad))
