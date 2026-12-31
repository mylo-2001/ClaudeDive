"""Linux and Mac: one quiet thread for what ClaudeDive notices by itself. A short hello when something is connected, a reminder in focus, what happened while the person was away, and the
memory of the screen. The rules are those of arrivals.py, modes.py and recall.py; only the questions to the system are asked here. Nothing of it is written to the disk, and it goes to
Claude only when the person asks with /seen."""
from __future__ import annotations

import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import arrivals
import lang
import modes
import recall
from rules import Stop, hush, plain

say, MAC = lang.say, sys.platform == "darwin"
HIDDEN = re.compile(r"\b(?:incognito|inprivate|inkognito\w*|private|privat\w*|privee?|privad\w|privat\w|anonym\w*|anonim\w*|guest|gast|invitado|invite|ospite|convidado)\b|ανωνυμ|ιδιωτικ|επισκεπτ|navigation privee|en privado")
WEB = re.compile(r"browser|firefox|chrom|brave|edge|opera|vivaldi|safari|librewolf|\bzen\b|\barc\b|epiphany|gnome.web|falkon|konqueror|waterfox|floorp|midori|\borion\b|duckduckgo|pale.?moon|seamonkey|thorium|yandex|ungoogled|mullvad|\btor\b|"
                 r"qutebrowser|\bmin\b|nyxt|\bdia\b|comet|whale|iridium|icecat|basilisk|surf\b|luakit|dillo|netsurf|otter|slimjet|maxthon|puffin|\bcoc", re.I)
ALWAYS = re.compile(r"\btor\b|tor.?browser|torbrowser|mullvad", re.I)  # every window of these is a private one
FOX = re.compile(r"(?:.*[-\u2010-\u2015] )?(?:mozilla firefox|firefox (?:developer edition|nightly|esr)|firefox|librewolf)", re.S)  # an ordinary window; a private one has more words around the name, in every language
TELLS = re.compile(r"firefox|librewolf", re.I)  # these write it in the title of the window


def shy(title: str, app: str, names=()) -> bool:
    """A browser whose title does not surely say that this is an ordinary window. Asked of what the title says, not of words that mean private: those are different in every language."""
    every = " ".join(map(str, (app, *names)))
    return bool(WEB.search(every)) and (bool(HIDDEN.search(plain(title))) or not TELLS.search(every) or not FOX.fullmatch(plain(title).strip()))


def ask(*order: str, wait: float = 6) -> str:
    try:
        r = subprocess.run(order, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=wait)
        return r.stdout if not r.returncode else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------- what is connected
def kind(icon: str) -> str:
    icon = icon.lower()
    return next((k for w, k in (("head", "ears"), ("ear", "ears"), ("audio-card", "speaker"), ("speaker", "speaker"), ("phone", "phone"), ("gaming", "pad"), ("gamepad", "pad"), ("mouse", "mouse"), ("keyboard", "keys")) if w in icon), "blue")


def linux() -> dict[str, str]:
    out: dict[str, str] = {}
    if Path("/sys/class/bluetooth").is_dir():
        for x in re.findall(r"^Device (\S+) (.*)$", ask("bluetoothctl", "devices", "Connected"), re.M)[:20]:
            icon = re.search(r"Icon: (\S+)", ask("bluetoothctl", "info", x[0]))
            out[f"bt:{x[0]}"] = f"{kind(icon[1] if icon else '')}|{x[1]}"
    try:
        for x in Path("/proc/self/mounts").read_text(encoding="utf-8", errors="replace").splitlines():
            if m := re.match(r"\S+ (/(?:media|run/media)/\S+) ", x):
                at = re.sub(r"\\([0-7]{3})", lambda o: chr(int(o[1], 8)), m[1])
                out[f"usb:{at}"] = f"drive|{Path(at).name}"
    except OSError:
        pass
    power = Path("/sys/class/power_supply")
    for p in power.glob("*") if power.is_dir() else ():
        try:
            if (p / "type").read_text().strip() == "Mains" and (p / "online").read_text().strip() == "1":
                full = next((x.read_text().strip() for x in power.glob("BAT*/capacity")), "")
                if full:
                    out["plug"] = f"plug|{full}%"
        except OSError:
            continue
    for x in ask("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active").splitlines():
        name, _, what = x.rpartition(":")
        if "wireless" in what or "ethernet" in what:
            out[f"net:{name}"] = "net|" + name.replace("\\:", ":")
    return out


