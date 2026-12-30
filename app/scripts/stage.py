"""A live scene on a whole monitor that changes with what the person says or sings and moves with the music of the computer.
  stage.py            opens it and reads sentences from the keyboard
The page is served only to this computer. The sound is measured in memory and never kept."""
from __future__ import annotations

import lang
import difflib
import ctypes
import http.server
import json
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import Future
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import screen as s

GREEK = lang.GREEK
TITLE = lang.say("ClaudeDive σκηνή", "ClaudeDive Visualizer")
# what it is called elsewhere: visualizer, visualiseur, visualizador, scène, Szene ... (plain letters)
ABROAD = re.compile(r"(?:claude,? )?(?:(?P<shut>close|stop|end|quit|exit|hide|turn off|ferme[rz]?|arrete[rz]?|quitte|schlie(?:ß|ss)e?|beende|stopp\w*|cierra|deten|para|chiudi|ferma|fecha|feche|encerra|pare|sluit|zamknij|kapat|закрои|inchide)"
                    r"|open|start|show(?: me)?|launch|play|turn on|ouvre[rz]?|lance[rz]?|demarre|montre(?:-| )?(?:moi)?|affiche|offne|starte?|zeig(?:e| mir)?|abre|inicia|muestra(?:me)?|pon|apri|avvia|mostra(?:mi)?|abra|inicie|open|toon|otworz|ac|открои|deschide)"
                    r"(?: (?:the|le|la|les|den|die|das|el|il|lo|o|a|de|het|mon|my|mein\w*|mi))? ?(?:l.)?(?:claudedive )?(?:visuali\w+|visualis\w+|visuals|scene|szene|escena|scena|cena|scenę|sahne\w*|sceny?|сцену)(?: (?:please|now|s.il te plait|maintenant|bitte|jetzt|por favor|ahora|per favore|adesso|agora))*[ .!]*")
MOST = {"planets": 9, "speed": 4, "zoom": 2.2, "sun": 3, "pulse": 1.5}  # every other number goes from 0 to 1
LEAST = {"sunx": -.8, "suny": -.35, "zoom": .6}
START = {"day": .12, "stars": .55, "nebula": .45, "galaxy": 0, "sun": 0, "sunx": 0, "suny": .1, "planets": 0, "speed": .5, "planet": 0, "aurora": 0, "clouds": .15, "lights": 0, "meteors": 0,
         "fireworks": 0, "storm": 0, "sea": 0, "mountains": 0, "city": 0, "forest": 0, "rain": 0, "snow": 0, "fire": 0, "fog": 0, "tint": 0, "zoom": 1, "pulse": 1,
         "sky1": "#1a1240", "sky2": "#7a4fa0", "glow1": "#7a4dff", "glow2": "#ff5fa8"}
COLORS = {"red": ("#4a0a16", "#e0453a"), "orange": ("#5a2410", "#ff9a4a"), "yellow": ("#6b4a08", "#ffd65a"), "green": ("#06301f", "#4fc98a"), "lightblue": ("#0d4a6b", "#9fe3f5"),
          "blue": ("#0a1c56", "#5a94f0"), "purple": ("#1f0f52", "#a274f0"), "pink": ("#54164a", "#ff8fc0"), "gray": ("#2b2e36", "#a9adb8"), "black": ("#020204", "#15151d")}

# ---------- words that need no thinking ----------
THINGS = [  # stem, what it means when it comes, what it means when it goes
    (r"πεφταστερ\w*|πεφτουν αστερια|meteors?|shooting stars", {"meteors": .9, "day": .05}, {"meteors": 0}), (r"αστερ\w*|αστρ\w*|stars?", {"stars": .9, "day": .06}, {"stars": 0}), (r"γαλαξι\w*|galax\w*", {"galaxy": 1, "stars": .6, "day": .04}, {"galaxy": 0}),
    (r"νεφελωμα\w*|nebula", {"nebula": 1, "day": .05}, {"nebula": 0}), (r"πλανητ\w*|planets?|ηλιακο συστημα", {"planets": 7, "sun": 1, "sunx": 0, "suny": .08, "day": .05}, {"planets": 0, "planet": 0}),
    (r"φεγγαρι\w*|moon", {"sun": 1.1, "day": .06, "sunx": .22, "suny": .22}, {"sun": 0}), (r"ηλιο[συν]?|sun", {"sun": 1.2, "day": .85, "sunx": .2, "suny": .24}, {"sun": 0}),
    (r"συννεφ\w*|clouds?", {"clouds": .75}, {"clouds": 0}), (r"βροχη\w*|rain", {"rain": .8, "clouds": .8}, {"rain": 0}), (r"χιονι\w*|snow", {"snow": .85}, {"snow": 0}),
    (r"καταιγιδα\w*|αστραπ\w*|κεραυν\w*|storm|lightning", {"storm": .9, "clouds": .9, "rain": .7, "day": .12}, {"storm": 0, "rain": 0}), (r"θαλασσα\w*|sea|ocean", {"sea": 1}, {"sea": 0}),
    (r"βουν\w*|mountains?", {"mountains": .9}, {"mountains": 0}), (r"πολη|city", {"city": .95}, {"city": 0}), (r"δασο\w*|δεντρα|forest|trees", {"forest": .9}, {"forest": 0}),
    (r"φωτια\w*|φλογ\w*|fire|flames", {"fire": .7}, {"fire": 0}), (r"πυροτεχνηματ\w*|βεγγαλικ\w*|fireworks", {"fireworks": .95, "day": .06}, {"fireworks": 0}), (r"σελασ|aurora", {"aurora": 1, "day": .04}, {"aurora": 0}),
    (r"φωτα|φωτακια|lights", {"lights": .7}, {"lights": 0}), (r"ομιχλη\w*|fog|mist", {"fog": .7}, {"fog": 0}),
    (r"νυχτα|βραδυ|night", {"day": .04, "stars": .6, "tint": 0}, None), (r"ηλιοβασιλεμα\w*|δυση|σουρουπο|sunset|dusk", {"day": .5, "sun": 1.5, "suny": -.02, "sunx": 0, "tint": 0}, None),
    (r"μερα|πρωι|daytime|day", {"day": .92, "sun": .9, "suny": .28, "tint": 0, "lights": 0}, None)]
