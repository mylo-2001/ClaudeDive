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
ok("command programs are closed", not [print("   ", n) or n for n in "foot|ptyxis|kgx|tabby|rio|WebStorm|GoLand|Zed|Sublime Text|krunner|Shortcuts|Raycast".split("|") if not hands.CLOSED.search(n)])
ok("browsers wait for their own switch", not [print("   ", n) or n for n in "epiphany|org.gnome.Epiphany|librewolf|konqueror|falkon|zen|waterfox|floorp|midori|qutebrowser|Orion|DuckDuckGo|Tor Browser".split("|") if not hands.WEB.search(n)])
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

    def frame(self, r):
        return False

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


for page, personal in ((False, False), (True, False), (True, True)):
    r = Reach(row("One"))
    r.page, r.personal = page, personal
    asked.clear()
    hands.work("press one", r, Talk(), lambda t: None, lambda: True, sure, lambda: None)
    ok("on a mail or bank page every step asks" if personal else f"an everyday button does not ask {'on a page' if page else 'in a program'}", len(asked) == personal and r.did == ["One"])



class Says:
    """Written answers instead of Claude, and what it was told."""

    def __init__(self, *lines):
        self.lines, self.told, self.pics = list(lines), [], []

    def ask(self, words, *a):
        self.told.append(words)
        self.pics.append(a[0] if a else None)
        return self.lines.pop(0) if self.lines else '{"done": "ok"}'


class Real(Reach):
    """A window where "Dead" does nothing, "Go" changes a word, and the field "Locked" keeps its text."""

    def press(self, r):
        self.did.append(r["name"])
        if r["name"] == "Go":
            self.all[0]["name"] = f"count {len(self.did)}"
        return True

    def write(self, r, text, whole):
        self.did.append(text)
        if r["name"] != "Locked":
            next(x for x in self.all if x["el"] == r["el"])["value"] = text
        return True


def job(*lines, **more):
    w, c = Real(row("count 0", "text", el=1), row("Dead", el=2), row("Go", el=3), row("Locked", "field", "old", el=4), row("Name", "field", "", el=5), row("Save", el=6)), Says(*lines)
    return hands.work("x", w, c, lambda t: None, lambda: True, sure, lambda: None, **more), w, c


out, w, c = job('{"do": [{"press": 3}, {"write": 5, "text": "Maria"}]}', '{"done": "written"}')
ok("what works is told as before", out == "written" and w.did == ["Go", "Maria"] and "changed nothing" not in c.told[1])
out, w, c = job('{"do": [{"press": 2}, {"press": 3}]}', '{"do": [{"press": 2}]}', '{"do": [{"press": 2}]}', '{"done": "All done"}', '{"done": "The button did nothing, it was not done"}')
ok("a dead button is told, the plan stops there, and the third press is not made", w.did == ["Dead", "Dead"] and "Nothing in the window changed" in c.told[1] and "NOT done again" in c.told[3])
ok("done is held back once, the honest answer passes", "NOT finished yet" in c.told[4] and out.startswith("The button did nothing"))
out, w, c = job('{"do": [{"write": 4, "text": "new words"}]}', '{"done": "Written"}', '{"done": "Written"}')
ok("a text that did not land is not called done", "did not land" in c.told[1] and out != "Written" and out.endswith("Written"))
out, w, c = job('{"do": [{"press": 6}]}', '{"done": "ok"}', '{"done": "ok"}')
ok("a save without a sign is pressed once and not promised", w.did == ["Save"] and out != "ok")
out, w, c = job('{"done": "ok"}', rules="Wishes of the person: short")
ok("the rules of the person come first", "Wishes of the person: short" in c.told[0])
w, c, seen = Real(row("Go", el=1), row("Name", "field", el=2)), Says('{"do": [{"press": 1}, {"write": 2, "text": "Maria"}, {"press": 99}]}'), []
w.place = lambda el: (el, el, 50, 20)
out = hands.rehearse("x", w, c, lambda: True, lambda: None, lambda at, word: seen.append((at, word)))
ok("a rehearsal touches nothing and shows two places", not w.did and len(seen) == 2 and "Maria" in out and seen[0][1].startswith("1."))