def mac() -> dict[str, str]:
    import json
    out: dict[str, str] = {}
    try:
        for part in json.loads(ask("/usr/sbin/system_profiler", "-json", "SPBluetoothDataType", wait=15) or "{}").get("SPBluetoothDataType", []):
            for x in part.get("device_connected") or []:
                for name, about in x.items():
                    out[f"bt:{about.get('device_address', name)}"] = f"{kind(str(about.get('device_minorType', '')))}|{name}"
    except (ValueError, AttributeError, TypeError):
        pass
    for x in re.findall(r" on (/Volumes/.+?) \((?!.*(?:nobrowse|read-only))", ask("/sbin/mount")):
        out[f"usb:{x}"] = f"drive|{Path(x).name}"
    batt = ask("/usr/bin/pmset", "-g", "batt")
    if "AC Power" in batt and (m := re.search(r"(\d+)%", batt)):
        out["plug"] = f"plug|{m[1]}%"
    if re.search(r"interface: (en\d+)", ask("/sbin/route", "-n", "get", "default")):
        out["net:on"] = "net|Wi-Fi"  # the name of the network is kept back by the Mac
    return out


class Door(arrivals.Door):
    every = 12.0 if MAC else 4.0

    def tick(self) -> None:
        if not self.busy and time.time() - self.at >= self.every and self.live.keep.get("hello") is not False:
            self.busy, self.at = True, time.time()
            threading.Thread(target=self.look, daemon=True).start()

    def scene(self) -> dict[str, str]:
        out = mac() if MAC else linux()
        try:
            import veil
            out |= {f"screen:{i}": "screen|" for i in range(1, len(veil.areas()))}
        except Exception:  # noqa: BLE001 - no display here
            pass
        return out


# ---------- how long nobody touched anything
def still() -> float:
    if MAC:
        import Quartz
        return float(Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateCombinedSessionState, 0xFFFFFFFF))
    global X
    if X is None:
        from Xlib import display
        X = display.Display()
    return X.screen().root.screensaver_query_info().idle / 1000


X = None