ADD = r"(?:βαλ\w*|θελω|καν\w*|γιν\w*|φερ\w*|δειξ\w*|αναψ\w*|προσθεσ\w*|ριξ\w*|και|τωρα|μετα|να|εχει|υπαρχ\w*|με|μια|ενα|εναν|το|τα|τη|την|τον|τουσ|τισ|λιγ\w*|πολ\w*|μου|στο|στη|στον|στην|ουρανο|φοντο|εικονα|σκηνη|παρακαλω|ωραια|ωραιο|εκει|εδω|put|add|make|it|show|some|the|a|an|and|with|now|i|want|vale|kane|thelo)"
GO = r"(?:βγαλ\w*|σβησ\w*|διωξ\w*|χωρισ|αφαιρεσ\w*|κρυψ\w*|φυγ\w*|remove|without|no|hide|vgale)"
OPEN = re.compile(r"\b(?:ανοιξ\w*|ξεκιν\w*|δειξ\w*|φτιαξ\w*|βαλ\w*|καν\w*|start|open|show|anoikse|anikse)\b.*\b(?:σκ[ηι]ν(?:η|ησ|ει|ι|οι|εσ)|sk[ihy]n(?:h|i|ei|oi)|σκηνικο|visuali[sz]er|visuals?|βιζουαλ\w*|ζωντανη εικονα|live scene|skini|skhnh)\b")
SHUT = re.compile(r"\b(?:κλεισ\w*|σταματ\w*|τελοσ|βγεσ|κρυψ\w*|close|stop|kleise)\b.*\b(?:σκ[ηι]ν(?:η|ησ|ει|ι|οι|εσ)|sk[ihy]n(?:h|i|ei|oi)|σκηνικο|visuali[sz]er|visuals?|βιζουαλ\w*|skini|skhnh)\b")


def parse(t: str) -> str | None:
    """'open', 'open here', 'close' or None, from plain() letters."""
    if len(t.split()) > 10:
        return None
    if re.search(r"visual ?(?:studio|basic|code)", t):  # that is a program
        return None
    if m := ABROAD.fullmatch(t.strip()):
        return "close" if m["shut"] else "open"
    if SHUT.search(t):
        return "close"
    if OPEN.search(t) and not re.search(r"\bαρχει|τελευταια σκηνη|ταινια", t):
        return "open here" if re.search(r"\b(?:εδω|πρωτη οθονη|κυρια οθονη|here|main)\b", t) else "open"
    return by_ear(t)


def by_ear(t: str) -> str | None:
    """"ανηξη τσκινη": the microphone wrote it wrong. A word that sounds like "σκηνη" in a short sentence, and what stands before it."""
    from difflib import SequenceMatcher
    one = lambda x: re.sub(r"[ηυ]|ει|οι", "ι", x).replace("ω", "ο").replace("αι", "ε")  # what sounds alike is written alike
    like = lambda x, y: SequenceMatcher(None, one(x), one(y)).ratio()
    w = re.sub(r"[^\w ]", " ", t).split()
    if not 0 < len(w) < 7 or re.search(r"\b(?:τι|ωραια σκ|ταινια\w*|εργο|αρχει\w*|σκυλ\w*|κανε|κανεισ|πωσ|γιατι|αυτη|εκεινη)\b", t):
        return None
    at = next((i for i, x in enumerate(w) if len(x) > 3 and max(like(x, "σκηνη"), like(x, "τη" + "σκηνη")) >= .8), None)
    if at is None:
        return None
    if any(like(x, "κλεισε") >= .72 for x in w[:at]):
        return "close"
    if any(max(like(x, v) for v in ("ανοιξε", "ανοιξετη", "ανοιγε", "ξεκινα")) >= .66 for x in w[:at]):
        return "open"
    return "open" if at == len(w) - 1 and one(w[at]) in ("σκινι", "τσκινι") and len(w) < 5 else None  # only the name of it is left of the sentence


def quick(t: str) -> dict | None:
    """The change, when the sentence only names things of the scene: no waiting for Claude."""
    import tone
    t = " ".join(re.sub(r"[^\w ]", " ", t.replace("'", " ").replace("’", " ")).split())
    if not t or len(t.split()) > 12:
        return None
    if re.fullmatch(r"(?:βγαλ\w*|σβησ\w*|καθαρισ\w*|clear)(?: (?:τα|τη|την))? (?:ολα|παντα|οθονη|everything|all)|(?:απο την αρχη|start over)", t):
        return {"clear": True}
    away, rest, out, hit = bool(re.search(rf"\b{GO}\b", t)), t, {}, False
    if away and re.search(r"\b(?:βαλ\w*|καν\w*|θελω|φερ\w*|put|add|make)\b", t):
        return None  # something goes and something comes: Claude reads it
    if re.search(r"\b(?:οχι|δεν|μην?|αντι|αλλαξ\w*|καντα|καν τα|πιο|not|instead|change|more|less)\b", t):
        return None
    for stem, come, go in THINGS:
        if re.search(rf"\b(?:{stem})\b", rest):
            if away and go is None:
                return None
            out.update(go if away else come)
            rest, hit = re.sub(rf"\b(?:{stem})\b", " ", rest), True
    if not away:
        for name, stem in tone.STEMS:
            if re.search(rf"\b(?:{stem})\b", rest):
                deep, light = COLORS[name]
                out.update(tint=.8, sky1=deep, sky2=light, glow1=light)
                rest, hit = re.sub(rf"\b(?:{stem})\b", " ", rest), True
                break
    rest = re.sub(rf"\b(?:{ADD}|{GO}|χρωμα\w*|ολο|ολα|ολη|παλι)\b", " ", rest)
    return out if hit and not rest.split() else None