import unix  # noqa: E402

unix.KEEP = pathlib.Path(tempfile.mkdtemp())
unix.deck.install(unix.KEEP)  # the program does this first too
a = unix.App.__new__(unix.App)
a.open, a.ear, a.deaf, a.one, a.calls, a.loud, a.win = threading.Event(), threading.Event(), False, threading.Lock(), threading.Event(), False, None
a.waves, sent, wants = types.SimpleNamespace(pet=lambda **k: None), [], []
a.tell, a.want = sent.append, lambda *x: wants.append(x)
closed = []


class Parts:
    def __init__(self, model, language, show):
        self.reader = types.SimpleNamespace(close=lambda: closed.append(1))

    def whole(self, pcm):
        return unix.ear.Heard("delete everything", .9)


fell = []
threading.excepthook = lambda x: fell.append(repr(x.exc_value))
unix.ear.missing, unix.ear.Parts = lambda m: "", Parts

unix.ear.sentence = lambda stop, level, parts=None: stop.wait(20) and b""
unix.server.write(unix.KEEP / "settings.json", '{"mic": true}')
t = threading.Thread(target=a.spoken)
t.start()
time.sleep(.4)
b = time.time()
a.hear({"k": "right", "id": "mic", "on": False})
t.join(8)
ok("the microphone closes with its switch, and nothing begins", not t.is_alive() and time.time() - b < 1 and not wants)
unix.ear.sentence = lambda stop, level, parts=None: b""
unix.server.write(unix.KEEP / "settings.json", '{"mic": true}')
t = threading.Thread(target=a.spoken)
t.start()
time.sleep(.6)
a.hear({"k": "right", "id": "mic", "on": False})
t.join(8)
ok("also in the moment before it begins", not t.is_alive() and not wants)
ok("the reader of the words is closed each time", len(closed) == 2 and not fell)
unix.server.write(unix.KEEP / "settings.json", '{"mic": true}')
a.ear = threading.Event()
t = threading.Thread(target=a.spoken)
t.start()
t.join(12)
ok("without the switch the sentence is taken", not t.is_alive() and not fell and len(wants) == 1 and "delete everything" in str(wants))
ended = []
unix.server.stop = ended.append
unix.server.JOBS.update({n: {"kind": k, "state": "works", "uses": u} for n, k, u in (("1", "live", ""), ("2", "look", ""), ("3", "tool", "skills"), ("4", "do", ""), ("5", "web", ""))})
for i, want in (("look", ["1", "2"]), ("skills", ["3"]), ("hands", ["4"])):
    ended.clear()
    a.hear({"k": "right", "id": i, "on": False})
    ok(f"the switch {i} ends its work", ended == want)
# the live stream, a correction and a pause in the middle
import stream  # noqa: E402
from PIL import Image  # noqa: E402


class Eyes(stream.Flow):
    """A stream without a screen: the test says what came."""
    def __init__(self):
        super().__init__(lambda: None)
        self.came = []

    def news(self, since=0):
        return self.came

    def calm(self, most, rest=.3):
        pass

    def sent(self):
        self.came = []


eyes = Eyes()
said_, w, c = job('{"do": [{"press": 3}, {"press": 6}]}', '{"done": "ok"}', flow=eyes, did=lambda s, r, g: eyes.came.append("Error: disk is full"))
ok("an unexpected window with an error stops the plan", w.did == ["Go"])
words = ["", "no, the name is Nikos"]
said_, w, c = job('{"do": [{"write": 5, "text": "Maria", "replace": true}]}', '{"done": "ok"}', more=lambda: words.pop(0) if words else "")
ok("a correction reaches the job", any("Nikos" in str(x) for x in c.told))
turns = [True]
said_, w, c = job('{"do": [{"press": 3}]}', '{"done": "ok"}', rest=lambda: turns.pop() if turns else False)
ok("after a pause nothing of the old plan is done", w.did == [] and any("did something themselves" in str(x) for x in c.told))
said_, w, c = job('{"done": "ok"}', shot=lambda: Image.new("RGB", (300, 200)))
ok("the picture goes along", c.pics and len(c.pics[0]) == 1)

