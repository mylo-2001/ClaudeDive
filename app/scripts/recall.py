"""What was on the screen a while ago, and what happened while the person was away. Both live only in the memory of this computer: nothing is written to the disk,
and it is gone when ClaudeDive ends.

The memory of the screen has a switch of its own in the permissions, off at first. It keeps the titles and the visible words of windows for two hours, never a picture.
Windows of password managers, mail, chat, banks, sign-ins and private browsing are left out, and so are lines that look like a password or a card."""
from __future__ import annotations

import ctypes
import re
import threading
import time
from collections import deque

import lang
import modes
import once
import screen as s

say = lang.say
HOURS, MOST, REST = 2 * 3600, 500, 8 * 60
HIDE = re.compile(r"(?i)passw|κωδικ[οό]ς? (?:πρ|χρ|ασφ|pin)|\bpin\b|\bcvv\b|\bcvc\b|\bοtp\b|secret|api[ _-]?key|token|\biban\b")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
KEYS = re.compile(r"\b(?:sk|pk|ghp|gho|xox[a-z]|AKIA|AIza)[-_A-Za-z0-9]{12,}|\beyJ[\w-]{20,}")


def clean(rows) -> str:
    out = []
    for x in rows:
        x = " ".join("".join(c for c in str(x) if c.isprintable()).split())[:240]
        if len(x) > 2 and not HIDE.search(x) and not CARD.search(x) and not KEYS.search(x) and x not in out:
            out.append(x)
    return " · ".join(out)[:2500]


def address(h: int) -> str:
    """What stands in the address line of a browser, without what comes after the question mark."""
    import direct
    try:
        c = next((c for c in s.controls(h) if c["type"] == "Edit" and re.search(r"address|διευθυνσ|adress|direcc|indirizzo|endere", s.plain(c["name"]))), None)
        t = str(direct.each(h, direct.same(h, c), lambda e, k: direct.read(e, "Edit")) or "").strip() if c else ""
    except (s.Stop, OSError):
        return ""
    t = t if "://" in t else "https://" + t
    m = re.fullmatch(r"(https?://(?:[\w-]+\.)+[a-z]{2,}(?::\d+)?(?:/[^\s?#]*)?)(\?v=[\w-]{6,20})?.*", t, re.I)  # the number of a video is needed to find it again
    return m[1] + (m[2] or "") if m else ""


class Watch(threading.Thread):
    """One quiet thread for both, and for the reminder in focus."""

    def __init__(self, live):
        super().__init__(daemon=True)
        self.live, self.off, self.rows, self.drift = live, False, deque(maxlen=MOST), modes.Drift()
        self.gone, self.before, self.new, self.report, self.last = 0.0, set(), {}, None, (0, "", 0.0)

    def run(self) -> None:
        while not self.off:
            try:
                self.look(time.time())
            except (s.Stop, OSError, ValueError, RuntimeError):
                pass  # a window went away while it was read
            time.sleep(3)

    @staticmethod
    def still() -> float:
        return ((s.k.GetTickCount() - s.Hands.last_input()) & 0xFFFFFFFF) / 1000

    def look(self, t: float) -> None:
        import sight
        h, calm = s.u.GetForegroundWindow() or 0, self.still()
        title = s.title(h) if h else ""
        if words := self.drift.look(self.live, h, title, t):
            self.live.nudge(words)
        self.away(t, calm)
        while self.rows and t - self.rows[0]["at"] > HOURS:
            self.rows.popleft()
        if not self.live.keep.get("agreed", {}).get("recall"):
            return self.rows.clear()
        if modes.now(self.live) == "gaming" or calm > 120 or not h or s.exe(h) in ("python", "pythonw", "explorer", "lockapp", "searchhost") or sight.private(h, self.live.allowed("code")) \
                or s.exe(h) in s.BROWSERS and not self.live.allowed("browsers"):
            return None
        if (h, title) == self.last[:2] and t - self.last[2] < 30:
            return None
        self.last = (h, title, t)
        cs = [c for c in s.controls(h)[:500] if not c["password"] and c["name"] and c["type"] in ("Text", "Document", "Hyperlink", "ListItem", "DataItem", "TabItem", "Header", "Edit", "Custom", "Group")]
        text = clean(c["name"] for c in cs)
        if self.rows and self.rows[-1]["title"] == title and self.rows[-1]["app"] == s.exe(h):
            old = self.rows[-1]
            old["to"], old["text"] = t, clean([*old["text"].split(" · "), *text.split(" · ")])
            return None
        self.rows.append({"at": t, "to": t, "app": s.exe(h), "title": clean([title]), "text": text, "url": address(h) if s.exe(h) in s.BROWSERS else ""})

    # --- while nobody was here
    def windows(self) -> dict[int, str]:
        import sight
        return {h: (s.title(h)[:90] if not sight.private(h, True) else "") for h in s.windows() if s.title(h) and s.exe(h) not in ("python", "pythonw", "lockapp", "searchhost", "textinputhost")}

    @staticmethod
    def files(since: float) -> list[str]:
        import files
        out = []
        for d in (files.place("downloads"), (files.place("documents") or once.Path.home()) / "ClaudeDive" / "Routines"):
            if d and d.is_dir():
                out += [f.name for f in d.iterdir() if f.is_file() and f.stat().st_mtime > since and f.suffix.lower() not in (".crdownload", ".part", ".tmp", ".ini")]
        return out[:12]

    def away(self, t: float, calm: float) -> None:
        if not self.gone and calm > REST:
            self.gone, self.before, self.new = t - calm, self.windows(), {}
        elif self.gone and calm > 5:
            for h, title in self.windows().items():
                if h not in self.before or title != self.before[h] and re.search(r"error|σφαλμα|failed|απετυχ|complete|finished|ολοκληρ|done|100 ?%", s.plain(title)):
                    self.new.setdefault(h, (t, title, s.exe(h)))
        elif self.gone:
            self.report = {"from": self.gone, "to": t, "windows": list(self.new.values()), "files": self.files(self.gone)}
            self.gone = 0.0


