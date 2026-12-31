"""The day: a short morning card (weather, appointments, mail) and a list of what ClaudeDive did today, where one line can be put back."""
from __future__ import annotations

import re
import time

import laptop
import screen as s

import lang
say = laptop.say
TALK = {"ask", "stop", "close", "recall", "remember", "forget", "rights", "links", "today", "again", "clock", "look", "explain", "digits", "crowd", "unwind", "revert", "camera", "eyes", "stage",
        "down", "up", "circle", "show", "copy", "wait", "slides"}
SECRET = re.compile(s.HUSH.pattern + r"|κωδικ|καρτα[σ]? (?:μου|τραπεζ)|αφμ|\d{6,}")


def parse(raw: str) -> tuple[str, str] | None:
    t = s.plain(raw).strip(" .!;,·?")
    if re.fullmatch(r"(?:claude |κλοντ |κλωντ )?(?:κανε |δωσε |πεσ |δειξε )?(?:μου )?(?:την |τη |μια |the |my )*(?:πρωινη (?:μου )?ενημερωση|ενημερωση (?:τησ )?(?:ημερασ|μερασ)|morning brief(?:ing)?)", t) \
            or re.fullmatch(r"(?:claude|κλοντ|κλωντ)[ ,]+καλημερα|καλημερα[ ,]+(?:claude|κλοντ|κλωντ)|good morning[ ,]+claude", t):
        return "brief", ""
    if m := re.fullmatch(r"(?:claude )?(?:μενω|ζω|η πολη μου ειναι|i live|my city is)(?: στην?| στο| στα| στισ| η| ο| το| in)* ([\w .-]{2,40})", t):
        return "place", raw.strip(" .!;,·?")[-len(m[1]):]
    if re.fullmatch(r"(?:claude )?(?:τι (?:εκανεσ|εχεισ κανει|καναμε)|(?:δειξε|πεσ)(?: μου)? (?:τι|οσα) εκανεσ|what did you do)(?: σημερα| today)", t):
        return "list", ""
    if m := re.fullmatch(r"(?:claude )?(?:αναιρεσε|αναιρεση|γυρνα|γυρισε|undo)(?: πισω)?(?: το| του| νουμερο| number)* (\d{1,2})(?: πισω)?", t):
        return "undo", m[1]
    return None


def words(place: str) -> str:
    """The question for the connections. Weather comes first: after a mail was read, a search needs the person's click."""
    first = f"First search the web for today's weather in {place}. Only after that open the connections. " if place else ""
    return (first + f"Then look at my calendar for today and at my mail of the last 24 hours. Answer in {lang.NAME} with short lines and nothing else:\n"
            + ("weather: temperature low to high, rain or not\n" if place else "") + "each appointment of today with its time, or that there is none\n"
            "how many unread mails, then at most three that a person wrote and that wait for an answer: sender and subject in a few words. No newsletters. "
            "Only read: send, change and mark nothing. What is not connected, say in three words.")


def brief(live) -> str:
    links = live.links = live.links or __import__("links").Links(live)
    links.stop()  # a fresh one has read nothing private yet, so the weather needs no question
    place = live.keep.get("place", "")
    got = links.ask(words(place), live.turn) or say("Δεν βρήκα κάτι", "I found nothing")
    return got if place else got + say("\nΠες «μένω στην Αθήνα» για να έχει και καιρό.", "\nSay “I live in Athens” to add the weather.")


def note(live, kind: str, text: str, how: str = "") -> None:
    """After a request that was carried out."""
    whole = __import__("retry").own(text)  # all lines: "delete these" may be followed by "but keep those"
    job = live.brain.job if kind == "ask" and live.brain else live.way or []
    text = text.split("\n")[0].strip()[:80]
    if (kind in TALK and not job) or kind == "dev" and how.split("|")[0] not in ("free", "tests", "commit", "open") or not live.allowed("memory") or not text or __import__("retry").view(whole) or s.hush(whole) or SECRET.search(s.plain(whole)):
        return
    day = time.strftime("%Y-%m-%d")
    said = getattr(getattr(live.brain, "proof", None), "report", None) if kind == "ask" and live.brain else None
    seen = said.words(1) if said else ""
    rows = [x for x in live.keep.get("did", []) if x["day"] == day][-59:]
    n = rows[-1]["n"] + 1 if rows else 1
    live.keep["did"] = [*rows, {"n": n, "day": day, "at": time.strftime("%H:%M"), "text": text, "size": __import__("once").size(kind), **({"whole": whole} if len(text) < len(whole) <= 600 else {"long": True} if len(whole) > 600 else {}), **({"seen": seen} if seen and not s.hush(seen) and not SECRET.search(s.plain(seen)) else {})}]
    if any(way for _, way in job):
        live.past[n] = job
        for old in list(live.past)[:-20]:
            del live.past[old]
    live.save()


SIZES = {"free": say("δωρεάν", "free"), "light": say("ελαφρύ", "light"), "heavy": say("βαρύ", "heavy")}  # what a request took from the plan


