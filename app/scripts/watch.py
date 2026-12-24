"""The video that plays in the browser: stop, go on, jump, speed. Talks to the player through Windows, so no click and no focus is needed."""
from __future__ import annotations

import ctypes
import re
import subprocess
import time
from ctypes import wintypes as w
from pathlib import Path

import lang
import screen as s
import spot

say = lang.say
GREEK = s.Companion.GREEK
THING = rf"(?:(?:το|τη|την|στο|στη|στην|the)? ?\b(?:{spot.SITE})\b)"
NUM = {"ενα": 1, "μια": 1, "δυο": 2, "δυ": 2, "τρια": 3, "τεσσερα": 4, "πεντε": 5, "δεκα": 10, "δεκαπεντε": 15, "εικοσι": 20, "τριαντα": 30, "σαραντα": 40, "πενηντα": 50, "εξηντα": 60}
ON = r"προχωρ\w*|προχορ\w*|πηγαινε|πανε|παμε|βαλ\w*|γυρν\w*|γυρισ\w*|πηδα|skip|jump|go|forward|rewind"


def seconds(t: str) -> float | None:
    t = re.sub(r"\b(" + "|".join(NUM) + r")\b", lambda m: str(NUM[m[1]]), t)
    if m := re.search(r"\b(\d+):(\d\d)(?::(\d\d))?\b", t):
        return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m[3] else int(m[1]) * 60 + int(m[2])
    total, found = 0.0, False
    for n, unit in re.findall(r"(\d+(?:[.,]\d+)?|μισο|half a)(?:ο|st|nd|th)? ?(δευτ\w*|sec\w*|λεπτ\w*|min\w*|ωρ\w*|hour\w*)", t):
        total += (0.5 if n in ("μισο", "half a") else float(n.replace(",", "."))) * (1 if unit[0] in "δs" else 60 if unit[0] in "λm" else 3600)
        found = True
    return total if found else None


def parse(t: str) -> str | None:
    """'pause', 'resume', 'seek 30', 'to 150', 'speed 1.5', 'speed +', 'speed -' or 'what'."""
    t = " ".join(re.sub(r"[!;?·]|[.,](?=\s|$)", " ", t).replace("'", " ").split())
    if len(t.split()) > 12:
        return None
    if m := re.match(rf"(?:(σταματα|σταματησε|παυση|παγωσε|stop|pause)|(συνεχισε|ξεκινα|ξαναβαλε|resume|continue)) {THING}$", t):
        return ("pause" if m[1] else "resume") + (" netflix" if re.search(r"netflix|σειρα|ταινια|επεισοδι|series|movie|film|episode", t) else " youtube" if "youtube" in t else "")
    if re.search(r"(?:πληρησ?|ολη|ολοκληρη|μεγαλη|full) ?(?:η |την )?(?:οθονη|screen)", t) and not re.sub(rf"(?:πληρησ?|ολη|ολοκληρη|μεγαλη|full|οθονη|screen|{THING}|καν\w*|βαλ\w*|βγ\w*|κλεισ\w*|ανοιξ\w*|γυρν\w*|σταματα|θελω|να|γινει|ειναι|το|τη|την|η|σε|στη|στην|απο|με|μου|exit|leave|make|it|the|go|to|put|in|a|οχι|μικρη?)(?=\s|$)", "", t).strip():
        return "small" if re.search(r"βγεσ|βγαλ|κλεισ|οχι|σταματα|μικρ|exit|leave", t) else "full"
    if re.search(r"εισαγωγη|\bintro\b|\brecap\b|τιτλουσ αρχησ", t) and re.search(r"παραλ|προσπερ|περασ|πηδ|πατ|skip|βγαλ", t) or re.fullmatch(r"(?:πατ\w* |κανε )?(?:το )?(?:skip|σκιπ|παραλειψη)(?: it)?", t):
        return "skip"
    if re.search(r"διαφημισ|\bads?\b", t) and re.search(r"παραλ|προσπερ|περασ|πηδ|skip|βγαλ", t):
        return "ad"
    if re.search(r"(?:επομενο|next|αλλο|προηγουμενο|previous) (?:επεισοδιο|episode|βιντεο|video)", t):
        return "before" if re.search(r"προηγ|prev", t) else "next"
    if re.search(r"υποτιτλ|subtitle", t):
        return "ask"  # a menu: needs eyes
    if re.search(r"χρονομετρ|ξυπνητηρ|υπενθυμ|timer|alarm|remind", t):
        return None
    t = re.sub(r"\b(" + "|".join(NUM) + r")\b", lambda m: str(NUM[m[1]]), t)
    about, n = re.search(THING, t), seconds(t)
    if re.search(r"ταχυτητα|speed", t) and not re.search(r"ποντικ|mouse|internet|ιντερνετ", t) or about and re.search(r"γρηγορ|\bαργ[αο]\b|faster|slower", t):
        if re.search(r"κανονικ|normal", t):
            return "speed 1"
        if m := re.search(r"\b([0-2](?:[.,]\d+)?)(?:x|χ)?\b", t):
            return "speed " + m[1].replace(",", ".")
        if re.search(r"διπλασι|double", t):
            return "speed 2"
        if re.search(r"γρηγορ|ανεβασ|αυξησ|μεγαλ|faster|up", t):
            return "speed +"
        if re.search(r"αργ|κατεβασ|μειωσ|χαμηλ|slower|down", t):
            return "speed -"
        return None
    if re.match(r"(?:ποιο|τι) (?:βιντεο|video|ταινια) (?:παιζει|ειναι)|τι (?:παιζει|βλεπω)(?: τωρα)?(?: στο \w+)?$|what(?: is|s) playing", t):
        return "what"
    if not re.match(rf"(?:{ON})\b", t) and not re.match(r"(?:\S+ ){1,2}(?:δευτερολεπτα|λεπτα?|seconds|minutes?) (?:μπροστα|πισω|forward|back)", t):
        return None
    if re.search(r"απο την αρχη|στην αρχη|the (?:start|beginning)", t) and about:
        return "to 0"
    back = re.search(r"πισω|γυρν|γυρισ|back|rewind", t)
    if n is not None:
        if re.search(r"\bστο\b (?:\d|λεπτο|δευτ)|\d+ο λεπτο|\bto\b", t) and not re.search(r"μπροστα|πισω", t):
            return f"to {n:g}"
        return f"seek {-n if back else n:g}"
    if about and (back or re.match(r"προχω|προχο|skip|forward|παμε|πηγαινε", t)):
        return f"seek {'-' if back else ''}{30 if re.search('πολυ', t) else 10}"
    return None


