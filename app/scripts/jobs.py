"""Work for Claude Code that runs in the background, and what its sessions are doing. Starting needs the person's yes with every word shown;
what a session asks later is answered by the person in its own window, never from here."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import coder
import laptop
import screen as s

say = laptop.say
CODE = coder.NAME
BACK = r"(?:στο|σε|in the|in) (?:παρασκηνιο|φοντο|background)"


def parse(raw: str) -> tuple[str, str] | None:
    """('start', words), ('cloud', words), ('list', ''), ('open', name) or ('app', '')."""
    t = s.plain(raw)
    if len(t) == len(raw) and (c := re.search(CODE, t)) and (m := re.compile(r"\b(?:στο|σε|in the|in) (?:cloud|κλαουντ|συννεφο|claude)(?! ?code)\b").search(t, c.end())):  # the microphone writes Claude for cloud
        left = " ".join((raw[:m.start()] + " " + raw[m.end():]).split())
        if (got := coder.parse(left)) and got[0] == "claude":
            return "cloud", got[1]
    if len(t) == len(raw) and re.search(CODE, t) and (m := re.search(rf"\b{BACK}\b", t)):
        left = " ".join((raw[:m.start()] + " " + raw[m.end():]).split())
        if (got := coder.parse(left)) and got[0] == "claude":
            return "start", got[1]
    t = re.sub(r"^(?:claude|και|λοιπον)[ ,]+(?=\S)(?!code|κοντ)", "", re.sub(r"\W+$", "", t))
    if re.search(rf"^(?:τι κανει|τι κανουν|πωσ παει|πωσ πανε|τελειωσε|τελειωσαν|δειξε(?: μου)?|what is|how is|is) .{{0,30}}(?:{CODE}|δουλειεσ (?:μου )?στο παρασκηνιο)(?: doing| done| going)?$", t):
        return "list", ""
    if m := re.search(rf"^(?:ανοιξε|δειξε|open|show)(?: μου)? (?:τη|την|the) (τελευταια |last )?(?:δουλεια|job)(?: (?:του |στο |of )?(?:{CODE}))?(?: (.{{2,40}}))?$", t):
        return "open", (m[2] or "").strip()
    if re.search(rf"^(?:συνεχισε|ανοιξε|βαλε|continue|open) (?:τη|την|the)?(?: τελευταια| last)? ?(?:συνομιλια|κουβεντα|συζητηση|conversation|session)(?: του| απο το| of)?(?: {CODE})? (?:στο|μεσα στο|in the) (?:claude )?(?:app|εφαρμογη|desktop)$", t):
        return "app", ""
    return None


def exe() -> str:
    import shutil
    x = shutil.which("claude.exe") or str(Path(shutil.which("claude.cmd") or "x").parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")
    if not Path(x).is_file():
        raise s.Stop(say("Δεν βρήκα το Claude Code", "Claude Code is not installed"))
    return x


def clean() -> dict:
    return {a: b for a, b in os.environ.items() if not a.upper().startswith("CLAUDE")}


def ask(*order: str, at: Path | None = None, wait: float = 40) -> str:
    try:
        p = subprocess.run([exe(), *order], cwd=at or coder.home(), env=clean(), capture_output=True, encoding="utf-8", errors="replace", timeout=wait, creationflags=0x08000000, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise s.Stop(say("Το Claude Code άργησε να απαντήσει", "Claude Code took too long to answer"))
    if p.returncode and "not trusted" in (p.stderr or "").lower():
        coder.window([exe()], at or coder.home())  # only the person answers that question
        raise s.Stop(say("Ρωτάει αν εμπιστεύεσαι τον φάκελο. Απάντησε εκεί και πες το ξανά", "It asks if you trust the folder. Answer there and say it again"))
    if p.returncode:
        raise s.Stop(say("Το Claude Code δεν το δέχτηκε", "Claude Code did not accept it"))
    return p.stdout


def sessions() -> list[dict]:
    try:
        got = json.loads(ask("agents", "--json", wait=20))
    except ValueError:
        return []
    return [x for x in got if isinstance(x, dict)] if isinstance(got, list) else []


def state(x: dict) -> str:
    """'busy', 'needs' or 'idle' from what Claude Code reports."""
    w = f"{x.get('status', '')} {x.get('state', '')} {x.get('waitingFor', '')}".lower()
    return "needs" if re.search(r"need|wait|block|permission", w) else "busy" if re.search(r"busy|work|run", w) else "idle"


def name(x: dict) -> str:
    return " ".join(str(x.get("name") or Path(str(x.get("cwd", ""))).name or "?").split())[:46]


def table() -> str:
    words = {"busy": say("δουλεύει", "working"), "needs": say("σε περιμένει", "waits for you"), "idle": say("τελείωσε ή περιμένει νέα δουλειά", "finished, or free")}
    rows = sorted(sessions(), key=lambda x: ["needs", "busy", "idle"].index(state(x)))
    if not rows:
        return say("Δεν τρέχει τίποτα στο Claude Code", "Nothing runs in Claude Code")
    return "\n".join(f"{name(x)}: {words[state(x)]}" for x in rows[:6]) + (say(f"\nκαι άλλα {len(rows) - 6}", f"\nand {len(rows) - 6} more") if len(rows) > 6 else "")


def start(text: str, sure) -> tuple[str, Path]:
    """The id of the new session and its own folder."""
    text = " ".join(text.lstrip("-").split())
    if not text:
        raise s.Stop(say("Πες μου τι να κάνει", "Tell me what it should do"))
    at = coder.project() if coder.HERE.search(s.plain(text)) else None
    if not sure("claude", text, str(at or coder.home())):
        raise s.Stop(say("Εντάξει, δεν το ξεκίνησα", "All right, not started"))
    new = at is None
    at = at or coder.fresh(text)
    if __import__("local").ON:  # with a local model it works in a window, where the person sees what it does
        coder.window([exe(), coder.inside(at, text) if new else text], at)
        return "", at
    before = {x.get("sessionId") for x in sessions()}
    __import__("limits").guard()
    ask("--bg", coder.inside(at, text) if new else text, at=at)
    end = time.time() + 12
    while time.time() < end:
        if x := next((x for x in sessions() if x.get("sessionId") not in before and x.get("kind") != "interactive"), None):
            return str(x.get("sessionId")), at
        time.sleep(0.8)
    return "", at


def cloud(text: str, sure) -> str:
    """A session on Anthropic's computers, in a window of its own: it goes on when this computer is off. It works on the project's GitHub repository."""
    text, at = " ".join(text.lstrip("-").split()), coder.project()
    if not sure("claude", "cloud: " + text, str(at)):
        raise s.Stop(say("Εντάξει, δεν το ξεκίνησα", "All right, not started"))
    coder.window([exe(), "--cloud", text], at)
    return say(f"Ξεκινά στο cloud: {at.name}", f"Starting in the cloud: {at.name}")


def follow(sid: str, tell, going) -> None:
    """Says once when it finished or needs the person. Runs in a thread of its own."""
    seen, end, missed = False, time.time() + 4 * 3600, 0
    while time.time() < end and going():
        time.sleep(12)
        try:
            x = next((x for x in sessions() if x.get("sessionId") == sid), None)
        except s.Stop:
            continue
        missed = 0 if x else missed + 1
        now = state(x) if x else "gone"
        if now == "needs":
            return tell(say(f"Το Claude Code σε ρωτάει κάτι: {name(x)}. Πες «άνοιξε τη δουλειά»", f"Claude Code asks you something: {name(x)}. Say “open the job”"))
        if now == "idle" or missed > 1:
            return tell(say("Το Claude Code τελείωσε", "Claude Code finished") + (f": {name(x)}" if x else "") + say(". Πες «άνοιξε τη δουλειά»", ". Say “open the job”"))


def show(want: str) -> str:
    """Opens a background session in a window of its own."""
    rows = [x for x in sessions() if x.get("kind") != "interactive"]
    rows.sort(key=lambda x: x.get("startedAt") or 0, reverse=True)
    x = next((x for x in rows if want and s.plain(want) in s.plain(name(x))), rows[0] if rows and not want else None)
    if not x:
        raise s.Stop(say("Δεν βρήκα δουλειά στο παρασκήνιο", "I found no job in the background"))
    coder.window([exe(), "attach", str(x.get("id") or str(x["sessionId"])[:8])], Path(x.get("cwd") or coder.home()))
    return say("Άνοιξε: ", "Opened: ") + name(x)


def app() -> str:
    at = coder.project()
    subprocess.Popen([exe(), "--desktop", "--continue"], cwd=at, env=clean(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return say(f"Ανοίγει στο Claude app: {at.name}", f"Opening in the Claude app: {at.name}")
