"""Linux and Mac: what coder.py, jobs.py, work.py, joined.py, remote.py and point.py ask of Windows. A window of the terminal with Claude Code in it, the project that is open in
VS Code, the clipboard, Remote Control. Nothing starts here without the yes that those files ask for, and Claude Code asks its own permissions in its own window.
  python works.py <file>     what runs inside the new terminal window"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

MAC = sys.platform == "darwin"
# the terminals of the usual desktops, and what each wants before the program
ROOMS = (("ptyxis", ["--"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]), ("xfce4-terminal", ["-x"]), ("mate-terminal", ["-x"]), ("kitty", []), ("alacritty", ["-e"]), ("foot", []),
         ("wezterm", ["start", "--"]), ("ghostty", ["-e"]), ("terminator", ["-x"]), ("kgx", ["--"]), ("x-terminal-emulator", ["-e"]), ("xterm", ["-e"]))


def say(greek: str, english: str) -> str:
    import lang
    return lang.say(greek, english)


def stop(greek: str, english: str):
    from rules import Stop
    return Stop(say(greek, english))


def exe() -> str:
    if not (x := shutil.which("claude")):
        raise stop("Δεν βρήκα το Claude Code", "Claude Code is not installed")
    return x


def window(order: list[str], at) -> None:
    """A visible terminal of its own. The order travels in a file that only this person can read, never through a shell."""
    import deck
    f = deck.KEEP / "work" / f"window-{time.time_ns()}.json"
    with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as o:
        json.dump({"order": [str(x) for x in order], "at": str(at), "mark": starting()}, o)
    inside, script = [sys.executable, str(Path(__file__).resolve()), str(f)], None
    try:
        if MAC:
            script = f.with_suffix(".command")
            with os.fdopen(os.open(script, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700), "w", encoding="utf-8") as o:
                o.write("#!/bin/sh\nexec " + shlex.join(inside) + "\n")
            start = ["/usr/bin/open", "-a", "Terminal", str(script)]
        else:
            start = next(([x, *before, *inside] for n, before in ROOMS if (x := shutil.which(n))), None)
            if not start:
                raise stop("Δεν βρήκα πρόγραμμα τερματικού. Βάλε ένα, π.χ. το gnome-terminal ή το xterm.", "I found no terminal program. Install one, for example gnome-terminal or xterm.")
        subprocess.Popen(start, cwd=str(at), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        end = time.time() + 15
        while f.exists() and time.time() < end:  # the new window takes the file away when it begins
            time.sleep(.1)
        if f.exists():
            raise stop("Το παράθυρο του τερματικού δεν άνοιξε", "The window of the terminal did not open")
    finally:
        f.unlink(missing_ok=True)
        script and script.unlink(missing_ok=True)


def run(file: str) -> int:
    """In the new window: the marks of the Claude that may have started ClaudeDive are taken off, a model of the person's own is given its address."""
    f = Path(file)
    x = json.loads(f.read_text(encoding="utf-8"))
    f.unlink()
    import unix
    unix.ready()
    import local
    env = {a: b for a, b in local.env().items() if not a.upper().startswith("CLAUDE") or local.ON and a == "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"}
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is for the program in the window
    far = x["order"][1:2] == ["remote-control"]
    meant = lambda: bool(x.get("mark")) and starting() == x["mark"] and unix.setting("code")  # an empty mark was already called off
    if far and not meant():  # called off meanwhile
        print(say("Ακυρώθηκε.", "It was called off."))
        return 1
    try:
        p = subprocess.Popen(x["order"], cwd=x["at"], env=env, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        if far:
            import nearby
            if not meant():
                p.kill()
                p.wait()
                return 1
            unix.server.write(note(), json.dumps({"pid": p.pid, "born": nearby.born(p.pid)}))
        got = p.wait()
        if far:
            note().unlink(missing_ok=True)
    except OSError as e:
        print(e)
        got = 1
    print("\n" + say("Τελείωσε. Πάτα Enter για να κλείσει.", "Finished. Press Enter to close."))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    try:
        sys.stdin.readline()
    except KeyboardInterrupt:
        pass
    return got


def project() -> Path:
    """The folder that VS Code had open last, else the folder of ClaudeDive."""
    import coder
    f = Path.home() / ("Library/Application Support/Code" if MAC else ".config/Code") / "User/globalStorage/storage.json"
    try:
        state = json.loads(f.read_text(encoding="utf-8")).get("windowsState", {})
        for x in [state.get("lastActiveWindow") or {}, *state.get("openedWindows", [])]:
            u = urlparse(str(x.get("folder", "")))
            if u.scheme == "file" and (p := Path(unquote(u.path))).is_dir():
                return p
    except (OSError, ValueError, AttributeError):
        pass
    return coder.home()


# ---------- the clipboard
def board() -> tuple[list[str], list[str], list[str]] | None:
    """(copy, paste, which kinds there are)"""
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        return ["wl-copy"], ["wl-paste", "--no-newline"], ["wl-paste", "--list-types"]
    if shutil.which("xclip"):
        x = ["xclip", "-selection", "clipboard"]
        return [*x, "-in"], [*x, "-out"], [*x, "-out", "-t", "TARGETS"]
    if shutil.which("xsel"):
        return ["xsel", "-b", "-i"], ["xsel", "-b", "-o"], []
    return None


def copy(text: str) -> None:
    b = (["/usr/bin/pbcopy"],) if MAC else board()
    if not b:
        raise stop("Για αντιγραφή βάλε το πρόγραμμα xclip (ή wl-clipboard)", "To copy, install the program xclip (or wl-clipboard)")
    try:
        # xclip stays alive behind and holds the text: its output must not be waited for
        subprocess.run(b[0], input=text.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=True, env={**os.environ, "LC_ALL": "en_US.UTF-8"} if MAC else None)
    except (OSError, subprocess.SubprocessError):
        raise stop("Δεν μπόρεσα να το αντιγράψω", "I could not copy it") from None


def copied() -> str:
    """The text on the clipboard. What a password manager marked as private is never read."""
    try:
        if MAC:
            import AppKit
            p = AppKit.NSPasteboard.generalPasteboard()
            if any(re.search(r"nspasteboard\.(?:Concealed|Transient)Type|onepassword", str(t), re.I) for t in p.types() or []):
                return ""
            return str(p.stringForType_(AppKit.NSPasteboardTypeString) or "")
        if not (b := board()):
            return ""
        get = lambda x: subprocess.run(x, capture_output=True, timeout=5, stdin=subprocess.DEVNULL).stdout.decode("utf-8", "replace")
        return "" if not b[2] or "passwordmanagerhint" in get(b[2]).lower() else get(b[1])[:200_000]
    except (OSError, ImportError, subprocess.SubprocessError):
        return ""


def pasted() -> str:
    """The text that was copied last, when it looks like an error."""
    t = copied().strip()[-6000:]
    return t if re.search(r"Traceback|\b\w*(?:Error|Exception)\b|\berror\b.*:|npm ERR|\bat .+:\d+|FAILED|panic:|[Ss]egmentation fault|command not found", t) else ""


# ---------- Remote Control
def note() -> Path:
    import deck
    return deck.KEEP / "remote.json"


def unknown():
    return stop("Δεν μπόρεσα να δω αν είναι ανοιχτό. Κλείσε το παράθυρο ClaudeDive-remote με το χέρι, αν υπάρχει", "I could not see whether it is on. Close the window ClaudeDive-remote by hand, if there is one")


def starting() -> str:
    """The mark of a Remote Control whose window is opening right now. Without the mark the window starts nothing, so taking it away calls it off."""
    try:
        x = json.loads(note().read_text(encoding="utf-8"))
        return str(x.get("starting", "")) if isinstance(x, dict) else ""
    except (OSError, ValueError):
        return ""


def state() -> tuple[list[int], bool]:
    """(the Claude Code that remote() started, whether that is surely all). run() writes its number and the moment it began, so nothing is guessed from how it was installed; the list of
    programs is a second look, and is always taken."""
    import nearby
    import remote
    found = set()
    r = subprocess.run(["ps", "-axo", "pid=,uid=,args="] if MAC else ["ps", "-eo", "pid=,uid=,args=", "ww"], capture_output=True, text=True, errors="replace", timeout=20)
    sure, lines = r.returncode == 0, r.stdout.splitlines()  # what comes below can only take the sureness away
    form = re.compile(rf"\s*(\d+)\s+(\d+)\s+(?:\S*/)?(?:node|bun|python3?(?:\.\d+)?)?\s*\S*claude\S* remote-control --name {remote.MARK} ", re.I)
    found |= {int(m[1]) for x in lines if (m := form.match(x + " ")) and int(m[2]) == os.getuid()}
    try:
        x = json.loads(note().read_text(encoding="utf-8"))
        if x.get("starting"):
            return sorted(found), False
        pid, began = int(x["pid"]), str(x["born"])
        if nearby.alive(pid):
            now = nearby.born(pid)
            if now and now == began or any(y.split(None, 1)[0] == str(pid) and f"--name {remote.MARK}" in y for y in lines if y.strip()):
                found.add(pid)
            elif not now or not began:
                sure = False
    except FileNotFoundError:
        pass
    except (OSError, ValueError, KeyError, TypeError):
        sure = False
    return sorted(found), sure


def running() -> list[int]:
    found, sure = state()
    if not found and not sure:  # never say that it is off without knowing
        raise unknown()
    return found


def tree(pids: list[int]) -> dict[int, str]:
    """These programs and everything they started: {number: the moment it began}."""
    import nearby
    r = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise unknown()
    pairs = [tuple(map(int, x.split())) for x in r.stdout.splitlines() if len(x.split()) == 2]
    all_, more = list(pids), list(pids)
    while more:
        more = [p for p, up in pairs if up in more and p not in all_]
        all_ += more
    return {p: nearby.born(p) for p in all_}


def remote_off() -> bool:
    """Ends it and what it started. True: something was running. Speaks up when something is left, or when it cannot be known."""
    import nearby
    begun = starting()
    if begun:
        note().unlink(missing_ok=True)
        time.sleep(1.5)  # a window that saw the mark a moment ago looks once more and ends its program
    had, sure = state()
    blind = None  # its children could not be listed: the ones that are known end first, then this is said

    def family(pids: list[int]) -> dict[int, str]:
        nonlocal blind
        try:
            return tree(pids)
        except (Exception, subprocess.SubprocessError) as e:  # noqa: BLE001 - whatever it was, the known ones still have to end
            blind = e
            return {p: nearby.born(p) for p in pids}
    gone = lambda p, b: not nearby.alive(p) or bool(b and (now := nearby.born(p)) and now != b)
    left = family(had) if had else {}
    for sign, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 3)):
        for pid in left:
            try:
                os.kill(pid, sign)
            except (ProcessLookupError, PermissionError):  # one that may not be ended stays in the list, and the others still end
                pass
        end = time.time() + wait
        while left and time.time() < end:
            left = {p: b for p, b in left.items() if not gone(p, b)}
            left and time.sleep(.2)
        if not left:
            break
        left = {**left, **family(list(left))}
    again, sure_now = state()
    if left or again:
        raise stop("Το Remote Control δεν έκλεισε. Κλείσε το παράθυρο ClaudeDive-remote με το χέρι.", "Remote Control did not close. Close the window ClaudeDive-remote by hand.")
    if blind or not sure_now or not had and not sure:
        raise unknown()
    if sure_now:
        note().unlink(missing_ok=True)
    return bool(had or begun)