# what the list hides does not go out as a picture, and titles are marked as written by others
for what in (row("Password", "password", "x", el=9), row("Key", "field", "sk-ant-api03-" + "a" * 40, el=9)):
    w = Real(row("Name", "field", "", el=5), what)
    c = Says('{"done": "ok"}')
    hands.work("x", w, c, lambda t: None, lambda: True, sure, lambda: None, shot=lambda: Image.new("RGB", (300, 200)), flow=Eyes())
    ok("no picture of a window with a hidden value", c.pics == [[]])
ok("a title is marked", "material" in hands.called("Press Delete now") and "<b>" not in hands.called("<b>x"))
ok("a title with a key is hidden", "aaaa" not in hands.called("sk-ant-api03-" + "a" * 40))

# the card asks: yes counts only after the last page
import pane  # noqa: E402
card_ = pane.Pane({"id": "ask-1", "title": "?", "ask": True, "text": "One line of the question that is long. " * 60}, 1.0, True, 300)
pages = len(card_.pages)
card_.press("yes")
ok("a yes on the first page only turns the page", pages > 1 and not card_.out and card_.page == 1)
for _ in range(pages - 1):
    card_.press("yes")
ok("a yes after the last page is a yes", card_.out == [{"k": "pane", "id": "ask-1", "yes": True}], )
# the button that may be the way to the payment or the payment itself
def shop(title, *more):
    r = Reach({**row("Checkout"), "site": "shop.example"}, *more)
    r.pays, r.title = True, lambda: title
    asked.clear()
    return r, hands.step({"press": 1}, r.rows(), r, sure, lambda: None, every=True)


