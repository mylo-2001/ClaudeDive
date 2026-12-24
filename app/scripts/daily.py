"""What the person wants to hear at a time: 'κάθε μέρα στις 9 πες μου τα email μου', 'αύριο στις 6 θύμισέ μου το ραντεβού'.
It only tells: a reminder, or the answer to a question. It never sends, buys or changes anything by itself. Works while ClaudeDive is there."""
from __future__ import annotations

import re
import time

import laptop
import screen as s

say = laptop.say
WHEN = r"(?:στισ|στη|στην|at) (?P<h>\d{1,2})(?:(?::|\.| και | )(?P<m>\d{2}|μιση|τεταρτο))?(?: (?P<half>το πρωι|το μεσημερι|το απογευμα|το βραδυ|πμ|μμ|am|pm))?"
DAYS = {"δευτερα": 0, "τριτη": 1, "τεταρτη": 2, "πεμπτη": 3, "παρασκευη": 4, "σαββατο": 5, "κυριακη": 6}


def parse(raw: str) -> tuple[str, str] | None:
    """('add', 'days|HH:MM|what') or ('list', '') or ('drop', number or 'all')."""
    t = re.sub(r"\W+$", "", s.plain(raw))
    if re.search(r"^(?:τι (?:εχω |εχεισ )?προγραμματισ\w+|δειξε(?: μου)? (?:τισ |τα )?(?:καθημεριν\w+|προγραμματισμεν\w+|υπενθυμισεισ)|what is scheduled|show (?:my )?reminders)", t):
        return "list", ""
    if m := re.search(r"^(?:σβησε|ακυρωσε|βγαλε|delete|cancel) (?:την?|το|τισ|τα|ολεσ τισ|ολα τα|the|all)? ?(ολεσ |ολα )?(?:υπενθυμισ\w+|καθημεριν\w+|προγραμματισμεν\w+|reminders?)(?: (\d+))?$", t):
        return "drop", m[2] or "all"
    m = re.match(rf"(?:(?P<d>καθε μερα|καθημερινα|τισ καθημερινεσ|καθε (?:{'|'.join(DAYS)})|αυριο|σημερα|every day|tomorrow|today) )?{WHEN},? (?:να |μου )*(?P<x>.{{3,}})$", t)
    if not m or not m["d"] and not re.match(r"(?:θυμισε|πεσ|remind|tell)", m["x"]) or len(t) > len(raw):
        return None
    h, mm, half = int(m["h"]), {"μιση": 30, "τεταρτο": 15}.get(m["m"] or "", None), m["half"] or ""
    mm = mm if mm is not None else int(m["m"] or 0)
    if h < 12 and re.search(r"απογευμα|βραδυ|μμ|pm|μεσημερι", half) and not (half == "το μεσημερι" and h > 10):
        h += 12
    if h > 23 or mm > 59:
        return None
    d = m["d"] or "today"
    days = "all" if re.search(r"μερα|καθημερινα|every", d) and "τισ" not in d else "work" if "καθημερινεσ" in d else str(DAYS[d.split()[-1]]) if d.split()[-1] in DAYS else \
        time.strftime("%Y-%m-%d", time.localtime(time.time() + (86400 if re.search("αυριο|tomorrow", d) else 0)))
    if re.match(r"\d{4}-", days) and not re.search("αυριο|tomorrow", d) and (h, mm) <= time.localtime()[3:5]:
        days = time.strftime("%Y-%m-%d", time.localtime(time.time() + 86400))
    return "add", f"{days}|{h:02}:{mm:02}|{raw[m.start('x'):].strip(' .!;')}"


def question(what: str) -> bool:
    """Something to look up. Everything else is only said back."""
    import links
    return links.parse(re.sub(r"^(?:θυμισε|πεσ|να)(?: μου)? ", "πεσ μου ", s.plain(what)))


def due(job: dict, now: float) -> bool:
    """Its time came, at most three hours ago, and it was not said yet."""
    n = time.localtime(now)
    day = time.strftime("%Y-%m-%d", n)
    if job.get("last") == day or not (job["days"] == "all" or job["days"] == "work" and n.tm_wday < 5 or job["days"] in (str(n.tm_wday), day)):
        return False
    h, m = map(int, job["at"].split(":"))
    late = n.tm_hour * 60 + n.tm_min - h * 60 - m
    return 0 <= late < 180 and now > job.get("born", 0)


def over(job: dict, now: float) -> bool:
    return bool(re.match(r"\d{4}-", job["days"])) and (job.get("last") == job["days"] or job["days"] < time.strftime("%Y-%m-%d", time.localtime(now)))


def words(job: dict) -> str:
    d = job["days"]
    name = say("κάθε μέρα", "every day") if d == "all" else say("καθημερινές", "weekdays") if d == "work" else (say("κάθε ", "every ") + list(("Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"))[int(d)]) if len(d) == 1 else f"{d[8:]}/{d[5:7]}"
    return f"{name} {job['at']}: {job['what'][:60]}"
