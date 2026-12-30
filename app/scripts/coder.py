"""VS Code and Claude Code: a prompt, a command, a new code file.
VS Code does not show other programs what is inside it, so nothing is ever typed or pressed in it blindly: an Enter could approve a question
of Claude Code. A draft goes in through Claude Code's own link; work starts in a window of its own, after a yes that shows every word of it."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, unquote, urlparse

import files
import laptop
import screen as s

say = laptop.say
NAME = r"(?:claude|cloud|κλο+υ?ν?[ντδ]+|κλωντ|κλωδ) ?(?:code|κοντ|κωντ|κωδ|κοουντ|κοουδ)"
# commands that the person types alone, whatever they said
DANGER = re.compile(r"\b(rm|rmdir|rd|del|erase|format|diskpart|shutdown|takeown|icacls|reg|regedit|bcdedit|vssadmin|cipher|sc|schtasks|runas|sudo|mkfs|dd|iex|invoke-expression|remove-\w+|clear-\w+|stop-computer|"
                    r"restart-computer|set-executionpolicy|set-mppreference|encodedcommand|frombase64string|prune|wipe)\b|--force|--hard|\bpush\b.* -f\b|clean -\w*f|skip-permissions|bypasspermissions|--no-verify|"
                    r"\b(irm|iwr|curl|wget)\b.*\||drop (table|database)|publish|deploy|\breset\b", re.I)
SOURCE = {".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".scss", ".json", ".md", ".sql", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".php", ".rb", ".kt", ".swift", ".vue", ".svelte", ".yml", ".yaml", ".xml", ".txt", ".sh", ".ps1"}


def parse(text: str) -> tuple[str, str] | None:
    """('claude', 'φτιάξε ένα site') from 'πες στο Claude Code να φτιάξει ένα site', or None."""
    raw = text.strip()
    t = s.plain(raw)
    for verb, rule in (("draft", rf"^(?:γραψε|βαλε|ετοιμασε|write|draft)(?: μου| ενα| το| a)* (?:prompt|προμπτ|προμτ|promt)(?: (?:στο|για το|στον|in|for) (?:{NAME}|vs ?code))?[\s:,]+(?:να |που |για |to |that )?(?P<x>.+)$"),
                       ("draft", rf"^(?:γραψε|βαλε|write|type)(?: μου)? (?:στο|στον|in|into|to) ?(?:{NAME}|vs ?code)[\s:,]+(?:να |that |to )?(?P<x>.+)$"),
                       ("claude", rf"^(?:πεσ|δωσε(?: μια)? εντολη|δωσε|ζητα|ζητησε|στειλε|tell|ask)(?: μια)?(?: στο| στον| απο το| το)? ?{NAME}[\s:,]+(?P<x>.+)$"),
                       ("claude", rf"^{NAME}[\s:,]+(?P<x>.{{4,}})$"),
                       ("command", r"^(?:τρεξε|εκτελεσε|γραψε|run|execute|type)(?: μου)? (?:στο|στη|in|in the) (?:terminal|τερματικο|cmd|powershell|γραμμη εντολων)[\s:,]+(?:(?:την )?εντολη )?(?P<x>[a-z].*)$"),
                       ("command", r"^(?:τρεξε|εκτελεσε|run|execute)(?: μου)?(?: (?:στο|in the) (?:terminal|τερματικο|vs ?code))?(?: (?:την|τη|the))?(?: (?:εντολη|command))?[\s:,]+(?P<x>(?:npm|npx|pnpm|yarn|node|python|py|pip|git|docker|uv|cargo|go|dotnet|php|composer|ls|dir|cd|code|claude|ffmpeg|ping|ipconfig|tracert|whoami|hostname|systeminfo|tree|echo|ver|where|tasklist|netstat|nslookup)\b.*)$")):
        if m := re.match(rule, t):
            return verb, raw[m.start("x"):].strip(" «»\"'")
    return None


def project() -> Path:
    """The folder that is open in the VS Code window the person used last."""
    f = Path(os.path.expandvars(r"%APPDATA%\Code\User\globalStorage\storage.json"))
    try:
        state = json.loads(f.read_text(encoding="utf-8")).get("windowsState", {})
        known = [unquote(urlparse(x["folder"]).path).lstrip("/") for x in [state.get("lastActiveWindow") or {}, *state.get("openedWindows", [])] if str(x.get("folder", "")).startswith("file:///")]
    except (OSError, ValueError):
        known = []
    title = next((s.title(h) for h in s.windows() if s.exe(h) == "code"), "")
    known = [Path(x) for x in known if Path(x).is_dir()]
    return next((x for x in known if x.name and x.name in title), known[0] if known else files.place("desktop"))


HERE = re.compile(r"\b(εδω|σε αυτο|στο ανοιχτο|στο ιδιο|σ αυτο|στο project|στο τωρινο|συνεχισε|διορθωσε|here|this project|the open|same project|continue|fix)\b")


def home() -> Path:
    """Where new work goes."""
    d = files.place("desktop") / "ClaudeDive"
    d.mkdir(parents=True, exist_ok=True)
    return d


def asking() -> bool:
    """VS Code shows a question in a window of its own."""
    b = s.ctypes.create_unicode_buffer(20)
    h = s.u.GetForegroundWindow()
    s.u.GetClassNameW(h, b, 20)
    return s.exe(h) == "code" and b.value == "#32770"


def fresh(text: str) -> Path:
    """A new folder in Desktop\\ClaudeDive with a short name from the task, so something new never mixes with open work. One place for all of
    them, so the person answers Claude Code's question about trust once, for that place, and never has it answered for them."""
    skip = r"(κανε|φτιαξε|δημιουργησε|κανει|φτιαξει|δημιουργησει|να|μου|ενα|εναν|μια|το|τη|την|τον|για|με|που|θελω|make|create|build|me|a|an|the|for|with|to|kane|mou|ena|gia)"
    words = [x for x in re.findall(r"\w+", text) if not re.fullmatch(skip, s.plain(x))][:4]
    f = files.free(home() / (" ".join(words)[:40].strip() or "ClaudeDive project"))
    f.mkdir()
    # the window stands in ClaudeDive itself, the one folder the person trusted; a file of its own makes it a new window each time
    (f / f"{f.name}.code-workspace").write_text(json.dumps({"folders": [{"path": ".."}]}), encoding="utf-8")
    return f