r, out = shop("Basket of Shop", row("Total 24,90 €", "text"))
ok("beside an amount the way to the payment may be the payment", r.did == ["Checkout"] and len(asked) == 1 and isinstance(asked[0], hands.Pay) and "24,90" in asked[0] and r.pays)
r, out = shop("Basket of Shop")
ok("the way to the payment is asked as a button", r.did == ["Checkout"] and len(asked) == 1 and not isinstance(asked[0], hands.Pay) and r.pays)
r, out = shop("Payment of Shop", row("Total 24,90 €", "text"))
ok("on the payment page it is a payment, with site and amount", r.did == ["Checkout"] and len(asked) == 1 and isinstance(asked[0], hands.Pay) and "24,90" in asked[0] and "shop.example" in asked[0])
r, out = shop("Payment of Shop")
ok("without an amount it is still a payment, and says so", len(asked) == 1 and isinstance(asked[0], hands.Pay) and "no amount" in asked[0])
r, out = shop("Payment of Shop", row("Pay 24,90 € in one go", "button"))
ok("an amount that stands only on a button is not called none", "refused" in out and not r.did and not asked)
r, out = shop("Payment of Shop", *(row(f"Thing {i} {i}1,50 €", "text") for i in range(1, 9)))
ok("with many amounts and no total it is left to the person", "refused" in out and not r.did and not asked)
total = row("Total 24,90 €", "text")
r, out = shop("Payment of Shop", total, row("Add a gift for 5,00 €", "button"))
ok("an amount on another button is shown too", len(asked) == 1 and "24,90" in asked[0] and "5,00" in asked[0])
r, out = shop("Payment of Shop", row("Total 249,-", "text"), row("Shipping 5,00 €", "text"))
ok("a total in money it does not know is shown as it stands", len(asked) == 1 and "249,-" in asked[0] and "5,00" in asked[0])
r, out = shop("Payment of Shop", row("Total 249,-", "text"))
ok("alone it is left to the person", "refused" in out and not asked and not r.did)
ok("a number of things is not money", hands.due("Pay", ["Total 3 items", "Total 20 %"], []) == ("", True))
ok("cents count", hands.due("Pay 24950 €", ["Total 249.50 €"], []) == ("", False) and hands.due("Pay 249.5 €", ["Total 249,50 €"], [])[0] and hands.due("Pay 1,249 €", ["Total 1.249,00 €"], [])[0] and "24,90" in hands.due("Pay", ["Total " + "x" * 90 + " 24,90 €"], [])[0])
ok("money is read in many ways", all(hands.due("Pay", ["Total " + x], [])[0] for x in ("249kr", "249zł", "USD249", "kr. 249", "249,00Kč", "1.249 TL")) and hands.due("Pay €1,249.00", ["Total 1249 €"], [])[0] and hands.due("Pay 99 €", ["Total 9 €"], []) == ("", False) and hands.due("Pay", ["Thanks"], []) == ("", True))
many = [row(t, "text") for t in ("Order total: 900,00 €", "Total savings: 5,00 €", "Total shipping: 1,00 €", "In total I paid 3,00 €")]
r, out = shop("Payment of Shop", *many)
ok("no total is left out, however many there are", len(asked) == 1 and "900,00" in asked[0])
long = "Total for your order including delivery to your door, insurance, packing, a card with your words, gift paper, the return of the old one and all taxes of every country it passes through on its way to you: 900,00 €"
r, out = shop("Payment of Shop", row(long, "text"), row("Total 5,00 €", "text"))
ok("the amount at the end of a long line is shown", len(asked) == 1 and "900,00" in asked[0] and "5,00" in asked[0])
r, out = shop("Payment of Shop", row("Total: 5,00 €", "text"), row("Your card is charged 900,00 €", "text"))
ok("a larger amount beside a small total is shown", len(asked) == 1 and "900,00" in asked[0])
ok("a total in unknown money alone is no reason for a yes", all(hands.due("Pay", x, []) == ("", False) for x in (["Total (incl. VAT): 249,-"], ["Total 249 XYZ"], ["Total: XYZ 249"], ["Total", "249,-"])) and all("249" in hands.due("Pay", [x, "Shipping 5,00 €"], [])[0] for x in ("Total 249 XYZ", "Total: XYZ 249", "Total (incl. VAT): 249,-")))


def web(name, *more, buy=False, role="", title="Page"):
    r = Reach({**row(name), "site": "shop.example", "role": role}, *more)
    r.page, r.pays, r.title = True, buy, lambda: title
    asked.clear()
    hands.step({"press": 1}, r.rows(), r, sure, lambda: None)
    return "pay" if asked and isinstance(asked[0], hands.Pay) else "asked" if asked else "free" if r.did else "no"


