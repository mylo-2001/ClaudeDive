"""/home: a light, a scene, anything that starts with a webhook (Home Assistant, IFTTT, Node-RED, Zapier). The person gives a name and an address once; the address is as good as a
key, so it is kept in the Credential Manager of Windows. Only the person's own words start one, never Claude. One that is called like a moment (meeting, focus, gaming, chill) starts by itself then."""
from __future__ import annotations

import hashlib
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

import lang
import local
import screen as s

say = lang.say
WHEN = {"meeting": r"συσκεψη|meeting|κληση|call", "focus": r"focus|συγκεντρωση", "gaming": r"gaming|παιχνιδι", "chill": r"chill|χαλαρα"}
VERBS = r"(?:αναψε|σβησε|ανοιξε|κλεισε|βαλε|κανε|τρεξε|ξεκινα|ενεργοποιησε|turn on|turn off|switch on|switch off|run|start|activate|open|close)"


def spot(name: str) -> str:
    return "home-" + hashlib.sha256(s.plain(name).encode()).hexdigest()[:24]


def address(text: str) -> str:
    """https anywhere; plain http only in the person's own network. An address with a name and password in it is refused."""
    p = urllib.parse.urlsplit(text.strip().strip("<>\"'"))
    host = (p.hostname or "").lower()
    base = f"{p.scheme}://{p.netloc}"
    if p.scheme == "http" and re.fullmatch(r"[a-z0-9-]+(?:\.local)?", host) and not p.username and not host.isdigit():
        base = ""  # homeassistant.local
    if base:
        local.address(base)
    if re.search(r"[\s\\\x00-\x1f]", text.strip()) or not p.path.strip("/") and not p.query:
        raise s.Stop(say("Βάλε ολόκληρη τη διεύθυνση του webhook", "Give the whole address of the webhook"))
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, p.query, ""))


def names(live) -> list[str]:
    return [n for n in live.keep.get("home", []) if isinstance(n, str)]


def find(live, text: str) -> str:
    """The one that these words name, with or without a verb in front."""
    t = re.sub(r"\s+", " ", s.plain(text)).strip(" .!;,·?")
    bare = re.sub(rf"^(?:(?:claude|κλοντ),? )?{VERBS}(?: (?:το|τα|τη|την|τον|the))? ", "", t)
    some = {s.plain(n): n for n in names(live)}
    return some.get(t) or some.get(bare) or ""


def call(name: str) -> None:
    url = __import__("keys").read(spot(name))
    if not url:
        raise s.Stop(say(f"Δεν έχω πια τη διεύθυνση για το «{name}». Βάλ' την ξανά", f"I no longer have the address of “{name}”. Add it again"))
    r = urllib.request.Request(address(url), data=b"{}", method="POST", headers={"Content-Type": "application/json", "User-Agent": "ClaudeDive"})
    try:
        local.within(9, lambda: urllib.request.build_opener(urllib.request.ProxyHandler({}), local.Stay).open(r, timeout=8).close())
    except urllib.error.HTTPError as e:
        raise s.Stop(say(f"Το «{name}» απάντησε με σφάλμα {e.code}", f"“{name}” answered with error {e.code}")) from None
    except (OSError, ValueError):
        raise s.Stop(say(f"Δεν απάντησε το «{name}». Είσαι στο ίδιο δίκτυο;", f"“{name}” did not answer. Are you in the same network?")) from None


def moment(live, which: str) -> None:
    """A meeting or a mode begins: what is called like it starts too. A lamp that is off must not stop the meeting."""
    for n in names(live):
        if re.fullmatch(WHEN[which], s.plain(n)):
            def go(n=n) -> None:
                try:
                    call(n)
                except s.Stop as e:
                    live.show(str(e)[:34], "stop")
            threading.Thread(target=go, daemon=True).start()


def rows(live) -> list[list[str]]:
    return [[n, say("Enter το ξεκινάει", "Enter starts it"), n] for n in names(live)] or [[say("Δεν έχεις βάλει κάτι", "Nothing here yet"), say("/σπίτι φως γραφείου http://homeassistant.local:8123/api/webhook/…", "/home desk light http://homeassistant.local:8123/api/webhook/…"), ""]]


def do(live, text: str) -> None:
    t = text.strip()
    if m := re.search(r"https?://\S+", t):
        name = " ".join(t[:m.start()].split()).strip(" :=,«»\"'")
        if not re.fullmatch(r"[\w .+-]{2,30}", name):
            raise s.Stop(say("Γράψε πρώτα ένα όνομα, π.χ. /σπίτι φως γραφείου http://…", "Write a name first, for example /home desk light http://…"))
        url = address(m[0])
        if not live.sure("home", f"{name}\n{urllib.parse.urlsplit(url).netloc}", say("Θα ξεκινάει όταν λες το όνομά του", "It will start when you say its name")):
            raise s.Stop(say("Εντάξει, δεν το έβαλα", "All right, not added"))
        __import__("keys").write(spot(name), url)
        live.keep["home"] = [*(n for n in names(live) if s.plain(n) != s.plain(name)), name][-40:]
        live.save()
        return live.answer(say(f"Μπήκε. Πες «{name}» ή /σπίτι {name}", f"Added. Say “{name}” or /home {name}"))
    if m := re.match(r"(?:βγαλε|σβησε|αφαιρεσε|remove|delete|forget) ", s.plain(t)):
        if n := find(live, t[m.end():]):
            if s.plain(n) == s.plain(t[m.end():]).strip():
                __import__("keys").forget(spot(n))
                live.keep["home"] = [x for x in names(live) if x != n]
                live.save()
                return live.show(say("Το έβγαλα", "Taken out"), "done")
    if not t:
        return live.answer("\n".join(names(live)) or rows(live)[0][0] + "\n" + rows(live)[0][1], hold=14)
    if not (n := find(live, t)):
        raise s.Stop(say("Δεν έχω κάτι με αυτό το όνομα. Γράψε /σπίτι", "I have nothing with this name. Write /home"))
    call(n)
    live.show(say(f"Έγινε: {n}", f"Done: {n}")[:34], "done")
