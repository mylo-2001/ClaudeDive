"""Goes to a playlist of Spotify, or starts it. Going there never starts music: when it is open already, ClaudeDive says so and asks for a song."""
from __future__ import annotations

import ctypes
import re
import time

import desk
import direct
import screen as s
import spot
import uia

LIKED = ("Τραγούδια που σου αρέσουν", "Liked Songs")
LIST = r"(?:play ?lists?|π[λ]ε[ιϊ] ?λιστ\w*|πλειλιστ\w*|λιστα αναπαραγωγησ|plei ?list)"
GO = r"(?:πηγαινε|πηγαιν\w*|παμε|πανε|πατε|παω|παει|πασ|ανοιξε|ανοιγε|δειξε|βγαλε|μπεσ|μπεστε|pigaine|phgaine|pane|pame|anoikse|deikse|go|open|show)"
PLAY = r"(?:παιξε|βαλε|ξεκινα|ξεκινησε|paikse|vale|ksekina|play|start|put on)"
MINE = r"(?:αγαπημεν\w*|agaphmen\w*|agapimen\w*|favou?rite|liked)"
SMALL = r"(?:μου|με|μασ|να|θελω|στην?|στισ|στα|στο|την?|τα|το|τησ|σε|mou|me|sthn?|stin?|thn?|tin?|ta|to|my|the)"


def parse(t: str) -> tuple[str, str] | None:
    """('go' or 'play', name), from plain() letters; the name is empty for the liked songs."""
    t = " ".join(re.sub(r"[^\w' ]", " ", t).split())
    t = re.sub(r"\s+(?:στο|απο το|on|in|sto)\s+(?:spotify|σποτιφα[ιη])$", "", re.sub(r"\s+(?:παρακαλω|σε παρακαλω|please)$", "", t))
    t = re.sub(r"^πανω (?=στην)", "πανε ", re.sub(r"^(?:(?:ωραια|ραρεα|λοιπον|τωρα|ρε|ελα|και|οκ|ok)\s+)+", "", t))
    if re.search(MINE, t):
        t = re.sub(r"\bλιστα\b(?! αναπαραγωγησ)", "playlist", t)
    m = re.fullmatch(rf"(?:(?:θελω|μπορεισ|θα ηθελα|thelo)\s+)?(?:να\s+|na\s+)?(?:μου\s+|με\s+)?(?P<v>{GO}|{PLAY})\s+(?P<r>.+)", t)
    if not m or "youtube" in t:
        return None
    how, rest = "play" if re.fullmatch(PLAY, m["v"]) else "go", m["r"]
    if re.fullmatch(rf"(?:{SMALL}\s+)*τραγουδια που (?:μου|σου) αρεσουν|(?:{SMALL}\s+)*liked songs|(?:{SMALL}\s+)*{MINE}(?:\s+{SMALL})*(?:\s+(?:{LIST}|τραγουδια|songs))?(?:\s+{SMALL})*", rest):
        return (how, "") if re.search(rf"{LIST}|τραγουδια|songs", rest) else None  # "my favourite" alone may be anything
    if re.fullmatch(rf"(?:{SMALL}\s+)*{LIST}\s+(?:{SMALL}\s+)*{MINE}(?:\s+{SMALL})*", rest):
        return how, ""
    if n := re.fullmatch(rf"(?:{SMALL}\s+)*{LIST}(?:\s+(?:μου|με ονομα|που λεγεται|mou))*\s+(?P<n>\S.*)", rest):
        return how, n["n"]
    return None


def seen(h: int) -> list[dict]:
    return each(h, None, None)


def each(h: int, pick, use):
    """direct.each, again when Spotify redrew the list while it was read. Without pick: all the controls."""
    for n in range(6):
        out: list[dict] = []
        try:
            r = direct.each(h, pick or (lambda c: out.append(c) or False), use)
            return r if pick else out
        except OSError:
            if n == 5:
                raise
            time.sleep(.2)


def press(h: int, good) -> bool:
    def use(e, _):
        p = direct.pattern(e, 10000)  # Invoke: no mouse
        if not p:
            return False
        try:
            uia.call(p, 3)
            return True
        finally:
            uia.release(p)
    return bool(each(h, lambda c: c["type"] == "Button" and good(c["name"]), use))


