"""/mode: one word for how the person wants to be left: focus, gaming, or their own. What a mode opens is chosen by them.
Everything here happens on this computer, without Claude."""
from __future__ import annotations

import re
import time

import lang
import screen as s

say = lang.say
KNOWN = {"focus": r"focus|συγκεντρωσ\w*|δουλεια\w*|διαβασμα\w*|work|study|fokous", "gaming": r"gam(?:e|ing)|παιχνιδι\w*|γκειμινγκ|paixnidi", "chill": r"chill|χαλαρ\w*|relax|ξεκουραση\w*"}
OFF = re.compile(r"off|τελοσ|κλεισε|κανονικ\w*|normal|τιποτα|stop|none|telos|end")
AWAY = re.compile(r"youtube|reddit|tik ?tok|instagram|facebook|twitter|\bx\.com\b| / x\b|netflix|twitch|9gag|pinterest", re.I)
SAFE = {"open", "song", "playlist", "pause", "resume", "laptop", "sound", "louder", "quieter", "windows", "timer", "web"}
MODE = r"(?:mode|λειτουργια|modo|μοντ|μοουντ)"


def named(t: str) -> str:
    return next((n for n, r in KNOWN.items() if re.fullmatch(r, t)), "")


def parse(raw: str) -> tuple[str, str] | None:
    t = re.sub(r"\s+", " ", s.plain(raw)).strip(" .!;,·?")
    words = "|".join(KNOWN.values())
    if re.fullmatch(rf"(?:claude,? )?(?:βγαινω απο|τελοσ|βγεσ απο|κλεισε|σταματα|stop|end|leave|exit|turn off)(?: (?:το|τη|την|the))?(?: (?:{words}))? ?{MODE}?(?: (?:{words}))?", t) and re.search(rf"\b(?:{words}|{MODE})\b", t) and re.search(rf"\b{MODE}\b|focus", t):
        return "mode", "off"
    if m := re.fullmatch(rf"(?:claude,? )?(?:μπαινω σε|μπεσ σε|βαλε|ξεκινα|ανοιξε|γυρνα σε|ενεργοποιησε|enter|start|go into|turn on|switch to|set)?(?: (?:το|τη|την|the|me to))?(?: ?{MODE})? ?(?P<n>{words})(?: {MODE})?", t):
        if re.search(rf"\b{MODE}\b", t) or re.match(r"(?:claude,? )?(?:μπαινω|μπεσ|enter|go into) ", t) and named(m["n"]) in ("focus", "gaming"):
            return "mode", named(m["n"])
    if m := re.fullmatch(rf"(?:claude,? )?(?:οταν (?:μπαινω|μπω) σε|when i (?:enter|start|go into)) (?P<n>{words})(?: {MODE})?,? (?:να )?(?P<a>.+)", t):
        return "mode", f"{named(m['n'])} + " + (raw.strip()[-len(m["a"]):] if len(s.plain(raw.strip())) == len(raw.strip()) else m["a"])
    return None


def rows(live) -> list[list[str]]:
    now, own = (live.keep.get("mode") or {}).get("name"), live.keep.get("modes", {})
    also = lambda n: (say(" Ανοίγει: ", " Opens: ") + ", ".join(own[n]))[:70] if own.get(n) else ""
    return [["focus", say("Σου θυμίζω αν ξεχαστείς σε YouTube, Reddit κ.ά.", "I remind you when you drift to YouTube, Reddit and so on") + also("focus"), "focus"],
            ["gaming", say("Κρύβομαι και σταματάω ό,τι τρέχει πίσω. Με καλείς με Ctrl+Alt+D", "I hide and stop what runs behind. Ctrl+Alt+D calls me") + also("gaming"), "gaming"],
            ["chill", say("Χωρίς υπενθυμίσεις και προτάσεις", "No reminders and no offers") + also("chill"), "chill"],
            ["off", say("Όλα κανονικά", "Everything as usual") + (say(f" (τώρα: {now})", f" (now: {now})") if now else ""), "off"]]


