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
KNOWN = ("tv", "home", "model", "effort", "usage", "local", "openrouter", "team", "skills", "create", "download", "remove", "restore", "history", "doctor", "help", "ask", "meeting", "recipes", "replay", "rule", "preferences", "try", "pause", "resume")
TRIED: list = []  # the last rehearsal: the job, its window, when
OWN = {"home", "local", "openrouter"}  # their words may carry an address or a key: never kept with the job
KEEP = Path()
HOST = SimpleNamespace(replay=None, sure=lambda text: False, fill=lambda title, about, secret=False: None, rights=lambda: None, right=lambda name: False, effects=lambda: False, task=lambda name, what, strict: None, speech=Path())
WHOLE: dict[str, str] = {}  # the words of a job as they were written, only in memory
CHILDREN: list[subprocess.Popen] = []


# ---------- what the commands find instead of Windows
def tie(p: subprocess.Popen) -> subprocess.Popen:
    CHILDREN[:] = [x for x in CHILDREN if x.poll() is None] + [p]
    return p


def end() -> None:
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


def papers_home() -> Path:
    d = Path.home() / "ClaudeDive"
    d.mkdir(mode=0o700, exist_ok=True)
    return d


def place(which: str) -> Path:
    """The downloads or the desktop, by the name they have in the language of this computer."""
    if not MAC and (x := shutil.which("xdg-user-dir")):
        got = subprocess.run([x, {"downloads": "DOWNLOAD", "desktop": "DESKTOP"}[which]], capture_output=True, text=True, timeout=5).stdout.strip()
        if got and Path(got).is_dir() and Path(got) != Path.home():
            return Path(got)
    return Path.home() / {"downloads": "Downloads", "desktop": "Desktop"}[which]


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
    module("screen", Stop=Stop, plain=plain, hush=hush, tie=tie, STATE=work, SHOW=show, **{x: getattr(rules, x) for x in ("HARD", "HUSH", "KEYLIKE", "RISKY", "VAGUE")})
    module("brain", MODELS=rules.MODELS, EFFORT="", launch=launch)
    module("coder", home=papers_home, NAME=r"claude ?code")
    module("files", place=place)
    module("stage", Ear=object)
    module("laptop", say=say)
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
    links = maker = None
    LOCK = threading.Lock()

    def __init__(self, server, j: dict):
        self.server, self.j, self.said, self.brain = server, j, "", SimpleNamespace(quick=self.keep.get("model") or "haiku", use=self.use, warm=lambda: None, ask=self.ask)

    @property
    def turn(self) -> int:
        return 0 if self.server.going(self.j) else -1

    def use(self, model: str) -> None:
        self.brain.quick = model

    def ask(self, text: str, turn: int = 0) -> None:
        self.answer(self.server.DO["ask"]({**self.j, "text": text}))

    def allowed(self, what: str) -> bool:
        return HOST.right(what)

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
    if (e := str(Live.keep.get("effort") or "")) in ("medium", "high", "xhigh", "max"):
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


def rows() -> list[list[str]]:
    """For the list that opens with "/": the word, what it does, every word that finds it, and whether something has to be written after it."""
    import commands
    return [[commands.ALL[n][1] if lang.GREEK else n, commands.ALL[n][2], commands.ALL[n][0], bool(commands.ALL[n][3]) and n not in ("tv", "model", "effort", "local", "openrouter", "home", "doctor", "meeting", "recipes", "history")]
            for n in KNOWN if n in commands.ALL and n != "ask"]


# ---------- which command it is
def parse(text: str) -> tuple[str, str] | None:
    """('tv', 'louder|3') or None. Only what the person wrote or said comes here, never what a page or a file says."""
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
    if got := commands.parse(text):
        if got[0] in KNOWN:
            return got
        if text.lstrip().startswith("/"):
            raise Stop(say(f"Το /{commands.ALL[got[0]][1]} δουλεύει προς το παρόν μόνο στα Windows.", f"/{got[0]} works only on Windows for now."))
    if job := crew.parse(text):
        return "team", job
    if n := home.find(me, text):
        return "home", n
    if got := skills.parse(text):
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
    try:
        if what == "tv?":
            import tv
            what, rest = "tv", tv.guess(live, rest)
            if not rest:
                raise Stop(say("Δεν κατάλαβα τι να κάνω στην τηλεόραση", "I did not understand what to do on the TV"))
        if what == "skill" or what == "skills":
            skill(live, *(rest.split("\n", 2) if what == "skill" else ("list", "", "")))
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
        elif what == "history":
            live.answer(history(server, j))
        elif what == "help":
            live.answer("\n".join(f"/{commands.ALL[n][1] if lang.GREEK else n}: {commands.ALL[n][2]}" for n in KNOWN if n in commands.ALL))
        else:
            commands.do(live, what, rest, 0)
    except Stop as e:
        raise server.Stop(str(e) or say("Σταμάτησε", "Stopped")) from None
    return live.said or say("Έγινε", "Done")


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


def history(server, me: dict) -> str:
    day = time.strftime("%Y-%m-%d")
    words = {"done": say("έγινε", "done"), "failed": say("δεν έγινε", "did not work"), "stopped": say("σταμάτησε", "stopped")}
    with server.LOCK:
        some = [j for j in sorted(server.JOBS.values(), key=lambda x: x["born"]) if j["state"] in words and time.strftime("%Y-%m-%d", time.localtime(j["born"])) == day and j is not me]
    return "\n".join(f"{time.strftime('%H:%M', time.localtime(j['born']))}  {j['text'].splitlines()[0][:80]} · {words[j['state']]}" for j in some) or say("Σήμερα δεν έκανα κάτι ακόμα", "I did nothing yet today")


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
