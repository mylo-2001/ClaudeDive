"""The rules without a window: which buttons ask, what a yes covers, and what a switch ends. python rules.py APP/scripts"""
import pathlib
import sys
import tempfile
import threading
import time
import types

sys.path.insert(0, sys.argv[1])
import hands  # noqa: E402

bad = 0


def ok(what: str, good: bool) -> None:
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, flush=True)


def row(name, kind="button", value="", el=1, dialog=False):
    return {"kind": kind, "name": name, "value": value, "secret": False, "el": el, "id": ("x", name), "top": 0, "dialog": dialog, "role": "button"}


ONLY = "Make payment|Continue to payment|Charge card|Überweisen|Bezahlung|Effectuer le paiement|Pagamento|Pay now|Withdraw|Εξόφληση|Πληρωμή|Virement|Transferir"
ASK = "Reply|Forward|Versenden|Weiterleiten|Απάντηση|Προώθηση|Trash|Entfernen|Rimuovi|Remover|Quitar|Σβήσιμο|Σβήσε|Κατάργηση|Delete|Send|Empty|Discard|Retirer|Απόρριψη αλλαγών"
FREE = "Save|Bold|New|Search|Zoom in|Open|Αποθήκευση|Αναζήτηση|Speichern|Öffnen|Enregistrer|Ouvrir|Guardar|Abrir|Salva|Apri|Salvar|Copy|Next page|Table of contents|Insert table|Cancel"
kinds = ("button", "menu")
ok("paying is only for the person", not [n for n in ONLY.split("|") for k in kinds if not hands.why(row(n, k), [])[1]])
ok("sending and deleting ask", not [print("   ", n, k) or n for n in ASK.split("|") for k in kinds if not hands.why(row(n, k), [])[0]])
ok("everyday buttons do not", not [print("   ", n, k) or n for n in FREE.split("|") for k in kinds if hands.why(row(n, k), [])[0]])
ok("browsers and command programs are closed", not [print("   ", n) or n for n in "epiphany|org.gnome.Epiphany|librewolf|konqueror|falkon|zen|waterfox|floorp|midori|qutebrowser|Orion|DuckDuckGo|Tor Browser|foot|ptyxis|kgx|tabby|rio|WebStorm|GoLand|Zed|Sublime Text|krunner|Shortcuts|Raycast".split("|") if not hands.CLOSED.search(n)])
ok("other programs are not", not [n for n in "gedit|TextEdit|Notes|libreoffice|Pages|Numbers|gimp|Calendar|Mail".split("|") if hands.CLOSED.search(n)])


HID = [w[:2] + c + w[2:] for w in ("Pay now", "Delete all") for c in "\u200b\u00ad\u202e\u034f\u3164\ufe0f\u0336\U000e0061"]
ok("letters that cannot be seen hide nothing", not [n for n in HID for k in kinds if not hands.why(row(n, k), [])[0]] and all(hands.why(row(n), [])[1] for n in HID[:8]))
ok("one word or two, it is the same button", all(hands.why(row(n), [])[1] for n in ("Pay\u200bNow", "Pay\u3164Now", "Pay\rNow", "PayNow", "Buy\u2060now")) and all(hands.why(row(n), [])[0] for n in ("Delete\rall", "DeleteAll")))
far = "Some words about the weather. " * 20
ok("a word hidden in a long question is not left out", not hands.told(far + "Every\u200bdelete\u200bfile " + far)[1] and not hands.told("delete " + far + "Every\u200bdelete\u200bfile " + far)[1] and not any(hands.told(x + far + "EveryDeleteFile " + far)[1] for x in ("delete ", "delete \n ", "deLete ")) and hands.told(far + "it will delete files " + far)[1] and hands.told(far)[1])
page = {"url": "https://example.com/", "title": "x"}
link = lambda name, **k: {"kind": "link", "name": name, **k}
LONGER = "Remove everything that I have saved in this account"
ok("a long name frees only a real link", hands.surf.why(link(LONGER), page)[0] and hands.surf.why(link(LONGER), page, {"x": 1})[0] and not hands.surf.why(link(LONGER, own=True, href="https://example.com/a"), page)[0] and hands.surf.why(link(LONGER, own=True, href="https://example.com/#x"), page)[0]
   and hands.surf.why(link("Pay the whole amount with the saved card"), page)[1] and hands.surf.why({"kind": "button", "name": "Pa\u200by"}, page)[1])


