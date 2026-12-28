"""/mcp and /plugin: connections of the person (ElevenLabs, Notion, Figma ...) and plugins of Claude Code.
A connection is only an https address. The person signs in on the page of that service, in their own browser: ClaudeDive never sees a password and takes no key.
What ClaudeDive then does through it goes by the rules of links.py: reading goes on, anything that makes, sends, changes or costs shows its exact words and waits for a yes."""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import lang
import screen as s

say = lang.say
KNOWN = {  # official addresses, each one seen to answer with its own sign-in
    "elevenlabs": ("https://api.elevenlabs.io/v1/mcp", say("Φωνές, μουσική, εικόνες και βίντεο. Ξοδεύει τα credits σου εκεί", "Voices, music, pictures and video. Uses your credits there")),
    "notion": ("https://mcp.notion.com/mcp", say("Σελίδες και σημειώσεις", "Pages and notes")),
    "figma": ("https://mcp.figma.com/mcp", say("Σχέδια", "Designs")),
    "canva": ("https://mcp.canva.com/mcp", say("Σχέδια και παρουσιάσεις", "Designs and presentations")),
    "linear": ("https://mcp.linear.app/mcp", say("Εργασίες ομάδας", "Tasks of a team")),
    "atlassian": ("https://mcp.atlassian.com/v1/mcp", say("Jira και Confluence", "Jira and Confluence")),
    "sentry": ("https://mcp.sentry.dev/mcp", say("Σφάλματα εφαρμογών", "Errors of apps")),
}
OFFICIAL = "claude-plugins-official"


def exe() -> str:
    return __import__("jobs").exe()


def run(*with_: str, wait: float = 60) -> tuple[int, str]:
    try:
        r = subprocess.run([exe(), *with_], cwd=Path.home(), stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=wait, creationflags=0x08000000)
        return r.returncode, (r.stdout + "\n" + r.stderr).strip()
    except subprocess.TimeoutExpired:
        raise s.Stop(say("Το Claude Code άργησε πολύ, δοκίμασε ξανά", "Claude Code took too long, try again"))


# ---------- connections
def address(text: str) -> str:
    """An https address of a public server, or ''. Nothing with a key, a name or a question in it."""
    text = text.strip().strip("<>\"'")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::443)?(?:/[A-Za-z0-9._~/-]*)?", text) or len(text) > 200:
        return ""
    host = (urlsplit(text).hostname or "").rstrip(".")
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]+", host) or host.endswith((".local", ".internal", ".localhost", ".lan", ".home", ".corp", ".intranet", ".private", ".home.arpa", ".test", ".example", ".invalid", ".onion", ".nip.io", ".sslip.io", ".xip.io")):
        return ""
    if any(len(x) > 40 or len(x) >= 16 and re.search(r"[0-9]", x) and re.search(r"[A-Za-z]", x) for x in urlsplit(text).path.split("/")):
        return ""  # it looks like a key inside the address
    return text