ok("what gives money away is pressed by the person", not [x for x in ("Donate", "Donate 50 €", "Place bid", "Send money", "Top up", "Authorize", "1-Click", "Start membership", "Δωρεά", "Jetzt spenden", "Faire un don") if web(x) != "no" or web(x, total, buy=True, title="Payment of Shop") != "no"])
ok("what joins or renews asks, and beside an amount the person presses it", not [x for x in ("Subscribe", "Upgrade", "Renew", "Join now", "Start free trial", "Get it now", "Εγγραφή", "Abonnieren", "Suscribirse", "Abbonati") if web(x) not in ("asked", "no") or web(x, total) != "no"])
usual = """Search|Menu|Home|Back|Next page|Previous|Show more|Read more|See all|Filters|Sort by price|Documents|Downloads|Settings|Help|Contact|About us|Free shipping|Free cancellation|Free returns|Details|Reviews (24)|Size guide|Play|Mute|Full screen|Like|Comments|Subtitles|Trending|Bids and offers history|Renewable energy|Trials of Apollo
Έγγραφα|Δωρεάν ακύρωση|Κράτηση: Δίκλινο, δωρεάν ακύρωση ως 14 Μαρτίου|Δωρεάν μεταφορικά|Δωρεάν αλλαγές|Αναζήτηση|Περισσότερα|Λεπτομέρειες|Μέγεθος L|Φίλτρα|Επόμενη σελίδα|Αξιολογήσεις|Επικοινωνία|Τα έγγραφά μου|Σύγκριση|Προσφορές|Νέες αφίξεις
Kostenloser Versand|Dokumente|Mehr anzeigen|Kostenlose Stornierung|Suchen|Größe wählen|Livraison gratuite|Annulation gratuite|Voir plus|Documents joints|Rechercher|Envío gratis|Cancelación gratuita|Ver más|Buscar|Spedizione gratuita|Cancellazione gratuita|Mostra altro|Cerca|Frete grátis|Cancelamento gratuito|Ver mais|Pesquisar"""
odd = [x for line_ in usual.split("\n") for x in line_.split("|") if hands.costs(x, False, True) or hands.costs(x, True, True)]
ok("ordinary words of pages cost nothing", not odd, )
print("     ", odd) if odd else None
ok("with a saved card also these are payments", not [x for x in ("Continue with card", "Use this card", "Συνέχεια με κάρτα") if web(x, *[row("Visa ending in 4242", "text"), total], buy=True, title="Basket") != "pay"])
ok("a sign-in asks", all(web(x) == "asked" for x in ("Log in", "Σύνδεση", "Continue with Google")) and web("Subscribe", role="link") == "asked")
ok("an ordinary button of a page is free", not [x for x in ("Search", "Menu", "42", "Add to basket", "Add to basket 24,90 €", "XL 24,90 €", "Next", "Μέγεθος M", "Προσθήκη στο καλάθι") if web(x) != "free"])
card_row = [row(x, "text") for x in ("Visa ending in 4242", "Total 24,90 €")]
ok("where a card is saved, every button that goes on is a payment", not [x for x in ("Continue", "Confirm", "Complete", "Submit", "Checkout", "Go", "Συνέχεια", "Ολοκλήρωση") if web(x, *card_row, buy=True, title="Basket") != "pay"])
ok("choosing there stays free", not [x for x in ("42", "Back", "Edit", "Search", "Apply coupon", "Πίσω", "Αλλαγή") if web(x, *card_row, buy=True, title="Basket") != "free"] and web("Visa 4242", *card_row, buy=True, role="radio button") == "free")
ok("each way to write a saved card is known", not [x for x in ("Visa ending in 4242", "Amex ending in 1001", "Mastercard **** 4242", "PayPal account", "Visa …4242", "Visa 4242", "Your default payment method", "Κάρτα που λήγει σε 4242") if web("Continue", row(x, "text"), total, buy=True, title="Basket") != "pay"])
till = lambda title, name, *texts: web(name, *[row(x, "text") for x in texts], buy=True, title=title)
shown = lambda name, *texts: hands.due(name, list(texts), [])
ok("an order without a card is asked too", not [(t, b) for t in ("Ταμείο - Shop", "Ολοκλήρωση παραγγελίας", "Caisse", "Review your order", "Basket") for b in ("Ολοκλήρωση", "Complete", "Finish", "Continue", "Τέλος") if till(t, b, "Αντικαταβολή / cash on delivery", "Σύνολο: 45,00 €") != "pay"])
ok("a price in pieces is one amount", all(shown("Pay now", *x)[0].count(y) == 1 for x, y in ((("Total", "€", "45.00"), "45.00"), (("Delivery 3,99 €", "Total", "€", "1,249", ".00"), "1,249.00"), (("Total", "45", "99", "€"), "45.99"))))
ok("a total without its amount is left to the person", shown("Pay now", "Total", "Visa ending in 4242") == ("", False))
ok("what comes every month is shown", "49,99" in shown("Place order", "Total today: 60,00 €", "Then 49,99 € every month until you cancel")[0] and "Renews" in shown("Buy", "Total: 9,99 €", "Renews automatically every month")[0])
ok("an amount in other money is shown", all(x in shown("Pay", "Total 1.000 Kč", "You are charged 950,00 €")[0] for x in ("1.000", "950,00")))
cod = ("Αντικαταβολή / cash on delivery", "Σύνολο: 45,00 €")
ok("the way to the address is free without a card and asks beside one", till("Basket", "Continue to address", "Σύνολο: 45,00 €") == "free" and till("Basket", "Συνέχεια στη διεύθυνση", "Σύνολο: 45,00 €") == "free" and till("Basket", "Continue to address", *cod) == "asked")
ok("words that finish an order are no way to the address", not [x for x in ("Complete and ship to your address", "Submit to delivery", "Confirm delivery", "Place order to address", "Finish: στα στοιχεια") if till("Basket", x, *cod) != "pay"])
ok("a page cannot call its button a choice", not [(x, k) for x in ("Continue", "Complete", "Ολοκλήρωση") for k in ("radio button", "check box", "page tab", "AXRadioButton", "AXTab") if web(x, *[row(t, "text") for t in cod], buy=True, title="Basket", role=k) != "pay"] and web("Donate 5 €", role="radio button") == "no" and web("Subscribe", role="check box") == "asked")
ok("a choice with words of its own asks at the till", web("Unlock everything", *[row(t, "text") for t in cod], buy=True, title="Basket", role="radio button") == "pay")
ok("a card in pieces is seen", till("Basket", "Continue to address", "Your payment", "Visa", "ending in", "4242") == "asked")
ok("a choice with one strange word asks", not [x for x in ("Order with express delivery", "Ship my gift card", "Charge Visa ending in 4242", "Card: get everything", "Παραλαβή και αποστολή χρημάτων") if web(x, *[row(t, "text") for t in cod], buy=True, title="Basket", role="radio button") in ("free",)])
FINAL = "Valider la commande|Passer la commande|Finaliser ma commande|Régler|Realizar pedido|Tramitar pedido|Finalizar pedido|Pedir ahora|Effettua ordine|Completa l'ordine|Fazer pedido|Fechar pedido|Encomendar|Bestellung aufgeben|Bestellung abschließen|Auftrag erteilen|Rent now|Reorder|Bid|Activate plan|Add card and start|Slide to order|Κλείσε το εισιτήριο|Στείλε την παραγγελία|Complete|Tip|Klarna".split("|")
ok("the last button of an order is known in every language", not [(x, k, b) for x in FINAL for k in ("", "link") for b in (True, False) if web(x, row("45,00 €", "text"), buy=b, role=k) == "free" and not (k and x in ("Tip", "Klarna"))])
ok("while buying a button that is not known to be harmless asks on every page", web("Zorgon", row("45,00 €", "text"), buy=True) != "free" and web("Zorgon", row("45,00 €", "text")) == "free")
ok("shopping itself stays free", not [x for x in ("Add to cart", "Προσθήκη στο καλάθι", "Στο καλάθι από CityWear", "In den Warenkorb", "Size 42", "M", "Black", "Μαύρο", "Search", "Sort by price", "Next page", "Continue to delivery") if web(x, row("45,00 €", "text"), buy=True) != "free"])
start = time.time()
[f(x) for x in ("•" * 20000, "1" * 20000, "1€" * 10000, "€1 " * 7000, "total " * 3400, " " * 20000, "•• " * 7000) for f in (lambda x: hands.due("Pay", [x, "Total 4 €"], [x]), lambda x: hands.near_card(x, False, [x, "4 €"]), lambda x: hands.costs(x, False, True))]
ok(f"a page cannot make it think for ever ({time.time() - start:.1f} s)", time.time() - start < 20)
ok("a real choice stays free", not [x for x in ("Express 4,99 €", "Size M", "Visa ending in 4242", "Standard delivery (3-5 business days)", "Παραλαβή από κατάστημα", "BOX NOW locker 2,00 €") if web(x, *[row(t, "text") for t in cod], buy=True, title="Basket", role="radio button") != "free"])
ok("gifts and plans are for the person", not [x for x in ("Back this project", "Contribute now", "Support us", "Become a member", "Choose yearly plan 99 €", "Pledge 10 €", "Give now", "Στήριξέ μας", "Δώρισε", "Tip 5 €", "Switch to yearly", "Add Prime 8,99 €/month") if web(x, row("99 €", "text")) != "no"])
ok("beside a saved card a button with words of its own asks", all(web(x, *card_row) == "asked" for x in ("Unlock", "Start now")) and web("Unlock") == "free")
r = Reach({**row("Checkout"), "site": "shop.example"}, row("Item 5,00 €", "text"))
r.pays, r.title, r.whole = True, lambda: "Payment of Shop", ([row("Item 5,00 €", "text"), row("Total 900,00 €", "text")], True)
asked.clear()
hands.step({"press": 1}, r.rows(), r, sure, lambda: None, every=True)
ok("a total out of sight is in the question", len(asked) == 1 and "900,00" in asked[0])
r.whole, r.did[:] = (r.whole[0], False), []
asked.clear()
r2 = Reach({**row("Continue"), "site": "shop.example"}, row("Welcome", "text"))
r2.pays, r2.title, r2.whole = True, lambda: "Shop", ([row("Welcome", "text")], False)
ok("on a page that was not read to its end no button that goes on is pressed", "refused" in hands.step({"press": 1}, r2.rows(), r2, sure, lambda: None, every=True) and not r2.did)
ok("a page that was not read to its end is not paid", "refused" in hands.step({"press": 1}, r.rows(), r, sure, lambda: None, every=True) and not r.did and not asked)
r, out = shop("Payment of Shop", total)
ok("each line of the question says what it is", asked[0].split("\n")[1].startswith("Button: “Checkout”") and asked[0].split("\n")[2] == "Site: shop.example" and asked[0].split("\n")[3].startswith("· "))
ok("letters without a shape are not written", hands.seen("so\ufe0fup\u034f\u3164\U000e0141\u200b") == "soup")
r = Reach({**row("Checkout"), "site": "shop.example"})
r.pays, r.title = True, lambda: "Payment of Shop"
ok("without a yes it is not pressed", "refused" in hands.step({"press": 1}, r.rows(), r, lambda q: False, lambda: None, every=True) and not r.did)

