"""/server: jobs on a server of the person's own, also while this computer is off, and the way for their phone from anywhere. The server is in the folder "server" of ClaudeDive.
What comes back is content: files are saved, never opened or run."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import keys
import lang
import local
import papers
import screen as s

say = lang.say
NAME = re.compile(r"(?!\.)(?!(?:con|prn|aux|nul|com[\d¹²³]|lpt[\d¹²³])(?:\.|$))[^\\/:*?\"<>|\x00-\x1f]{1,120}(?<![ .])", re.I)
RUNS = re.compile(r"\.(?:desktop|appimage|deb|rpm|flatpakref|app|command|dmg|pkg|tool|workflow|scpt|terminal|webloc|sh|exe|com|scr|msi|msix|bat|cmd|ps1|psm1|vbs|vbe|wsf|wsh|hta|lnk|url|reg|cpl|jar|pif|scf|inf|appref-ms|dll|sys|jse|pyw|pyz|msc|chm|iso|img|vhdx?|msp|mst|wsc|ws|settingcontent-ms|library-ms|search-ms|application|appinstaller|appx|gadget|docm|dotm|xlsm|xltm|xlam|pptm|ppam|xll|one|diagcab|theme)$", re.I)


FILM = r"([^\\/:*?\"<>|,«»]+\.(?:mp4|mov|mkv|webm|m4v|avi))\b"
LOCK = threading.RLock()
CONTENT = re.compile(r"\.(?:html?|css|js|mjs|json|txt|md|csv|tsv|xml|srt|vtt|pdf|docx|xlsx|pptx|od[tsp]|png|jpe?g|webp|gif|avif|bmp|ico|svg|mp4|webm|mov|mkv|m4v|avi|mp3|wav|m4a|ogg|opus|flac|woff2?|ttf|otf|glb|gltf|bin|map|wasm)", re.I)  # what a job makes; on Linux and Mac nothing else is taken


class Full(s.Stop):
    pass


def parse(raw: str) -> str:
    """The job, when they ask for it on the server; else ''."""
    t = s.plain(raw)
    m = len(t) == len(raw) and re.match(r"\s*(?:claude,? )?(?:στον|στο|πεσ στον|βαλε τον|ston|on (?:the|my)|tell (?:the|my)|let (?:the|my)) (?:server|σερβερ)(?: μου| mou)?[\s,:]+(?:να |to |na )?(.{6,})", t, re.S)
    return raw[m.start(1):].strip() if m else ""


def host(live) -> str:
    return urllib.parse.urlsplit(live.keep.get("server", {}).get("url", "")).netloc.lower()


def spot(url: str) -> str:
    return "server." + urllib.parse.urlsplit(url).netloc.lower()


def call(url: str, how: str, path: str, body: object = None, wait: float = 15, raw: bool = False):
    """One question to the server. Its key goes only there, and never along to another address."""
    b = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
    r = urllib.request.Request(url + path, b, {"Authorization": f"Bearer {keys.read(spot(url))}", "User-Agent": "ClaudeDive"}, method=how)

    def go():
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), local.Stay).open(r, timeout=wait) as f:
            got = f.read(20_000_000)
        return got if raw else json.loads(got or b"{}")
    try:
        got = local.within(wait + 5, go)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise s.Stop(say("Ο server δεν δέχτηκε το κλειδί. Γράψε /server και τη διεύθυνσή του ξανά", "The server did not accept the key. Write /server and its address again")) from None
        try:
            why = str(json.loads(e.read(2000)).get("wrong", ""))[:120]
        except (ValueError, AttributeError, OSError):
            why = ""
        raise s.Stop(say(f"Ο server απάντησε: {why or e.code}", f"The server answered: {why or e.code}")) from None
    except (OSError, ValueError):
        raise s.Stop(say("Δεν απαντάει ο server. Είναι ανοιχτός, και είσαι στο ίδιο Tailscale;", "The server does not answer. Is it on, and are you in the same Tailscale?")) from None
    if not raw and not isinstance(got, dict):
        raise s.Stop(say("Αυτό δεν είναι server του ClaudeDive", "This is not a server of ClaudeDive"))
    return got


def connect(live, text: str) -> None:
    url, turn = local.address(text), live.turn
    if not live.sure("server", urllib.parse.urlsplit(url).netloc, say("Ό,τι ζητάς με /server θα πηγαίνει εκεί. Μετά ανοίγει παράθυρο για το κλειδί του", "What you ask for with /server will go there. Then a window opens for its key")):
        raise s.Stop(say("Εντάξει, δεν το σύνδεσα", "All right, not connected"))
    old = keys.read(spot(url))
    if not keys.window(spot(url), lambda: turn == live.turn):
        raise s.Stop(say("Χωρίς κλειδί δεν συνδέομαι. Το δείχνει ο server με: docker compose exec brain key", "Without its key I cannot connect. The server shows it with: docker compose exec brain key"))
    try:
        got = call(url, "GET", "/health", wait=30)
        if not isinstance(got.get("version"), str):
            raise s.Stop(say("Αυτό δεν είναι server του ClaudeDive", "This is not a server of ClaudeDive"))
        there = [str(j.get("id")) for j in call(url, "GET", "/jobs").get("jobs") or [] if isinstance(j, dict)]
    except s.Stop:
        keys.forget(spot(url))
        if old:  # the one that worked before stays
            keys.write(spot(url), old)
        raise
    with LOCK:
        was = live.keep.get("server") or {}
        live.keep["server"] = was if was.get("url") == url else {"url": url, "open": [], "told": there[-200:]}  # what other days left there is no news
    live.save()
    live.answer(say("Ο server συνδέθηκε.", "The server is connected.") + ("" if got.get("signed_in") else say(" Δεν έχει μπει ακόμα στο Claude: γράψε στον server  docker compose exec brain claude", " It is not signed in to Claude yet: on the server write  docker compose exec brain claude"))
                + say("\nΠες π.χ. /server φτιάξε μου ένα site για φούρνο", "\nSay for example /server make a site for a bakery"), hold=16)


def kind(text: str) -> str:
    t = s.plain(text)
    if (re.search(FILM, t, re.I) or re.search(r"\b(?:βιντεο\w*|videos?|vinteo|ταινι\w*|κλιπ|clips?|film)\b", t)) and re.search(r"\b(?:κοψ|κρατ|ενωσ|καν|γυρν|μικρυν|συμπιεσ|βγαλ|επιταχυν|αργ|μετατρεψ|cut|keep|join|merge|make|turn|compress|shrink|speed|convert|trim|mute|remove)\w*", t) and not re.search(r"youtube|\bsite|σελιδα", t):
        return "video"
    if re.search(r"\b(?:φτιαξ|φτιαχν|γραψ|δημιουργ|σχεδιασ|make|build|write|create|design|ftiaks|ftiax)\w*\b.*\b(?:site|ιστοσελιδ\w*|σελιδα|website|web ?page|page|παιχνιδι|game|προγραμμα|program|script|app|εφαρμογη|κωδικα|code)\b", t):
        return "site"
    if re.search(r"https?://|\bwww\.|\b(?:μπεσ|μπεισ|συμπληρωσ|συμπληρων|go to|fill|visit|open)\b.*\b(?:σελιδα|site|φορμα|form|page)", t):
        return "web"
    return "ask"


def rows(live) -> str:
    got = call(live.keep["server"]["url"], "GET", "/jobs").get("jobs")
    name = {"waits": say("περιμένει", "waits"), "works": say("δουλεύει", "works"), "done": say("έτοιμο", "done"), "failed": say("δεν βγήκε", "failed"), "stopped": say("σταμάτησε", "stopped"), "files": say("περιμένει αρχεία", "waits for files")}
    some = [j for j in got if isinstance(j, dict)][-8:] if isinstance(got, list) else []
    return "\n".join(f"{name.get(j.get('state'), '?')}: {' '.join(str(j.get('text', '')).split())[:60]}" + (f"  ({str(j.get('now'))[:40]})" if j.get("now") else "") for j in reversed(some)) or say("Καμία δουλειά ακόμα", "No jobs yet")


def send(live, f: Path, url: str, i: str, going) -> None:
    """A film goes up in pieces, straight from the disk."""
    import http.client
    u = urllib.parse.urlsplit(url)
    c = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=60)
    size, sent, told = f.stat().st_size, 0, 0.0
    try:
        c.putrequest("PUT", f"{u.path}/jobs/{i}/in/{urllib.parse.quote(f.name)}")
        c.putheader("Authorization", f"Bearer {keys.read(spot(url))}")
        c.putheader("Content-Length", str(size))
        c.endheaders()
        with open(f, "rb") as x:
            while b := x.read(1 << 20):
                if not going():
                    raise s.Stop("")
                c.send(b)
                sent += len(b)
                if time.time() - told > .5:
                    told = time.time()
                    live.show(say(f"Ανεβαίνει {sent * 100 // max(1, size)}%", f"Uploading {sent * 100 // max(1, size)}%"), "work")
        r = c.getresponse()
        if r.status != 200:
            raise s.Stop(say("Ο server δεν πήρε το βίντεο", "The server did not take the video"))
    except (OSError, http.client.HTTPException):
        raise s.Stop(say("Κόπηκε η σύνδεση με τον server", "The connection to the server broke off")) from None
    finally:
        c.close()


def job(live, text: str, turn: int) -> None:
    url, k, film = live.keep["server"]["url"], kind(text), None
    if s.hush(text):
        raise s.Stop(say("Έχει μέσα κάτι που μοιάζει με κωδικό, δεν το στέλνω", "It has something like a password in it, I do not send it"))
    if k == "video":
        import cuts
        m = re.search(FILM, text, re.I)
        film = cuts.source(re.sub(r"^.*\s(?:το|του|το αρχείο|the|of|from|από|αρχείο|file|video|βίντεο)\s+", "", m[1], flags=re.I).strip() if m else "")
        if not live.sure("upload", f"{film.name}\n{film.stat().st_size / 1e6:.0f} MB", say(f"Ανεβαίνει στον δικό σου server: {host(live)}", f"It goes up to your own server: {host(live)}")):
            raise s.Stop(say("Εντάξει, δεν ανέβηκε", "All right, not uploaded"))
    got = call(url, "POST", "/jobs", {"kind": k, "text": text})
    i = str(got.get("id"))
    if not re.fullmatch(r"[0-9]{10}-[0-9a-f]{8}", i):
        raise s.Stop(say("Αυτό δεν είναι server του ClaudeDive", "This is not a server of ClaudeDive"))
    if film:
        try:
            send(live, film, url, i, lambda: turn == live.turn)
            call(url, "POST", f"/jobs/{i}/start", {})
        except s.Stop:
            try:
                call(url, "DELETE", f"/jobs/{i}")
            except s.Stop:
                pass
            raise
    with LOCK:
        live.keep["server"]["open"] = [*live.keep["server"].get("open", []), i][-30:]
        live.save()
    live.show(say("Το έχει ο server. Θα σου πω μόλις τελειώσει", "The server has it. I tell you when it is done"), "done")


def fetch(live, j: dict) -> str:
    """The files of a job, into a folder of their own. Names that Windows reads in another way and files that would run are left out."""
    import coder
    url, i = live.keep["server"]["url"], j["id"]
    some = [f for f in j.get("files") or [] if isinstance(f, dict) and isinstance(f.get("name"), str) and type(f.get("size")) is int and f["size"] >= 0][:500]
    if not some:
        return ""
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", " ".join(re.sub(r"\S*://\S*", "", str(j.get("text", ""))).split()[:6])).strip(" .")[:50] or "ClaudeDive"
    d = coder.home() / "Server" / f"{i[-8:]} {title}"
    if sum(f["size"] for f in some) > 6_000_000_000 or sum(f["size"] for f in some) > shutil.disk_usage(coder.home()).free - 1_000_000_000:
        raise Full(say("Δεν χωράνε τα αρχεία του server σε αυτόν τον δίσκο", "The files of the server do not fit on this disk"))
    n = 0
    for f in some:
        parts = f["name"].split("/")
        if len(parts) > 8 or not all(NAME.fullmatch(p) and not RUNS.search(p) for p in parts) or os.name != "nt" and not CONTENT.fullmatch(Path(parts[-1]).suffix):
            continue
        to = d.joinpath(*parts)
        if d.resolve() not in to.resolve().parents:
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        part = to.with_name(to.name + ".part")
        r = urllib.request.Request(f"{url}/jobs/{i}/out/{urllib.parse.quote(f['name'])}", headers={"Authorization": f"Bearer {keys.read(spot(url))}"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), local.Stay).open(r, timeout=60) as x, open(part, "wb") as y:
            left = f["size"]
            while left > 0 and (b := x.read(min(left, 1 << 20))):
                y.write(b)
                left -= len(b)
        if left:
            raise OSError("broke off")  # the whole job is fetched again later
        part.replace(to)
        try:
            if os.name == "nt":
                with open(f"{to}:Zone.Identifier", "w") as z:  # Windows asks before it runs something of this
                    z.write("[ZoneTransfer]\nZoneId=3\n")
            else:
                os.chmod(to, 0o600)  # nothing of it is a program on Linux and Mac
                if sys.platform == "darwin" and subprocess.run(["/usr/bin/xattr", "-w", "com.apple.quarantine", f"0081;{int(time.time()):x};ClaudeDive;", str(to)], capture_output=True, timeout=10, stdin=subprocess.DEVNULL).returncode:
                    to.unlink()  # without the mark of a download the Mac would not ask before it opens it
                    continue
        except (OSError, subprocess.SubprocessError):
            if os.name != "nt":
                to.unlink(missing_ok=True)
                continue
        n += 1
    return str(d) if n else ""


class Watch:
    """Looks now and then what the server finished, also what it did while this computer was off."""

    def __init__(self, live):
        self.live, self.at, self.busy, self.bad = live, 0.0, False, 0

    def tick(self) -> None:
        k = self.live.keep.get("server") or {}
        if not k.get("url") or self.busy or time.time() - self.at < min(180, 8 * 2 ** self.bad if k.get("open") else 180):
            return
        self.busy, self.at = True, time.time()
        threading.Thread(target=self.look, daemon=True).start()

    def look(self) -> None:
        try:
            self.news()
            self.bad = 0
        except (s.Stop, OSError, ValueError, KeyError, TypeError, AttributeError):
            self.bad = min(6, self.bad + 1)  # later again
        finally:
            self.busy = False

    def news(self) -> None:
        live, k = self.live, self.live.keep["server"]
        was = list(k.get("open", []))
        got = call(k["url"], "GET", "/jobs").get("jobs")
        if not isinstance(got, list):
            return
        got = sorted((x for x in got if isinstance(x, dict)), key=lambda x: str(x.get("end")))[-150:]
        if lost := set(was) - {str(x.get("id")) for x in got}:
            with LOCK:
                k["open"] = [x for x in k.get("open", []) if x not in lost]
                live.save()
        for j in got:
            i = str(j.get("id"))
            mine = i in k.get("open", [])
            if not re.fullmatch(r"[0-9]{10}-[0-9a-f]{8}", i) or j.get("state") not in ("done", "failed", "stopped") or not mine and not (j.get("routine") and i not in k.get("told", [])):
                continue
            words, at = str(j.get("text_out") or "").strip()[:6000], ""
            if j["state"] == "done":
                try:
                    at = fetch(live, j)
                except Full as e:
                    at = str(e)
                if not at and j.get("kind") in ("ask", "web") and (what := papers.kind(str(j.get("text", "")))):
                    import coder
                    at = str(papers.save(what, " ".join(str(j["text"]).split()[:6]), re.sub(r"(?m)^#+\s*|\*\*", "", words), coder.home() / "Server"))
            if live.keep.get("server") is not k:  # forgotten or changed in the meantime
                return
            with LOCK:
                k["open"] = [x for x in k.get("open", []) if x != i]
                k["told"] = [*k.get("told", []), i][-200:]
                live.save()
            if j["state"] != "stopped":
                head = say("Από τον server: ", "From the server: ") + ("" if j["state"] == "done" else say("δεν βγήκε. ", "it did not work out. "))
                live.answer(head + (words if j.get("kind") != "video" or j["state"] != "done" else "") + (f"\n{at}" if at else ""), hold=22)


def routine(live, text: str, turn: int) -> bool:
    """'κάθε μέρα στις 9 ...' runs there at its time, also with this computer off."""
    import daily
    got = daily.parse(text)
    rest = got[1] if got and got[0] == "add" else daily.understand(text, lambda: turn == live.turn) if daily.near(text) else ""
    if not rest:
        return False
    days, at, what = rest.split("|", 2)
    k = kind(what)
    k = "ask" if k == "video" else k
    now = call(live.keep["server"]["url"], "GET", "/health").get("time")
    if not live.sure("routine", f"{daily.words({'days': days, 'at': at, 'what': ''}).rstrip(': ')}\n{what}", say(f"Στον server {host(live)}, που η ώρα του είναι {str(now)[:5]}. Τρέχει και με κλειστό υπολογιστή", f"On the server {host(live)}, where it is {str(now)[:5]} now. It runs also with this computer off")):
        raise s.Stop(say("Εντάξει, δεν το έβαλα", "All right, not added"))
    call(live.keep["server"]["url"], "POST", "/routines", {"days": days, "at": at, "what": what, "kind": k})
    live.show(say("Μπήκε στον server", "The server has it"), "done")
    return True


def do(live, text: str, turn: int) -> None:
    raw = text.strip()
    t, k = s.plain(raw), live.keep.get("server") or {}
    first = raw.split(" ")[0] if raw else ""
    if re.match(r"https?://", first) or raw and " " not in raw and re.fullmatch(r"[\w-]+(?:\.[\w-]+)+(?::\d+)?|localhost:\d+", first):
        return connect(live, first if "://" in first else ("http://" if re.match(r"localhost|[\d.]+(?::|$)", first) or ".ts.net" in first else "https://") + first)
    if not k.get("url"):
        raise s.Stop(say("Γράψε τη διεύθυνση του server σου, π.χ. /server http://100.80.1.2:8787\nΠώς τον στήνεις: φάκελος server στο GitHub του ClaudeDive", "Write the address of your server, for example /server http://100.80.1.2:8787\nHow to set it up: the folder server in ClaudeDive on GitHub"))
    if not raw:
        h = call(k["url"], "GET", "/health", wait=30)
        return live.answer(f"{host(live)}" + ("" if h.get("signed_in") else say("  ·  δεν έχει μπει στο Claude", "  ·  not signed in to Claude")) + "\n" + rows(live), hold=16)
    if t in ("off", "forget", "ξεχασε", "αποσυνδεση", "disconnect", "κλεισε"):
        if live.keep.get("phone_away"):
            live.phone("off")
        keys.forget(spot(k["url"]))
        live.keep.pop("server", None)
        live.save()
        return live.answer(say("Τον ξέχασα. Οι ρουτίνες που του έδωσες τρέχουν ακόμα εκεί, εκτός αν τις έσβησες πριν με /server ρουτίνες off", "Forgotten. The routines you gave it still run there, unless you removed them before with /server routines off"), hold=12)
    if t in ("stop", "στοπ", "σταματα"):
        bad: list[str] = []
        for i in k.get("open", []):
            try:
                call(k["url"], "POST", f"/jobs/{i}/stop", {})
            except s.Stop:
                bad.append(i)
        if bad and len(bad) == len(k.get("open", [])):
            call(k["url"], "GET", "/health")  # says so when the server is away
        return live.show(say("Σταμάτησαν οι δουλειές στον server", "The jobs on the server stopped"), "stop")
    if m := re.fullmatch(r"(?:κινητο|τηλεφωνο|phone|mobile|kinito|kinhto)(?: (off|κλειστο|κλεισε))?", t):
        if os.name != "nt":
            raise s.Stop(say("Το κινητό μέσω server γίνεται μόνο στα Windows. Εδώ γράψε /remote.", "The phone through the server is only for Windows. Here write /remote."))
        if m[1]:
            return live.show(live.phone("off"), "done")
        if not live.sure("afar", say("Το κινητό σου θα δίνει εντολές σε αυτόν τον υπολογιστή από παντού", "Your phone will give commands to this computer from anywhere"),
                         say(f"Μέσα από τον {host(live)}, που δίνει και τη σελίδα στο κινητό. Άνοιξέ το μόνο αν ο server είναι δικός σου. Αποστολή και διαγραφή θέλουν πάντα κλικ εδώ", f"Through {host(live)}, which also gives your phone the page. Turn it on only if the server is your own. Sending and deleting always need a click here")):
            raise s.Stop(say("Εντάξει, έμεινε κλειστό", "All right, it stays off"))
        return live.show(live.phone("away"), "done")
    if m := re.fullmatch(r"(?:ρουτινεσ|routines|routinew)(?: (off|σβησε|delete|κλεισε))?", t):
        if m[1]:
            call(k["url"], "DELETE", "/routines/all")
            return live.show(say("Σβήστηκαν από τον server", "Removed from the server"), "done")
        import daily
        got = [r for r in call(k["url"], "GET", "/routines").get("routines") or [] if isinstance(r, dict)]
        return live.answer("\n".join(daily.words({"days": str(r.get("days")), "at": str(r.get("at"))[:5], "what": str(r.get("what"))}) for r in got if re.fullmatch(r"all|work|[0-6]|\d{4}-\d\d-\d\d", str(r.get("days")))) or say("Καμία ρουτίνα στον server", "No routines on the server"), hold=14)
    if len(raw) < 6:
        raise s.Stop(say("Γράψε τι να κάνει ο server", "Write what the server should do"))
    if not routine(live, raw, turn):
        job(live, raw, turn)