# ---------- Claude paints ----------
RULES = """You paint a live scene on a big screen while a person speaks or sings. You get the numbers of the scene now and their words. Answer with ONE line of JSON and nothing else. It begins with "new": true when the words bring a new subject, place, style, mood or group (the old picture is then emptied for you: give the whole new one, day, sky and figures), or "new": false when they add to the picture ("and a cat", "βάλε και ...") or change one detail; then only what changes.

Numbers, 0 to 1 unless said otherwise:
day (0 night, 0.5 sunset, 1 full day), stars, nebula, galaxy, clouds, aurora, meteors, fireworks, lights (soft lamps on a ceiling), storm (lightning), rain, snow, fire (flames from below), fog,
sea, mountains, city, forest (these four stand on the horizon), sun (0-3, its size; by night it is the moon), sunx (-0.8 to 0.8), suny (-0.35 low to 0.42 high), planets (0-9, they circle around the sun), speed (0-4, how fast they circle; 0.5 calm), planet (one big rocky planet with a ring in the middle),
zoom (0.6-2.2), pulse (0-1.5, how much it moves with the music), tint (0-1, how much the two sky colours below replace the natural sky)
Colours, "#rrggbb": sky1 (top of the sky), sky2 (at the horizon), glow1 and glow2 (nebula and light)
Figures (animals, people, machines, plants, objects; they are real 3D and move) stand in the same line beside the numbers, under the name "add" and nothing around it: "add": [{"id": "dragon", "what": "a flying red dragon", "n": 1, "act": "fly", "x": 0.5, "y": 0.4, "size": 0.5}]; at most 4 kinds, together at most 12. "remove": ["dragon"] takes one away, ["all"] takes all.
 "what": exactly a name from the list below when it fits (then it is there at once), else your own clear description in English, at most 14 words, with its colours; it is then built in about 15 seconds. "n" how many of it.
 "act": fly (circles through the air), swim, walk, sail (a boat on the sea), stand (on the ground), dance (to the music), play (they run about and pass a ball; all with "play" play together), chase (they run after each other), launch (a rocket takes off), spin, float (in the air). "x" 0 left - 1 right, "y" 0 top - 1 bottom (only for float, spin, fly, swim), "size" 0.12-0.8 of the height of the screen: 0.5 for one alone, 0.3 for two or three, 0.2 for five and more.
 "mood": only for claude and codex, their faces show it: "happy", "laugh", "wow", "sad", "angry", "love", "sleepy", "wink". Leave it out and the face changes by itself with what they do. To change only the face, give the same figure again with the same "id", "n", "act" and size.
 There at once: LIBRARY
"text": "words" writes at most 40 letters on the scene, only when they ask to write something. "clear": true empties the scene first.

What the words mean:
- An order ("make it day", "κάν' τα αστέρια", "πιο γρήγορα", "βγάλε τα φώτα"): do it. "Change them to stars" also sets to 0 what "them" was. "More" and "less" go from the number of now.
- A song or a poem ("the moonlight is fading", "βρέχει στη φτωχογειτονιά"): paint its picture softly, change two to five numbers, keep the rest.
- A mood ("something calm", "κάτι τρομακτικό"): choose the whole scene and its colours.
- Full day needs a sun: sun 0.9, suny 0.28, clouds 0.4, unless they say otherwise.
- "Five X and five Y play with each other": two kinds, each with its "n" and "act": "play". Claude (Claude Code) is "claude" (also "red claude", "blue claude" ...), ChatGPT, GPT, OpenAI and Codex are all "codex" in the list. What two figures do together, show with their acts and places.
- "Improvise", "do what you like", "surprise me": invent a whole picture with a small story, two or three kinds of figures from the list, fitting light and colours, and another one each time.
- Figures on the ground need ground: mountains 0.6, with forest, city, snow or sea when it fits.
- Two things never stand on the same place: choose x and y beside what is there. Under water there is no horizon: sea 0, fog 0.4, blue and green sky colours, fish and bubbles.
- Keep it beautiful: dark enough for light to glow, few things at a time, colours that fit. When a new main thing comes, lower what covers it. The big planet and the planets with a sun cover each other: only one of the two.
- Words with no picture in them, talk to other people, or sounds that make no sense: {"skip": true}
- A request about the computer, an app, the music player, a message or a question: {"pass": true}
The words come from a microphone that writes badly: a word that makes no sense is one that sounds like it."""


def flat(x: dict) -> dict:
    """The figures at their place, also when the model packed them into one more field ("figures": [{"add": [...]}])."""
    inner = x.pop("figures", None)
    for part in inner if isinstance(inner, list) else [inner]:
        if isinstance(part, dict):
            for k in ("add", "remove"):
                if isinstance(part.get(k), list):
                    x[k] = [*(x[k] if isinstance(x.get(k), list) else []), *part[k]]
            if "what" in part:
                x["add"] = [*(x["add"] if isinstance(x.get("add"), list) else []), part]
    return x


