"""Linux and Mac: folders, programs and sound of this computer, for the commands that are the same as on Windows (/tidy, /computer, undo, /tour).
There files.py, pc.py and duck.py ask Windows; here the same questions go to the system that is there. Nothing here asks Claude."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import lang
from rules import Stop, plain

say = lang.say
MAC = sys.platform == "darwin"
SEEN: dict = {}
KINDS = (("DOWNLOAD", "Downloads", "ληψεισ|λιψεισ|κατεβασμενα|downloads?"), ("DESKTOP", "Desktop", "επιφανεια εργασιασ|επιφανεια|desktop"), ("DOCUMENTS", "Documents", "εγγραφα|documents?"),
         ("PICTURES", "Pictures", "εικονεσ|φωτογραφιεσ|pictures?|photos"), ("MUSIC", "Music", "μουσικη|music"), ("VIDEOS", "Movies" if MAC else "Videos", "βιντεο|videos?|movies"))


# ---------- folders
def place(text: str) -> Path | None:
    """A folder of the system by the name people give it, in the language of this computer."""
    t = re.sub(r"^(?:φακελο[σ]?|folder|the|τον|την|τισ|τα|μου|my) | (?:folder|φακελο[σ]?|μου)$", "", plain(text or "").strip())
    for kind, name, words in KINDS:
        if re.fullmatch(words, t):
            if not MAC and (x := shutil.which("xdg-user-dir")):
                got = subprocess.run([x, kind], capture_output=True, text=True, timeout=5).stdout.strip()
                if got and Path(got).is_dir() and Path(got) != Path.home():
                    return Path(got)
            return Path.home() / name
    return None


def own(f: Path) -> Path:
    """Only inside the home folder of the person, and never in the hidden parts where programs keep their things."""
    home, real = Path(os.path.realpath(Path.home())), Path(os.path.realpath(f))
    inside = real.relative_to(home).parts if real.is_relative_to(home) else ()
    if not inside or any(p.startswith(".") for p in inside) or MAC and inside[0] in ("Library", "Applications"):
        raise Stop(say("Αυτόν τον φάκελο δεν τον πειράζω, είναι του συστήματος ή κάποιου προγράμματος", "I leave this folder alone, it belongs to the system or to a program"))
    return Path(f)


def free(f: Path) -> Path:
    """The same name, or with a number: nothing is ever written over."""
    n, out = 2, f
    while os.path.lexists(out):
        out, n = f.with_name(f"{f.stem} {n}{f.suffix}"), n + 1
    return out


def one(name: str, folder: bool | None = None, inside: Path | None = None) -> list[Path]:
    """The folder with this name: a known one, or one that lies at most two steps inside the known ones."""
    if at := place(name):
        if at.is_dir():
            return [at]
    want = re.sub(r"^(?:(?:τον?|την?|τα|the|φακελο[σ]?|folder) )+| folder$", "", plain(name).strip()).strip()
    some, exact = [], []
    for root in {p for k in ("desktop", "documents", "downloads", "pictures") if (p := place(k)) and p.is_dir()} | {Path.home()}:
        for at in (x for deep in ("*", "*/*") if deep == "*" or root != Path.home() for x in root.glob(deep)):
            try:
                if at.name.startswith(".") or at.is_symlink() or not at.is_dir():
                    continue
            except OSError:
                continue
            got = plain(at.name).strip()
            (exact if got == want else some if want and want in got else []).append(at)
    found = list(dict.fromkeys(exact or some))
    if len(found) == 1:
        return found
    if not found:
        raise Stop(say(f"Δεν βρήκα φάκελο «{name[:40]}»", f"I found no folder “{name[:40]}”"))
    raise Stop(say("Ταιριάζουν πολλοί: ", "Several fit: ") + ", ".join(str(x.relative_to(Path.home())) if x.is_relative_to(Path.home()) else str(x) for x in found[:5]))


def explorer() -> tuple[Path | None, list[Path]]:
    return None, []  # which folder a file manager shows is not asked here


# ---------- programs
CORE = re.compile(r"(?:systemd\S*|init|login\S*|xorg|xwayland|x|gnome-shell|mutter|muffin|cinnamon\S*|plasmashell|kwin\S*|kded\S*|ksmserver|xfce4-\S*|xfwm4|xfdesktop|mate-\S*|marco|lxqt-\S*|openbox|i3|sway|hyprland|picom|compton|gdm\S*|sddm\S*|lightdm\S*|"
                  r"dbus-\S*|pipewire\S*|wireplumber|pulseaudio|polkit\S*|gvfs\S*|at-spi\S*|xdg-\S*|ibus\S*|fcitx\S*|gnome-keyring\S*|ssh-agent|gpg-agent|bash|zsh|sh|fish|sudo|su|"
                  r"kernel_task|launchd|windowserver|loginwindow|finder|dock|systemuiserver|controlcenter|notificationcenter|spotlight|coreaudiod|cfprefsd|distnoted|universalaccessd|talagent|usernoted|wallpaperagent|windowmanager|"
                  r"python[\d.]*|claude|node|claudedive)", re.I)


def can(name: str) -> bool:
    return not CORE.fullmatch(name.strip())


def rows() -> list[tuple[int, str, float, int]]:
    """(pid, program, seconds of processor so far, MB) of the programs of this person."""
    out = []
    if not MAC and Path("/proc/self/stat").exists():
        tick, page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
        for d in Path("/proc").iterdir():
            if not d.name.isdigit():
                continue
            try:
                if d.stat().st_uid != os.getuid():
                    continue
                head, _, rest = (d / "stat").read_text(errors="replace").rpartition(")")
                part = rest.split()
                try:
                    name = Path(os.readlink(d / "exe")).name.removesuffix(" (deleted)")
                except OSError:
                    name = head.partition("(")[2]
                out.append((int(d.name), name, (int(part[11]) + int(part[12])) / tick, int((d / "statm").read_text().split()[1]) * page // 1_048_576))
            except (OSError, ValueError, IndexError):
                continue  # it ended meanwhile
        return out
    r = subprocess.run(["ps", "-U", str(os.getuid()), "-xo", "pid=,time=,rss=,comm="], capture_output=True, text=True, errors="replace", timeout=10).stdout
    for line in r.splitlines():
        if m := re.match(r"\s*(\d+)\s+(?:(\d+)-)?([\d:.]+)\s+(\d+)\s+(.+)$", line):
            sec = 0.0
            for x in m[3].split(":"):
                sec = sec * 60 + float(x)
            app = re.search(r"/([^/]+)\.app/", m[5])  # the first one: the helpers inside belong to it
            out.append((int(m[1]), app[1] if app else m[5].rsplit("/", 1)[-1], sec + int(m[2] or 0) * 86400, int(m[4]) // 1024))
    return out


def table() -> list[dict]:
    """Every program of now, its processes together, as pc.table() on Windows."""
    before, t = {(p, n): c for p, n, c, _ in rows()}, time.time()
    time.sleep(.9)
    out: dict[str, dict] = {}
    now = rows()
    took = time.time() - t
    for p, n, c, mb in now:
        if p == os.getpid():
            continue
        o = out.setdefault(n.lower(), {"name": n, "cpu": 0.0, "mb": 0, "pids": []})
        o["cpu"] += max(0.0, c - before.get((p, n), c)) / took / (os.cpu_count() or 1) * 100
        o["mb"] += mb
        o["pids"].append(p)
    return list(out.values())


def hogs() -> str:
    some = table()
    line = lambda x: f"{x['name']}: {x['cpu']:.0f}% CPU, {x['mb'] / 1024:.1f} GB" + ("" if can(x["name"]) else say(" (δεν το κλείνω εγώ)", " (I do not close this one)"))
    top = sorted((x for x in some if x["cpu"] >= 1), key=lambda x: -x["cpu"])[:4]
    big = [x for x in sorted(some, key=lambda x: -x["mb"])[:4] if x not in top]
    return "\n".join(map(line, top + big)) + say("\nΓια να κλείσει κάποιο: «τερμάτισε το …»", "\nTo end one: “kill …”")


def desk():
    if MAC:
        from backends.mac.desktop import desktop
    else:
        from backends.linux.pick import desktop
    return desktop


def born(pid: int) -> str:
    """The same number may belong to another program later."""
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5, env={**os.environ, "LC_ALL": "C", "TZ": "UTC"}).stdout.strip()


def alive(pid: int) -> bool:
    """False only when it is surely gone: the system says so, or it ended and waits to be cleared away."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout.strip()
    return not state.startswith("Z")


