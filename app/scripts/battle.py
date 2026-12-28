"""/battle: a small water duel for two. Against the robot, two at one keyboard, or a friend in the same Wi-Fi who has ClaudeDive too.
The game has a window of its own: a page of ours in Chrome or Edge, without internet and without the accounts of the person.
A friend sees a name, a level and a fighter made of numbers, and sends only which keys are down. Nobody is seen in the network
until the person opens that part, and nobody can ask while the window is closed unless the switch there is on."""
from __future__ import annotations

import json
import os
import queue
import random
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

import battle_crown
import battle_rules as r
import lang

say = lang.say
SAVE = Path.home() / ".claude/skills-data/battle.json"
# From which level each part can be worn
NEED = {"body": [1, 1, 1, 2, 4, 6, 9, 12], "color": [1, 1, 1, 1, 2, 3, 4, 5, 6, 8, 10, 14], "eyes": [1, 1, 1, 2, 3, 5, 7, 8], "hat": [1, 1, 2, 3, 4, 5, 6, 8, 10, 13],
        "weapon": [1, 1, 1, 2, 4, 6, 8, 11], "aura": [1, 2, 3, 4, 6, 8, 10, 13], "move": [1, 1, 2, 4, 6, 9, 12]}
ROBOTS = ("Foam", "Nami", "Pearl", "Kelpie", "Barnacle", "Splash", "Marlin", "Coralie")


def name_of(x) -> str:
    x = re.sub(r"\s+", " ", re.sub(r"[^\w -]", "", str(x or ""))).strip()[:16].strip()
    return x if any(c.isalpha() for c in x) else say("Παίκτης", "Player")[:16]


def fits(parts, level: int, king: bool) -> dict:
    parts = parts if isinstance(parts, dict) else {}
    return {p: v if type(v := parts.get(p)) is int and (v == 31 and king or 0 <= v < len(NEED[p]) and NEED[p][v] <= level) else 31 if king and p not in parts else 0 for p in r.PARTS}


def load(king: bool = False) -> dict:
    try:
        x = json.loads(SAVE.read_text(encoding="utf-8"))
        x = x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        x = {}
    if "name" not in x:
        try:
            x["name"] = json.loads((SAVE.parent / "copilot.json").read_text(encoding="utf-8")).get("name")
        except (OSError, ValueError, AttributeError):
            pass
    xp = x.get("xp") if type(x.get("xp")) is int and 0 <= x["xp"] < 10 ** 7 else 0
    return {"name": name_of(x.get("name")), "xp": xp, "parts": fits(x.get("parts"), r.level(xp)[0], king), "day": str(x.get("day") or ""), "open": x.get("open") is True,
            "id": x["id"] if re.fullmatch(r"[0-9a-f]{64}", str(x.get("id"))) else secrets.token_hex(32), "friends": friends_of(x.get("friends"))}


def friends_of(x) -> dict:
    """{who: {name, won, lost, day}}: only in this file, never sent."""
    good = {}
    for k, f in (x.items() if isinstance(x, dict) else ()):
        if re.fullmatch(r"[0-9a-f]{32}", str(k)) and isinstance(f, dict) and all(type(f.get(n)) is int and 0 <= f[n] < 10 ** 6 for n in ("won", "lost")):
            good[k] = {"name": name_of(f.get("name")), "won": f["won"], "lost": f["lost"], "day": str(f.get("day") or "")[:10]}
    return good


def scores(friends: dict) -> list:
    """The last friends first."""
    return [[f["name"], f["won"], f["lost"]] for f in sorted(friends.values(), key=lambda f: f["day"], reverse=True)]


def store(x: dict) -> None:
    SAVE.parent.mkdir(parents=True, exist_ok=True)
    new = SAVE.with_suffix(".new")
    new.write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    new.chmod(0o600)  # the secret between two friends is in it
    os.replace(new, SAVE)