def clean(x: dict, now: dict) -> tuple[dict, list, list, str | None]:
    """Only known names, numbers inside their limits, colours and paths of the right form. What Claude writes is never run."""
    new = {}
    for k, v in x.items():
        if k in START and isinstance(START[k], str):
            if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
                new[k] = v.lower()
        elif k in START and isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
            new[k] = round(min(MOST.get(k, .8 if k == "sunx" else .42 if k == "suny" else 1), max(LEAST.get(k, 0), float(v))), 3)
    add, left = [], 12
    for a in (x["add"] if isinstance(x.get("add"), list) else [])[:4]:
        if not isinstance(a, dict) or not (what := " ".join(re.sub(r"[^\w' ,-]", " ", str(a.get("what") or a.get("id") or "")).split()).lower()[:140]):
            continue
        num = lambda k, lo, hi, d: min(hi, max(lo, float(a[k]))) if isinstance(a.get(k), (int, float)) and not isinstance(a.get(k), bool) else d
        n = min(left, int(num("n", 1, 10, 1)))
        if n:
            left -= n
            add.append({"id": re.sub(r"\W", "", str(a.get("id") or what))[:20] or "thing", "what": what, "n": n, "act": a.get("act") if a.get("act") in ACTS else "float", "mood": a.get("mood") if a.get("mood") in MOODS else "",
                        "x": num("x", .06, .94, .5), "y": num("y", .1, .9, .42), "size": round(num("size", .1, .85, .45 if n < 2 else .3 if n < 4 else .2), 3)})
    gone = [re.sub(r"\W", "", str(r))[:20] for r in x["remove"]] if isinstance(x.get("remove"), list) else []
    return new, add, gone, " ".join(str(x["text"]).split())[:40] if isinstance(x.get("text"), str) else None


ACTS = ("fly", "swim", "walk", "sail", "stand", "dance", "play", "chase", "launch", "spin", "float")
MOODS = ("happy", "laugh", "wow", "sad", "angry", "love", "sleepy", "wink")
MADE = Path.home() / ".claude" / "skills-data" / "figures.json"  # what Claude built on this computer: the next time it is there at once