AGO = re.compile(r"πριν (?:απο )?(?:(?P<h>μια|1|δυο|2)? ?ωρ\w+|(?P<half>μιση) ωρα|(?P<m>\d{1,3}|πεντε|δεκα|εικοσι|λιγο|λιγα)(?: λεπτα)?)|(?:(?P<e>\d{1,3}|an?|half an|two) (?P<u>minutes?|hours?) ago)")
SAW = r"(?:εβλεπα|ειδα|διαβαζα|διαβασα|ειχα ανοιχτ\w+|κοιταζα|κοιτουσα|i saw|i was (?:reading|looking at|watching)|i had open|i read|evlepa|eida)"
RULE = re.compile(rf"(?:claude,? )?(?:(?:ποι\w+|τι) (?:ηταν|ειναι)|βρεσ|βρεσ μου|βρισκεισ|ανοιξε|ξαναανοιξε|δειξε|which|what was|find|open|show)(?: (?:μου|me))? .*{SAW}.*")
LOST = re.compile(r"(?:claude,? )?(?:τι (?:εχασα|εγινε οσο ελειπα|εγινε οσο ημουν εξω|εγινε οταν ελειπα|νεα οσο ελειπα)|what did i miss|what happened while i was (?:away|gone|out)|ti exasa)")


def parse(raw: str) -> tuple[str, str] | None:
    t = re.sub(r"\s+", " ", s.plain(raw)).strip(" .!;,·?")
    if LOST.fullmatch(t):
        return "missed", ""
    if RULE.fullmatch(t) and re.search(r"πριν|νωριτερα|προηγουμενωσ|σημερα|πρωτυτερα|εκειν|ago|earlier|before|today|that", t) and not re.search(r"χθεσ|yesterday|mail|μηνυμα", t):
        return "recall", raw
    return None


