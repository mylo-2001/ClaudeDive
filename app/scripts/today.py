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
SECRET = re.compile(r"κωδικ|password|\bpin\b|iban|καρτα[σ]? (?:μου|τραπεζ)|αφμ|\d{6,}")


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
    job = live.brain.job if kind == "ask" and live.brain else []
    text = text.split("\n")[0].strip()[:80]
    if (kind in TALK and not job) or kind == "dev" and how.split("|")[0] not in ("free", "tests", "commit", "open") or not live.allowed("memory") or not text or SECRET.search(s.plain(text)):
        return
    day = time.strftime("%Y-%m-%d")
    rows = [x for x in live.keep.get("did", []) if x["day"] == day][-59:]
    n = rows[-1]["n"] + 1 if rows else 1
    live.keep["did"] = [*rows, {"n": n, "day": day, "at": time.strftime("%H:%M"), "text": text}]
    if any(way for _, way in job):
        live.past[n] = job
        for old in list(live.past)[:-20]:
            del live.past[old]
    live.save()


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