class Figures:
    """3D figures as plain numbers (balls, limbs, sheets): those of the program, those built before, and new ones that a Claude designs."""

    def __init__(self, ready):
        self.all, self.ready, self.busy, self.lock = {}, ready, set(), threading.Lock()
        for f in (Path(__file__).with_name("figures.json"), MADE):
            try:
                self.all |= {k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if self.good(v)}
            except (OSError, ValueError, AttributeError):
                pass

    @staticmethod
    def name(what: str) -> str:
        return re.sub(r"^(?:an?|the|some)\s+", "", what.lower().strip())

    def near(self, what: str) -> str:
        """The figure of the list that these words mean ("a flying red dragon" is "red dragon"), or the words themselves. Another colour is another figure."""
        k = re.sub(r"\b(?:chat ?gpt|gpt|openai)\b", "codex", self.name(what))
        if k in self.all:
            return k
        w, paint = set(k.split()), {"red", "blue", "green", "yellow", "orange", "purple", "pink", "black", "white", "golden", "gold", "silver", "brown", "grey", "gray", "teal", "turquoise"}
        fit = [n for n in self.all if set(n.split()) <= w and not (w - set(n.split())) & paint and (w - set(n.split())) <= {"flying", "cute", "little", "small", "big", "happy", "playing", "running", "swimming", "dancing", "friendly", "a", "with", "wings", "standing", "walking", "round", "the", "funny", "cartoon", "large", "tiny"}]
        return max(fit, key=len, default=k)

    @staticmethod
    def good(x) -> bool:
        """Only parts and movements of the known form, numbers inside limits: it is data for the mesh, never code."""
        nums = lambda v, n: isinstance(v, list) and len(v) == n and all(isinstance(k, (int, float)) and not isinstance(k, bool) and abs(k) < 1000 for k in v)
        small = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
        if not isinstance(x, dict) or not isinstance(x.get("parts"), list) or not 2 <= len(x["parts"]) <= 90:
            return False
        for p in x["parts"]:
            if not isinstance(p, dict) or p.get("s") not in ("ball", "limb", "tube", "sheet", "box", "can", "ring"):
                return False
            r = p.get("r")
            if not (small(r, .001, 3) or p["s"] in ("ball", "box") and nums(r, 3) and all(.001 <= v <= 3 for v in r)):
                return False
            if any(k in p and not nums(p[k], 3) for k in ("at", "to", "rot")) or p["s"] == "limb" and not (nums(p.get("at"), 3) and nums(p.get("to"), 3)) or p["s"] == "can" and not small(p.get("h"), .001, 4):
                return False
            if p["s"] in ("tube", "sheet") and not (isinstance(p.get("pts"), list) and 2 <= len(p["pts"]) <= 40 and all(nums(q, 3 if p["s"] == "tube" else 2) for q in p["pts"])):
                return False
            if any(k in p and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(p[k])) for k in ("c", "c2")) or any(k in p and not small(p[k], 0, 3) for k in ("r2", "mid", "blend", "gloss", "glow", "round", "puff")):
                return False
        for m in (x.get("moves") or {}).values() if isinstance(x.get("moves") or {}, dict) else [None]:
            if not isinstance(m, dict) or any(k in m and not nums(m[k], 3) for k in ("at", "axis")) or any(k in m and not small(m[k], -400, 400) for k in ("deg", "speed", "phase", "rest")):
                return False
        w = x.get("wave")
        return not w or isinstance(w, dict) and all(small(w.get(k), -5, 5) for k in ("from", "amp", "waves", "speed"))

    def get(self, what: str) -> dict | None:
        """The figure, or None while it is being built."""
        k = self.near(what)
        if k in self.all:
            return self.all[k]
        with self.lock:
            if k not in self.busy and len(self.busy) < 3:
                self.busy.add(k)
                threading.Thread(target=self.build, args=(k,), daemon=True).start()
        return None

    def build(self, k: str) -> None:
        import brain
        p = None
        try:
            for _ in range(2):
                p, q, text, end = brain.launch("sonnet", "low", Path(__file__).with_name("sculptor.txt")), queue.Queue(), "", time.time() + 75
                threading.Thread(target=brain.Brain.read, args=(p, q), daemon=True).start()
                p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": k}}).encode() + b"\n")
                p.stdin.flush()
                while time.time() < end:
                    try:
                        line = q.get(timeout=.3)
                    except queue.Empty:
                        continue
                    if line is None:
                        break
                    text += line + "\n"
                p.kill()
                try:
                    x = json.loads(re.search(r"\{.*\}", text, re.S)[0])
                except (TypeError, ValueError):
                    continue
                if self.good(x):
                    x = {n: x[n] for n in ("parts", "moves", "wave") if n in x}  # nothing that was not checked
                    self.all[k] = x
                    with self.lock:
                        old = json.loads(MADE.read_text(encoding="utf-8")) if MADE.exists() else {}
                        MADE.write_text(json.dumps(dict(list({**old, k: x}.items())[-200:]), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                    return
        except (OSError, ValueError, s.Stop):
            pass
        finally:
            if p:
                p.kill()
            self.busy.discard(k)
            self.ready(k)


FREE = r"\bαυτοσχεδ\w*|\bαυτο ?σχεδ\w*|\b(?:οτι|ο τι) (?:θεσ|θελεισ)\b|\bεκπληξε με\b|\bimprovi[sz]e\b|\bsurprise me\b|\bautosxed\w*|\boti theleis\b"
DEEP = r"\b(?:κατω απο τη|μεσα στη) θαλασσα\b|\bβυθο\w*|\bυποβρυχι\w*|\bunder ?water\b|\bunder the sea\b|\bkato apo th thalassa\b"
MORE = r"\b(?:και|κι|βαλε|βαλτε|προσθεσε|ακομα|ακομη|επισησ|μαζι|τον|την|τουσ|τισ|τα|αυτο\w*|and|add|put|also|more|vale|kai|prosthese)\b"
FREE_END = r"\b(?:σταματα|φτανει|αρκει|αρκετα|μεινε|κρατα)\b.*(?:ετσι|αυτο|αυτοσχεδ\w*)|\bstop improvi\w*|\bstay\b"


class Painter:
    """A small Claude of its own: it only turns words into numbers."""

    def __init__(self):
        self.p, self.q, self.asked, self.lock, self.names = None, None, 0, threading.Lock(), list

    def warm(self) -> None:
        import brain
        with self.lock:
            if self.p and self.p.poll() is None and self.asked < 40:  # a long talk becomes slow: a fresh one after forty
                return
            self.stop()
            s.STATE.mkdir(exist_ok=True)
            f = s.STATE / "stage.txt"
            f.write_text(RULES.replace("LIBRARY", ", ".join(self.names())), encoding="utf-8")
            self.p, self.q, self.asked = brain.launch("haiku", "low", f), queue.Queue(), 0
            threading.Thread(target=brain.Brain.read, args=(self.p, self.q), daemon=True).start()

    def stop(self) -> None:
        if self.p:
            self.p.kill()
        self.p = None

    def ask(self, scene: dict, things: list, words: str, lately: list, wait: float = 14) -> dict:
        self.warm()
        q = self.q
        while not q.empty():
            q.get_nowait()
        now = {k: v for k, v in scene.items() if v}
        text = f"Scene now: {json.dumps(now)}\nThings on it: {', '.join(f"{x['n']} {x['what']} ({x['act']}, id {x['id']})" for x in things) or 'none'}\nTheir words before: {' | '.join(lately[-3:]) or 'none'}\nTheir words now: {words[:400]}"
        self.p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}).encode() + b"\n")
        self.p.stdin.flush()
        self.asked += 1
        end, found, all_ = time.time() + wait, {}, ""
        while time.time() < end:
            try:
                line = q.get(timeout=.1)
            except queue.Empty:
                continue
            if line is None:
                break
            all_ += line + "\n"
            if not found and (m := re.search(r"\{.*\}", all_, re.S)):
                try:
                    found = json.loads(m[0])
                except json.JSONDecodeError:
                    pass
        else:
            self.stop()  # it is still talking: the next words get a fresh one
        return flat(found) if isinstance(found, dict) else {}


# ---------- the sound of the computer ----------
class Meter:
    """Bass, middle, high and beat out of the sound of the last twentieth of a second."""
    N = 2048

    def __init__(self, rate: int):
        import numpy as np
        self.np, self.ring, self.win = np, np.zeros(self.N, np.float32), np.hanning(self.N)
        f = np.fft.rfftfreq(self.N, 1 / rate)
        self.bands = [(f > 35) & (f < 150), (f > 300) & (f < 2200), (f > 4000) & (f < 12000)]
        self.top, self.mean, self.beat, self.heard = [1e-4] * 3, 0.0, 0.0, 0.0

    def add(self, x) -> None:
        self.ring, self.heard = self.np.concatenate((self.ring, x))[-self.N:], time.time()

    def numbers(self) -> list[float]:
        np = self.np
        if time.time() - self.heard > .15:
            self.ring = np.zeros(self.N, np.float32)  # nothing plays: the system sends nothing
        spec, out = np.abs(np.fft.rfft(self.ring * self.win)) / self.N, []
        for i, b in enumerate(self.bands):
            v = float(np.sqrt((spec[b] ** 2).mean()))
            self.top[i] = max(v, self.top[i] * .9985, 2e-6)  # loud and quiet songs move the picture alike
            out.append(min(1.0, (v / self.top[i]) ** 1.3) if v > 3e-6 else 0.0)
        self.beat = 1.0 if out[0] > .45 and out[0] > self.mean * 1.35 and self.beat < .35 else self.beat * .86
        self.mean += (out[0] - self.mean) * .08
        return [round(v, 3) for v in (*out, self.beat)]


