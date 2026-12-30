"""One new mail in the Gmail page, field by field, with the picture that is on the clipboard pasted in the text.
It never presses Send: that is a separate step which waits for the person's yes."""
from __future__ import annotations

import re
import time

import direct
import pointer
import screen as s
import uia

say = __import__("laptop").say
NEW = re.compile(r"(?:συνταξη|compose|nouveau message|schreiben|redactar|scrivi|escrever)")
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.A)  # Gmail writes a Greek name right against the address


def steady(do):
    """The page redraws itself while it is read: a control that is gone at that moment is looked for again."""
    for left in (3, 2, 1, 0):
        try:
            return do()
        except OSError:
            if not left:
                raise s.Stop(say("Η σελίδα του Gmail δεν απαντά, πες το ξανά", "The Gmail page does not answer, say it again"))
            time.sleep(.25)


def boxes(h: int) -> list[dict]:
    """The mails being written. Only what stands in such a box is read, never the list of mails behind it."""
    items, out = steady(lambda: s.controls(h)), []
    for n, box in enumerate(items):
        if box["type"] != "Window":
            continue
        x, y, w, hh = box["rect"]
        inside = []
        for c in items[n + 1:]:
            r = c["rect"]
            if c["type"] == "Window" and r != box["rect"]:
                break
            if c["type"] != "DataItem" and x - 2 <= r[0] and r[0] + r[2] <= x + w + 4 and y - 2 <= r[1] < y + hh:
                inside.append(c)
        edits = [c for c in inside if c["type"] == "Edit"]
        body = next((c for c in edits if c["rect"][3] > 60), None)
        if body and len(edits) > 1:
            out.append({"box": box, "in": inside, "subject": edits[0], "body": body, "to": next((c for c in inside if c["type"] == "ComboBox"), None)})
    return out


def people(b: dict) -> set[str]:
    """The addresses in "To". The person's own "From" line stands above it and is left out."""
    top = b["to"]["rect"][1] - 6 if b["to"] else b["box"]["rect"][1] + 40
    return {a.lower() for c in b["in"] if top <= c["rect"][1] < b["subject"]["rect"][1] - 4 for a in ADDRESS.findall(c["name"])}


def chips(b: dict) -> list[str]:
    """Everybody in "To", as the page shows them: somebody known by name only."""
    if not b["to"]:
        return []
    x, y, w, hh = b["to"]["rect"]
    return [c["name"] for c in b["in"] if c["type"] == "ListItem" and b["box"]["rect"][1] + 60 < c["rect"][1] < y + hh]


def offered(b: dict) -> list[str]:
    """The addresses Gmail offers under the line while one is typed."""
    y = b["to"]["rect"][1] + b["to"]["rect"][3] if b["to"] else 10 ** 6
    return [a.lower() for c in b["in"] if c["type"] == "ListItem" and y <= c["rect"][1] < y + 200 for a in ADDRESS.findall(c["name"])[:1]]


def value(h: int, c: dict) -> str:
    return str(steady(lambda: direct.each(h, direct.same(h, c), lambda e, _: direct.read(e, "Edit"))) or "")


def focus(h: int, find) -> None:
    """The cursor in the control that find() returns. What is typed next must not land somewhere else."""
    for _ in range(4):
        c = find()
        if c and steady(lambda: direct.each(h, direct.same(h, c), lambda e, _: uia.call(e, 3) or True)):
            time.sleep(.12)
            if (c := find()) and c["focus"]:
                return
        time.sleep(.2)
    raise s.Stop(say("Δεν μπήκε ο κέρσορας στο πεδίο", "The cursor did not go into the field"))


def empty(h: int, b: dict) -> bool:
    """Nobody has written in it: no receiver, no subject, no text, no picture."""
    return not (people(b) or chips(b) or value(h, b["subject"]) or value(h, b["body"]).strip() or any(c["type"] == "Image" and c["rect"][2] > 60 for c in b["in"]))


def wait(what, seconds: float):
    end = time.time() + seconds
    while time.time() < end:
        if s.HALT.is_set():
            raise s.Stop("stopped by voice")
        if got := what():
            return got
        time.sleep(.2)
    return None


def page(live) -> tuple[int, dict]:
    """Gmail in front, and its button for a new mail."""
    live.act("web", "https://mail.google.com")

    def there():
        h = s.u.GetForegroundWindow()
        if s.exe(h) in s.BROWSERS and "gmail" in s.plain(s.title(h)):
            return next(((h, c) for c in s.controls(h) if c["type"] == "Button" and NEW.fullmatch(s.plain(c["name"]).strip())), None)
        return None
    got = wait(there, 20)
    if not got:
        raise s.Stop(say("Το Gmail δεν άνοιξε. Δες αν είσαι συνδεδεμένος", "Gmail did not open. See whether you are signed in"))
    return got