def texts() -> dict:
    return {
        "bot": say("Εναντίον ρομπότ", "Against the robot"), "bot2": say("Προπόνηση, σε τρεις δυσκολίες", "Training, three strengths"), "duo": say("Δύο στο ίδιο πληκτρολόγιο", "Two at one keyboard"), "duo2": say("Εσύ και όποιος κάθεται δίπλα", "You and whoever sits next to you"),
        "wifi": say("Φίλος στο ίδιο Wi-Fi", "A friend in the same Wi-Fi"), "wifi2": say("Ο καθένας στον υπολογιστή του", "Each at their own computer"), "mine": say("Ο παίκτης μου", "My fighter"), "mine2": say("Σώμα, χρώματα, όπλο, ειδική κίνηση", "Body, colours, weapon, special move"),
        "easy": say("Εύκολο", "Easy"), "medium": say("Μέτριο", "Medium"), "hard": say("Δύσκολο", "Hard"), "dice": say("Τυχαία", "Surprise me"), "done": say("Έτοιμος", "Done"), "back": say("Πίσω", "Back"),
        "open": say("Να μπορούν να με προκαλούν και με κλειστό παράθυρο, όσο τρέχει το ClaudeDive", "Let friends challenge me while this window is closed and ClaudeDive runs"),
        "code": say("Βλέπετε τον ίδιο αριθμό;", "Do you both see this number?"), "codep": say("Διάβασέ τον στον φίλο σου. Έτσι ξέρεις ότι παίζεις με εκείνον.", "Read it to your friend. That way you know it is really them."), "same": say("Ναι, ο ίδιος", "Yes, the same"), "other": say("Όχι", "No"),
        "waiting": say("Περιμένω και τον φίλο σου…", "Waiting for your friend too…"), "menu": say("Μενού", "Menu"), "pause": say("Διάλειμμα", "Pause"), "goon": say("Συνέχεια", "Go on"), "quit": say("Τέλος αγώνα", "End the match"),
        "keys1": say("A D κίνηση · W άλμα · Shift ορμή και άμυνα · F χτύπημα · K ειδική · M ήχος", "A D move · W jump · Shift dash and block · F hit · K special · M sound"), "keys2": say("← → κίνηση · ↑ άλμα · ↓ ορμή · . χτύπημα · / ειδική", "← → move · ↑ jump · ↓ dash · . hit · / special"),
        "name": say("Το όνομά σου", "Your name"), "level": say("Επίπεδο", "Level"), "round": say("Γύρος", "Round"), "last": say("Τελευταίος γύρος", "Final round"), "fight": say("Μάχη!", "Fight!"), "won": say("Νίκη!", "Victory!"), "lost": say("Παραλίγο!", "So close!"), "wait": say("Περίμενε…", "Hold on…"),
        "special": say("{0}: ειδική κίνηση", "{0}: special move"), "block": say("Άμυνα", "Block"), "look": say("Ψάχνω… Ο φίλος σου ανοίγει κι αυτός το /battle και πατάει το ίδιο. Αν ρωτήσουν τα Windows, επίτρεψέ το για ιδιωτικά δίκτυα.", "Looking… Your friend opens /battle too and chooses the same. If Windows asks, allow it for private networks."),
        "found": say("Διάλεξε ποιον προκαλείς", "Choose who to challenge"), "accept": say("Σε προκαλεί! Πάτα για να δεχτείς", "Challenges you! Press to accept"), "asked": say("Περιμένω απάντηση…", "Waiting for an answer…"), "challenge": say("προκάλεσέ τον", "challenge"),
        "invited": say("Πρόκληση από: {0}", "Challenge from: {0}"), "refused": say("Αυτή τη φορά όχι", "Not this time"), "gain": say("+{0} πόντοι · επίπεδο {1}", "+{0} points · level {1}"), "nogain": say("Φιλικός αγώνας, χωρίς πόντους", "A friendly match, no points"), "gifts": say("Ξεκλείδωσες:", "You unlocked:"),
        "again": say("Ρεβάνς", "Rematch"), "friends": say("Ζήτα ρεβάνς", "Ask for a rematch"), "wants": say("Ο φίλος σου θέλει ρεβάνς!", "Your friend wants a rematch!"), "yes": say("Πάμε ξανά!", "Let’s go again!"), "left": say("Ο φίλος σου έφυγε", "Your friend has left"),
        "record": say("Μεταξύ σας: {0} – {1}", "Between you: {0} – {1}"), "first": say("Πρώτη σας μάχη", "Your first match"), "scores": say("Σκορ με φίλους", "Scores with friends"), "gone": say("Χάθηκε η σύνδεση με τον φίλο σου", "The connection to your friend is gone"), "locked": say("Ξεκλειδώνει στο επίπεδο {0}", "Unlocks at level {0}"), "badname": say("Το όνομα θέλει 1 έως 16 γράμματα ή αριθμούς", "The name needs 1 to 16 letters or digits"),
        "only": say("Μόνο εσύ", "Only you"), "mute": say("Χωρίς ήχο", "Sound off"), "loud": say("Με ήχο", "Sound on"), "p_body": say("Σώμα", "Body"), "p_color": say("Χρώμα", "Colour"), "p_eyes": say("Μάτια", "Eyes"), "p_hat": say("Καπέλο", "Hat"), "p_weapon": say("Όπλο", "Weapon"), "p_aura": say("Αύρα", "Aura"), "p_move": say("Ειδική", "Special")}