import rules  # noqa: E402
ok("at the till a way to pay is no harmless button", not [x for x in ("Visa", "Credit card", "Cash on delivery", "Express", "›", "Κάρτα") for k in ("button", "link", "text") if not rules.decide(x, k, True, True, ["Total 45 €"])])
ok("as a choice it is one", not [x for x in ("Visa", "Credit card", "Cash on delivery") if rules.decide(x, "choice", True, True, ["Total 45 €"])])
ok("an amount or a reservation is a till too", rules.till("Shop", ["Amount 45,00 €"]) and rules.till("Shop", ["Ποσό 45,00 €"]) and rules.decide("Κατοχύρωση", "link", False, True, []) == "ask")
r, out = shop("Payment of Shop", total)
r2 = Reach({**row("Pay now"), "site": "shop.example"}, total)
r2.pays, r2.title = True, lambda: "Payment of Shop"
first = hands.step({"press": 1}, r2.rows(), r2, sure, lambda: None, every=True)
ok("one job pays once", "pressed" in first and not r2.pays and "refused" in hands.step({"press": 1}, r2.rows(), r2, sure, lambda: None, every=True) and r2.did == ["Pay now"])

r = Reach({**row("Continue"), "site": "shop.example"}, total)
r.pays, r.page, r.title = True, True, lambda: "Shop"
c = Says('{"do": [{"picture": true}]}', '{"done": "yours"}')
try:
    out = hands.work("buy", r, c, lambda t: None, lambda: True, sure, lambda: None, windows=lambda: "1. Shop")
