"""Which Claude does the thinking: the models and the effort levels that this account really has, as Claude Code itself lists them, and how much of the plan is used.
Asking for the list sends no message and costs nothing. The address of the account is never read out of the answer."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time

import brain
import lang
import screen as s

say = lang.say
LEVELS = {"low": ("χαμηλη χαμηλα λιγη low niedrig faible baja bassa baixa", say("Χαμηλή", "Low"), say("Η πιο γρήγορη", "The fastest")),
          "medium": ("μεσαια μετρια medium mittel moyen media", say("Μεσαία", "Medium"), say("Λίγο πιο αργή, σκέφτεται περισσότερο", "A little slower, thinks more")),
          "high": ("υψηλη ψηλα πολλη high hoch haute alta", say("Υψηλή", "High"), say("Για δύσκολα, αργεί", "For hard things, slow")),
          "xhigh": ("πολυ-υψηλη xhigh extra-high", say("Πολύ υψηλή", "Extra high"), say("Αργεί αρκετά και ξοδεύει πιο πολύ από το πλάνο", "Quite slow, uses more of the plan")),
          "max": ("μεγιστη max maximum maximal massima maxima", say("Μέγιστη", "Max"), say("Η πιο αργή, ξοδεύει το πιο πολύ", "The slowest, uses the most"))}
KNOWN: dict = {}


def talk(message: str = "", wait: float = 30) -> list[dict]:
    """What Claude Code says at its start and, with a message, until its answer."""
    exe = shutil.which("claude")
    if not exe:
        raise s.Stop(say("Δεν βρήκα το Claude Code", "Claude Code is not installed"))
    if message:
        __import__("limits").guard()
    s.STATE.mkdir(exist_ok=True)
    p = s.tie(subprocess.Popen([exe, "-p", "--model", "haiku", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                                "--system-prompt", "Answer with ok."], cwd=s.STATE, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))
    end = threading.Timer(wait, p.kill)
    end.start()
    out = []
    try:
        p.stdin.write(json.dumps({"type": "control_request", "request_id": "a", "request": {"subtype": "initialize", "hooks": None}}) + "\n")
        if message:
            p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": message}}) + "\n")
        p.stdin.flush()
        for line in p.stdout:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            out.append(x)
            if x.get("type") == ("result" if message else "control_response"):
                break
    except OSError:
        pass
    finally:
        end.cancel()
        p.kill()
    return out


def mine(message: str = "") -> dict:
    """{'models': [...], 'plan': 'Claude Max', 'limits': {...}}; the list is kept for ten minutes."""
    if not message and KNOWN.get("models") and time.time() - KNOWN["at"] < 600:
        return KNOWN
    limits = {}
    for x in talk(message):
        if x.get("type") == "control_response":
            r = (x.get("response") or {}).get("response") or {}
            some = [m for m in r.get("models") or [] if isinstance(m, dict) and re.fullmatch(r"[a-z0-9][a-z0-9.\[\]-]{1,60}", str(m.get("value"))) and m["value"] != "default"]
            KNOWN.update(commands=[c for c in r.get("commands") or [] if isinstance(c, dict)][:300], version=r.get("claude_code_version"), models=some, plan=str((r.get("account") or {}).get("subscriptionType") or "")[:30], at=time.time())
        elif x.get("type") == "rate_limit_event":
            limits = x.get("rate_limit_info") or {}
            __import__("limits").saw(x)
    return {**KNOWN, "limits": limits}


def title(m: dict) -> str:
    return "".join(c for c in str(m.get("displayName") or m["value"]) if c.isprintable())[:40]


def same(model: str, m: dict) -> bool:
    return model in (m["value"], m.get("resolvedModel"))


def find(text: str, models: list[dict]) -> dict | None:
    """'opus', 'όπους 5.5', 'claude-sonnet-5-5' -> one of these models. Without a number the newest of its family."""
    t = s.plain(text).replace(",", ".")
    if x := next((m for m in models if t.strip() in (m["value"], s.plain(title(m)))), None):
        return x
    family = next((n for n, words in brain.MODELS.items() if re.search(words, t)), "")
    if not family:  # a family that came out after this version of ClaudeDive
        family = next((w for m in models for w in re.findall(r"[a-z]{4,}", s.plain(title(m))) if w not in ("claude", "default", "recommended") and re.search(rf"\b{w}\b", t)), "")
    some = [m for m in models if family and family in s.plain(title(m))]
    if number := re.search(r"\d+(?:[. ]\d+)?", t):
        n = number[0].replace(" ", ".")
        return next((m for m in some if re.search(rf"(?<![\d.]){re.escape(n)}(?![\d.])", title(m))), None)
    return some[0] if some else None


def options(live, which: str) -> list[list[str]]:
    """The rows of the list in the field: what is shown, a word about it, what is sent."""
    here = lambda yes: say("Τώρα · ", "Now · ") if yes else ""
    if which == "local":
        return __import__("local").rows(live)
    if which in ("tv", "home"):
        return __import__(which).rows(live)
    if which == "pet":
        return [[say("Έλα", "Come"), say("Βγαίνει στην οθόνη", "It comes to the screen"), "come"], [say("Κάτσε", "Sit"), say("Μένει στη γωνία", "It stays in the corner"), "sit"], [say("Περπάτα", "Walk"), say("Περνάει από κάτω", "It walks along the lower edge"), "walk"],
                [say("Άλλαζε χρώματα", "Change colours"), say("Και με λόγια: κόκκινο, μπλε", "Also in words: red, blue"), "rainbow"], [say("Κρύψου για σήμερα", "Hide for today"), say("Γυρίζει αύριο", "It is back tomorrow"), "hide today"], [say("Κρύψου", "Hide"), say("Ώσπου να το φωνάξεις", "Until you call it"), "hide"]]
    if which == "computer":
        return [[say("Τι τον βαραίνει;", "What slows it?"), say("Επεξεργαστής και μνήμη ανά πρόγραμμα", "Processor and memory for each program"), "hogs"], [say("Κλείσε αυτό που κόλλησε", "Close what is stuck"), say("Ρωτάει πρώτα", "Asks first"), "stuck"],
                [say("Ήχος ανά πρόγραμμα", "Volume of each program"), say("Και με λόγια: χαμήλωσε το Spotify στο 30", "Also in words: turn Spotify down to 30"), "mixer"]]
    if which == "openrouter":
        return __import__("local").shelf()
    if which == "history":
        return __import__("today").rows(live)
    if which == "recipes":
        return __import__("recipes").rows(live)
    if which == "look":
        return __import__("look").rows()
    if which == "mode":
        return __import__("modes").rows(live)
    if which == "speed":
        now = live.keep.get("speed", 3.0)
        return [[n, here(abs(now - v) < .1) + about, code] for n, about, code, v in ((say("Αργά", "Slow"), say("Βλέπεις κάθε κίνηση", "You see every move"), "slow", 1.2), (say("Κανονικά", "Normal"), say("Όπως συνήθως", "As usual"), "normal", 3.0), ("Turbo", say("Όσο πιο γρήγορα γίνεται", "As fast as it goes"), "turbo", 6.0))]
    if which == "mcp":
        return __import__("joined").rows(live)
    if which == "plugin":
        return __import__("joined").plugins()
    if which == "continue":
        return __import__("work").rows()
    if which == "language":
        return [[n[0], here(code == lang.CODE) + code, code] for code, n in lang.KNOWN.items()]
    models, now = mine().get("models", []), live.brain.quick if live.brain else ""
    if which == "model":
        return [[title(m), here(same(now, m)) + str(m.get("description") or "")[:80], m["value"]] for m in models]
    m = next((m for m in models if same(now, m)), None)
    levels = (m.get("supportedEffortLevels") or []) if m else list(LEVELS)
    return [[level(x)[1], here(x == (brain.EFFORT or "low")) + level(x)[2], x] for x in levels if re.fullmatch(r"[a-z][a-z-]{1,19}", str(x))]


def level(x: str) -> tuple[str, str, str]:
    """A level that is not known here yet is shown under its own name."""
    return LEVELS.get(x) or (x, x.title(), say("Καινούριο επίπεδο του Claude", "A new level of Claude"))


def model(live, text: str) -> None:
    models = mine().get("models", [])
    if not models:
        raise s.Stop(say("Το Claude Code δεν μου έδωσε τα μοντέλα σου. Είσαι συνδεδεμένος;", "Claude Code did not give me your models. Are you signed in?"))
    now = next((title(m) for m in models if same(live.brain.quick, m)), live.brain.quick)
    names = ", ".join(title(m) for m in models)
    if not text:
        return live.answer(say(f"Δουλεύω με το {now}.\nΤο πλάνο σου έχει: {names}", f"I work with {now}.\nYour plan has: {names}"), hold=20)
    m = find(text, models)
    if not m:
        raise s.Stop(say(f"Το πλάνο σου δεν έχει «{text[:30]}». Έχει: {names}", f"Your plan does not have “{text[:30]}”. It has: {names}"))
    live.keep["model"] = m["value"]
    if brain.EFFORT and brain.EFFORT not in (m.get("supportedEffortLevels") or []):
        brain.EFFORT = live.keep["effort"] = ""
    live.save()
    live.brain.use(m["value"])
    threading.Thread(target=live.brain.warm, daemon=True).start()
    live.answer(say(f"Δουλεύω με το {title(m)}", f"I work with {title(m)}") + ("" if "haiku" in m["value"] else say(". Στα κλικ είναι πιο αργό από το Haiku.", ". For clicks it is slower than Haiku.")))


def effort(live, text: str) -> None:
    rows = options(live, "effort")
    if not rows:
        raise s.Stop(say("Αυτό το μοντέλο δεν έχει επίπεδα σκέψης", "This model has no effort levels"))
    t = s.plain(text).strip().replace(" ", "-")
    want = next((x for x, w in LEVELS.items() if t == x or t in w[0].split()), t)
    if not text or want not in [r[2] for r in rows]:
        return live.answer(say("Πόσο σκέφτομαι: ", "How much I think: ") + level(brain.EFFORT or "low")[1] + say("\nΜπορείς να πεις: ", "\nYou can say: ") + ", ".join(r[0] for r in rows), hold=14)
    brain.EFFORT = live.keep["effort"] = "" if want == "low" else want
    live.save()
    live.brain.use(live.brain.quick)
    threading.Thread(target=live.brain.warm, daemon=True).start()
    live.answer(say("Πόσο σκέφτομαι: ", "How much I think: ") + f"{level(want)[1]}. {level(want)[2]}.")


def usage(live, text: str = "") -> None:
    """The limits come only with an answer, so this sends one word to the smallest model."""
    if text and __import__("limits").say_so(live, text):
        return
    if __import__("local").ON:
        return live.answer(say("Δουλεύει δικό σου μοντέλο, χωρίς όρια.", "A model of your own is working, without limits."))
    live.show(say("Κοιτάω τα όριά σου", "Looking at your limits"), "work")
    turn = live.turn
    got = mine("ok")
    if live.turn != turn:  # stopped meanwhile
        return
    windows, lines = got["limits"].get("unifiedWindows") or {}, []
    for key, name in (("five_hour", say("5 ώρες", "5 hours")), ("seven_day", say("Εβδομάδα", "Week")), ("seven_day_opus", say("Εβδομάδα, Opus", "Week, Opus")), ("seven_day_sonnet", say("Εβδομάδα, Sonnet", "Week, Sonnet"))):
        w = windows.get(key)
        if isinstance(w, dict) and isinstance(w.get("utilization"), (int, float)):
            used = round(max(0, w["utilization"]) * 100)
            back = time.strftime("%d/%m %H:%M", time.localtime(w["resetsAt"])) if isinstance(w.get("resetsAt"), (int, float)) else "?"
            lines.append(f"{name}: {'█' * min(10, round(used / 10))}{'░' * (10 - min(10, round(used / 10)))} {used}%" + say(f", ανανεώνεται {back}", f", renews {back}"))
    plan = (say("Πλάνο: ", "Plan: ") + got["plan"] + "\n") if got.get("plan") else ""
    live.answer(plan + ("\n".join(lines) or say("Ο λογαριασμός σου δεν δίνει όρια εδώ. Με κλειδί API πληρώνεις όσο χρησιμοποιείς.", "Your account gives no limits here. With an API key you pay for what you use.")), hold=24)


def check(live) -> None:
    """Once a day: a model that the plan no longer has is changed for the usual one, and the person hears it."""
    was = "" if __import__("local").ON else live.keep.get("model")
    models = mine().get("models", []) if was else []
    if was and models and not any(same(was, m) for m in models):
        new = next((m["value"] for m in models if "haiku" in m["value"]), models[0]["value"])
        live.keep["model"] = new
        live.save()
        live.brain.use(new)
        live.answer(say(f"Το {was} δεν υπάρχει πια στο πλάνο σου. Δουλεύω με το {new}.", f"{was} is no longer in your plan. I work with {new}."))


def do(live, name: str, text: str) -> None:
    if name in ("model", "effort") and __import__("local").ON:
        raise s.Stop(say("Τώρα δουλεύει το τοπικό μοντέλο. Γράψε /τοπικό για αλλαγή", "The local model is working now. Write /local to change it"))
    if not live.brain:
        raise s.Stop(say("Δεν βρήκα το Claude Code", "Claude Code is not installed"))
    {"model": lambda: model(live, text), "effort": lambda: effort(live, text), "usage": lambda: usage(live, text)}[name]()
