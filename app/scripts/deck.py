"""The slash commands of Windows on Linux and Mac: /tv, /home, /model, /effort, /usage, /local, /openrouter, /team, /skills, /create, /download, /remove, /restore, /history, /doctor.
The commands themselves are the same files as on Windows. They ask for a "screen" (what is Windows there) and for a "live" (the program around them); here both are small and hold
only what these commands use. Nothing in this file presses or reads anything."""
from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

import lang
import rules
from rules import Stop, hush, plain

say = lang.say
MAC = sys.platform == "darwin"
KNOWN = ("control", "tv", "home", "model", "effort", "usage", "local", "openrouter", "team", "skills", "create", "download", "remove", "restore", "history", "doctor", "help", "ask", "meeting", "recipes", "replay", "rule", "preferences", "try", "pause", "resume", "tidy", "computer", "tour", "language", "update", "plan", "goal", "continue", "fix", "install", "mcp", "plugin", "remote", "hidden", "trip", "table", "mode", "missed", "seen", "speed", "hello", "look", "news", "server", "text")
TRIED: list = []  # the last rehearsal: the job, its window, when
OWN = {"home", "local", "openrouter", "mcp", "server"}  # their words may carry an address or a key: never kept with the job
KEEP = Path()
HOST = SimpleNamespace(front=lambda: None, private=lambda h: True, want=lambda text: None, guard=None, closed=lambda: False, pet=lambda on: None, picture=lambda most: b"", replay=None, center=None, again=lambda: None, sure=lambda text: False, fill=lambda title, about, secret=False: None, rights=lambda: None, right=lambda name: False, effects=lambda: False, task=lambda name, what, strict: None, speech=Path())
WHOLE: dict[str, str] = {}  # the words of a job as they were written, only in memory
CHILDREN: list[subprocess.Popen] = []


# ---------- what the commands find instead of Windows
def tie(p: subprocess.Popen) -> subprocess.Popen:
    CHILDREN[:] = [x for x in CHILDREN if x.poll() is None] + [p]
    return p


def end() -> None:
    if gear := sys.modules.get("gear"):
        gear.halt(6)
    for p in CHILDREN:
        if p.poll() is None:
            p.kill()


class Quiet(subprocess.Popen):
    """creationflags hide a console window on Windows, and are refused everywhere else."""

    def __init__(self, *a, creationflags=0, **k):
        super().__init__(*a, **k)


def module(name: str, **what) -> ModuleType:
    m = ModuleType(name)
    m.__dict__.update(what)
    sys.modules[name] = m
    return m


def launch(model: str, effort: str, at: Path):
    """A Claude without tools and without settings of the person: it can only answer."""
    import local
    exe = shutil.which("claude")
    if not exe:
        raise Stop(say("Δεν βρήκα το Claude Code", "Claude Code is not installed"))
    return tie(subprocess.Popen([exe, "-p", "--model", local.who(model), *([] if local.ON else ["--effort", effort]), "--input-format", "stream-json", "--output-format", "stream-json", "--include-partial-messages", "--verbose",
                                 "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--system-prompt-file", str(at)],
                                cwd=KEEP / "work", env=local.env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL))


def lines(p, q) -> None:
    """Each finished line of the answer goes on the queue, then None at the end of the turn."""
    text = ""
    for raw in iter(p.stdout.readline, b""):
        try:
            m = json.loads(raw)
        except ValueError:
            continue
        if m.get("type") == "stream_event":
            text += m["event"].get("delta", {}).get("text", "")
            *some, text = text.split("\n")
            for x in some:
                q.put(x)
        elif m.get("type") == "result":
            q.put(text)
            text = ""
            q.put(None)
    q.put(None)


def papers_home() -> Path:
    d = Path.home() / "ClaudeDive"
    d.mkdir(mode=0o700, exist_ok=True)
    return d


def install(at: Path) -> None:
    """Once, before the first command is loaded. at: the private folder of the settings."""
    global KEEP
    KEEP = at
    work = at / "work"
    work.mkdir(parents=True, exist_ok=True)
    work.chmod(0o700)
    if os.name == "nt" or "screen" in sys.modules:
        return
    subprocess.Popen = Quiet
    show = lambda what: [str(Path(__file__).with_name("waves.py")), what] if HOST.effects() else ["-c", "import sys; sys.stdin.read()"]  # without effects the work goes on all the same
    module("screen", HALT=threading.Event(), Stop=Stop, plain=plain, hush=hush, tie=tie, STATE=work, SHOW=show, Ask=lambda head, text: SimpleNamespace(text=text), **{x: getattr(rules, x) for x in ("HARD", "HUSH", "KEYLIKE", "RISKY", "VAGUE")})
    module("brain", MODELS=rules.MODELS, EFFORT="", launch=launch, Brain=SimpleNamespace(read=lines))
    import nearby
    module("files", **{x: getattr(nearby, x) for x in ("place", "own", "free", "one", "explorer", "SEEN")})
    module("duck", programs=lambda calls=False: [(x["name"].lower(), None) for x in nearby.sounds()], FREE=set())
    import tour
    tour.steps = nearby.steps
    module("laptop", say=say)
    import works
    works.fit()
    module("keys", read=read, write=write, forget=forget, window=window)
    module("tvcode", ask=code)
    atexit.register(end)
    import tv
    tv.HOME = at / "tv"  # with the key of the remote: only this person opens the folder


# ---------- keys: only in the store of the system
def name(host: str) -> str:
    if not re.fullmatch(r"[a-z0-9.\[\]:-]{1,200}", host):
        raise ValueError("no address")
    return f"ClaudeDive: {host}"