def plain(s) -> list:
    return [s.tick, s.winner, list(s.wins), [list(d) for d in s.drops], [[p.x, p.facing, p.y, p.vy, p.dash, p.cooldown, p.recovery, p.charge, p.drops, p.score] for p in s.players]]


class Game:
    """Everything of one window, in one thread. show(x) sends to the page; hear(x) is what the page or the network said."""

    def __init__(self, show, king=None, seed=None):
        self.show, self.sign = show, king
        self.me, self.q = load(bool(king)), queue.SimpleQueue()
        self.lobby = self.match = self.state = None
        self.mode, self.next, self.held, self.pause, self.bot, self.keys, self.last, self.auto = "", 0.0, 0.0, 0.0, 1, (0, 0), "", ""
        self.dice = random.Random(seed)

    def card(self) -> dict:
        level, into, need = r.level(self.me["xp"])
        return {"name": self.me["name"], "parts": self.me["parts"], "level": level, "into": into, "need": need, "king": bool(self.sign)}

    def mine(self) -> dict:
        return {k: self.card()[k] for k in ("name", "parts", "level")}

    def begin(self, go: str = "", take: dict | None = None, calm: bool = False) -> None:
        self.show({"k": "start", "texts": texts(), "need": NEED, "calm": calm, "me": self.card(), "lang": lang.CODE, "open": self.me["open"], "go": "lan" if take else go})
        if take:
            self.lan(True, take)

    # ---- on this computer
    def start(self, mode: str, level: int = 1) -> None:
        self.lan(False)
        me, seed = self.mine(), secrets.randbits(32)
        lv = max(1, me["level"] + self.dice.randint(-1, 2)) if mode == "bot" else me["level"]
        other = {"name": self.dice.choice([n for n in ROBOTS if n != me["name"]]) if mode == "bot" else name_of(say("Παίκτης 2", "Player 2")), "level": lv, "parts": {p: self.dice.choice([i for i, n in enumerate(NEED[p]) if n <= max(lv, 4)]) for p in r.PARTS}}
        if other["parts"]["color"] == me["parts"]["color"]:
            other["parts"]["color"] = (other["parts"]["color"] + 1) % 4
        self.mode, self.bot, self.seed, self.keys, self.pause = mode, level, seed, (0, 0), 0.0
        self.state = r.new(seed, me, other)
        self.ready([me, other], 0, seed)
        self.held = time.perf_counter() + 4.8
        self.next = self.held

    def ready(self, fighters: list, side: int, seed: int, record: list | None = None) -> None:
        king = any(31 in f["parts"].values() for f in fighters)
        self.side = side
        self.show({"k": "ready", "mode": self.mode, "fighters": fighters, "side": side, "arena": 5 if king else seed % 5, "record": record})
        self.show({"k": "state", "s": plain(r.new(seed, *fighters)), "e": []})

    def tick(self) -> None:
        """One step of the rules when it is time for it."""
        now = time.perf_counter()
        if not self.state or self.pause or now < self.next:
            return
        self.next = max(self.next + 1 / r.RATE, now - .1)
        a, b = self.keys
        if self.mode == "bot":
            b = r.bot(self.state, 1, self.bot, self.seed ^ 0x5bd1e995)
        self.state, events = r.step(self.state, (a, b))
        self.show({"k": "state", "s": plain(self.state), "e": [list(e) for e in events]})
        if self.state.winner != -1:
            won, self.state = self.state.winner == 0, None
            self.end(won if self.mode == "bot" else None)
        elif self.state.tick % r.ROUND_TICKS == 0:
            self.next = now + 4.6

    def met(self, x, won: bool | None = None) -> list:
        """What stands between the person and this friend, with the new result when there is one."""
        f = self.me["friends"].get(x.friend) or {"name": "", "won": 0, "lost": 0, "day": ""}
        if won is not None:
            f = {"name": name_of(x.fighters[1 - x.side]["name"]), "won": f["won"] + won, "lost": f["lost"] + (not won), "day": time.strftime("%Y-%m-%d")}
            self.me["friends"].pop(x.friend, None)
            self.me["friends"][x.friend] = f
            for k in sorted(self.me["friends"], key=lambda k: self.me["friends"][k]["day"])[:-200]:
                del self.me["friends"][k]
        return [f["won"], f["lost"]]

    def end(self, won: bool | None, record: list | None = None) -> None:
        before, gain, gifts = self.card(), 0, []
        if won is not None:
            today = time.strftime("%Y-%m-%d")
            gain = r.reward("win" if won else "loss", self.me["day"] != today)
            self.me["xp"] += gain
            self.me["day"] = today
            gifts = [[p, i] for p in r.PARTS for i, n in enumerate(NEED[p]) if before["level"] < n <= r.level(self.me["xp"])[0]]
            self.keep()
        self.show({"k": "over", "before": before, "after": self.card(), "gain": gain, "gifts": gifts, "me": self.card(), "record": record})

    def keep(self) -> None:
        try:
            store(self.me)
        except OSError:
            pass  # the match goes on; only the points of today are not kept

    # ---- with a friend
    def lan(self, on: bool, take: dict | None = None) -> None:
        import battle_net
        if self.lobby:
            self.lobby.stop()
            self.lobby = self.match = None
        if on:
            self.state = None
            n = self.gen = getattr(self, "gen", 0) + 1
            self.auto = take["peer"] if take else ""
            self.lobby = battle_net.Lobby(self.me["name"], self.mine(), lambda kind, data: self.q.put(("net", n, kind, data)), self.sign, take, bytes.fromhex(self.me["id"]))
            self.lobby.start()
            self.show({"k": "scores", "all": scores(self.me["friends"])[:8]})
            if take:
                self.lobby.accept(take["peer"])

    def net(self, kind: str, x) -> None:
        if kind == "people":
            self.show({"k": "people", "all": x})
        elif kind == "invited":
            who = next((p for p in self.lobby.people() if p["id"] == x), None)
            if who:
                self.show({"k": "invited", "id": x, "name": who["name"]})
        elif kind == "refused":
            self.show({"k": "refused"})
        elif kind == "code":
            self.show({"k": "code", "code": x})
        elif kind == "ready":
            self.match, self.mode, self.state = x, "lan", None
            self.ready(list(x.fighters), x.side, x.seed, self.met(x))
        elif kind == "state" and self.match:
            s, events = x
            self.show({"k": "state", "s": plain(s), "e": [list(e) for e in events]})
        elif kind in ("paused", "back"):
            self.show({"k": kind})
        elif kind == "over" and self.match:
            done, self.match = self.match, None
            if x is None:
                self.show({"k": "gone"})
            else:
                won = x == done.side
                self.end(won, self.met(done, won))
        elif kind in ("wants", "left"):
            self.show({"k": kind})
        elif kind == "trouble":
            self.show({"k": "trouble", "text": {"commitment mismatch": say("Κάποιος μπήκε στη μέση. Δοκιμάστε ξανά.", "Somebody got in between. Try again."), "invitation expired": say("Η πρόκληση έληξε", "The challenge ran out"), "invalid opponent": say("Ο φίλος σου έχει άλλη έκδοση. Κάντε και οι δύο /update.", "Your friend has another version. Both of you: /update.")}.get(
                x, say("Δεν βρήκα δίκτυο σπιτιού, ή παίζει ήδη άλλο παράθυρο", "No home network here, or another window plays already"))})

    # ---- what the page says; it is our page, and still only known words count
    def hear(self, x) -> None:
        k = x.get("k") if isinstance(x, dict) else None
        if k == "in":
            a, b = x.get("a"), x.get("b")
            if all(type(v) is int and 0 <= v <= r.MASK for v in (a, b)):
                self.keys = a, b
                if self.match:
                    self.match.send(a)
        elif k == "bot" and x.get("level") in (1, 2, 3):
            self.start("bot", x["level"])
        elif k == "duo":
            self.start("duo")
        elif k == "again" and self.mode in ("bot", "duo"):
            self.start(self.mode, self.bot)
        elif k == "again" and self.mode == "lan" and self.lobby and not self.match:
            self.lobby.confirm(True)
        elif k == "pause" and self.state:
            now = time.perf_counter()
            if x.get("on") is True:
                self.pause = self.pause or now
            elif self.pause:
                self.next, self.pause = self.next + now - self.pause, 0.0
        elif k == "leave":
            self.state = None
            self.lan(False)
        elif k == "lan":
            self.lan(x.get("on") is True)
        elif k in ("invite", "accept", "refuse") and self.lobby and isinstance(x.get("id"), str):
            getattr(self.lobby, k)(x["id"])
        elif k == "confirm" and self.lobby and type(x.get("yes")) is bool:
            self.lobby.confirm(x["yes"])
        elif k == "save":
            self.me["name"], self.me["parts"] = name_of(x.get("name")), fits(x.get("parts"), self.card()["level"], bool(self.sign))
            self.keep()
            self.show({"k": "me", "me": self.card()})
        elif k == "open":
            self.me["open"] = x.get("on") is True
            self.keep()

    def turn(self) -> None:
        """All that came, then one step. Called again and again."""
        wait = .25 if not self.state or self.pause else max(0.0, min(.25, self.next - time.perf_counter()))
        try:
            got = self.q.get(timeout=wait) if wait > .001 else self.q.get_nowait()
            while True:
                if got[0] == "page":
                    self.hear(got[1])
                elif got[0] == "net" and self.lobby and got[1] == self.gen:
                    self.net(got[2], got[3])
                got = self.q.get_nowait()
        except queue.Empty:
            pass
        self.tick()