def write(live, to: str, subject: str, text: str, paste: bool) -> tuple[int, str]:
    """Returns the window and what is really in the mail now."""
    if to and not ADDRESS.fullmatch(to):
        raise s.Stop(say("Δεν έχω ολόκληρη τη διεύθυνση", "I do not have the whole address"))
    whole = "\n".join(x for x in (say("Προς: ", "To: ") + (to or "-"), say("Θέμα: ", "Subject: ") + subject if subject else "", text, say("και η εικόνα που αντέγραψες", "and the picture you copied") if paste else "") if x)
    if not live.may(s.Ask("", whole), 0, "page", "Gmail"):  # a page may have put these words into Claude's mouth
        raise s.Stop(say("Εντάξει, δεν το έγραψα", "All right, not written"))
    with s.by_person():  # exactly what they just read
        return fill(live, to, subject, text, paste)


def fill(live, to: str, subject: str, text: str, paste: bool) -> tuple[int, str]:
    h, new = page(live)
    old = boxes(h)  # with the ones the person has open
    b = next((x for x in old if empty(h, x)), None)  # an empty one is used, not a second one
    if not b:
        pointer.press(h, new) or live.step(h, {"click": new["name"]})
        b = wait(lambda: next((x for x in boxes(h) if empty(h, x)), None), 8)  # not "the one in a new place": Gmail moves the old one aside
    if not b:
        raise s.Stop(say("Η σύνταξη δεν άνοιξε", "The new mail did not open"))
    at = b["box"]["rect"]

    def now() -> dict:
        got = wait(lambda: next((x for x in boxes(h) if abs(x["box"]["rect"][0] - at[0]) < 30), None), 3)
        if not got:  # another tab, or closed: nothing more is typed
            raise s.Stop(say("Η σύνταξη δεν φαίνεται πια, σταμάτησα", "The mail is not on the screen any more, I stopped"))
        return got
    if not empty(h, now()):
        raise s.Stop(say("Η σύνταξη έχει ήδη κείμενο, δεν γράφω πάνω του", "That mail already has text, nothing was written in it"))
    if subject:
        focus(h, lambda: now()["subject"])
        live.step(h, {"type": subject})
    if text or paste:
        focus(h, lambda: now()["body"])
        if text:
            live.step(h, {"type": text + ("\n" if paste else "")})
    picture = False
    if paste:
        count = lambda: sum(c["type"] == "Image" or bool(re.search(r"\.(?:png|jpe?g|mp4)\b", c["name"].lower())) for c in now()["in"])
        had = count()
        live.step(h, {"keys": "ctrl+v"})
        picture = bool(wait(lambda: count() > had, 12))
    if to:  # last: a mail without a receiver cannot leave by accident
        def receivers() -> dict:
            """The line "To" folds to one word when nobody is in it, so it is opened from the subject."""
            for _ in range(2):
                if now()["to"]:
                    break
                focus(h, lambda: now()["subject"])
                live.step(h, {"keys": "shift+tab"})
                wait(lambda: now()["to"], 2)
            if not now()["to"]:
                raise s.Stop(say("Δεν βρήκα το πεδίο «Προς»", "I did not find the field for the receiver"))
            return now()["to"]
        focus(h, receivers)
        live.step(h, {"type": to})
        first = wait(lambda: offered(now()), 1.5)
        if first and first[0] != to.lower():  # Tab would take somebody else
            raise s.Stop(say("Το Gmail προτείνει άλλον παραλήπτη, διάλεξέ τον εσύ", "Gmail offers somebody else, choose the receiver yourself"))
        live.step(h, {"keys": "tab"})
        time.sleep(.3)
        receivers()
        wait(lambda: len(chips(now())) == 1, 5)  # the page shows the name a moment later
    b = now()
    who = chips(b)
    if to and (len(who) != 1 or people(b) - {to.lower()}):
        print(f"  (receivers shown: {len(who)}, other addresses: {len(people(b) - {to.lower()})}, line open: {bool(b['to'])})", flush=True)
        raise s.Stop(say("Ο παραλήπτης δεν μπήκε σωστά, κοίταξέ τον πριν το στείλεις", "The receiver is not right, look before you send it"))
    if paste and not picture:
        raise s.Stop(say("Το email γράφτηκε, αλλά η εικόνα δεν μπήκε", "The mail is written, but the picture is not in it"))
    return h, (f"The mail is ready: to {to or 'nobody yet'}" + (f" (shown as {who[0][:40]!r})" if who and who[0].lower() != to.lower() else "")
               + f", subject {subject[:80]!r}" + (", the picture is in the text" if picture else "") + ". It is NOT sent. Say so in one short sentence.")