GOOD = re.compile(r"[\x21-\x7e]{8,500}")
NO_STORE = say("Αυτός ο υπολογιστής δεν έχει ανοιχτή θήκη για κλειδιά, και δεν τα γράφω αλλού.", "This computer has no open store for keys, and I write them nowhere else.")


def security(order: str) -> subprocess.CompletedProcess:
    """The key goes in through the input, so no other program sees it among the running commands."""
    return subprocess.run(["/usr/bin/security", "-i"], input=order + "\n", capture_output=True, text=True, timeout=20)


class Store:
    """The Secret Service of the desktop, over D-Bus. A locked one is never asked to open by itself."""

    def __init__(self):
        from jeepney import DBusAddress, new_method_call
        from jeepney.io.blocking import open_dbus_connection
        self.call = new_method_call
        self.at = lambda path, face: DBusAddress(path, bus_name="org.freedesktop.secrets", interface="org.freedesktop.Secret." + face)
        self.bus = open_dbus_connection("SESSION")
        self.session = self.ask("/org/freedesktop/secrets", "Service", "OpenSession", "sv", ("plain", ("s", "")))[1]

    def ask(self, path: str, face: str, what: str, kinds: str = "", body: tuple = ()):
        from jeepney import MessageType
        r = self.bus.send_and_get_reply(self.call(self.at(path, face), what, kinds or None, body), timeout=8)
        if r.header.message_type != MessageType.method_return:
            raise OSError("the store refused")
        return r.body

    def find(self, host: str) -> str:
        open_, shut = self.ask("/org/freedesktop/secrets", "Service", "SearchItems", "a{ss}", ({"application": "ClaudeDive", "server": host},))
        if shut and not open_:
            raise OSError("locked")
        return open_[0] if open_ else ""

    def read(self, host: str) -> str:
        at = self.find(host)
        return bytes(self.ask(at, "Item", "GetSecret", "o", (self.session,))[0][2]).decode("ascii", "replace") if at else ""

    def write(self, host: str, key: str) -> None:
        item = {"org.freedesktop.Secret.Item.Label": ("s", name(host)), "org.freedesktop.Secret.Item.Attributes": ("a{ss}", {"application": "ClaudeDive", "server": host})}
        self.ask("/org/freedesktop/secrets/aliases/default", "Collection", "CreateItem", "a{sv}(oayays)b", (item, (self.session, b"", key.encode(), "text/plain"), True))
        if self.read(host) != key:  # a store that only says yes
            raise OSError("not kept")

    def forget(self, host: str) -> None:
        if at := self.find(host):
            self.ask(at, "Item", "Delete")


def stored(what: str, host: str, *key) -> str:
    try:
        s = Store()
        try:
            return getattr(s, what)(host, *key) or ""
        finally:
            s.bus.close()
    except Exception as e:  # noqa: BLE001 - no bus, no store, locked, refused: for the person it is the same, and the message must not carry the key
        raise Stop(NO_STORE) from (None if what == "write" else e)


def read(host: str) -> str:
    label = name(host)
    if MAC:
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-a", "ClaudeDive", "-s", label, "-w"], capture_output=True, text=True, timeout=20)
        got = r.stdout.strip() if not r.returncode else ""
    else:
        try:
            got = stored("read", host)
        except Stop:
            got = ""
    return got if GOOD.fullmatch(got) else ""


def write(host: str, key: str) -> None:
    label = name(host)
    if not GOOD.fullmatch(key):
        raise Stop(say("Αυτό δεν μοιάζει με κλειδί.", "This does not look like a key."))
    if MAC:
        security(f'add-generic-password -U -a ClaudeDive -s "{label}" -X {key.encode().hex()}')
        if read(host) != key:
            raise Stop(NO_STORE)
    else:
        stored("write", host, key)


def forget(host: str) -> None:
    label = name(host)
    if MAC:
        security(f'delete-generic-password -a ClaudeDive -s "{label}"')
    else:
        stored("forget", host)


def window(where: str, going=lambda: True) -> bool:
    """The person types a key into a field of its own; it goes to the store and nowhere else."""
    key = HOST.fill(say(f"Το κλειδί για το {where}", f"The key for {where}"), say("Μένει μόνο στη θήκη κλειδιών αυτού του υπολογιστή.", "It stays only in the key store of this computer."), True)
    if not key or not going():
        return False
    write(where, key.strip())
    return True


def code(tv: str, check, going) -> bool:
    """The code that the TV shows. Asks again after a wrong one."""
    title, end_ = say("Ο κωδικός της τηλεόρασης", "The code of the TV"), time.time() + 240
    about = say(f"Η {tv} δείχνει έξι γράμματα και αριθμούς. Γράψ' τα εδώ.", f"{tv} shows six letters and digits. Write them here.")
    while going() and time.time() < end_:
        got = HOST.fill(title, about)
        if not got or not going():
            return False
        got = re.sub(r"[\s-]", "", got).upper()
        if re.fullmatch(r"[0-9A-F]{6}", got) and check(got):
            return True
        about = say("Δεν ήταν αυτός. Δες τον ξανά στην οθόνη της.", "That was not it. Look at its screen again.")
    return False