def window(o: dict) -> None:
    """The process of the window."""
    import chrome

    page, calm, place = Path(__file__).resolve().parent / "battle.html", False, (1280, 680, None, None)
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes as w

        import card
        import fx
        import screen as s
        at = w.POINT()
        s.u.GetCursorPos(ctypes.byref(at))
        x1, y1, x2, y2 = card.work_area(at.x, at.y)
        k = s.scale(at.x, at.y)
        wide = min(1280, (x2 - x1) / k * .94, ((y2 - y1) / k * .94 - 40) * 2)
        high = wide / 2 + 40
        place, calm = (wide, high, x1 / k + ((x2 - x1) / k - wide) / 2, y1 / k + ((y2 - y1) / k - high) / 2), fx.calm()
    game = Game(lambda x: win.tell(x), battle_crown.signer())
    win = chrome.Page(page, SAVE.parent / "battle-window", lambda x: game.q.put(("page", x)), "G", place)
    if not win.ready(75):
        raise SystemExit(1)
    game.begin(o.get("go", ""), o.get("take"), calm)
    try:
        while not win.gone:
            game.turn()
    finally:
        game.lan(False)


OPEN: list = []  # the process of the window


def busy() -> bool:
    return bool(OPEN and OPEN[0].poll() is None)


def go(live, o: dict) -> None:
    Stop = __import__("screen" if os.name == "nt" else "rules").Stop
    p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "show"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
    OPEN[:] = [p]
    if os.name == "nt":
        import screen as s
        s.tie(p)
    try:
        p.stdin.write(json.dumps(o).encode())
        p.stdin.close()
    except OSError:
        raise Stop(say("Δεν άνοιξε το παράθυρο, πες το ξανά", "The window did not open, say it again")) from None
    p.stdin = None