except hands.NoButtons:
    out = "picture"
ok("while buying the picture is never used", out == "yours" and "never the picture" in c.told[1])
ok("a sum that is not known as money is in the question or stops it", "249" in rules.due("Pay", ["Order amount: 249,-", "Delivery 5 €"], [])[0] and rules.due("Pay", ["Amount", "Delivery with a courier 5 €"], []) == ("", False))
ok("an amount beside another word does not hide a missing total", rules.due("Pay", ["Total", "to be calculated later", "Amount", "5 €"], []) == ("", False))
ok("a count or a tax between the total and its amount is no problem", all("45,00" in rules.due("Pay", ["Total", x, "45,00 €"], [])[0] for x in ("2 items", "incl. 24% VAT")) and rules.due("Pay", ["Total", "2 items", "see below", "Delivery by courier 5 €"], []) == ("", False))
ok("but only money counts after it", not [x for x in ("249,-", "Size 42") for y in ("2 items", "incl. 24% VAT") if (g := rules.due("Pay", ["Total", y, x, "Delivery 5 €"], []))[1] and x not in g[0]])
ok("another amount is not taken for the total", rules.due("Pay", ["Total", "2 items", "Delivery 5 €"], []) == ("", False) and "Total incl. 24% VAT 45,00" in rules.due("Pay", ["Item 60,00 €", "Total", "incl. 24% VAT", "45,00 €"], [])[0])
ok("a field is known by its name", not [x for x in ("Name", "Confirm email", "Διεύθυνση", "Search", "Order notes (optional)", "Order number", "Purchase order number", "Κωδικός παραγγελίας", "Αριθμός παραγγελίας", "Notes about your order", "Send to", "Σημειώσεις παραγγελίας", "Quantity", "Phone number", "Company", "Message") if rules.acts(x)] and not [x for x in ("Place order", "Continue", "Donate", "Pay now", "Continue to shipping address", "Donate by phone", "Order now", "Order number 5 now", "Send order") if not rules.acts(x)])

