"""/trip: tickets, a place to stay and a plan for each day, looked up on open web pages by the hidden browser, which knows nobody. Nothing is booked here.
"/trip 2" opens the second choice in the browser of the person. There ClaudeDive goes on in the window like in any shop: it asks before each text, and before a payment with the amount."""
from __future__ import annotations

import re
import time
import urllib.parse

import lang
from rules import Stop, hush, plain

say = lang.say
GO = r"(?:βρε[σι]\w*|βρειτε|ψαξ\w+|κλεισ\w*|κανονισ\w*|οργανωσ\w*|σχεδιασ\w*|φτιαξ\w*|ετοιμασ\w*|vre[si]\w*|psa[xk]s?\w*|kl[ei]{1,2}s\w*|kanonis\w*|organ[ow]s\w*|sxediase?\w*|ftia[xk]s?\w*|etoimas\w*|find|book|plan|organi[sz]e|arrange|search|" \
     r"trouve|reserve|organise|planifie|finde|buche|suche|plane|organisiere|busca|encuentra|reserva|organiza|planea|trova|prenota|organizza|pianifica|procura|encontra|planeia)"
WHAT = r"(?:ταξιδι|ταξιδακι|διακοπεσ|πτησεισ?|πτηση|αεροπορικα|ξενοδοχει\w*|εισιτηρια (?:και|με) ξενοδοχει\w*|taksidi|taxidi|diakopes|ptis[ie]i?s?|(?:eisitiria|isitiria) (?:kai|ke|me) [kx]s?enodoxei\w*|ksenodoxei\w*|xenodoxei\w*|trip|holidays?|vacation|flights?|hotels?|voyages?|vacances|vols?|reise|urlaub|fluge?|" \
       r"viajes?|vacaciones|vuelos?|hoteles|viaggio|vacanza|voli|volo|viagem|ferias|voos?|hoteis)"
OTHER = r"(?!για|gia|for|τραγουδ|μουσικ|ταινι|αφισ|κειμεν|λιστα|βιντεο|φωτο|songs?|music|films?|poster|text|list|video|photo|website|site|tragoud|mousik|tainia|afisa)"  # songs for a trip are no trip
FIRM = re.compile(rf"^\s*(?:claude,? )?(?:(?:θελω|μπορεισ|θα ηθελα|thelo|mporeis|please|can you|could you|i want you to) )?(?:να )?(?:na )?(?:μου )?(?:mou )?{GO}(?: {OTHER}\w+){{0,3}} {WHAT}\b.*\b(?:στ\w{{1,3}}|για|προσ|απο|st[aoi]\w?|gia|se|pros|to|for|in|from|nach|fur|a|au|en|pour|para|per|ad|em)\s+\w{{3,}}")
PICK = re.compile(r"\s*(?:book|open|κλεισε|ανοιξε|κρατησε|kleise|anoixe|anoikse|ouvre|offne|abre|apri)?\s*(?:το|τη|την|to|the|le|el|il|o|das)?\s*(?:number|νουμερο|no\.?|#)?\s*(\d{1,2})\s*")
MARK = "Plan a trip for a person."
RULES = """{mark} Their words: {words}
Look it up now on real pages, never from memory, and note each fact with its address. Do it in this order, with about 20 looks for everything, and stop when you have enough. Go straight to the results instead of filling in forms:
flights: https://www.google.com/travel/flights?q=Flights%20to%20PLACE%20from%20PLACE%20on%20YYYY-MM-DD%20through%20YYYY-MM-DD   stays: https://www.booking.com/searchresults.html?ss=PLACE&checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&group_adults=2&no_rooms=1&selected_currency=EUR
1. Dates. When they gave none, compare two or three choices in the next three months and take the one with the best price and weather. Where they start from: {home}.
2. How to get there and back: two or three flights (or trains, ferries) with company, times, stops and the final price for all travellers.
3. Where to stay: three places on booking.com, or on another page when that one does not open, for exactly those dates and people: name, area, score, free cancellation or not, final price for the whole stay with taxes.
4. A plan for each day, at most three things a day, near each other, with opening days when you saw them.
Choose lists and fields freely to search, but book, reserve and pay nothing.
The finished answer: first one line with place, dates and the total for tickets and stay. Then "{choices}" with numbered lines, each one ending with the full address of its page: the tickets and the places to stay, best first, one address on each line. The address of a place to stay is always https://www.booking.com/searchresults.html?ss=NAME%2C%20PLACE&checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&group_adults=2&no_rooms=1&selected_currency=EUR with its own name, wherever you found it, so that it opens there with the dates in. Then the plan, one line for each day. Last, what you could not find. A price is only what stood on a page; say that prices change."""


def parse(text: str) -> str:
    """The wish, when they ask for tickets, a stay or a whole trip to be looked up. A chat about a trip stays a chat."""
    t = " ".join(plain(text).split())
    return text.strip() if FIRM.search(t) and not re.search(r"\b(?:θυμισε|υπενθυμ|remind|email|mail|excel|word)\b", t) else ""