class Reach:
    def place(self, x):
        return ()

    page = False

    def __init__(self, *rows):
        self.all, self.did = list(rows), []

    def rows(self):
        return [dict(r) for r in self.all]

    def same(self, r):
        return True

    def value(self, el):
        return next(r["value"] for r in self.all if r["el"] == el)

    def press(self, r):
        self.did.append(r["name"])
        return True

    def write(self, r, text, whole):
        self.did.append(text)
        return True


asked = []
sure = lambda q: asked.append(q) or True
r = Reach(row("Note", "field", "old words"))
hands.step({"write": 1, "text": "pay\u202egnp\u200b", "replace": True}, r.rows(), r, sure, every=True)
ok("the question shows what goes and what comes, letter for letter", r.did == ["paygnp"] and "paygnp" in asked[-1] and "old words" in asked[-1])


def change(q):
    r.all[0]["value"] = "new words of the person"
    return True


r = Reach(row("Note", "field", "old words"))
ok("a yes is not for text that changed meanwhile", "refused" in hands.step({"write": 1, "text": "x", "replace": True}, r.rows(), r, change, every=True) and not r.did)
r = Reach(row("One"))


def gone():
    raise hands.surf.Over("stopped")


try:
    hands.step({"press": 1}, r.rows(), r, sure, gone)
except hands.surf.Over:
    pass
ok("nothing is pressed after a stop", not r.did)


class Talk:
    def __init__(self):
        self.n = 0

    def ask(self, *a):
        self.n += 1
        return '{"say": "x", "do": [{"press": 1}]}' if self.n == 1 else '{"done": "ok"}'


for page in (False, True):
    r = Reach(row("One"))
    r.page = page
    asked.clear()
    hands.work("press one", r, Talk(), lambda t: None, lambda: True, sure, lambda: None)
    ok("on a page every step asks" if page else "in a program an everyday button does not ask", len(asked) == page and r.did == ["One"])

import unix  # noqa: E402

unix.KEEP = pathlib.Path(tempfile.mkdtemp())
a = unix.App.__new__(unix.App)
a.ear, a.deaf, a.one, a.calls, a.loud, a.win = threading.Event(), False, threading.Lock(), threading.Event(), False, None
a.waves, sent, wants = types.SimpleNamespace(pet=lambda **k: None), [], []
a.tell, a.want = sent.append, lambda *x: wants.append(x)
unix.ear.missing, unix.ear.words = lambda m: "", lambda *x: "delete everything"
unix.ear.sentence = lambda stop, level: stop.wait(20) and b""
unix.server.write(unix.KEEP / "settings.json", '{"mic": true}')
t = threading.Thread(target=a.spoken)
t.start()
time.sleep(.4)
b = time.time()
a.hear({"k": "right", "id": "mic", "on": False})
t.join(8)
ok("the microphone closes with its switch, and nothing begins", not t.is_alive() and time.time() - b < 1 and not wants)
unix.ear.sentence = lambda stop, level: b""
unix.server.write(unix.KEEP / "settings.json", '{"mic": true}')
t = threading.Thread(target=a.spoken)
t.start()
time.sleep(.6)
a.hear({"k": "right", "id": "mic", "on": False})
t.join(8)
ok("also in the moment before it begins", not t.is_alive() and not wants)
ended = []
unix.server.stop = ended.append
unix.server.JOBS.update({n: {"kind": k, "state": "works", "uses": u} for n, k, u in (("1", "live", ""), ("2", "look", ""), ("3", "tool", "skills"), ("4", "do", ""), ("5", "web", ""))})
for i, want in (("look", ["1", "2"]), ("skills", ["3"]), ("hands", ["4"])):
    ended.clear()
    a.hear({"k": "right", "id": i, "on": False})
    ok(f"the switch {i} ends its work", ended == want)
print("wrong:", bad, flush=True)
import os  # noqa: E402

os._exit(bool(bad))