ALL = "chrome|edge|firefox|brave|opera|netflix"
last = ""  # the player that played or was stopped last: "go on" means this one


def player(what: str, by: float = 0, who: str = ALL) -> list[list[str]]:
    global last
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("player.ps1")), "-Do", what, "-Who", who, "-By", f"{by:g}"],
                       capture_output=True, timeout=12, creationflags=0x08000000)
    out = [x.split("|") for x in r.stdout.decode("utf-8", "replace").splitlines() if "|" in x]
    last = next((p[0] for p in out if p[1] == "Playing" or what == "pause"), last)
    return out


def page() -> int:
    """The window with the video: the one that plays, else the one in front of the others."""
    for p in player("list"):
        if p[1] == "Playing" and (h := next((h for h in s.windows() if s.exe(h) in spot.BROWSERS and ("netflix" if "netflix" in p[0].lower() else "youtube") in s.plain(s.title(h))), 0)):
            return h
    return next((h for h in s.windows() if s.exe(h) in spot.BROWSERS and not s.u.IsIconic(ctypes.c_void_p(h)) and re.search("youtube|netflix|tiktok|facebook|instagram", s.plain(s.title(h)))), 0)


def full(h: int) -> bool:
    """Does the window cover its whole monitor, the taskbar too?"""
    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]
    i, r = Info(size=ctypes.sizeof(Info)), w.RECT()
    s.u.MonitorFromWindow.restype = ctypes.c_void_p
    s.u.GetMonitorInfoW(ctypes.c_void_p(s.u.MonitorFromWindow(ctypes.c_void_p(h), 2)), ctypes.byref(i))
    s.u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(r))
    return not s.u.IsZoomed(ctypes.c_void_p(h)) and (r.left, r.top, r.right, r.bottom) == (i.all.left, i.all.top, i.all.right, i.all.bottom)


def big(h: int, run, on: bool = True) -> bool:
    """Full screen on or off with the player's own key; True when it is so at the end."""
    for _ in range(2):
        if full(h) == on:
            return True
        run(h, [{"keys": "f"}])
        end = time.time() + 2.5
        while time.time() < end and full(h) != on:
            time.sleep(.1)
    return full(h) == on


def started(seconds: float = 14) -> int:
    """Waits until Netflix really plays and gives its window."""
    end = time.time() + seconds
    while time.time() < end:
        if any(p[1] == "Playing" and "netflix" in p[0].lower() for p in player("list")):
            return page()
    return 0