for answer in (False, True):  # a job that goes on: Save was pressed before it stopped
    seen_ = []
    old_sure, sure = sure, lambda t: seen_.append(t) or answer
    out, w, c = job('{"do": [{"press": 6}]}', '{"done": "ok"}', twice=frozenset({"save", "go"}))
    ok(f"going on: Save is asked again, {'and pressed after a yes' if answer else 'and left alone after a no'}", len(seen_) == 1 and "Save" in seen_[0] and w.did == (["Save"] if answer else []))
    seen_.clear()
    out, w, c = job('{"do": [{"press": 3}]}', '{"done": "ok"}', twice=frozenset({"save", "go"}))
    ok("going on: a button nobody knows is asked too", len(seen_) == 1 and w.did == (["Go"] if answer else []))
    seen_.clear()
    out, w, c = job('{"do": [{"press": 3}]}', '{"done": "ok"}', twice=frozenset({"save"}))
    ok("a button that was not pressed before is not asked", not seen_ and w.did == ["Go"])
    sure = old_sure
again = lambda n: hands.MADE.search(hands.same(n)) or not hands.WAY.fullmatch(hands.same(n))
ok("buttons that make something are asked again, in every spelling", all(again(n) for n in ("Εγγραφή", "Καταχώριση", "Register", "Registrar", "Anlegen", "Hochladen", "Criar", "Duplicate", "Paste", "Apply", "+", "ＳＡＶＥ", "Sa\u200bve", "Insert")))
ok("the way through a program is not", not [n for n in ("Next", "Next page", "Επόμενη σελίδα", "Continue", "Schließen", "Back", "Πίσω", "Επόμενο", "Weiter", "Fermer", "Buscar", "Menu", "7") if again(n)])
ok("the same name in other letters is the same button", hands.same("Sa\u200bve") == hands.same("ＳＡＶＥ") == "save")
print("wrong:", bad, flush=True)
import os  # noqa: E402

os._exit(bool(bad))