def inside(at: Path, text: str) -> str:
    return say(f"Δούλεψε μόνο μέσα στον φάκελο «{at.name}», που είναι καινούργιος για αυτή τη δουλειά.\n\n", f"Work only inside the folder “{at.name}”, made new for this task.\n\n") + text


def studio(at: Path | None) -> None:
    """A new VS Code window, in front, with this folder. The windows that are open stay as they are."""
    code = Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"))
    if not code.exists():
        raise s.Stop(say("Δεν βρήκα το VS Code", "VS Code is not installed"))
    before = {x for x in s.windows() if s.exe(x) == "code"}
    subprocess.Popen([str(code), "--new-window", *([str(f) if (f := at / f"{at.name}.code-workspace").exists() else str(at)] if at else [])], env={a: b for a, b in os.environ.items() if a != "ELECTRON_RUN_AS_NODE"})
    end = time.time() + 20
    while time.time() < end:
        if h := next((x for x in s.windows() if s.exe(x) == "code" and x not in before and s.title(x)), 0):
            time.sleep(2.5)  # its extensions start after the window
            s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
            return
        time.sleep(0.2)
    raise s.Stop(say("Άργησε να ανοίξει το VS Code", "VS Code took too long to open"))


def begin(at: Path) -> str:
    """Enter, only when the title of this new window says that Claude Code's own page is in front. While VS Code still asks the person
    something, the title does not change and nothing is pressed."""
    end = time.time() + 12
    while time.time() < end:
        if asking():
            return say("Εμπιστεύεσαι τον φάκελο; Πάτα Trust folder και μετά Enter", "Do you trust the folder? Press Trust folder, then Enter")
        h = s.u.GetForegroundWindow()
        if s.exe(h) == "code" and s.title(h).startswith("Claude Code") and at.name in s.title(h):
            time.sleep(1.5)  # the page fills in the words
            if s.u.GetForegroundWindow() == h and s.title(h).startswith("Claude Code"):
                s.u.keybd_event(13, 28, 0, 0)
                s.u.keybd_event(13, 28, 2, 0)
                late = time.time() + 4
                while time.time() < late:
                    if asking():
                        return say("Εμπιστεύεσαι τον φάκελο; Πάτα Trust folder", "Do you trust the folder? Press Trust folder")
                    time.sleep(0.1)
                return say(f"Ξεκίνησε, στον φάκελο «{at.name}»", f"Started, in “{at.name}”")
        time.sleep(0.2)
    return say(f"Νέο VS Code, φάκελος «{at.name}». Αν ρωτάει κάτι, απάντησέ του, και μετά Enter.", f"New VS Code, folder “{at.name}”. Answer what it asks, then press Enter.")