# ---------- the program around a command
class Live:
    keep: dict = {}
    past: dict = {}
    tour = None  # the card of /tour that is shown, for every job
    LOUD: dict = {}  # how loud it was before "mute", on a Mac
    BACK: list = []  # the last job that can be put back
    did: list = []
    did_now = False
    way: list = []
    links = maker = None
    listed = None  # the numbers of /continue
    linked_last = (0.0, "")
    passed = None  # a sentence that the scene gave back
    LOCK = threading.Lock()

    def __init__(self, server, j: dict):
        self.keep["agreed"] = {"recall": HOST.right("recall") and HOST.right("look")}
        self.server, self.j, self.said, self.brain = server, j, "", SimpleNamespace(quick=self.keep.get("model") or "haiku", use=self.use, warm=lambda: None, ask=self.ask)

    @property
    def turn(self) -> int:
        return 0 if self.server.going(self.j) else -1

    def use(self, model: str) -> None:
        self.brain.quick = model

    def ask(self, text: str, turn: int = 0) -> None:
        self.answer(self.server.DO["ask"]({**self.j, "text": text}))

    def need_files(self) -> None:
        """The question with the whole list is asked before anything moves."""

    def allowed(self, what: str) -> bool:
        return HOST.right(what)

    @property
    def watch(self):
        return HOST.guard

    def linked(self, text: str) -> str:
        import links
        x = links.Links(self)
        self.j["uses"] = "links"  # it ends with that permission
        try:
            return x.ask(text, 0)
        finally:
            x.stop()

    def front(self) -> int:
        return 0

    def target(self) -> int:
        raise Stop(say("Αντίγραψε πρώτα το σφάλμα και πες το ξανά", "Copy the error first and say it again"))

    def may(self, ask, _: int, kind: str, where: str) -> bool:
        return self.sure(kind, ask.text)

    @property
    def drop(self):
        return SimpleNamespace(send=lambda say="", mood="": self.show(say))

    def permit(self) -> None:
        HOST.rights()

    def sure(self, kind: str, what: str, where: str = "") -> bool:
        self.show(say("Περιμένω το ναι σου", "Waiting for your yes"))
        return self.turn == 0 and HOST.sure(what + (f"\n\n{where}" if where else "")) and self.turn == 0

    def show(self, text: str, mood: str = "") -> None:
        self.j["now"] = str(text)[:120]
        if mood in ("done", "stop"):
            self.said = self.said or str(text)

    def answer(self, text: str, hold: float = 0) -> None:
        self.said = str(text)

    def rest(self) -> None:
        """The person wants to save the limit of the plan: every other job ends."""
        for n in [n for n, j in list(self.server.JOBS.items()) if j is not self.j and n != self.j["id"] and j["state"] in ("works", "waits")]:
            self.server.stop(n)

    def save(self) -> None:
        with self.LOCK:
            self.server.write(KEEP / "deck.json", json.dumps(self.keep, ensure_ascii=False))


def load(server) -> None:
    """What was chosen before: the model, the TV, the home."""
    try:
        x = json.loads((KEEP / "deck.json").read_text(encoding="utf-8"))
        Live.keep = x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        Live.keep = {}
    import brain
    import limits
    import local
    import surf
    surf.HEARD[0] = limits.saw
    local.load(Live(server, {"id": "", "state": "works"}))
    if (e := str(Live.keep.get("effort") or "")) != "low" and re.fullmatch(r"[a-z][a-z-]{1,19}", e):
        brain.EFFORT = e
    first, env = server.start, server.env

    def start(args: list[str], rules_: str, at: Path, model: str = ""):
        if not local.ON:
            try:
                limits.guard()
            except Stop as e:
                raise server.Stop(str(e)) from None
        mine = str(Live.keep.get("model") or "")
        model = model or (mine if re.fullmatch(r"[a-z0-9][a-z0-9.\[\]-]{1,60}", mine) else "")
        return first([*args, *(["--effort", brain.EFFORT] if brain.EFFORT and model != "haiku" and not local.ON else [])], rules_, at, local.who(model) if local.ON else model)
    server.start, server.env = start, lambda: local.env() if local.ON else env()
    plainly = server.DO["ask"]

    def ask(j: dict) -> str:
        """A question goes with what they asked to be remembered, and in Obsidian the talk is written down. Both only with their permissions."""
        import gear
        import vault
        live = Live(server, j)
        said = plainly({**j, "text": gear.known(live, j["text"]) + j["text"]})
        vault.talked(live, j["text"], said)
        return said
    server.DO["ask"] = ask


def rows() -> list[list[str]]:
    """For the list that opens with "/": the word, what it does, every word that finds it, and whether something has to be written after it."""
    import commands
    return [[commands.ALL[n][1] if lang.GREEK else "theme" if n == "look" else n, commands.ALL[n][2], commands.ALL[n][0], bool(commands.ALL[n][3]) and n not in ("tv", "model", "effort", "local", "openrouter", "home", "doctor", "meeting", "recipes", "history")]
            for n in KNOWN if n in commands.ALL and n != "ask"]


# ---------- which command it is
def parse(text: str) -> tuple[str, str] | None:
    """('tv', 'louder|3') or None. Only what the person wrote or said comes here, never what a page or a file says."""
    import scenes
    if how := scenes.parse(text):
        return "scene", how
    got = order(text)
    if text != Live.passed and scenes.wants(text, got):
        return "paint", text
    return got