def do(order: str, run) -> tuple[str, str]:
    """(what to show, the order that puts it back). `run(window, steps)` presses keys through the usual checks."""
    what, _, arg = order.partition(" ")
    if what in ("pause", "resume"):
        there = player("list")
        who = next((re.escape(p[0]) for p in there if arg == "netflix" and "netflix" in p[0].lower() or arg == "youtube" and "netflix" not in p[0].lower() and not p[1] == ("Paused" if what == "pause" else "Playing")), "")
        if not who and what == "resume" and any(p[0] == last for p in there):
            who = re.escape(last)
        done = player("pause" if what == "pause" else "play", who=who or ALL)
        return (say("Σταμάτησε", "Paused") if what == "pause" else say("Συνεχίζει", "Playing")) if done else say("Δεν παίζει κάποιο βίντεο", "No video is playing"), f"{'resume' if what == 'pause' else 'pause'} {arg}".strip()
    if what in ("full", "small"):
        h = page()
        if not h:
            return "", ""
        if not big(h, run, what == "full"):
            raise s.Stop(say("Δεν άλλαξε η πλήρης οθόνη", "Full screen did not change"))
        return say("Πλήρης οθόνη", "Full screen") if what == "full" else say("Κανονικό παράθυρο", "Normal window"), "small" if what == "full" else "full"
    if what == "skip":
        h = page()
        if not h or "netflix" not in s.plain(s.title(h)):
            return "", ""
        at = lambda: next((int(p[2]) for p in player("list") if "netflix" in p[0].lower()), 0)
        was, t0 = at(), time.time()
        run(h, [{"keys": "s"}])  # Netflix's own key for "Skip intro"
        time.sleep(1.2)
        if at() - was - (time.time() - t0) < 4:
            raise s.Stop(say("Δεν έχει παράλειψη αυτή τη στιγμή", "There is nothing to skip right now"))
        return say("Το παρέλειψα", "Skipped"), ""
    if what == "next" and (h := page()) and "youtube" in s.plain(s.title(h)):
        run(h, [{"keys": "shift+n"}])
        return say("Επόμενο βίντεο", "Next video"), ""
    if what in ("seek", "to"):
        done = player(what, float(arg))
        if not done or done[0][2] != "True":
            raise s.Stop(say("Αυτό το βίντεο δεν με αφήνει να το προχωρήσω", "This video does not let me jump"))
        at = int(done[0][3])
        return f"{at // 60}:{at % 60:02d}", f"seek {-float(arg):g}" if what == "seek" else ""
    if what == "speed":
        h = page()
        if not h or "youtube" not in s.plain(s.title(h)):
            raise s.Stop(say("Την ταχύτητα την αλλάζω μόνο στο YouTube", "I change the speed only on YouTube"))
        if arg in "+-":
            run(h, [{"keys": "shift+period" if arg == "+" else "shift+comma"}] * 2)
            return say("Πιο γρήγορα", "Faster") if arg == "+" else say("Πιο αργά", "Slower"), "speed -" if arg == "+" else "speed +"
        n = max(1, min(8, round(float(arg) * 4)))
        run(h, [{"keys": "shift+comma"}] * 7 + [{"keys": "shift+period"}] * (n - 1))  # down to 0.25, then up a quarter at a time
        return f"{n / 4:g}x", "speed 1"
    return "", ""


if __name__ == "__main__":
    for q in ("σταμάτα το βίντεο", "συνέχισε την ταινία", "προχώρα το βίντεο 30 δευτερόλεπτα", "προχώρησέ το ένα λεπτό", "πήγαινε 10 δευτερόλεπτα πίσω", "πήγαινε στο 2:30", "πήγαινε στο πέντε λεπτά",
              "προχώρα το βίντεο", "γύρνα το βίντεο πίσω", "βάλε το βίντεο από την αρχή", "βάλε ταχύτητα 1.5", "βάλε την ταχύτητα στο 2", "κάνε το βίντεο πιο γρήγορο", "παίξε το βίντεο πιο αργά", "κανονική ταχύτητα",
              "τι παίζει", "πήγαινε στο Gmail", "βάλε χρονόμετρο 5 λεπτά", "βάλε το βίντεο δίπλα", "πήγαινε πίσω", "βάλε ξυπνητήρι σε 10 λεπτά", "άνοιξε το YouTube", "προχώρα", "κάν' το πλήρη οθόνη", "βγες από την πλήρη οθόνη", "πάτα παράλειψη εισαγωγής", "skip intro", "πάτα skip", "βάλε το επόμενο επεισόδιο", "επόμενο τραγούδι", "βάλε ελληνικούς υπότιτλους", "παράλειψε τη διαφήμιση", "άλλαξε οθόνη"):
        print(f"{str(parse(s.plain(q))):12}", q)