def parse(raw: str) -> str:
    """The question about the score, said in plain words; else ''."""
    import screen as s
    t = s.plain(raw)
    ask = re.search(r"\bποσ\w+ (?:φορ\w+|μαχ\w+|νικ\w+).{0,30}\b(?:νικησ|κερδισ|εχασ|χασ|νικ)\w*|\bhow (?:many|often).{0,30}\b(?:won|win|beat|beaten|lost|lose)\b", t)
    return raw if ask and (re.search(r"\b(?:battle|μαχ\w+)\b", t) or any(names(f["name"]) & set(re.findall(r"\w+", t)) for f in load()["friends"].values())) else ""


def names(name: str) -> set:
    """A name as people say it: Νίκος, Νίκο, Νίκου."""
    import screen as s
    return {x for w in s.plain(name).split() if len(w) > 2 for x in (w, re.sub(r"[σςνs]$", "", w), re.sub(r"οσ$", "ου", w))}


def do(live, text: str = "") -> None:
    import chrome
    import screen as s
    t = s.plain(text)
    if parse(text) or re.search(r"\b(?:σκορ|score\w*|νικ\w+|εχασ\w+|κερδισ\w+|wins?|lost|won)\b", t):
        got = scores(load()["friends"])
        one = [x for x in got if names(x[0]) & set(re.findall(r"\w+", t))]
        live.show(" · ".join(say(f"{n}: νίκες {a}, ήττες {b}", f"{n}: won {a}, lost {b}") for n, a, b in (one or got)[:6]) or say("Δεν έχεις παίξει ακόμα με φίλο", "You have not played with a friend yet"), "done")
        return
    if busy():
        raise s.Stop(say("Η μάχη είναι ήδη ανοιχτή", "The battle is open already"))
    if not chrome.where():
        raise s.Stop(say("Για το παιχνίδι χρειάζομαι τον Chrome ή τον Edge", "For the game I need Chrome or Edge"))
    if live.arena:
        live.arena.stop()  # the window needs the place in the network
    go(live, {"go": "lan" if re.search(r"\b(?:wi-?fi|φιλ\w+|friend\w*|lan)\b", t) else "mine" if re.search(r"\b(?:παικτη\w*|fighter|editor)\b", t) else ""})
    live.show(say("Ώρα για μάχη!", "Time for a battle!"), "done")