def order(text: str) -> tuple[str, str] | None:
    import commands
    import crew
    import home
    import skills
    import tv
    me = SimpleNamespace(keep=Live.keep)
    if how := tv.parse(text):
        return "tv", how
    if m := re.fullmatch(r"(?:claude,? )?(?:/(?:recipes|συνταγες) (?:learn|μαθε)|μαθε (?:το|αυτο|το αυτο)(?: ωσ| σαν)?|learn (?:this|it)(?: as)?) (.{2,40})", plain(text)):
        return "learn", text[m.start(1):m.end(1)] if len(plain(text)) == len(text) else m[1]
    import modes
    import recall
    if got := modes.parse(text) or recall.parse(text):
        return {"recall": "seen"}.get(got[0], got[0]), got[1]
    word = plain(text).strip(" .!;?")
    if Live.tour and re.fullmatch(r"(?:claude )?(?:επομενο|παμε στο επομενο|συνεχισε|next|go on|epomeno|weiter|suivant|siguiente|avanti|seguinte|τελοσ|κλεισε (?:την )?ξεναγηση|αρκει|end|stop|telos|ende|fin|fine|fim)", word):
        return "tour?", text
    import play
    if how := play.parse(text):
        return "game", how
    import gear
    if got := gear.parse(text):
        return got
    if re.fullmatch(r"(?:claude )?(?:αναιρεσε|αναιρεση|παρ(?:ε)? το πισω|γυρνα το πισω|(?:κανε ?το )?οπωσ ηταν(?: πριν)?|undo(?: it| that| this)?|put it back|take it back|anairese|gyrna to piso)", word):
        return "undo", ""
    import pc
    if how := pc.parse(text):
        return "computer", "\n".join(how)
    import trip
    if how := trip.parse(text):
        return "trip", how
    if got := commands.parse(text):
        if got[0] in KNOWN:
            return got
        if text.lstrip().startswith("/"):
            raise Stop(say(f"Το /{commands.ALL[got[0]][1]} δουλεύει προς το παρόν μόνο στα Windows.", f"/{got[0]} works only on Windows for now."))
    import coder
    import links
    if (how := coder.parse(text)) and how[0] in ("claude", "draft"):
        return "code", how[1]
    if HOST.right("links") and not text.lstrip().startswith("/") and (links.parse(plain(text)) or any(re.search(rf"\b{re.escape(n)}\b", plain(text)) for n in Live.keep.get("mcp") or {})):
        return "links", text
    if job := crew.parse(text):
        return "team", job
    if n := home.find(me, text):
        return "home", n
    if got := skills.parse(text):
        if got[0] == "slash" and not (HOST.right("skills") and any(x.name.lower() == got[1].lower() for x in skills.find())) and (name_ := __import__("news").find(me, got[1])):
            return "news", f"{name_} {got[2] if len(got) > 2 else ''}".strip()
        if got[0] == "slash" and not HOST.right("skills"):  # their folder is not even read
            raise Stop(say(f"Δεν ξέρω το /{got[1][:30]}. Αν είναι skill σου, άνοιξε το «Τα skills μου» στις άδειες.", f"I do not know /{got[1][:30]}. If it is a skill of yours, turn on “My skills” in the permissions."))
        if got[0] != "slash" or any(x.name.lower() == got[1].lower() for x in skills.find()):
            return "skill", "\n".join(got)
        raise Stop(say(f"Δεν ξέρω το /{got[1][:30]}. Γράψε /help για όλες τις εντολές.", f"I do not know /{got[1][:30]}. Write /help for all commands."))
    if Live.keep.get("tv") and HOST.right("tv") and tv.about(text):
        return "tv?", text
    return None


def shown(name_: str, text: str) -> str:
    """The words that may stay with the job."""
    return re.sub(r"\S*(?:://|@)\S*|\S{25,}", "…", text) if name_ in OWN else text