def here(rows: list[dict]) -> str:
    """The name of the page that is open in Spotify."""
    return next((m[1].strip() for c in rows if c["type"] == "Group" and (m := re.match(r"Spotify [–-] (.+)", c["name"]))), "")


def fits(name: str, want: str) -> bool:
    return name in LIKED if not want else s.plain(name) == want or len(want) > 3 and want in s.plain(name)


def runs(rows: list[dict], name: str) -> bool:
    return any(c["type"] == "Button" and re.fullmatch(rf"(?:Παύση του|Pause) {re.escape(name)}", c["name"]) for c in rows)


def start(h: int, name: str) -> bool:
    return press(h, lambda n: bool(re.fullmatch(rf"(?:Αναπαραγωγή του|Play) {re.escape(name)}", n)))


SONG = re.compile(r"(?:Παίξε το|Play) (.+) (?:από|by):? (.+)")


def songs(rows: list[dict]) -> list[tuple[str, str]]:
    """Title and artist of the songs of the open playlist that Spotify has drawn, in their order."""
    return [(m[1], m[2]) for c in rows if c["type"] == "Button" and (m := SONG.fullmatch(c["name"]))]


def hit(rows: list[dict], want: str) -> str:
    """The song of the list that these words name, as Spotify writes its button."""
    words = [w for w in s.plain(want).split() if w not in ("απο", "του", "τησ", "των", "το", "by", "the", "απ")]
    for c in rows:
        if c["type"] == "Button" and words and (m := SONG.fullmatch(c["name"])) and all(w in s.plain(m[1] + " " + m[2]) for w in words):
            return c["name"]
    return ""


def look(h: int, words: str) -> bool:
    """Writes into the search field of the open playlist, or empties it."""
    def field(c):
        return c["type"] == "Edit" and re.search(r"playlist|τραγουδι", s.plain(c["name"])) is not None

    def put(e, _):
        p = direct.pattern(e, 10002)  # Value
        if not p:
            return False
        try:
            direct.put_text(p, words)
            return True
        finally:
            uia.release(p)
    if each(h, field, put):
        return True
    if not words or not press(h, lambda n: n in ("Κάνε αναζήτηση σε playlist", "Search in playlist")):
        return False
    end = time.time() + 2
    while time.time() < end:
        time.sleep(.15)
        if each(h, field, put):
            return True
    return False


def find(h: int, want: str) -> str:
    """The button of that song inside the open playlist, also when it is far down. Empty: it is not there."""
    if name := hit(seen(h), want):
        return name
    if not look(h, want):
        return ""
    end, name = time.time() + 2.5, ""
    while not name and time.time() < end:
        time.sleep(.25)
        name = hit(seen(h), want)
    return name


def play(h: int, want: str) -> str:
    """Plays a song out of the open playlist, so the playlist goes on after it. The title, or nothing."""
    name = find(h, want)
    done = bool(name) and press(h, lambda n: n == name)
    look(h, "")
    return SONG.fullmatch(name)[1] if done else ""


def visit(how: str, want: str) -> tuple[str, str, int]:
    """What happened ('there', 'went', 'plays', 'started' or 'none'), the name of the playlist, the window."""
    h = spot.window()
    if not h:
        desk.open_app("spotify:collection:tracks" if not want else "spotify:")
        end = time.time() + 20
        while not (h := spot.window()) and time.time() < end:
            time.sleep(.3)
        if not h:
            return "none", "", 0
        time.sleep(2)
    rows = seen(h)
    name, was = here(rows), True
    if not fits(name, want):
        was = False
        row = next((c for c in rows if c["type"] == "DataItem" and fits(c["name"], want)), None)
        if row:
            press(h, lambda n: n.startswith(row["name"] + " ") and "•" in n)
        elif not want:
            desk.open_app("spotify:collection:tracks")
        else:
            return "none", "", h
        end = time.time() + 8
        while time.time() < end and not fits(name := here(rows := seen(h)), want):
            time.sleep(.25)
        if not fits(name, want):
            return "none", "", h
    if how == "play":
        if runs(rows, name):
            return "plays", name, h
        return ("started" if start(h, name) else "none"), name, h
    return "there" if was else "went", name, h