class Watch:
    """While ClaudeDive runs and the switch in the game is on: a friend in the same Wi-Fi can ask for a match."""

    def __init__(self, live):
        self.live, self.at, self.lobby, self.asked, self.open, self.seen = live, 0.0, None, None, False, None
        self.quiet, self.not_now, self.no = 0.0, {}, 0  # until when nobody may ask, whom not to hear, how many times in a row it was no

    def stop(self) -> None:
        lobby, self.lobby = self.lobby, None
        if lobby:
            lobby.stop()

    def tick(self) -> None:
        if time.time() - self.at < 3:
            return
        self.at = time.time()
        try:
            stamp = SAVE.stat().st_mtime_ns
        except OSError:
            stamp = None
        if stamp != self.seen:
            self.no = 0  # the person was in the game: hear friends again
            self.seen, self.open = stamp, stamp is not None and load()["open"]
        want = self.open and self.live.on and not busy() and not self.asked and self.no < 3 and time.time() > self.quiet
        if want and self.lobby and not self.lobby._thread.is_alive():  # the network changed
            self.stop()
        if want and not self.lobby:
            import battle_net
            me = load()
            box: list = []
            lobby = battle_net.Lobby(me["name"], {"name": me["name"], "parts": me["parts"], "level": r.level(me["xp"])[0]}, lambda kind, x: self.come(box[0], x) if kind == "invited" else None)
            box.append(lobby)
            self.lobby = lobby
            lobby.start()
        elif not want and self.lobby and not self.asked:
            self.stop()

    def come(self, lobby, peer: str) -> None:
        """In the thread of the network: leave a note and go on at once."""
        if self.asked or lobby is not self.lobby or self.live.busy or self.no >= 3 or time.time() < self.quiet or self.not_now.get(lobby.where(peer), 0) > time.time():
            return
        who = next((p for p in lobby.people() if p["id"] == peer), None)
        if who:
            self.asked = who
            self.live.hand.submit(self.ask, lobby, who)

    def ask(self, lobby, who: dict) -> None:
        """One question at a time, and a new order of the person closes it. After a no, nobody asks for two minutes and that address
        not for ten; after three in a row nobody, until the person opens the game."""
        live, yes, addr = self.live, False, lobby.where(who["id"])
        try:
            if live.on and live.sure("battle", say(f"{who['name']}, επίπεδο {who['level']}", f"{who['name']}, level {who['level']}"), say("στο ίδιο Wi-Fi", "in the same Wi-Fi")):
                yes = True
                take = lobby.hand(who["id"])
                self.lobby = None
                if take:
                    go(live, {"take": take})
                else:
                    live.show(say("Η πρόκληση έληξε. Άνοιξε το /battle και προκάλεσέ τον εσύ.", "The challenge ran out. Open /battle and challenge them yourself."), "done")
            else:
                lobby.refuse(who["id"])
        except Exception:  # noqa: BLE001 - a game must never stop the helper
            self.stop()
        finally:
            self.no = 0 if yes else self.no + 1
            if not yes:
                self.quiet, self.not_now = time.time() + 120, {**({k: v for k, v in self.not_now.items() if v > time.time()} if len(self.not_now) < 64 else {}), addr: time.time() + 600}
            self.asked = None


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    window(json.loads(sys.stdin.buffer.read() or b"{}"))