def run(server, j: dict) -> str:
    """The work of a job of the kind "tool"."""
    import commands
    text = WHOLE.pop(j["id"], j["text"])
    live, got = Live(server, j), parse(text)
    if not got:
        raise server.Stop(say("Δεν κατάλαβα την εντολή, γράψε την ξανά.", "I did not understand the command, write it again."))
    what, rest = got
    if what in ("plan", "goal", "continue", "fix", "install", "plugin", "remote", "code"):
        j["uses"] = "code"  # it ends with that permission
    try:
        if what == "tv?":
            import tv
            what, rest = "tv", tv.guess(live, rest)
            if not rest:
                raise Stop(say("Δεν κατάλαβα τι να κάνω στην τηλεόραση", "I did not understand what to do on the TV"))
        if what == "skill" or what == "skills":
            skill(live, *(rest.split("\n", 2) if what == "skill" else ("list", "", "")))
        elif what == "tour?":
            __import__("tour").reply(live, rest)
        elif what == "undo":
            undo(live)
        elif what == "computer":
            import nearby
            how, _, arg = rest.partition("\n")
            if how not in ("level", "mixer", "hogs", "stuck", "end"):  # typed after the slash
                how, arg = (__import__("pc").parse(rest) or ("hogs", "")) if rest.strip() else ("hogs", "")
            nearby.computer(live, how, arg)
        elif what == "game":
            __import__("gamer").do(live, rest, HOST)
        elif what == "scene":
            __import__("scenes").do(live, rest, HOST)
        elif what == "paint":
            did = __import__("scenes").paint(rest)
            if did == "pass":  # it was for ClaudeDive itself
                Live.passed = rest
                HOST.want(rest)
            live.answer(say("Στη σκηνή", "On the scene") if did == "done" else say("Το κάνω εγώ", "I do it") if did == "pass" else say("Δεν είχε κάτι να ζωγραφίσω", "There was nothing to paint in it"))
        elif what in ("music", "shot", "marked", "memory", "vault"):
            __import__("gear").do(live, what, rest)
        elif what == "text":
            import picked
            if not rest.strip():
                raise Stop(say("Μάρκαρε κείμενο και γράψε τι να το κάνω, π.χ. /κείμενο μετάφρασέ το στα αγγλικά", "Mark a text and write what to do with it, for example /text translate it into Greek"))
            how = picked.parse(rest) or picked.parse(rest + " " + say("αυτό", "this"))
            if not how:
                raise Stop(say("Μπορώ: μετάφραση, πιο ευγενικό, πιο σύντομο, διόρθωση, περίληψη, εξήγηση, απάντηση, πίνακα Excel", "I can: translate, more polite, shorter, correct, summary, explain, reply, a table for Excel"))
            __import__("gear").do(live, "marked", how[1])
        elif what == "server":
            __import__("away").do(live, rest, 0)
        elif what == "news":
            live.j["uses"] = "code"
            __import__("news").do(live, rest)
        elif what == "language":
            language(live, rest)
        elif what == "links":
            linked(live, rest)
        elif what == "code":
            work(live, rest)
        elif what == "remote":
            __import__("works").remote_do(live, rest)
        elif what == "hidden":
            if len(rest.strip()) < 4:
                raise Stop(say("Γράψε και τη δουλειά, π.χ. /κρυφά βρες τρία ξενοδοχεία στη Ρώμη", "Write the job too, for example /hidden find three hotels in Rome"))
            HOST.task("web", rest.strip(), False)
            live.answer(say("Ξεκινάω, σε δικό μου browser που δεν φαίνεται", "I begin, in a browser of my own that is not shown"))
        elif what == "trip":
            import trip
            done = sorted((x for x in list(server.JOBS.values()) if x["kind"] == "web" and x["state"] == "done" and trip.MARK in x["text"]), key=lambda x: x["born"])
            if done and (live.keep.get("trip") or {}).get("job") != done[-1]["id"]:
                live.keep["trip"] = {"job": done[-1]["id"], "links": trip.links(done[-1].get("text_out") or "")}
                live.save()
            if got_ := trip.pick(live, rest):
                import gear
                gear.page(got_[1])
                live.answer(trip.next_(*got_))
            else:
                HOST.task("web", " ".join(rest.split())[:60] + "\n" + trip.wish(live, rest), False)
                live.answer(say("Ψάχνω εισιτήρια και ξενοδοχεία, σε δικό μου browser που δεν φαίνεται. Μετά γράψε /ταξίδι 1 για να ανοίξω την πρώτη επιλογή", "I look for tickets and places to stay, in a browser of my own that is not shown. Then write /trip 1 and I open the first choice"))
        elif what == "mode":
            __import__("guard").mode(live, rest, HOST.pet)
        elif what == "seen" and not live.keep["agreed"]["recall"]:
            live.permit()
            raise Stop(say("Άνοιξε το «Μνήμη οθόνης» και το «Ένα παράθυρο που διαλέγεις» στις άδειες. Θυμάμαι από εκείνη την ώρα και μετά", "Turn on “Memory of the screen” and “A window you choose” in the permissions. I remember from that moment on"))
        elif what == "seen":
            live.j["uses"] = "recall"  # it ends with that permission
            __import__("recall").find(live, rest, 0)
        elif what == "look":
            wear(live, rest)
        elif what == "table":
            table(live, rest)
        elif what == "update":
            update(live, rest)
        elif what == "doctor" and __import__("report").asked(rest):
            import report
            import unix_setup
            rows = unix_setup.look()
            names = ("Python", "Claude Code", "signed in", "browser", "FFmpeg", "X11 session")
            live.answer(report.told(report.write(report.page(unix_setup.VERSION, lang.CODE, [("ok" if r[2] else "person", n) for r, n in zip(rows, names)], None), Path.home() / "ClaudeDive")))
        elif what == "doctor":
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("unix_setup.py")), "check"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            live.answer(r.stdout.strip() or say("Δεν μπόρεσα να κοιτάξω", "I could not look"))
        elif what == "meeting":
            __import__("talks").meeting(live, rest, HOST.speech, lambda: HOST.right("mic"))
        elif what == "learn":
            learn(live, rest)
        elif what == "recipes":
            live.brain.closed, live.brain.stop = "", lambda: None
            live.brain.ask = lambda text_, turn_: recipe(live, text_)
            commands.do(live, what, rest, 0)
        elif what == "replay":
            if not HOST.replay:
                raise Stop(say("Αυτό δείχνει εικόνες, οπότε γίνεται μόνο με το ζωάκι ή το παράθυρο ανοιχτό.", "This shows pictures, so it works only with the creature or the window open."))
            HOST.replay()
            live.answer(say("Να τι έκανα", "This is what I did"))
        elif what == "control":
            if not HOST.center:
                raise Stop(say("Αυτό θέλει τα εφέ στην οθόνη. Άνοιξέ τα στις /άδειες.", "This needs the effects on the screen. Turn them on in /permissions."))
            HOST.center()
            live.answer(say("Το κέντρο ελέγχου", "The Control Center"))
        elif what == "history":
            live.answer(history(server, j, live, rest))
        elif what == "help":
            live.answer("\n".join(f"/{commands.ALL[n][1] if lang.GREEK else n}: {commands.ALL[n][2]}" for n in KNOWN if n in commands.ALL))
        else:
            commands.do(live, what, rest, 0)
    except Stop as e:
        raise server.Stop(str(e) or say("Σταμάτησε", "Stopped")) from None
    finally:
        if what != "undo" and live.did_now:
            Live.BACK[:] = [(time.time(), live.did)]
        if "tour" in live.__dict__:
            Live.tour = live.__dict__["tour"]
        if "listed" in live.__dict__:
            Live.listed = live.__dict__["listed"]
    return live.said or say("Έγινε", "Done")