def missed(live, turn: int) -> None:
    r = live.watch.report if live.watch else None
    if not r or time.time() - r["to"] > 3 * 3600:
        raise s.Stop(say("Δεν έλειψες πάνω από 8 λεπτά, όσο τρέχω", "You were not away for more than 8 minutes while I was running"))
    clock = lambda t: time.strftime("%H:%M", time.localtime(t))
    out = [say(f"Έλειψες {clock(r['from'])} με {clock(r['to'])}", f"You were away from {clock(r['from'])} to {clock(r['to'])}")]
    bad = [f"• {clock(a)} {t or e}" for a, t, e in r["windows"]]
    out += [say("Εμφανίστηκαν:", "These appeared:"), *bad[:6]] if bad else [say("Κανένα νέο παράθυρο ή σφάλμα", "No new window or error")]
    if r["files"]:
        out += [say("Νέα αρχεία:", "New files:"), *(f"• {n[:48]}" for n in r["files"][:6])]
    if live.allowed("links"):
        live.answer("\n".join(out), hold=20)
        got = live.linked(f"Look only at mail that arrived after {time.strftime('%Y-%m-%d %H:%M', time.localtime(r['from']))}. In {lang.NAME}, plain short lines: how many, then at most four that a person wrote or that matter: sender and subject. "
                          "No newsletters. Only read: send, change and mark nothing. When no mail is connected answer in three words.")
        out += [say("Mail:", "Mail:"), got]
    live.stay = time.time() + 30
    live.answer("\n".join(out), hold=30)


def find(live, text: str, turn: int) -> None:
    if not live.keep.get("agreed", {}).get("recall"):
        live.permit()
        raise s.Stop(say("Άνοιξε το «Μνήμη οθόνης» στις άδειες. Θυμάμαι από εκείνη την ώρα και μετά", "Turn on “Memory of the screen” in the permissions. I remember from then on"))
    t, now = s.plain(text), time.time()
    rows = [x for x in (live.watch.rows if live.watch else ()) if x["title"]]
    want = 0.0
    if m := AGO.search(t):
        n = {"πεντε": 5, "δεκα": 10, "εικοσι": 20, "λιγο": 8, "λιγα": 8}.get(m["m"] or "", int(m["m"]) if (m["m"] or "").isdigit() else 0)
        want = 30 if m["half"] else n if n else (120 if m["h"] in ("δυο", "2") else 60) if not m["e"] else (30 if m["e"] == "half an" else 2 if m["e"] == "two" else int(m["e"]) if m["e"].isdigit() else 1) * (60 if "hour" in m["u"] and m["e"] != "half an" else 1)
    words = {w for w in re.findall(r"\w{4,}", t) if not re.match(r"ποιο|ηταν|εκειν|αρθρο|σελιδα|εβλεπα|ειδα|πριν|ωρα|λεπτα|βρεσ|ανοιξε|νωριτερα|that|what|earlier|page|minutes", w)}

    def score(x) -> float:
        body = s.plain(x["title"] + " " + x["url"] + " " + x["text"])
        return sum(3 if w[:6] in s.plain(x["title"]) else 1 for w in words if w[:6] in body) - (min(abs(now - want * 60 - x["at"]), abs(now - want * 60 - x["to"])) / 600 if want else (now - x["to"]) / 7200)
    best = sorted(rows, key=score, reverse=True)[:14]
    if not best:
        raise s.Stop(say("Δεν θυμάμαι κάτι ακόμα", "I remember nothing yet"))
    live.show(say("Θυμάμαι…", "Remembering…"), "work")
    ago = lambda x: round((now - x["to"]) / 60)
    got = once.found(once.ask(f'A person asks for something they saw on their screen earlier. You get what was there. Answer with ONE JSON object and nothing else: {{"n": number of the entry or -1, "say": "the answer in {lang.NAME}, at most 35 words"}}. '
                              "Only from the entries; -1 when none fits. Say what it was; opening it is done by the program, so never speak about that.", "\n\n".join(f"[{i}] {ago(x)} minutes ago, {x['app']}: {x['title']} {x['url']}\n{x['text'][:900]}" for i, x in enumerate(best)) + f"\n\nThe person asks: {text}", lambda: turn == live.turn))
    n = got.get("n")
    if not isinstance(n, int) or not 0 <= n < len(best):
        raise s.Stop(say("Δεν το βρίσκω σε όσα θυμάμαι από τις τελευταίες δύο ώρες", "I do not find it in what I remember of the last two hours"))
    x = best[n]
    live.answer(f"{str(got.get('say') or x['title'])[:300]}\n{x['title'][:80]} · {say(f'πριν {ago(x)} λεπτά', f'{ago(x)} minutes ago')}" + (f"\n{x['url'][:90]}" if x["url"] else ""), hold=18)
    if x["url"] and live.allowed("browsers") and re.search(r"\b(?:ξανα)?ανοιξε|\bopen\b", t):  # an address that was on the screen, not one that Claude wrote
        live.act("web", x["url"])