def do(live, text: str, turn: int) -> None:
    t = s.plain(text).strip()
    name, _, more = (x.strip() for x in (text.partition("+") if "+" in text else text.partition(" ")))
    if OFF.fullmatch(t):
        return leave(live)
    n = named(s.plain(name))
    if not n:
        raise s.Stop(say("Πες focus, gaming, chill ή off", "Say focus, gaming, chill or off"))
    if more:
        jobs = [re.sub(r"^(?:να )?(?:μου )?", "", x.strip()) for x in re.split(r",|\s+και\s+|\s+and\s+", more) if x.strip()][:5]
        out = []
        for j in jobs:
            kind, _ = live.meaning(j)
            if kind not in SAFE:
                j = f"{say('άνοιξε', 'open')} {j}"
                kind, _ = live.meaning(j)
            if kind not in SAFE:
                raise s.Stop(say(f"Το «{j[:30]}» δεν το βάζω σε λειτουργία. Μόνο προγράμματα, μουσική, ήχο και φωτεινότητα", f"I do not put “{j[:30]}” in a mode. Only programs, music, sound and brightness"))
            out.append(j[:80])
        live.keep["modes"] = {**live.keep.get("modes", {}), n: out}
        live.save()
        return live.answer(say(f"Στο {n} θα κάνω: ", f"In {n} I will do: ") + ", ".join(out))
    enter(live, n, turn)


def enter(live, n: str, turn: int) -> None:
    live.keep["mode"] = {"name": n, "at": time.time()}
    live.save()
    for j in live.keep.get("modes", {}).get(n, []):
        if turn != live.turn:
            return
        kind, rest = live.meaning(j)
        if kind in SAFE:
            try:
                live.act(kind, rest)
            except s.Stop as e:
                live.show(str(e)[:34], "stop")
            time.sleep(.6)
    __import__("home").moment(live, n)
    if n == "gaming":
        if live.sight:
            live.sight.off = True
        live.answer(say("Καλό παιχνίδι! Κρύβομαι σε λίγο. Με Ctrl+Alt+D γυρίζω", "Have a good game! I hide in a moment. Ctrl+Alt+D brings me back"), hold=5)
        live.leaving = (time.time() + 5, turn)
        live.drop.hush = time.time() + 12 * 3600
    elif n == "focus":
        live.answer(say("Focus. Αν ξεχαστείς κάπου, θα σου το θυμίσω. Τις ειδοποιήσεις των Windows τις κλείνεις με Win+N, στο καμπανάκι",
                        "Focus. If you drift away, I remind you. Windows' own notifications are turned off with Win+N, at the bell"), hold=9)
    else:
        live.show(say("Εντάξει, ησυχία", "All right, quiet"), "done")


def leave(live) -> None:
    was = (live.keep.pop("mode", None) or {}).get("name")
    live.drop.hush = 0.0
    live.save()
    live.show(say("Πάλι κανονικά", "Back to normal") if was else say("Δεν ήσουν σε λειτουργία", "No mode was on"), "done")


def now(live) -> str:
    m = live.keep.get("mode") or {}
    return m.get("name", "") if time.time() - m.get("at", 0) < 12 * 3600 else ""


class Drift:
    """In focus: the same distraction in front for twenty seconds, one reminder, then five minutes of peace."""

    def __init__(self):
        self.since, self.told = 0.0, 0.0

    def look(self, live, h: int, title: str, t: float) -> str:
        if now(live) != "focus" or not h or s.exe(h) not in s.BROWSERS or not (m := AWAY.search(title)):
            self.since = 0.0
            return ""
        self.since = self.since or t
        if t - self.since > 20 and t - self.told > 300:
            self.told = t
            return say(f"Είσαι σε focus και ξεχάστηκες στο {m[0].strip(' /')}. Γυρνάμε;", f"You are in focus and drifted to {m[0].strip(' /')}. Shall we go back?")
        return ""
