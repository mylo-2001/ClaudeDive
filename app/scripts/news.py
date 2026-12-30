"""What is new in the Claude of this account: models that came into the plan, and commands that a new Claude Code brought. /news shows them.
Claude Code itself gives the list, without a message and without cost, so nothing here has to be written anew when Anthropic adds something. The Claude app has no such list."""
from __future__ import annotations

import re
import time

import engines
import lang
import screen as s

say = lang.say
WORD = re.compile(r"[a-z][a-z0-9:-]{1,40}")
INSIDE = {"clear", "compact", "color", "rename", "focus", "context", "recap", "exit", "resume", "heapdump", "reload-skills", "reload-plugins", "workflow-launch-exec", "autocompact"}  # they only mean something in a talk that is already going on


def clean(t: object, most: int) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in str(t or "")).split())[:most]


def now() -> dict:
    """{'models': {name for the program: name to read}, 'commands': {name: what it does}, 'version': '2.1.358'}"""
    got = engines.mine()
    return {"models": {m["value"]: engines.title(m) for m in got.get("models") or []},
            "commands": {c["name"]: clean(c.get("description"), 160) for c in got.get("commands") or [] if isinstance(c, dict) and WORD.fullmatch(str(c.get("name"))) and c["name"] not in INSIDE},
            "version": clean(got.get("version"), 20)}


def fresh(live) -> tuple[list[str], dict]:
    """(new models, new commands) since the last look. The first look only remembers."""
    have, was = now(), live.keep.get("claude")
    if not have["models"]:
        return [], {}
    models, commands = [], {}
    if isinstance(was, dict) and was.get("models"):
        models = [name for name in dict.fromkeys(have["models"].values()) if name not in was["models"]]
        commands = {n: about for n, about in have["commands"].items() if n not in was.get("commands", {})} if was.get("commands") else {}
    if not isinstance(was, dict) or models or commands or was.get("version") != have["version"]:
        # what is missing today may be back tomorrow and is no news then
        old = was if isinstance(was, dict) else {}
        live.keep["claude"] = {"models": list(dict.fromkeys([*old.get("models", []), *have["models"].values()]))[-80:], "commands": {**old.get("commands", {}), **have["commands"]}, "version": have["version"],
                               "new": {"at": time.time(), "models": models, "commands": commands} if models or commands else old.get("new")}
        live.save()
    return models, commands


def words(models: list[str], commands: dict) -> str:
    out = []
    if models:
        out.append(say("Νέα μοντέλα στο πλάνο σου: ", "New models in your plan: ") + ", ".join(models) + say(". Γράψε /μοντέλο για να διαλέξεις.", ". Write /model to choose."))
    if commands:
        out.append(say("Νέες εντολές του Claude Code:", "New commands of Claude Code:") + "".join(f"\n/{n}" + (f": {about[:90]}" if about else "") for n, about in list(commands.items())[:6]) + ("\n…" if len(commands) > 6 else ""))
    return "\n".join(out)


def look(live) -> None:
    """Quietly, once a day. Each thing is told once."""
    if __import__("local").ON:
        return
    try:
        if text := words(*fresh(live)):
            live.answer(text)
    except (s.Stop, OSError, ValueError, KeyError, TypeError):
        pass  # tomorrow again


def find(live, word: str) -> str:
    """The command of Claude Code with this name, "" when there is none. A name that is not known yet is looked up at once, so a new one works on its first day."""
    w = word.strip("/ ").lower()
    if not WORD.fullmatch(w) or w in INSIDE:
        return ""
    have = (live.keep.get("claude") or {}).get("commands") or {}
    if w not in have:
        try:
            have = now()["commands"]
        except (s.Stop, OSError, ValueError, KeyError, TypeError):
            return ""
    return w if w in have else ""


def run(live, word: str, rest: str) -> None:
    """A command of Claude Code: it opens in its own window, in the project that is open, and asks there for its own permissions."""
    import coder
    import work
    if not live.allowed("code"):
        live.permit()
        raise s.Stop(say("Άνοιξε το «Claude Code» στις άδειες και πες το ξανά", "Turn on “Claude Code” in the permissions and say it again"))
    text = f"/{word} {' '.join(rest.split())[:4000]}".strip()
    at = coder.project()
    about = ((live.keep.get("claude") or {}).get("commands") or {}).get(word, "")
    if not live.sure("claude", text + (f"\n{about}" if about else ""), str(at)):
        raise s.Stop(say("Εντάξει, δεν το ξεκίνησα", "All right, not started"))
    coder.window(work.order(["--permission-mode", "default"], text), at)
    live.answer(say(f"Το Claude Code ξεκίνησε με /{word} στον φάκελο {at.name}. Ό,τι σε ρωτήσει, το απαντάς εσύ.", f"Claude Code started with /{word} in {at.name}. What it asks, you answer."))


def do(live, text: str = "") -> None:
    """/news: what came last, and all there is."""
    word, _, rest = text.strip().partition(" ")
    if word and (name := find(live, word)):
        return run(live, name, rest)
    live.show(say("Ρωτάω το Claude Code", "I ask Claude Code"), "work")
    models, commands = fresh(live)
    have, last = now(), ((live.keep.get("claude") or {}).get("new") or {})
    if not have["models"]:
        raise s.Stop(say("Το Claude Code δεν απάντησε. Είσαι συνδεδεμένος;", "Claude Code did not answer. Are you signed in?"))
    new = words(models or last.get("models") or [], commands or last.get("commands") or {})
    live.answer((new or say("Τίποτα καινούριο από την τελευταία φορά που κοίταξα.", "Nothing new since I last looked.")) + f"\n\nClaude Code {have['version']}\n" + say("Μοντέλα: ", "Models: ") + ", ".join(dict.fromkeys(have["models"].values()))
                + say("\nΕντολές του, γράφονται και εδώ: ", "\nIts commands, you can write them here too: ") + ", ".join(f"/{n}" for n in sorted(have["commands"])), hold=30)