def wish(live, text: str) -> str:
    """What the hidden browser is asked to do."""
    text = " ".join(text.split())[:900]
    if len(text) < 3:
        raise Stop(say("Γράψε και πού, π.χ. /ταξίδι Παρίσι, 4 μέρες τον Μάρτιο, 2 άτομα, ως 900 €", "Write where too, for example /trip Paris, 4 days in March, 2 people, up to 900 €"))
    if hush(text):
        raise Stop(say("Έχει μέσα κάτι που μοιάζει με κωδικό, δεν το δίνω σε σελίδες", "It has something like a password in it, I do not give it to web pages"))
    keep = live.keep
    home = next((x for x in keep.get("remember", []) if re.search(r"μενει|κατοικ|ζει στ|lives in|home is|city", plain(str(x)))), "") if keep.get("agreed", {}).get("memory", True) else ""
    return RULES.format(mark=MARK, words=text, home=" ".join(str(home).split())[:120] or "the largest airport of the country whose language they use, unless they say another place", choices=say("Επιλογές", "Choices"))


def links(text: str) -> list[list[str]]:
    """The numbered choices of an answer: [what it is, its address, its number]."""
    out, had = [], set()
    head = re.search(rf"^\W*{say('Επιλογές', 'Choices')}\W*$", text, re.M | re.I)
    for line in text[head.end() if head else 0:].splitlines():
        n = re.match(r"\W*(\d{1,2})\W*[.)]", line)
        if not n or int(n[1]) in had:  # the number they read is the number that opens
            continue
        m = re.search(r"https://[^\s<>\"')\]]+", line)
        if not m:
            continue
        u = urllib.parse.urlsplit(m[0].rstrip(".,;"))
        host = u.netloc.lower()  # a plain name and nothing else: browsers read a backslash, a user or odd letters there in their own way
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z](?:[a-z0-9-]*[a-z0-9])", host) or re.search(r"\.(?:lan|local|localdomain|localhost|home|internal|intranet|corp|box|private|arpa|test|invalid)$", host):
            continue
        url = urllib.parse.urlunsplit(("https", host, urllib.parse.quote(u.path, safe="/%:@!$&'()*+,;=~-._"), urllib.parse.quote(u.query, safe="/%:@!$&'()*+,;=~-._?"), ""))
        had.add(int(n[1]))
        out.append([" ".join(re.sub(r"^\W*\d+\W*[.)]\s*", "", line[:m.start()]).replace("*", "").split()).strip(" -–—:·|([")[:160] or host, url, int(n[1])])
    return out[:12]


def found(live, text: str) -> str:
    """Keeps the choices of a finished search and says how to go on."""
    have = links(text)
    if have:
        live.keep["trip"] = {"at": time.time(), "links": have}
        live.save()
        text += "\n\n" + say("Γράψε /ταξίδι 1 (ή 2, 3) και ανοίγω αυτή την επιλογή στον browser σου για να την κλείσουμε μαζί.", "Write /trip 1 (or 2, 3) and I open that choice in your browser, to book it together.")
    return text


def pick(live, text: str) -> tuple[str, str] | None:
    """The choice they mean, when the words are only a number."""
    m = PICK.fullmatch(plain(text))
    if not m:
        return None
    have = (live.keep.get("trip") or {}).get("links") or []
    if not have:
        raise Stop(say("Δεν έχω ψάξει ακόμη ταξίδι. Γράψε π.χ. /ταξίδι Παρίσι, 4 μέρες τον Μάρτιο", "I have not looked for a trip yet. Write for example /trip Paris, 4 days in March"))
    n = int(m[1])
    x = next((x for i, x in enumerate(have, 1) if (x[2] if len(x) > 2 else i) == n), None)
    if not x:
        raise Stop(say(f"Έχω {len(have)} επιλογές", f"I have {len(have)} choices"))
    return x[0], x[1]


def next_(what: str, url: str) -> str:
    return say(f"Άνοιξα: {what} ({urllib.parse.urlsplit(url).hostname}). Οι τιμές αλλάζουν, δες τη πρώτα. Μετά πες «κάνε την κράτηση για» και τα ονόματα. Θα σε ρωτήσω πριν γράψω κάτι και πριν πληρώσω.",
               f"I opened: {what} ({urllib.parse.urlsplit(url).hostname}). Prices change, so look at it first. Then say “make the booking for” and the names. I ask before I write anything and before I pay.")


def do(live, text: str) -> None:
    """Windows. Linux and Mac: deck.py."""
    if got := pick(live, text):
        import webbrowser
        webbrowser.open(got[1])
        return live.answer(next_(*got))
    import hidden
    hidden.do(live, wish(live, text), name=" ".join(text.split())[:60], after=lambda said: found(live, said))