def window(order: list[str], at: Path) -> None:
    """A visible window of its own, without the marks of the Claude session that may have started the button."""
    import local
    env = {a: b for a, b in local.env().items() if not a.upper().startswith("CLAUDE") or local.ON and a == "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"}
    subprocess.Popen(order, cwd=at, env=env, creationflags=0x10)


def do(verb: str, text: str, sure, name: str = "", folder: str = "", here: bool = False) -> str:
    text = text.strip()
    if not text:
        raise s.Stop(say("Πες μου τι να γράψω", "Tell me what to write"))
    new = verb in ("draft", "claude") and not here and not folder and not HERE.search(s.plain(text))
    at = files.one(folder, True)[0] if folder else project()
    if verb == "draft":
        if new:
            at = fresh(text)
            studio(at)
            text = inside(at, text)
        os.startfile("vscode://anthropic.claude-code/open?prompt=" + quote(text[:6000]))
        if new:
            return begin(at)
        time.sleep(1.0)
        if h := next((x for x in s.windows() if s.exe(x) == "code" and not s.u.IsIconic(x)), 0):  # the link alone leaves VS Code behind other windows
            s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
        return say("Το έγραψα στο VS Code. Αν ρωτήσει, πάτα Open, και μετά Enter για να ξεκινήσει.", "It is in VS Code. If it asks, press Open, then Enter to start.")
    if verb == "claude" and new:  # an empty folder of its own, where Claude Code still asks before it does anything that matters
        at = fresh(text)
        studio(at)
        os.startfile("vscode://anthropic.claude-code/open?prompt=" + quote(inside(at, text)[:6000]))
        return begin(at)
    if verb == "claude":
        exe = shutil.which("claude.exe") or str(Path(shutil.which("claude.cmd") or "x").parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")
        if not Path(exe).is_file():  # not the .cmd: cmd.exe would read signs like & in the prompt as commands
            raise s.Stop(say("Δεν βρήκα το Claude Code", "Claude Code is not installed"))
        text = " ".join(text.lstrip("-").split())
        if not sure("claude", text, str(at)):
            raise s.Stop(say("Εντάξει, δεν το ξεκίνησα", "All right, not started"))
        window([exe, text], at)
        return say(f"Το Claude Code ξεκίνησε στον φάκελο {at.name}. Ό,τι σε ρωτήσει, το απαντάς εσύ.", f"Claude Code started in {at.name}. What it asks, you answer.")
    if verb == "command":
        if re.search(r"[\r\n\x00-\x1f]", text) or len(text) > 300:
            raise s.Stop(say("Μία εντολή τη φορά", "One command at a time"))
        if DANGER.search(text):
            raise s.Stop(say("Αυτή η εντολή μπορεί να σβήσει ή να αλλάξει πολλά. Τη γράφεις εσύ.", "That command can delete or change a lot. You type it yourself."))
        if not sure("command", text, str(at)):
            raise s.Stop(say("Εντάξει, δεν την έτρεξα", "All right, not run"))
        window(["powershell.exe", "-NoLogo", "-NoExit", "-Command", text], at)
        return say(f"Τρέχει σε δικό της παράθυρο, στον φάκελο {at.name}.", f"It runs in its own window, in {at.name}.")
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name).strip(" .") or "code.txt"
    if Path(clean).suffix.lower() not in SOURCE:
        raise s.Stop(say("Αυτό δεν είναι αρχείο κώδικα", "That is not a code file"))
    f = files.free(files.own(at / clean))
    f.write_text(text + "\n", encoding="utf-8")
    code = Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"))
    subprocess.Popen([str(code) if code.exists() else "notepad.exe", str(f)], env={a: b for a, b in os.environ.items() if a != "ELECTRON_RUN_AS_NODE"})
    return say("Έγραψα τον κώδικα: ", "Code written: ") + files.near(f)