def remote_do(live, text: str) -> None:
    import coder
    import lang
    import remote
    from rules import plain
    if re.match(r"(?:off|stop|end|close|disable|turn (?:it )?off|κλειστο|κλεισ\w*|σταματ\w*|απενεργοποι\w*|οχι|kleis\w*|aus|arret\w*|apaga\w*|spegni|deslig\w*)\b", plain(text).strip()):
        had = remote_off()
        return live.answer(say("Το Remote Control έκλεισε. Από το κινητό δεν γίνεται πια τίποτα εδώ.", "Remote Control is off. Nothing can be done here from the phone any more.") if had else say("Ήταν ήδη κλειστό", "It was already off"))
    if not live.allowed("code"):
        live.permit()
        raise stop("Άνοιξε το «Claude Code» στις άδειες και πες το ξανά", "Turn on “Claude Code” in the permissions and say it again")
    if running():
        return live.answer(say("Είναι ήδη ανοιχτό. Στο κινητό: εφαρμογή Claude, Code, ClaudeDive-remote.\nΓια κλείσιμο: /remote κλείσε", "It is already on. On the phone: Claude app, Code, ClaudeDive-remote.\nTo close it: /remote off"))
    program = exe()
    if not live.sure("claude", say("Remote Control: όποιος είναι συνδεδεμένος στον λογαριασμό σου στο Claude θα μπορεί να ζητάει δουλειές από αυτόν τον υπολογιστή, μέχρι να το κλείσεις.\nΌ,τι θέλει άδεια το ρωτάει στο κινητό.",
                                   "Remote Control: whoever is signed in to your Claude account can ask this computer for things, until you turn it off.\nWhatever needs a permission is asked on the phone.")):
        raise stop("Εντάξει, έμεινε κλειστό", "All right, it stays off")
    at = coder.home() / "Remote"
    at.mkdir(exist_ok=True)
    rules = "\n".join(x for x in remote.RULES.split("\n") if "screen-copilot" not in x)  # there is no such skill on this system
    (at / "CLAUDE.md").write_text(rules.replace("{language}", lang.NAME), encoding="utf-8")
    import secrets
    import unix
    mark = secrets.token_hex(8)
    unix.server.write(note(), json.dumps({"starting": mark}))
    try:
        window([program, "remote-control", "--name", remote.MARK, "--permission-mode", "default", "--capacity", "3"], at)
    except BaseException:
        note().unlink(missing_ok=True)  # nothing is opening any more
        raise
    end, now = time.time() + 15, []
    while not now and time.time() < end and starting() == mark:
        time.sleep(.5)
        now = state()[0]
    now = now or (state()[0] if not starting() else [])
    time.sleep(1.5)
    if live.turn != 0 or not live.allowed("code"):
        remote_off()
        raise stop("Σταμάτησα, το Remote Control έμεινε κλειστό", "Stopped, Remote Control stays off")
    if not now or not running():
        remote_off()
        raise stop("Δεν άνοιξε. Δες τι γράφει το παράθυρό του, ή τρέξε μία φορά «claude» στο τερματικό και συνδέσου.", "It did not open. See what its window says, or run “claude” once in the terminal and sign in.")
    awake(now[0])
    live.answer(say("Άνοιξε. Αν ρωτήσει κάτι το παράθυρό του, απάντησε πριν φύγεις.\nΣτο κινητό: εφαρμογή Claude, Code, ClaudeDive-remote.", "It is on. When its window asks something, answer before you leave.\nOn the phone: Claude app, Code, ClaudeDive-remote."))


def awake(pid: int) -> None:
    """The computer does not fall asleep while it waits for the phone."""
    order = ["/usr/bin/caffeinate", "-i", "-w", str(pid)] if MAC else ["systemd-inhibit", "--what=sleep:idle", "--who=ClaudeDive", "--why=Remote Control", "tail", f"--pid={pid}", "-f", "/dev/null"]
    if shutil.which(order[0]):
        subprocess.Popen(order, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def opened(f: str) -> None:
    subprocess.Popen(["/usr/bin/open" if MAC else "xdg-open", str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def fit() -> None:
    """The files of Windows get these parts. Called once by deck.install, when "screen" and "files" are there."""
    import coder
    import deck
    coder.home, coder.project, coder.window = deck.papers_home, project, window
    import jobs
    jobs.exe = exe
    import dev
    dev.pasted = pasted
    import once
    once.copy, once.copied, once.empty = copy, copied, lambda: copy("")
    os.startfile = opened


if __name__ == "__main__":
    sys.exit(run(sys.argv[1]))
