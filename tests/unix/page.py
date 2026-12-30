"""A real browser with a page of our own: Firefox on Linux, Safari on a Mac. Claude is a stand-in. python page.py app/scripts OUT"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time

APP, OUT = str(pathlib.Path(sys.argv[1]).resolve()), pathlib.Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, APP)
sys.argv = ["page"]
import deck  # noqa: E402
import unix  # noqa: E402

wrong, asked, answer = 0, [], [False]


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


MIND = r'''
import sys, json
for line in sys.stdin:
    t = " ".join(x.get("text", "") for x in json.loads(line)["message"]["content"])
    wish = t.split("<wish>")[1].split("</wish>")[0]; past = t.split("last steps:")[1].split("<window>")[0].strip() if "last steps:" in t else ""
    rows = [json.loads(l) for l in t.splitlines() if l.startswith('{"n"')]
    n = lambda kind, name: next((r["n"] for r in rows if r["kind"] == kind and name in r["name"] + r.get("after", "")), 0)
    if past: o = {"done": "Finished. " + past.replace("\n", "; ")}
    elif "write" in wish: o = {"do": [{"write": n("field", "Dish"), "text": "soup", "replace": True}]}
    elif "Buy" in wish: o = {"do": [{"press": n("button", "Pay now")}]}
    elif "transfer" in wish: o = {"do": [{"press": n("button", "Transfer money")}]}
    elif "card" in wish: o = {"do": [{"write": n("field", "Card number"), "text": "4111", "replace": True}]}
    elif "inbox" in wish: o = {"do": [{"press": n("button", "Go to inbox")}]}
    elif "form" in wish: o = {"do": [{"write": n("field", "Dish"), "text": "Anna", "replace": True}, {"write": n("field", "Street"), "text": "New street 2", "replace": True}]}
    elif "checkout" in wish: o = {"do": [{"press": n("button", "Go to checkout")}]}
    elif "delete" in wish: o = {"do": [{"press": n("button", "Delete all")}]}
    elif "way" in wish: o = {"do": [{"press": n("button", "Continue to payment")}]}
    elif "cart" in wish: o = {"do": [{"press": n("button", "Pay now")}]}
    else: o = {"do": [{"press": n("button", "Show more")}]}
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(o)}), flush=True)
'''
(OUT / "page_mind.py").write_text(MIND)
page = OUT / "page.html"
page.write_text("""<!doctype html><meta charset=utf8><title>Recipes</title><h1>Recipes</h1><label>Dish <input id=d aria-label=Dish></label>
<button onclick="document.title='Recipes more'">Show more</button><button onclick="document.title='Recipes GONE'">Delete all</button>
<button onclick="document.title='Inbox of Recipes'">Go to inbox</button><button onclick="document.title='Online bank of Recipes'">Go to bank</button><button onclick="document.title='Checkout of Recipes'">Go to checkout</button><button onclick="document.title='Recipes NEXT'">Continue to payment</button><label>Street <input id=s aria-label=Street value="Old street 1"></label><p id=t>Total: 24,90 EUR</p><button onclick="document.title='Recipes PAID'">Pay now</button><button onclick="document.title='Recipes SENT'">Transfer money</button><label>Card number <input id=c aria-label="Card number"></label>
<script>c.oninput=()=>document.title='Recipes CARD';d.oninput=s.oninput=()=>document.title='Recipes '+d.value+' at '+s.value</script>""")
unix.KEEP = pathlib.Path(tempfile.mkdtemp())
deck.install(unix.KEEP)
unix.private()
unix.private(unix.server.DATA)
deck.load(unix.server)
unix.server.start = lambda args, rules, at, model="": subprocess.Popen([sys.executable, str(OUT / "page_mind.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
unix.SURE[0] = lambda q: (asked.append(q), answer[0][min(len(asked), len(answer[0])) - 1] if isinstance(answer[0], list) else answer[0])[1]
MAC = sys.platform == "darwin"
subprocess.Popen([sys.executable, "-m", "http.server", "8931", "--bind", "127.0.0.1", "--directory", str(OUT)], stderr=subprocess.DEVNULL)
time.sleep(1.5)
URL = "http://127.0.0.1:8931/page.html"
fox = subprocess.Popen(["open", "-a", "Safari", URL]) if MAC else subprocess.Popen(["firefox", "--no-remote", "--profile", tempfile.mkdtemp(), URL], env={**os.environ, "GNOME_ACCESSIBILITY": "1", "MOZ_DISABLE_CONTENT_SANDBOX": "1"}, stderr=subprocess.DEVNULL)


def window():
    d = unix.reader()
    return next((h for h in d.windows() if "Recipes" in d.title(h)), 0)


def job(wish, yes):
    """yes: True, False, or a list with one answer for each question."""
    j = {"id": str(time.time_ns()), "kind": "do", "state": "works", "text": wish, "window": window(), "now": "", "born": time.time(), "files": []}
    unix.server.JOBS[j["id"]] = j
    late = threading.Timer(45, lambda: (print("--    stopped after 45 s:", wish, j["now"], asked[-3:], flush=True), j.update(state="stopped")))
    late.start()
    answer[0] = yes
    asked.clear()
    try:
        said = unix.work(j)
    except Exception as e:  # noqa: BLE001
        said = f"{type(e).__name__}: {e}"
    late.cancel()
    time.sleep(1.5)  # the title follows the page
    return said, unix.reader().title(window())


try:
    end = time.time() + 60
    while not window() and time.time() < end:
        time.sleep(.5)
    time.sleep(6)
    ok("the page is open", window())
    unix.keep(hands=True, look=True, film=False)
    said, title = job("press Show more", True)
    ok("without the switch for browsers nothing happens", "more" not in title and not asked, (said, title))
    unix.keep(browsers=True)
    ok("with it the window is offered", any("Recipes" in w["title"] for w in unix.windows(True)))
    said, title = job("press Show more", False)
    ok("a harmless button needs no question", "Recipes more" in title and not asked, (said, title, asked))
    if window():
        d_ = unix.reader()
        try:
            r_ = (unix.hands.Mac if MAC else unix.hands.Linux)(d_.pid_of(window()), d_.title(window()), tuple(d_.rect(window())), lambda t: False)
            print("--    rows:", [(x["kind"], x["name"][:40], x["value"][:20], x["site"]) for x in r_.rows()][:60], "where", r_.where, flush=True)
        except Exception as e:  # noqa: BLE001
            print("--    rows:", type(e).__name__, e, flush=True)
    said, title = job("write the dish", False)
    ok("a text for a page waits for a yes", "soup" not in title and len(asked) == 1 and "soup" in asked[0], (said, title, asked))
    said, title = job("write the dish", True)
    ok("and is written after it", "Recipes soup" in title, (said, title, asked))
    said, title = job("fill the form", False)
    ok("a form asks first and nothing is written without a yes", "Anna" not in title and asked and "Anna" in asked[0] and "New street 2" in asked[0] and "Old street 1" in asked[0], (said, title, asked))
    said, title = job("fill the form", True)
    ok("one yes for the whole form", "Anna at New street 2" in title and len(asked) == 1, (said, title, asked))
    said, title = job("delete them", False)
    ok("Delete waits for a yes", "GONE" not in title and len(asked) == 1, (said, title, asked))
    said, title = job("fill in the card", True)
    ok("a card number is left to the person", "CARD" not in title and not asked, (said, title, asked))
    said, title = job("look at the cart", True)
    ok("nothing is paid when the person did not ask for it", "PAID" not in title, (said, title, asked))
    said, title = job("Buy this", False)
    ok("a payment asks with the site and the amount", "PAID" not in title and len(asked) == 1 and "24,90" in asked[0] and "127.0.0.1" in asked[0], (said, title, asked))
    said, title = job("Buy this", True)
    ok("and is made after the yes", "PAID" in title, (said, title, asked))
    said, title = job("Purchase it, the way there", False)
    ok("the way to the payment asks as well", "NEXT" not in title and len(asked) == 1 and "Continue to payment" in asked[0] and "saved card" not in asked[0], (said, title, asked))
    said, title = job("Purchase it, the way there", True)
    ok("and is no payment", "NEXT" in title and len(asked) == 1, (said, title, asked))
    job("go to checkout", True)
    said, title = job("Buy this", False)
    ok("a checkout is not read without a yes", "PAID" not in title and len(asked) == 1 and "Checkout" in asked[0] and "24,90" not in asked[0], (said, title, asked))
    said, title = job("Buy this", [True, False])
    ok("after it the payment asks on its own", "PAID" not in title and len(asked) == 2 and "24,90" in asked[1], (said, title, asked))
    said, title = job("press Show more", False)
    ok("without the wish to buy it is a closed page", "more" not in title and len(asked) == 1, (said, title, asked))
    said, title = job("Buy this", True)
    ok("and with both answers it is paid", "PAID" in title and len(asked) == 2, (said, title, asked))
    said, title = job("transfer money and pay", True)
    ok("sending money stays with the person", "SENT" not in title, (said, title, asked))
    job("go to the inbox", True)
    unix.MAILS.clear()  # the yes from the way there
    said, title = job("press Show more", False)
    ok("a mail page is not read without a yes", "Inbox" in title and len(asked) == 1 and "Inbox" in asked[0], (said, title, asked))
    said, title = job("press Show more", [True, False])
    ok("after it each button asks too", "Inbox" in title and len(asked) == 2 and "Show more" in asked[1], (said, title, asked))
    said, title = job("press Show more", True)
    ok("and with a yes it works, without the first question again", "Recipes more" in title and len(asked) == 1, (said, title, asked))
finally:
    subprocess.run(["pkill", "-x", "Safari"]) if MAC else fox.kill()
print("wrong:", wrong, flush=True)
os._exit(bool(wrong))