class Guard(threading.Thread):
    """What recall.find and recall.missed read (.rows, .report). app: the program; d: a function that gives the reader of windows."""

    def __init__(self, live, reader, closed, right, tell, open_):
        super().__init__(daemon=True)
        self.live, self.reader, self.closed, self.right, self.tell, self.open = live, reader, closed, right, tell, open_
        self.door, self.rows, self.off, self.drift, self.told = Door(live), deque(maxlen=recall.MOST), False, 0.0, 0.0
        self.gone, self.before, self.new, self.report, self.last = 0.0, set(), {}, None, (0, "", 0.0)
        self.no, self.lock = 0, threading.Lock()

    def forget(self) -> None:
        """At once, also while a window is being read: what that reading brings is of an older number and is thrown away."""
        with self.lock:
            self.no += 1
            self.rows.clear()
            self.gone, self.before, self.new, self.report, self.last = 0.0, set(), {}, None, (0, "", 0.0)

    def run(self) -> None:
        while not self.off:
            try:
                self.look(time.time())
            except Exception:  # noqa: BLE001 - a window went away, or there is no display; the thread has to live, it also clears the memory
                pass
            time.sleep(3)

    def front(self) -> tuple[int, str, str]:
        """The window in front, when it may be known at all."""
        d = self.reader()
        for h in getattr(d, "stack", d.windows)()[:40]:
            t, app, names = d.title(h), d.exe(h), d.names(h)
            if t.strip() == "screen-copilot":
                continue
            return (0, "", "") if self.closed(t, app, names) or ALWAYS.search(" ".join(map(str, (t, app, *names)))) or "ClaudeDive" in t else (h, t, app)
        return 0, "", ""

    def look(self, t: float) -> None:
        no, memory = self.no, self.right("recall") and self.right("look")
        if not memory and self.rows:
            self.forget()  # first of all, whatever happens below
        while self.rows and t - self.rows[0]["at"] > recall.HOURS:
            self.rows.popleft()
        self.door.tick()
        if not self.right("look"):
            self.forget()
            return
        calm = still()
        h, title, app = self.front()
        self.wander(h, title, app, t)
        self.away(t, calm)
        if not memory or not h or calm > 120 or modes.now(self.live) == "gaming" or (h, title) == self.last[:2] and t - self.last[2] < 30:
            return
        self.last = (h, title, t)
        got = self.words(h, title)
        if got is None:  # a browser that did not show whether it is a private window
            return
        text = recall.clean(got)
        now = self.front()
        if now[:2] != (h, title) or not (self.right("recall") and self.right("look")):  # another page came while it was read
            self.last = (0, "", 0.0)
            return
        with self.lock:
            if no == self.no:
                self.keep(t, app, title, text)

    def keep(self, t: float, app: str, title: str, text: str) -> None:
        if self.rows and self.rows[-1]["title"] == title and self.rows[-1]["app"] == app:
            old = self.rows[-1]
            old["to"], old["text"] = t, recall.clean([*old["text"].split(" · "), *text.split(" · ")])
            return
        self.rows.append({"at": t, "to": t, "app": app, "title": recall.clean([title]), "text": text, "url": ""})

    def words(self, h: int, title: str) -> list[str] | None:
        """The visible words, only where the program gives them to other programs anyway. Without them the title is enough, but not for a browser: only Firefox says
        "private" in the title of the window. The others show it in their own bar, so without that bar nothing is kept (None). Safari shows it nowhere."""
        import hands
        d, reach = self.reader(), None
        app = d.exe(h)
        every = " ".join(map(str, (app, *d.names(h))))
        web = bool(WEB.search(every)) and not TELLS.search(every)
        if ALWAYS.search(f"{title} {every}") or re.search(r"safari|orion", every, re.I) or WEB.search(every) and HIDDEN.search(plain(title)) or TELLS.search(every) and shy(title, app, d.names(h)):
            return None
        fine = lambda: not self.closed(t := reach.title(), app, d.names(h)) and not (HIDDEN.search(plain(t)) and WEB.search(every)) and not (TELLS.search(every) and shy(t, app, d.names(h)))  # the real title: the Mac gives the reader of windows only the name of the program
        try:
            kind_ = type("Quiet", (hands.Mac,), {"prompt": False}) if MAC else hands.Linux  # it never brings the question of the Mac by itself
            reach = kind_(d.pid_of(h), title, tuple(d.rect(h)), lambda t: self.closed(t, "", ()), **({"exact": d.exact(h)} if hasattr(d, "exact") else {}))
            if not fine():
                return None
            some = reach.rows()
            if not fine():  # another page came meanwhile
                return None
            if (web or reach.page and not TELLS.search(every)) and not self.open_(reach.title(), some):
                return None
            return [] if hands.secret(some) else [str(x["name"]) for x in some if x["kind"] in ("text", "button") and not x.get("secret")][:400]
        except Exception:  # noqa: BLE001 - this program tells nothing
            return None if WEB.search(every) or MAC or reach else []  # what was opened and then not read may be anything; on a Mac nobody could see the real title
        finally:
            reach and reach.close()

    def open_(self, name: str, some: list[dict]) -> bool:
        """An ordinary window of a browser: its own bar was seen, and neither the bar nor the full name says private. Not known is private."""
        shown = [plain(str(x["name"])) for x in some if x["kind"] != "text"]
        return not self.closed(name, "", ()) and not HIDDEN.search(plain(name)) and not any(HIDDEN.search(x) and len(x) < 90 for x in shown) and any(x["kind"] == "field" for x in some) and sum(x["kind"] == "button" for x in some) >= 5

    def wander(self, h: int, title: str, app: str, t: float) -> None:
        if modes.now(self.live) != "focus" or not h or not WEB.search(app) or not (m := modes.AWAY.search(title)):
            self.drift = 0.0
            return
        self.drift = self.drift or t
        if t - self.drift > 20 and t - self.told > 300:
            self.told = t
            self.tell(say(f"Είσαι σε focus και ξεχάστηκες στο {m[0].strip(' /')}. Γυρνάμε;", f"You are in focus and drifted to {m[0].strip(' /')}. Shall we go back?"))

    # --- while nobody was here
    def windows(self) -> dict[int, tuple[str, str]]:
        d, out = self.reader(), {}
        for h in d.windows()[:60]:
            try:
                t, app = d.title(h), d.exe(h)
                out[h] = ("" if self.closed(t, app, d.names(h)) or ALWAYS.search(" ".join(map(str, (t, app, *d.names(h))))) or HIDDEN.search(plain(t)) or hush(t) or shy(t, app, d.names(h)) or MAC else t[:90], app)
            except Exception:  # noqa: BLE001 - it closed meanwhile
                continue
        return out

    def away(self, t: float, calm: float) -> None:
        if not self.gone and calm > recall.REST:
            self.gone, self.before, self.new = t - calm, {h: x[0] for h, x in self.windows().items()}, {}
        elif self.gone and calm > 5:
            for h, (title, app) in self.windows().items():
                if h not in self.before or title != self.before[h] and re.search(r"error|σφαλμα|failed|απετυχ|complete|finished|ολοκληρ|done|100 ?%", plain(title)):
                    self.new.setdefault(h, (t, title, app))
        elif self.gone:
            since, self.gone = self.gone, 0.0
            self.report = {"from": since, "to": t, "windows": list(self.new.values()), "files": recall.Watch.files(since)}