def polite(pid: int, windows: list[int]) -> None:
    """As its own X: it may ask to save."""
    if MAC:
        from AppKit import NSRunningApplication
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        app and app.terminate()
        return
    from Xlib import X, display
    from Xlib.protocol import event
    d = display.Display()
    try:
        root = d.screen().root
        for h in windows:
            root.send_event(event.ClientMessage(window=d.create_resource_object("window", h), client_type=d.intern_atom("_NET_CLOSE_WINDOW"), data=(32, [X.CurrentTime, 2, 0, 0, 0])),
                            event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        d.flush()
    finally:
        d.close()


def end(live, arg: str) -> str:
    """A program with a window, by its name: first its own X, with a yes; when it stays, ending it, with another."""
    want, d, some = plain(arg).replace(" ", ""), desk(), {}
    for h in d.windows():
        try:
            pid, exe, title = d.pid_of(h), d.exe(h), d.title(h)
        except Exception:  # noqa: BLE001 - it closed meanwhile, or it is a protected one
            continue
        if pid and (want in plain(exe).replace(" ", "") or want in plain(next((n for p, n, *_ in rows() if p == pid), "")).replace(" ", "")):
            some.setdefault(pid, [exe, title, []])[2].append(h)
    if not some:
        raise Stop(say(f"Δεν βρήκα ανοιχτό το {arg}", f"{arg} is not open"))
    if len(some) > 1:
        raise Stop(say("Ταιριάζουν δύο προγράμματα, πες το όνομά του", "Two programs fit, say its name"))
    (pid, (name, title, hs)), = some.items()
    if not can(name) or not can(next((n for p, n, *_ in rows() if p == pid), name)) or pid == os.getpid():
        raise Stop(say("Αυτό είναι του συστήματος ή δικό μου, δεν το κλείνω", "This belongs to the system or to me, I do not close it"))
    whose = born(pid)
    blind = not MAC and bool(os.environ.get("WAYLAND_DISPLAY"))  # nobody may press the X of another program there: one question, about ending it
    if not blind and not live.sure("close", f"{name}\n{title[:60]}", say("Του ζητάω να κλείσει, όπως με το Χ", "I ask it to close, as with its X")):
        raise Stop(say("Εντάξει, μένει ανοιχτό", "All right, it stays open"))
    if born(pid) != whose:
        raise Stop(say("Έκλεισε στο μεταξύ", "It closed meanwhile"))
    if not blind:
        polite(pid, hs)
    until = time.time() + (0 if blind else 6)
    while time.time() < until and alive(pid):
        time.sleep(.2)
    if not alive(pid) or not MAC and not blind and not {h for h in d.windows()} & set(hs):
        return say(f"Έκλεισε το {name}", f"{name} is closed")
    if not live.sure("kill", f"{name}\n{title[:60]}", say("Σε Wayland δεν μπορώ να πατήσω το Χ του. Αν το τερματίσω, ό,τι δεν έχεις αποθηκεύσει χάνεται", "On Wayland I cannot press its X. If I end it, what is not saved is lost") if blind else say("Είναι ακόμα ανοιχτό, ίσως σε ρωτάει κάτι. Αν το τερματίσω, ό,τι δεν έχεις αποθηκεύσει χάνεται", "It is still open, perhaps it asks you something. If I end it, what is not saved is lost")):
        raise Stop(say("Εντάξει, το αφήνω", "All right, I leave it"))
    if whose and born(pid) == whose:
        os.kill(pid, signal.SIGKILL)
        time.sleep(.6)
    return say(f"Τερματίστηκε το {name}", f"{name} was ended") if not alive(pid) else say(f"Το σύστημα δεν με άφησε να κλείσω το {name}", f"The system did not let me end {name}")


# ---------- how loud each program is
def sounds() -> list[dict]:
    """Linux: every program that plays, from PulseAudio or PipeWire. A Mac has no volume for each program, only Spotify and Music have one of their own."""
    if MAC:
        return [{"name": n, "app": n} for n in ("Spotify", "Music") if subprocess.run(["pgrep", "-x", n], capture_output=True).returncode == 0]
    x = shutil.which("pactl")
    if not x:
        return []
    r = subprocess.run([x, "list", "sink-inputs"], capture_output=True, text=True, errors="replace", timeout=8, env={**os.environ, "LC_ALL": "C"}).stdout
    out = []
    for part in re.split(r"(?m)^Sink Input #", r)[1:]:
        n, loud = re.match(r"\d+", part), re.search(r"Volume:.*?(\d+)%", part)
        name = re.search(r'application\.process\.binary = "([^"]+)"', part) or re.search(r'application\.name = "([^"]+)"', part)
        if n and loud and name:
            out.append({"id": n[0], "name": name[1], "now": int(loud[1]), "off": bool(re.search(r"(?m)^\s*Mute: yes", part))})
    return out


def script(app: str, what: str) -> str:
    r = subprocess.run(["osascript", "-e", f'tell application "{app}" to {what}'], capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise Stop(say(f"Το Mac δεν με άφησε να μιλήσω στο {app}. Δες Ρυθμίσεις → Απόρρητο → Αυτοματισμός.", f"The Mac did not let me talk to {app}. See Settings → Privacy → Automation."))
    return r.stdout.strip()


def level(live, name: str, way: str) -> str:
    import pc
    want = plain(pc.NICE.get(name, name)).replace(" ", "")
    some = [x for x in sounds() if want in plain(x["name"]).replace(" ", "")]
    if not some:
        raise Stop(say(f"Το {name} δεν βγάζει ήχο τώρα", f"{name} plays no sound now") if not MAC else
                   say("Στο Mac αλλάζω τον ήχο μόνο σε Spotify και Music, τα άλλα δεν έχουν δικό τους", "On a Mac I change the sound only of Spotify and Music, the others have none of their own"))
    new = lambda old: max(0, min(100, old + (20 if way == "up" else -20) if way in ("up", "down") else int(way)))
    before, now = [], 0
    for x in some:
        if MAC:
            old = int(float(script(x["app"], "get sound volume") or 0))
            now = 0 if way == "mute" else (live.LOUD.pop(x["app"], 60) if way == "back" else new(old))
            if way == "mute":
                live.LOUD[x["app"]] = old
            script(x["app"], f"set sound volume to {now}")
            before.append((x, old, False))
        else:
            before.append((x, x["now"], x["off"]))
            now = 0 if way == "mute" else x["now"] if way == "back" else new(x["now"])
            way in ("mute", "back") or subprocess.run(["pactl", "set-sink-input-volume", x["id"], f"{now}%"], timeout=8)
            subprocess.run(["pactl", "set-sink-input-mute", x["id"], "1" if way == "mute" else "0"], timeout=8)

    def undo() -> bool:
        for x, old, off in before:
            if MAC:
                script(x["app"], f"set sound volume to {old}")
            else:
                subprocess.run(["pactl", "set-sink-input-volume", x["id"], f"{old}%"], timeout=8)
                subprocess.run(["pactl", "set-sink-input-mute", x["id"], "1" if off else "0"], timeout=8)
        return True
    live.did, live.did_now = [(say(f"ήχος στο {some[0]['name']}", f"sound of {some[0]['name']}"), undo)], True
    return f"{some[0]['name']}: {now}%"


def mixer() -> str:
    some = sounds()
    if MAC:
        return "\n".join(f"{x['name']}: {script(x['app'], 'get sound volume')}%" for x in some) or say("Δεν τρέχει ούτε το Spotify ούτε το Music", "Neither Spotify nor Music is running")
    return "\n".join(f"{x['name']}: " + (say("σίγαση", "muted") if x["off"] else f"{x['now']}%") for x in some) or say("Κανένα πρόγραμμα δεν βγάζει ήχο τώρα", "No program plays sound now")


def computer(live, what: str, arg: str) -> None:
    if what == "level":
        return live.answer(level(live, *arg.split("|")))
    if what == "mixer":
        return live.answer(mixer())
    if what == "hogs":
        live.show(say("Κοιτάω τι τρέχει", "Looking what runs"), "work")
        return live.answer(hogs())
    if what == "stuck":
        raise Stop(say("Εδώ δεν βλέπω ποιο κόλλησε. Πες μου το όνομά του: «τερμάτισε το …»", "I can not see here which one hangs. Tell me its name: “kill …”"))
    live.answer(end(live, arg))


# ---------- the tour
def steps() -> list[tuple[str, str]]:
    return [(say("Βλέπω το παράθυρο που διαλέγεις, όταν με ρωτάς.", "I see the window you choose, when you ask."), "/" + say("κοίτα", "look")),
            (say("Κάνω πράγματα στα προγράμματά σου και σε σελίδες, με φωνή ή γράψιμο.", "I do things in your programs and on web pages, by voice or typing."), say("φτιάξε μου ένα site για τον φούρνο μου", "make a site for my bakery")),
            (say("Τακτοποιώ έναν φάκελο και το γυρίζω πίσω αν το θες.", "I sort a folder, and put it back when you want."), say("τακτοποίησε τις λήψεις", "tidy my downloads")),
            (say("Με το / βλέπεις όλες τις εντολές και τα skills σου.", "With / you see all commands and your skills."), "/" + say("βοήθεια", "help")),
            (say("Εσύ έχεις τον έλεγχο: πες «σταμάτα» και σταματάω. Πριν στείλω ή σβήσω κάτι, ρωτάω.", "You are in control: say “stop” and I stop. Before I send or delete something, I ask."), "/" + say("άδειες", "permissions"))]