class Ear(threading.Thread):
    """Bass, middle, high and beat of whatever plays on the speakers (WASAPI loopback). Only four numbers leave this class."""

    def __init__(self):
        super().__init__(daemon=True)
        self.now, self.on, self.error = [0.0, 0.0, 0.0, 0.0], True, ""

    def run(self) -> None:
        while self.on:
            try:
                self.listen()
            except (OSError, ValueError) as e:
                self.error = str(e)[:80]
            self.now = [0.0] * 4
            time.sleep(1.5)  # headphones came or went: try again

    def listen(self) -> None:
        import numpy as np

        from laptop import Sound
        P, call, ref, ole = ctypes.c_void_p, Sound.call, ctypes.byref, ctypes.windll.ole32
        g = lambda t: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(t).bytes_le)
        ole.CoInitializeEx(None, 0)
        many, one, client, cap, fmt = P(), P(), P(), P(), P()

        def ok(hr: int, what: str) -> None:
            if hr < 0:
                raise OSError(f"{what} 0x{hr & 0xFFFFFFFF:08X}")
        ok(ole.CoCreateInstance(g("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, g("A95664D2-9614-4F35-A746-DE8DB63617E6"), ref(many)), "devices")
        ok(call(many, 4, ctypes.c_int(0), ctypes.c_int(0), ref(one)), "speaker")
        ok(call(one, 3, g("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"), ctypes.c_uint32(23), None, ref(client)), "client")
        ok(call(client, 8, ref(fmt)), "format")
        head = ctypes.string_at(fmt, 18)
        tag, ch, rate, bits = int.from_bytes(head[:2], "little"), int.from_bytes(head[2:4], "little"), int.from_bytes(head[4:8], "little"), int.from_bytes(head[14:16], "little")
        if bits != 32 or tag not in (3, 0xFFFE):
            raise ValueError("sound format")
        ok(call(client, 3, ctypes.c_int(0), ctypes.c_uint32(0x20000), ctypes.c_longlong(2_000_000), ctypes.c_longlong(0), fmt, None), "start")
        ok(call(client, 14, g("C8ADBD64-E71E-48A0-A4DE-185C395CD317"), ref(cap)), "capture")
        ok(call(client, 10), "run")
        meter, born = Meter(rate), time.time()
        try:
            while self.on:
                size = ctypes.c_uint32()
                ok(call(cap, 5, ref(size)), "sound went away")
                while size.value:
                    data, n, flags = P(), ctypes.c_uint32(), ctypes.c_uint32()
                    ok(call(cap, 3, ref(data), ref(n), ref(flags), None, None), "read")
                    if n.value:
                        x = np.zeros(n.value, np.float32) if flags.value & 2 else np.frombuffer(ctypes.string_at(data, n.value * ch * 4), np.float32).reshape(-1, ch).mean(1)
                        self.raw(x, rate)
                        meter.add(x)
                    call(cap, 4, n)
                    ok(call(cap, 5, ref(size)), "sound went away")
                self.now = meter.numbers()
                time.sleep(.025)
                if time.time() - born > 20 and self.moved(many, one, call, ref, P):
                    return
        finally:
            call(client, 11)
            for x in (cap, client, one, many):
                if x:
                    call(x, 2)
            ole.CoTaskMemFree(fmt)

    def raw(self, x, rate: int) -> None:
        """For meeting.py; here the sound itself is not used."""

    last_look = 0.0

    def moved(self, many, one, call, ref, P) -> bool:
        """Did the person choose other speakers?"""
        if time.time() - self.last_look < 3:
            return False
        self.last_look, new, a, b = time.time(), P(), ctypes.c_wchar_p(), ctypes.c_wchar_p()
        if call(many, 4, ctypes.c_int(0), ctypes.c_int(0), ref(new)):
            return True
        call(new, 5, ref(a)), call(one, 5, ref(b))
        other = a.value != b.value
        call(new, 2)
        return other


# ---------- the page ----------
class Stage:
    def __init__(self):
        self.one = threading.Lock()  # one question to the painter at a time
        self.scene, self.things, self.text = dict(START), [], ""
        self.on, self.voice, self.version, self.back, self.lately = False, 0.0, 0, [], []
        self.figures, self.free = Figures(self.fresh), 0
        self.painter, self.ear, self.web, self.window, self.turn = Painter(), None, None, None, 0
        self.painter.names = lambda: list(self.figures.all)[:140]

    def fresh(self, k: str) -> None:
        """A figure is ready: the page gets it. One that could not be built goes away."""
        if k not in self.figures.all:
            self.things = [x for x in self.things if self.figures.name(x["what"]) != k]
        self.version += 1

    def serve(self) -> int:
        stage, here = self, Path(__file__).parent
        page = lang.page((here / "stage.html").read_text(encoding="utf-8")).replace("/*FORMS*/", (here / "forms.js").read_text(encoding="utf-8")).replace("/*ACTS*/", (here / "acts.js").read_text(encoding="utf-8")).encode()
        self.key = secrets.token_urlsafe(18)

        class Page(http.server.BaseHTTPRequestHandler):
            def good(self) -> bool:
                u = urlsplit(self.path)
                return self.headers.get("Host", "").split(":")[0] == "127.0.0.1" and secrets.compare_digest(parse_qs(u.query).get("k", [""])[0], stage.key)

            def do_GET(self) -> None:
                path = urlsplit(self.path).path
                if not self.good() or path not in ("/", "/live"):
                    return self.send_error(404)
                self.send_response(200)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Type", "text/html; charset=utf-8" if path == "/" else "text/event-stream")
                if path == "/":
                    self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; worker-src blob:")
                    self.send_header("Content-Length", str(len(page)))
                    self.end_headers()
                    self.wfile.write(page)
                    return None
                self.end_headers()
                seen, quiet = -1, False
                try:
                    while stage.on:
                        if seen != stage.version:
                            seen = stage.version
                            self.wfile.write(f"event: scene\ndata: {json.dumps({'scene': stage.scene, 'shapes': [{**x, 'form': stage.figures.get(x['what'])} for x in stage.things], 'text': stage.text})}\n\n".encode())
                        n = list(stage.ear.now) if stage.ear else [0, 0, 0, 0]
                        stage.voice *= .93
                        n[1] = max(n[1], round(stage.voice, 3))  # the person's own voice moves it too
                        if any(n) or not quiet:
                            self.wfile.write(f"event: ear\ndata: {json.dumps(n)}\n\n".encode())
                        quiet = not any(n)
                        self.wfile.flush()
                        time.sleep(1 / 30)
                except OSError:
                    pass

            def do_POST(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                if self.good() and urlsplit(self.path).path == "/paper" and stage.wanted and 1000 < size < 80_000_000:
                    data = self.rfile.read(size)
                    if data[:8] == b"\x89PNG\r\n\x1a\n":
                        stage.wanted.put(data)
                    self.send_response(204)
                    return self.end_headers()
                if not self.good() or urlsplit(self.path).path != "/close":
                    return self.send_error(404)
                self.send_response(204)
                self.end_headers()
                threading.Thread(target=stage.close, daemon=True).start()

            def log_message(self, *a) -> None:
                pass
        self.web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        self.web.daemon_threads = True
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        return self.web.server_address[1]

    def open(self, here: bool = False, browser: bool = True) -> str:
        """Fills the second monitor, or the only one. Gives the address of the page."""
        if self.on:
            return self.url
        self.on, self.ear = True, (Ear if os.name == "nt" else __import__("scenes").Speakers)()
        self.ear.start()
        self.url = f"http://127.0.0.1:{self.serve()}/?k={self.key}"
        threading.Thread(target=self.painter.warm, daemon=True).start()
        if browser and os.name != "nt":
            import scenes
            try:
                self.window = scenes.browse(self.url, here)
            except (s.Stop, OSError):
                self.close()
                raise
            threading.Thread(target=self.watch, args=(0,), daemon=True).start()
        elif browser:
            import monitors
            at = monitors.areas()
            x, y = at[0 if here or len(at) < 2 else 1][:2]
            exe = next((p for p in (Path(os.environ.get(a, "")) / b for a in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") for b in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")) if p.is_file()), None)
            if not exe:
                self.close()
                raise s.Stop(lang.say("Χρειάζομαι Edge ή Chrome", "I need Edge or Chrome"))
            before = s.u.GetForegroundWindow()
            self.window = s.tie(subprocess.Popen([str(exe), f"--user-data-dir={s.STATE / 'stage-browser'}", f"--app={self.url}", f"--window-position={x + 40},{y + 40}", "--window-size=1200,700", "--start-fullscreen", "--no-first-run",
                                                  "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update", "--hide-crash-restore-bubble"],
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            threading.Thread(target=self.watch, args=(before,), daemon=True).start()
        return self.url

    wanted = None

    def still(self, to: Path, going) -> Path:
        """The scene as a picture in the size of the main monitor, drawn by a browser that nobody sees."""
        import io
        import queue
        from PIL import Image
        exe = next((p for p in (Path(os.environ.get(a, "")) / b for a in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") for b in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")) if p.is_file()), None)
        if not exe:
            raise s.Stop(lang.say("Χρειάζομαι Edge ή Chrome", "I need Edge or Chrome"))
        wide, high = s.u.GetSystemMetrics(0), s.u.GetSystemMetrics(1)
        self.wanted = queue.Queue()
        p = s.tie(subprocess.Popen([str(exe), "--headless=new", f"--user-data-dir={s.STATE / 'paper-browser'}", f"--window-size={wide + 60},{high + 160}", "--force-device-scale-factor=1",
                                    "--no-first-run", "--disable-extensions", "--disable-sync", "--use-angle=d3d11", "--enable-gpu", self.url + "&paper=1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        try:
            end = time.time() + 75
            while time.time() < end and going():
                try:
                    with Image.open(io.BytesIO(self.wanted.get(timeout=0.2))) as im:
                        k = max(wide / im.width, high / im.height)
                        im = im.convert("RGB").resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
                        x, y = (im.width - wide) // 2, (im.height - high) // 2
                        im.crop((x, y, x + wide, y + high)).save(to)
                    return to
                except queue.Empty:
                    pass
            raise s.Stop(lang.say("Δεν βγήκε εικόνα", "No picture came out"))
        finally:
            self.wanted = None
            p.kill()

    def watch(self, before: int) -> None:
        """Gives the keyboard back to the window the person was in, and notices when they close the scene themselves."""
        time.sleep(2.5)
        try:
            if before and self.on:
                s.u.SetForegroundWindow(ctypes.c_void_p(before))
        finally:
            w = self.window
            while self.on and w and w.poll() is None:
                time.sleep(.5)
            if self.on and w is self.window:
                self.close()

    def close(self) -> None:
        self.on = False
        if self.ear:
            self.ear.on = False
        if self.window and self.window.poll() is None:
            self.window.terminate()
        self.window = None
        self.painter.stop()
        if self.web:
            threading.Thread(target=self.web.shutdown, daemon=True).start()
            self.web = None

    def change(self, x: dict) -> bool:
        """Puts a change on the scene. False: there was nothing in it."""
        new, add, gone, text = clean(x, self.scene)
        if not (new or x.get("new") is True and x.get("add") or add or gone or text is not None or x.get("clear") is True):
            return False
        self.back = [*self.back, (dict(self.scene), list(self.things), self.text)][-20:]
        if x.get("new") is True:  # the old picture goes, its light stays until the new one says otherwise
            self.scene, self.things, self.text = {**START, "day": self.scene["day"], "stars": .5 if self.scene["day"] < .3 else 0, "nebula": .3 if self.scene["day"] < .3 else 0, "clouds": 0 if self.scene["day"] < .3 else .35}, [], ""
        if x.get("clear") is True:
            self.scene, self.things, self.text = {**START, "stars": 0, "nebula": .12, "clouds": 0}, [], ""
        self.scene = {**self.scene, **new}
        names = {a["id"] for a in add}
        self.things = [*[t for t in self.things if t["id"] not in names and t["id"] not in gone and "all" not in gone], *add][-4:]
        self.text = self.text if text is None else text
        if any(a["act"] in ("walk", "stand", "dance", "play", "chase", "launch") for a in self.things) and not any(self.scene[k] > .5 for k in ("sea", "mountains", "city", "forest")):
            self.scene["mountains"] = .55  # nobody walks on air
        if self.scene["day"] > .75 and not self.scene["sun"] and not self.scene["storm"] and not self.scene["fog"]:
            self.scene |= {"sun": .9, "suny": .28}
        self.version += 1
        return True

    def undo(self) -> bool:
        if not self.back:
            return False
        self.scene, self.things, self.text = self.back.pop()
        self.version += 1
        return True

    deep = False  # the scene is under water

    def improvise(self, mine: int) -> None:
        """One new picture after the other until they say something else."""
        n = 0
        while self.on and self.free == mine and n < 60:
            n += 1
            at = time.time()
            with self.one:
                x = self.painter.ask(self.scene, self.things, f"Improvise, picture {n}: do what you like. A new picture with a little story, not like the ones before; figures only from the list.", self.lately)
            if self.free == mine and self.on and self.change({**x, "remove": [*(x.get("remove") if isinstance(x.get("remove"), list) else []), "all"]} if x.get("add") else x):
                self.lately = [*self.lately, "(you showed: " + ", ".join(a["what"] for a in self.things) + ")"][-6:]
            while self.on and self.free == mine and time.time() - at < 15:
                time.sleep(.2)

    draft = None  # (words, scene number, the answer that is on its way)

    def begin(self, words: str) -> None:
        """The quick words are painted while the exact ones are still being written. Nothing is shown before say()."""
        if not self.on or self.free or not words or re.search(FREE + "|" + FREE_END, s.plain(words)) or quick(s.plain(words)) or not self.one.acquire(blocking=False):
            return
        f = Future()
        self.draft = (s.plain(words), self.version, f)

        def run() -> None:
            try:
                f.set_result(self.painter.ask(self.scene, self.things, words, self.lately))
            except Exception:
                f.set_result({})
            finally:
                self.one.release()
        threading.Thread(target=run, daemon=True).start()

    def sketch(self, words: str) -> dict:
        d, self.draft = self.draft, None
        if d and d[1] == self.version and difflib.SequenceMatcher(None, d[0], s.plain(words)).ratio() > .88 and re.findall(r"\d+", d[0]) == re.findall(r"\d+", s.plain(words)) and (x := d[2].result(timeout=15)):
            return x
        with self.one:  # other words: from the beginning
            return self.painter.ask(self.scene, self.things, words, self.lately)

    def say(self, words: str) -> str:
        """'done', 'skip' (nothing to paint), 'pass' (it is for ClaudeDive itself) or 'late' (newer words came)."""
        self.turn += 1
        mine = self.turn
        t = s.plain(words)
        if re.search(FREE_END, t):
            self.free = 0
            return "done"
        self.free = 0
        if re.search(FREE, t):
            self.free = mine
            threading.Thread(target=self.improvise, args=(mine,), daemon=True).start()
            return "done"
        if x := quick(s.plain(words)):
            self.change(x)
            self.lately = [*self.lately, words][-6:]
            return "done"
        x = self.sketch(words)
        if x.get("add") and x.get("new") is not True and not re.search(MORE, t):
            x.setdefault("remove", ["all"])  # other figures without "and", "put" or "also": the old ones go
            x["new"] = self.deep and not re.search(DEEP, t)  # up from the sea: everything is different there
        if re.search(DEEP, t):
            x |= {"sea": 0, "mountains": 0, "city": 0, "forest": 0, "sun": 0, "planets": 0, "planet": 0, "stars": 0, "nebula": 0, "galaxy": 0, "clouds": 0, "day": .3, "fog": .4, "tint": .85, "sky1": "#0b3d5c", "sky2": "#2a9d8f", "glow1": "#4fd1c5", "glow2": "#a7f3d0"}
            self.deep = True
        elif self.deep and any(x.get(k) for k in ("stars", "meteors", "aurora", "galaxy", "sun", "clouds", "sea", "mountains", "city", "forest", "fireworks", "lights")):
            x["new"] = True  # something of the sky or the land: up from the sea
        if x.get("new") is True and not re.search(DEEP, t):
            self.deep = False
            if re.search(r"\bθαλασσ\w*|\bλιμν\w*|\bωκεαν\w*|\b(?:sea|lake|ocean)\b", t):
                x["sea"] = max(.6, x["sea"] if isinstance(x.get("sea"), (int, float)) else 0)
        if mine != self.turn or not self.on:
            return "late"
        if x.get("pass") is True:
            return "pass"
        if self.change(x):
            self.lately = [*self.lately, words][-6:]
            return "done"
        return "skip"


if __name__ == "__main__":
    st = Stage()
    print(st.open("here" in sys.argv).split("?")[0], "- write a sentence, empty line ends")
    try:
        while st.on and (line := input("> ").strip()):
            t = time.time()
            print(st.say(line), f"{time.time() - t:.1f} s")
    finally:
        st.close()