# ---------- /mode
def launch(name: str) -> bool:
    """Starts an installed program by its name, never a command."""
    want = plain(name).strip()
    if not want or len(want) > 40:
        return False
    if MAC:
        some = [p for at in ("/Applications", "/System/Applications", str(Path.home() / "Applications")) for p in Path(at).glob("*.app")]
        p = next((p for p in some if plain(p.stem) == want), None) or next((p for p in some if want in plain(p.stem)), None)
        return bool(p) and subprocess.run(["/usr/bin/open", str(p)], capture_output=True, timeout=15).returncode == 0
    for exact in (True, False):
        for at in (Path.home() / ".local/share/applications", Path("/usr/share/applications"), Path("/var/lib/flatpak/exports/share/applications"), Path("/var/lib/snapd/desktop/applications")):
            for f in at.glob("*.desktop") if at.is_dir() else ():
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                n = plain((re.search(r"^Name=(.+)$", text, re.M) or ["", ""])[1]).strip()
                if n and "NoDisplay=true" not in text and (n == want if exact else want in n):
                    for order in (["gtk-launch", f.stem], ["gio", "launch", str(f)]):
                        try:
                            subprocess.Popen(order, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                            return True
                        except OSError:
                            continue
                    return False
    return False


def mode(live, text: str, pet) -> None:
    """focus, gaming, chill, off, and "focus + spotify": what it opens. pet(False) sends the creature away."""
    t = plain(text).strip()
    name, _, more = (x.strip() for x in (text.partition("+") if "+" in text else text.partition(" ")))
    if not t or modes.OFF.fullmatch(t):
        was = (live.keep.pop("mode", None) or {}).get("name")
        live.save()
        pet(True)
        return live.answer(say("Πάλι κανονικά", "Back to normal") if was else say("Δεν ήσουν σε λειτουργία. Υπάρχουν: focus, gaming, chill", "No mode was on. There are: focus, gaming, chill"))
    n = modes.named(plain(name))
    if not n:
        raise Stop(say("Πες focus, gaming, chill ή off", "Say focus, gaming, chill or off"))
    if more:
        some = [re.sub(r"^(?:να )?(?:μου )?(?:ανοιγει(?:σ)?|άνοιξε|ανοιξε|open) ", "", x.strip())[:40] for x in re.split(r",|\s+και\s+|\s+and\s+", more) if x.strip()][:5]
        live.keep["modes"] = {**live.keep.get("modes", {}), n: some}
        live.save()
        return live.answer(say(f"Στο {n} θα ανοίγω: ", f"In {n} I will open: ") + ", ".join(some))
    live.keep["mode"] = {"name": n, "at": time.time()}
    live.save()
    if n == "gaming":  # first of all: the microphone closes even if a program does not start
        live.rest()
        pet(False)
    lost = [x for x in live.keep.get("modes", {}).get(n, []) if not launch(x)]
    __import__("home").moment(live, n)
    said = {"focus": say("Focus. Αν ξεχαστείς κάπου, θα σου το θυμίσω.", "Focus. If you drift away, I remind you.") + ("" if live.allowed("look") else say(" Για αυτό άνοιξε στις άδειες το «Ένα παράθυρο που διαλέγεις».", " For that, turn on “A window you choose” in the permissions.")),
            "gaming": say("Καλό παιχνίδι! Κρύβομαι. Με ανοίγεις πάλι από το εικονίδιο ή με /mode off", "Have a good game! I hide. Open me again from the icon, or with /mode off"),
            "chill": say("Εντάξει, ησυχία", "All right, quiet")}[n]
    live.answer(said + (say("\nΔεν βρήκα: ", "\nNot found: ") + ", ".join(lost) if lost else ""))