def table(live) -> str:
    rows = [x for x in live.keep.get("did", []) if x["day"] == time.strftime("%Y-%m-%d")]
    if not rows:
        return say("Σήμερα δεν έχω κάνει κάτι ακόμα", "I did nothing yet today")
    out = [f"{x['n']}. {x['at']} {x['text'][:52]}" + (say(" (γύρισε)", " (put back)") if x.get("back") else " ↺" if x["n"] in live.past else "") for x in rows[-9:]]
    if len(rows) > 9:
        out.insert(0, say(f"Τα τελευταία 9 από {len(rows)}:", f"The last 9 of {len(rows)}:"))
    if live.past:
        out.append(say(f"↺ γυρίζει πίσω: πες «αναίρεσε το {max(live.past)}»", f"↺ can be put back: say “undo {max(live.past)}”"))
    return "\n".join(out)


def rows(live) -> list[list[str]]:
    """For the list in the field, the newest first."""
    if not live.allowed("memory"):
        return [[say("Η μνήμη είναι κλειστή", "Memory is off"), say("Enter ανοίγει τις άδειες", "Enter opens the permissions"), ""]]
    out = []
    for x in reversed([x for x in live.keep.get("did", []) if x["day"] == time.strftime("%Y-%m-%d")]):
        n = len(live.past.get(x["n"], []))
        out.append([f"{x['n']}. {x['text'][:52]}", x["at"] + " · " + (SIZES[x["size"]] + " · " if x.get("size") in SIZES else "") + (say("γύρισε πίσω", "put back") if x.get("back") else say(f"{n} αλλαγές, Enter για να τις δεις", f"{n} changes, Enter shows them") if n else say("δεν γυρίζει από εμένα", "I can not put it back")), str(x["n"])])
    return out or [[say("Σήμερα δεν έκανα κάτι ακόμα", "I did nothing yet today"), " ", ""]]


def history(live, text: str) -> None:
    """/history: the list of today; with a number the steps of that job, and the question whether to put it back."""
    if not live.allowed("memory"):
        live.permit()
        raise s.Stop(say("Για το ιστορικό άνοιξε τη «Μνήμη» στις άδειες. Μένει σε αυτό το PC", "For the history turn on “Memory” in the permissions. It stays on this PC"))
    import retry
    if (k := retry.again(text) if text else None) is not None or (k := retry.number(text)) is not None:
        return redo(live, k)
    m = re.search(r"\d+", text)
    if not m:
        return live.answer(table(live), hold=24)
    n = int(m[0])
    x = next((x for x in live.keep.get("did", []) if x["n"] == n and x["day"] == time.strftime("%Y-%m-%d")), None)
    if not x:
        raise s.Stop(say(f"Σήμερα δεν έχω κάνει κάτι με τον αριθμό {n}", f"I did nothing with the number {n} today"))
    job = live.past.get(n)
    if not job:
        return live.answer(f"{x['at']} {x.get('whole') or x['text']}\n" + (x["seen"] + "\n" if x.get("seen") else "") + say(f"Για να γίνει πάλι: «κάν' το {n} ξανά».", f"To do it again: “do {n} again”.") + "\n" + (say("Έχει γυρίσει πίσω.", "It was put back.") if x.get("back") else say("Αυτό δεν γυρίζει από εμένα. Αν μπορείς, κάνε Ctrl+Z στο πρόγραμμα.", "I can not put this back. If you can, press Ctrl+Z in the program.")), hold=14)
    what = "\n".join("- " + str(label) + ("" if way else say(" (δεν γυρίζει μόνο του)", " (does not go back by itself)")) for label, way in job)
    if not live.sure("undo", f"{x['at']} {x['text']}\n{what}", "ClaudeDive"):
        raise s.Stop(say("Εντάξει, έμεινε όπως είναι", "All right, it stays as it is"))
    undo(live, n)


def redo(live, n: int) -> None:
    """A job of today once more, as if the person said it now: whatever sends, deletes or pays asks again by itself."""
    if not live.allowed("memory"):
        raise s.Stop(say("Για το ιστορικό άνοιξε τη «Μνήμη» στις άδειες. Μένει σε αυτό το PC", "For the history turn on “Memory” in the permissions. It stays on this PC"))
    some = [x for x in live.keep.get("did", []) if x["day"] == time.strftime("%Y-%m-%d")]
    x = next((x for x in some if x["n"] == n), None) if n else some[-1] if some else None
    if not x:
        raise s.Stop(say(f"Σήμερα δεν έχω κάνει κάτι με τον αριθμό {n}", f"I did nothing with the number {n} today") if n else say("Σήμερα δεν έχω κάνει κάτι ακόμα", "I did nothing yet today"))
    text = x.get("whole") or x["text"]
    if x.get("long") or len(x["text"]) >= 80 and not x.get("whole"):
        raise s.Stop(say("Αυτό ήταν πολύ μεγάλο για να το θυμάμαι ολόκληρο. Πες το ξανά", "That was too long to be kept whole. Say it again"))
    if not live.sure("redo", text, say("Έγινε στις ", "Done at ") + x["at"]):
        raise s.Stop(say("Εντάξει, δεν το ξανάκανα", "All right, I did not do it again"))
    import sys
    kind, rest = sys.modules[type(live).__module__].order(text)
    live.hand.submit(live.do, live.turn, kind, rest, text, time.time(), True)


def undo(live, n: int) -> None:
    job = live.past.pop(n, None)
    if not job:
        raise s.Stop(say(f"Το {n} δεν γυρίζει από εμένα", f"I cannot put {n} back"))
    live.did = job
    for x in live.keep.get("did", []):
        if x["n"] == n:
            x["back"] = True
    live.unwind()
    live.save()