def undo(live) -> None:
    if not Live.BACK or time.time() - Live.BACK[0][0] > 6 * 3600:
        raise Stop(say("Δεν έχω κάτι δικό μου να γυρίσω πίσω", "There is nothing of mine to put back"))
    _, job = Live.BACK.pop()
    whole = all([way() for _, way in reversed(job)])
    if not whole:
        Live.BACK.append((time.time(), job))
        raise Stop(say("Κάτι έμεινε, ίσως είναι ανοιχτό σε πρόγραμμα. Κλείσ' το και πες το ξανά.", "Something stayed, perhaps it is open in a program. Close it and say it again."))
    live.answer(say("Το γύρισα όπως ήταν: ", "Put back: ") + ", ".join(what for what, _ in job))


def wear(live, text: str) -> None:
    """/theme: the colours, the size and the creature. Every window reads the choice when it opens, so the program opens again."""
    import look

    def put(live_, skin: dict) -> None:
        import tone
        try:
            x = json.loads(tone.KEEP.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            x = {}
        tone.KEEP.parent.mkdir(parents=True, exist_ok=True)
        live_.server.write(tone.KEEP, json.dumps({**(x if isinstance(x, dict) else {}), "skin": skin}, ensure_ascii=False))
        live_.answer(" · ".join((look.SETS[skin["set"]][0], look.PETS[skin["pet"]][0], look.SIZES[skin["size"]][0])))
        HOST.again()
    look.wear = put
    look.do(live, text)


def linked(live, text: str) -> None:
    """The connections of the person's own Claude account and those of /mcp. links.py decides what is only read and what waits for a yes."""
    import links
    x = links.Links(live)
    live.j["uses"] = "links"  # it ends with that permission
    try:
        live.answer(x.ask(text, 0))
        Live.linked_last = (time.time(), live.said)
    finally:
        x.stop()


def work(live, text: str) -> None:
    """"Tell Claude Code to ...": it opens in a window of its own, in a new folder or in the project that they speak of."""
    import work as w
    if not live.allowed("code"):
        live.permit()
        raise Stop(say("Άνοιξε το «Claude Code» στις άδειες και πες το ξανά", "Turn on “Claude Code” in the permissions and say it again"))
    text = w.tidy(text, 4000)
    at, words = w.place(live, text, text)
    __import__("coder").window(w.order(["--permission-mode", "default"], words), at)
    live.answer(say(f"Το Claude Code ξεκίνησε στον φάκελο {at.name}. Ό,τι σε ρωτήσει, το απαντάς εσύ.", f"Claude Code started in {at.name}. What it asks, you answer."))


def table(live, text: str) -> None:
    """The table in the window that is in front, read from one picture of it."""
    import once
    import point
    once.window = lambda live_, h, most=1500, around=None, side=0: HOST.picture(most)
    t = plain(text)
    point.grab(live, text if re.search(r"κειμενο|\btext\b|excel|csv", t) else "excel " + text, 0)


def language(live, text: str) -> None:
    if not text.strip():
        return live.answer(say("Μιλάμε: ", "We speak: ") + lang.OWN.get(lang.CODE, lang.CODE) + "\n" + "\n".join(f"/{say('γλώσσα', 'language')} {c}  {n}" for c, n in lang.OWN.items() if c in ("el", "en", "fr", "de", "es", "it", "pt")))
    word = plain(text).strip()
    code = word if word in lang.KNOWN else lang.parse(f"speak {word}") or lang.parse(f"μιλα {word}")
    if not code:
        raise Stop(say("Δεν κατάλαβα τη γλώσσα", "I did not understand the language"))
    if os.environ.get("CLAUDEDIVE_LANG"):
        raise Stop(say("Η γλώσσα είναι ορισμένη στο CLAUDEDIVE_LANG αυτού του υπολογιστή", "The language is set by CLAUDEDIVE_LANG on this computer"))
    lang.choose(code)
    live.answer(say(f"Από εδώ και πέρα {lang.OWN.get(code, code)}. Ξανανοίγω σε λίγο.", f"{lang.OWN.get(code, code)} from now on. I open again in a moment."))
    HOST.again()


def update(live, text: str) -> None:
    """The same questions and checks as on Windows. The files are put in place by the installer of the new version, which keeps the old one when something fails."""
    import io
    import tempfile
    import zipfile

    import commands
    import update as up
    if plain(text).strip() in ("off", "οχι", "κλειστα", "stop", "on", "ναι", "ανοιχτα"):
        return up.do(live, text, 0)
    live.show(say("Κοιτάω για νέα έκδοση", "Looking for a new version"))
    tag, notes = up.newest()
    if not tag:
        return live.answer(say(f"Έχεις την πιο νέα έκδοση, την {up.VERSION}", f"You have the newest version, {up.VERSION}"))
    if not live.sure("update", f"ClaudeDive {up.VERSION} → {tag.lstrip('v')}\n{notes}\n" + say(f"Από github.com/{up.REPO}. Οι ρυθμίσεις σου μένουν.", f"From github.com/{up.REPO}. Your settings stay.")):
        raise Stop(say("Εντάξει, έμεινε όπως ήταν", "All right, it stays as it was"))
    live.show(say("Κατεβάζω τη νέα έκδοση", "Downloading the new version"))
    try:
        z = zipfile.ZipFile(io.BytesIO(commands.fetch(f"https://codeload.github.com/{up.REPO}/zip/refs/tags/{tag}", 150_000_000, lambda: live.turn == 0)))
    except (OSError, zipfile.BadZipFile):
        raise Stop(say("Δεν κατέβηκε, δοκίμασε ξανά", "Not downloaded, try again")) from None
    with tempfile.TemporaryDirectory(dir=KEEP) as d:
        renew(z, tag, Path(d))
    live.answer(say(f"Μπήκε η {tag.lstrip('v')}. Ξανανοίγω σε λίγο.", f"{tag.lstrip('v')} is in. I open again in a moment."))
    HOST.again()


def renew(z, tag: str, new: Path) -> None:
    import commands
    import update as up
    for i in z.infolist():
        path = i.filename.partition("/")[2]
        if (path.startswith("app/") or path == "server/server.py") and not i.is_dir() and commands.good(path) and (i.external_attr >> 16) & 0o170000 != 0o120000:
            f = new / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(z.read(i))
    at = new / "app" / "scripts"
    it = (at / "unix.py").read_text(encoding="utf-8") if (at / "unix.py").exists() else ""
    if up.number((re.search(r'^VERSION = "([^"]*)"', it, re.M) or ["", ""])[1]) != up.number(tag):
        raise Stop(say("Τα αρχεία δεν είναι της έκδοσης που λένε, δεν άλλαξα τίποτα", "The files are not of the version they claim, I changed nothing"))
    run = lambda py, *x: subprocess.run([py, *x], cwd=new, capture_output=True, text=True, errors="replace", timeout=900, stdin=subprocess.DEVNULL)
    if " 0 problems" not in run(sys.executable, str(at / "selfcheck.py")).stdout:
        raise Stop(say("Η νέα έκδοση δεν πέρασε τον έλεγχό της, δεν άλλαξα τίποτα", "The new version did not pass its check, I changed nothing"))
    base = next((str(x) for n in (f"python{sys.version_info[0]}.{sys.version_info[1]}", "python3") if (x := Path(sys.base_prefix) / "bin" / n).exists()), "")
    if not base:
        raise Stop(say("Δεν βρήκα την Python με την οποία μπήκα. Τρέξε το install.sh της νέας έκδοσης.", "I did not find the Python I was installed with. Run install.sh of the new version."))
    r = run(base, str(at / "unix_setup.py"), "--yes")
    if r.returncode or "✓" not in r.stdout:
        raise Stop(say("Η εγκατάσταση δεν τελείωσε, έμεινε η παλιά έκδοση: ", "Installing did not finish, the old version stayed: ") + (r.stdout.strip().splitlines() or ["?"])[-1].strip()[:160])


def learn(live, name_: str) -> None:
    """The last job gets a name, and /recipes does it again or makes it a file for a friend."""
    kinds = ("do", "ask", "web", "site")
    with live.server.LOCK:
        last = next((x for x in sorted(live.server.JOBS.values(), key=lambda x: x["born"], reverse=True) if x["kind"] in kinds and x["state"] == "done"), None)
    if not last:
        raise Stop(say("Δεν βρήκα δουλειά που μόλις έγινε, για να τη μάθω", "I found no job that was just done, to learn it"))
    if last.get("strict"):
        raise Stop(say("Η τελευταία δουλειά ήταν συνταγή άλλου. Μένει στη λίστα ως δική του.", "The last job was a recipe of somebody else. It stays on the list as theirs."))
    if not live.sure("learn", f"{name_}\n{last['text']}", say("Να το θυμάμαι με αυτό το όνομα;", "Shall I remember it by this name?")):
        raise Stop(say("Εντάξει, δεν το κράτησα", "All right, not kept"))
    live.keep["routines"] = {**live.keep.get("routines", {}), name_: last["text"]}
    live.keep["kinds"] = {**live.keep.get("kinds", {}), name_: last["kind"]}
    live.save()
    live.answer(say(f"Το έμαθα. Γράψε /recipes run {name_} για να το ξανακάνω, ή /recipes share {name_} για αρχείο.", f"Learned. Write /recipes run {name_} to do it again, or /recipes share {name_} for a file."))


def recipe(live, order: str) -> None:
    """What recipes.py starts. When somebody else wrote it, it works in one window that the person chooses, and every single step waits for a yes."""
    strict, own = bool(live.brain.closed), live.keep.get("routines", {})
    if strict:
        n, _, what = live.brain.closed.partition("\n")  # exactly what stood in the question
    else:
        n = next((x for x in own if order.endswith((f"«{x}»: {own[x]}", f"“{x}”: {own[x]}"))), "") or next((x for x in own if x in order and order.endswith(own[x])), "")
        what = own.get(n, "")
    if not what:
        raise Stop(say("Δεν τη βρήκα. Γράψε /recipes για να δεις ποιες έχεις", "Not found. Write /recipes to see which you have"))
    HOST.task("do" if strict else live.keep.get("kinds", {}).get(n, "do"), what, strict)
    live.answer(say(f"Ξεκινάω: {n}", f"I begin: {n}"))


ENDED = ("done", "failed", "stopped")


def numbered(server, day: str) -> list[tuple[int, dict]]:
    """Every job of the day has its number from its beginning on, so a job that ends later moves no other."""
    import retry
    with server.LOCK:
        jobs = [j for j in sorted(server.JOBS.values(), key=lambda x: x["born"]) if time.strftime("%Y-%m-%d", time.localtime(j["born"])) == day and not retry.view(j["text"])]
        n = max((j.get("no", 0) for j in jobs), default=0)
        for j in jobs:
            if "no" not in j:  # it keeps the number that was shown once, also when the oldest are deleted
                n += 1
                j["no"] = n
                if j["state"] in ENDED:  # the others are written again when they end
                    try:
                        server.keep(j)
                    except Exception:  # noqa: BLE001 - a full disk must not hide the list
                        pass
        return [(j["no"], j) for j in jobs]


def center(server, waves, version: str, rights, want) -> None:
    """/control: its buttons are commands, and they come in as if the person had written them."""
    import center as c
    import retry
    old = getattr(waves, "center", None)
    if not waves.on:
        raise Stop(say("Αυτό θέλει τα εφέ στην οθόνη. Άνοιξέ τα στις /άδειες.", "This needs the effects on the screen. Turn them on in /permissions."))
    if old and old.poll() is None:
        raise Stop(say("Είναι ήδη ανοιχτό", "It is open already"))

    def run():
        waves.center = waves.show("center", pipe=True)
        return waves.center

    def give(ask: bool) -> dict:
        day, has = time.strftime("%Y-%m-%d"), rights()
        some = [(n, j) for n, j in numbered(server, day) if j["state"] in ENDED]
        return c.facts(Live.keep, Live.keep.get("model") or "haiku", (sum(r["on"] for r in has), len(has)), [[n, time.strftime("%H:%M", time.localtime(j["born"])), j["text"].splitlines()[0][:120], j["state"]]
                       for n, j in reversed(some)], version, ask)
    c.open_(run, give, want)


def history(server, me: dict, live=None, how: str = "") -> str:
    """The jobs of today with their numbers; "3 again" does one more time what the person wrote then."""
    import retry
    day = time.strftime("%Y-%m-%d")
    words = {"done": say("έγινε", "done"), "failed": say("δεν έγινε", "did not work"), "stopped": say("σταμάτησε", "stopped")}
    some = [(n, j) for n, j in numbered(server, day) if j["state"] in words and j is not me]
    if some and live and (m := re.search(r"\d+", how)) or some and live and retry.again(how) == 0:
        n = retry.number(how)
        n = retry.again(how) if n is None else n
        at = int(m[0]) if n is None else n
        j = next((j for k, j in some if k == at), None) if at else next((j for _, j in reversed(some) if not j["text"].startswith("/")), some[-1][1])
        if j is None:
            raise Stop(say(f"Σήμερα δεν έχω κάνει κάτι με τον αριθμό {at}", f"I did nothing with the number {at} today"))
        if n is None:
            return f"{time.strftime('%H:%M', time.localtime(j['born']))} {j['text'][:600]} · {words[j['state']]}\n" + (j["seen"] + "\n" if j.get("seen") else "") + say(f"Για να γίνει πάλι: «κάν' το {at} ξανά».", f"To do it again: “do {at} again”.")
        if j.get("dry"):
            raise Stop(say("Αυτό ήταν μόνο δοκιμή, δεν έγινε. Για να γίνει, πες το κανονικά", "That was only a rehearsal, it was not done. To have it done, say it as a job"))
        if j.get("strict") or j.get("masked") or j["kind"] not in ("ask", "web", "site", "do", "tool"):
            raise Stop(say("Αυτό δεν μπορώ να το ξανακάνω μόνο από τα λόγια του. Πες το από την αρχή", "I cannot do this again from its words alone. Say it from the beginning"))
        if not live.sure("redo", say("Να το ξανακάνω;\n", "Do this again?\n") + (j.get("goal") or j["text"])):
            raise Stop(say("Εντάξει, δεν το ξανάκανα", "All right, I did not do it again"))
        HOST.task(j["kind"], j.get("goal") or j["text"], False)
        return say("Ξεκινάω", "I begin")
    return "\n".join(f"{n}. {time.strftime('%H:%M', time.localtime(j['born']))}  {j['text'].splitlines()[0][:80]} · {say('δοκιμή', 'rehearsed') if j.get('dry') else words[j['state']]}" for n, j in some) or say("Σήμερα δεν έκανα κάτι ακόμα", "I did nothing yet today")


def skill(live, how: str, which: str, job: str) -> None:
    """A job with a skill of the person. Claude gets its guide and only the folder of this job: no command of the skill runs."""
    import skills
    if not live.allowed("skills"):
        live.permit()
        raise Stop(say("Άνοιξε το «Τα skills μου» στις άδειες και πες το ξανά", "Turn on “My skills” in the permissions and say it again"))
    have = skills.find()
    if how == "list" or not have:
        return live.answer(skills.table(have))
    if len(job.strip()) < 3:
        raise Stop(say("Πες μου και τη δουλειά, όχι μόνο το skill", "Tell me the job too, not only the skill"))
    live.j["uses"] = "skills"  # it ends with that permission
    going = lambda: live.turn == 0
    live.show(say("Κοιτάω τα skills σου", "Looking at your skills"))
    x = skills.named(which, have) if which else None
    some = [x] if x else skills.pick(job + (f"\nThe skill they mean: {which}" if which else ""), have, going, 1, False)
    if not some:
        raise Stop(say(f"Δεν βρήκα skill για «{(which or job)[:40]}»", f"I found no skill for “{(which or job)[:40]}”"))
    live.keep["skills_last"] = [some[0].name, *(n for n in live.keep.get("skills_last", []) if n != some[0].name)][:5]
    live.save()
    said = live.server.DO["file"]({**live.j, "text": f"{job}\n\nThe person chose this guide of theirs for the job. Follow it as far as your tools allow; what it asks to run or install, leave out and say so.\n{skills.guide(some)}"})
    live.answer(said + "\n" + say(f"(με το skill {some[0].name})", f"(with the skill {some[0].name})"))