def public(url: str) -> bool:
    """The name leads to the open internet, not into the person's own network."""
    try:
        some = {x[4][0] for x in socket.getaddrinfo(urlsplit(url).hostname, 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        raise s.Stop(say("Δεν βρίσκω αυτή τη διεύθυνση στο ίντερνετ", "I can not find this address on the internet"))
    return bool(some) and all(ipaddress.ip_address(x.split("%")[0]).is_global for x in some)


def theirs() -> dict:
    """The connections in the person's Claude Code that are only an address: {name: address}. Those with a key are not touched and not shown to anyone."""
    try:
        some = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8")).get("mcpServers") or {}
        return {n: x["url"] for n, x in some.items() if isinstance(x, dict) and x.get("type") == "http" and not x.get("headers") and address(str(x.get("url", "")))}
    except (OSError, ValueError, AttributeError):
        return {}


def names() -> set:
    try:
        return set(json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8")).get("mcpServers") or {})
    except (OSError, ValueError, AttributeError):
        return set()


def config(mine: dict | None) -> list[str]:
    """What links.py adds when it starts its Claude. Also when it is empty: without this option Claude Code leaves out the connections of the claude.ai account too."""
    have = {n: {"type": "http", "url": u} for n, u in (mine or {}).items() if re.fullmatch(r"[a-z0-9][a-z0-9-]{1,29}", n) and address(str(u))}
    return ["--mcp-config", json.dumps({"mcpServers": have})]


def rows(live) -> list[list[str]]:
    mine = live.keep.get("mcp") or {}
    return ([[n, say("συνδεδεμένο · Enter ξαναμπαίνεις", "connected · Enter signs in again"), n] for n in mine]
            + [[n, what, n] for n, (_, what) in KNOWN.items() if n not in mine]
            + [[n, say("την έχει το Claude Code · Enter τη δίνει και σε μένα", "Claude Code has it · Enter gives it to me too"), n] for n in theirs() if n not in mine and n not in KNOWN])


def connect(live, text: str, turn: int) -> None:
    if not live.allowed("links"):
        live.permit()
        raise s.Stop(say("Άνοιξε το «Συνδέσεις και αναζήτηση» και πες το ξανά", "Turn on “Connections and search” and say it again"))
    mine = live.keep.get("mcp") or {}
    if not text:
        return live.answer(say("Συνδέσεις: ", "Connections: ") + (", ".join(mine) or say("καμία ακόμα", "none yet")) + say("\nΓράψε /mcp και ένα όνομα (", "\nWrite /mcp and a name (") + ", ".join(KNOWN)
                           + say(") ή τη διεύθυνση https της υπηρεσίας. Ό,τι έχει ο λογαριασμός σου στο claude.ai το βλέπω ήδη.", ") or the https address of the service. What your claude.ai account has I see already."), hold=20)
    if m := re.match(r"(?:remove|delete|off|disconnect|βγαλε|σβησε|αποσυνδεσε|κλεισε)\s+(\S+)$", s.plain(text)):
        n = next((n for n in mine if n == m[1]), "")
        if not n:
            raise s.Stop(say("Δεν έχω τέτοια σύνδεση", "I have no such connection"))
        live.keep["mcp"] = {a: b for a, b in mine.items() if a != n}
        live.save()
        again(live)
        return live.answer(say(f"Δεν το χρησιμοποιώ πια. Στο Claude Code μένει, το βγάζεις με: claude mcp remove {n}", f"I do not use it any more. Claude Code still has it, take it out with: claude mcp remove {n}"))
    words = text.split()
    url = next((a for w in words if (a := address(w))), "")
    if not url and "://" in text:
        raise s.Stop(say("Θέλω μόνο μια απλή διεύθυνση https, χωρίς κλειδί μέσα. Αν η υπηρεσία δίνει μόνο διεύθυνση με κλειδί, βάλε την εσύ στο Claude Code", "I need a plain https address, without a key in it. If the service only gives an address with a key, add it in Claude Code yourself"))
    if len(words) > (2 if url else 1):
        raise s.Stop(say("Γράψε /mcp και ένα όνομα ή μια διεύθυνση, χωρίς κλειδιά", "Write /mcp and a name or an address, without keys"))
    have = theirs()
    if url:
        name = next((n for n, u in {**have, **{n: v[0] for n, v in KNOWN.items()}}.items() if u == url), "")
        host = [x for x in (urlsplit(url).hostname or "").split(".") if x not in ("mcp", "api", "www", "com", "io", "app", "dev", "ai", "net", "org")]
        name = name or re.sub(r"[^a-z0-9-]", "", (next((w for w in words if w != url), "") or (host or ["service"])[-1]).lower())[:30]
    else:
        name = s.plain(words[0]).strip("«»\"'.")
        url = KNOWN[name][0] if name in KNOWN else have.get(name) or mine.get(name) or ""
    if not url:
        raise s.Stop(say("Δεν το ξέρω. Γράψε /mcp και τη διεύθυνση https που δίνει η υπηρεσία", "I do not know it. Write /mcp and the https address that the service gives"))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,29}", name):
        raise s.Stop(say("Δώσε του κι ένα απλό όνομα: /mcp όνομα https://…", "Give it a simple name too: /mcp name https://…"))
    if name in names() and have.get(name) != url or name in mine and mine[name] != url:
        raise s.Stop(say(f"Υπάρχει ήδη άλλη σύνδεση με το όνομα {name}. Γράψε: /mcp άλλο-όνομα {url}", f"There is another connection named {name}. Write: /mcp other-name {url}"))
    if not public(url):
        raise s.Stop(say("Αυτή η διεύθυνση οδηγεί σε ιδιωτικό δίκτυο, οπότε δεν τη συνδέω", "This address leads into a private network, so I do not connect it"))
    if not live.sure("mcp", f"{name}\n{url}\n" + ("" if name in KNOWN and KNOWN[name][0] == url else say("Δεν είναι στη λίστα μου. Βεβαιώσου ότι η διεύθυνση είναι από την ίδια την υπηρεσία.\n", "It is not on my list. Make sure the address is from the service itself.\n"))
                     + say("Μπαίνει στο Claude Code σου και τη χρησιμοποιώ κι εγώ. Θα ανοίξει ο browser για να συνδεθείς εσύ εκεί.\nΔιαβάζω ελεύθερα. Για ό,τι φτιάχνει, στέλνει, αλλάζει ή ξοδεύει credits θα σε ρωτάω κάθε φορά.",
                           "It goes into your Claude Code and I use it too. The browser opens and you sign in there.\nI read freely. For anything that makes, sends, changes or uses credits I ask you each time."), ""):
        raise s.Stop(say("Εντάξει, δεν σύνδεσα τίποτα", "All right, nothing connected"))
    if name not in names():
        code, out = run("mcp", "add", "--transport", "http", "--scope", "user", name, url)
        if code:
            raise s.Stop(say("Το Claude Code δεν την πρόσθεσε: ", "Claude Code did not add it: ") + " ".join(out.split())[:160])
    live.keep["mcp"] = {**mine, name: url}
    live.save()
    import coder
    coder.window([exe(), "mcp", "login", name], str(Path.home()))
    again(live)
    live.answer(say(f"Συνδέσου στον browser που ανοίγει. Μετά πες μου τι θέλεις, π.χ. «με το {name} …».", f"Sign in in the browser that opens. Then tell me what you want, like “with {name} …”."), hold=16)


def again(live) -> None:
    """The helper starts anew at the next question, with the connections of now."""
    if live.links:
        live.links.stop()


# ---------- plugins of Claude Code
def shops() -> dict:
    """{'name@shop': (description, where it comes from)} of the catalogues this Claude Code has."""
    base, out = Path.home() / ".claude" / "plugins", {}
    try:
        some = json.loads((base / "known_marketplaces.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    for shop, x in sorted(some.items(), key=lambda p: p[0] != OFFICIAL):
        try:
            for p in json.loads((Path(x["installLocation"]) / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))["plugins"]:
                src = p.get("source")
                src = (src.get("url") or src.get("repo") or src.get("package") or "") if isinstance(src, dict) else str((x.get("source") or {}).get("repo") or shop)
                key = f"{p['name']}@{shop}"
                if re.fullmatch(r"\w[\w.-]*@\w[\w.-]*", key):
                    out[key] = (clean(p.get("description"), 300), clean(src, 160))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def clean(t, most: int) -> str:
    import commands
    t = str(t or "")
    return "" if commands.hidden(t) else " ".join("".join(c if c.isprintable() else " " for c in t).split())[:most]


def installed() -> dict:
    try:
        return {k: v for k, v in (json.loads((Path.home() / ".claude" / "plugins" / "installed_plugins.json").read_text(encoding="utf-8")).get("plugins") or {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def plugins() -> list[list[str]]:
    got = installed()
    return [[k.split("@")[0], (say("το έχεις · ", "you have it · ") if k in got else "") + d[:80], k] for k, (d, _) in shops().items()]


def plugin(live, text: str) -> None:
    if not live.allowed("code"):
        live.permit()
        raise s.Stop(say("Άνοιξε το «VS Code και Claude Code» και πες το ξανά", "Turn on “VS Code and Claude Code” and say it again"))
    got, all_ = installed(), shops()
    if not text:
        return live.answer(say(f"Έχεις {len(got)} plugins. Γράψε /plugin και ένα όνομα για να βάλεις κι άλλο.", f"You have {len(got)} plugins. Write /plugin and a name to add one."), hold=14)
    m = re.match(r"(?:(remove|delete|uninstall|βγαλε|σβησε|αφαιρεσε)|install|add|βαλε|εγκαταστησε)\s+(?=\S)", s.plain(text))
    off, name = bool(m and m[1]), (text[m.end():] if m and len(s.plain(text)) == len(text) else text).strip().lower()
    some = [k for k in (got if off else all_) if name in (k.lower(), k.split("@")[0].lower())]
    if not some:
        if off:
            raise s.Stop(say("Δεν έχεις τέτοιο plugin", "You have no such plugin"))
        raise s.Stop(say("Δεν είναι στους καταλόγους που έχει το Claude Code σου. Άλλον κατάλογο τον προσθέτεις εσύ εκεί, με /plugin", "It is not in the catalogues of your Claude Code. You add another catalogue there yourself, with /plugin"))
    if len(some) > 1:
        return live.answer(say("Υπάρχει σε πολλούς καταλόγους, γράψε ποιο: ", "Several catalogues have it, write which: ") + ", ".join(some[:6]))
    k = some[0]
    if off:
        if not live.sure("plugin", f"{k}\n" + say("Βγαίνει από το Claude Code σου.", "It is taken out of your Claude Code."), ""):
            raise s.Stop(say("Εντάξει, το άφησα", "All right, I left it"))
        code, out = run("plugin", "uninstall", k)
    else:
        if k in got:
            return live.answer(say("Το έχεις ήδη: ", "You have it already: ") + k)
        d, src = all_[k]
        if not live.sure("plugin", f"{k}\n{d}\n{src}\n" + ("" if k.endswith("@" + OFFICIAL) else say("Δεν είναι από τον επίσημο κατάλογο της Anthropic.\n", "It is not from Anthropic's official catalogue.\n"))
                         + say("Ένα plugin μπορεί να τρέχει προγράμματα στον υπολογιστή σου χωρίς να ρωτάει. Δεν το έχω ελέγξει. Βάλε το μόνο αν εμπιστεύεσαι όποιον το έφτιαξε.",
                               "A plugin can run programs on your computer without asking. I have not checked it. Add it only if you trust who made it."), ""):
            raise s.Stop(say("Εντάξει, δεν το έβαλα", "All right, not added"))
        live.show(say("Το βάζω", "Adding it"), "work")
        code, out = run("plugin", "install", k, "--scope", "user", wait=180)
    if code:
        raise s.Stop(say("Το Claude Code δεν το έκανε: ", "Claude Code did not do it: ") + " ".join(out.split())[:200])
    live.answer(say("Βγήκε.", "Taken out.") if off else say("Μπήκε. Δουλεύει στο Claude Code από την επόμενη συνομιλία. Αν έχει σύνδεση που θέλεις κι εδώ, γράψε /mcp.", "Added. It works in Claude Code from the next conversation. If it has a connection you want here too, write /mcp."))
