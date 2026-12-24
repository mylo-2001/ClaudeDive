"""Which colours the helper has: all of them in turn, only the named ones, or a single one that stays.
  tone.py "γίνε κόκκινο"      prints what it understands"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

KEEP = Path.home() / ".claude" / "skills-data" / "copilot.json"
PAIRS = {  # light and deep; white words stay readable on every deep one
    "red": ((255, 168, 150), (196, 40, 36)), "orange": ((255, 205, 160), (184, 74, 30)), "yellow": ((255, 226, 120), (146, 104, 0)),
    "green": ((176, 240, 190), (20, 122, 82)), "lightblue": ((170, 232, 250), (16, 116, 148)), "blue": ((160, 205, 255), (30, 92, 190)),
    "purple": ((206, 190, 255), (107, 79, 208)), "pink": ((255, 186, 222), (190, 56, 122)), "gray": ((205, 208, 214), (98, 102, 114)),
    "black": ((128, 130, 142), (36, 37, 44)),
}
STEMS = [("red", r"κοκκιν\w*|kok+in\w*|red"), ("orange", r"πορτοκαλ\w*|portokal\w*|orange"), ("yellow", r"κιτριν\w*|kitrin\w*|yellow"), ("green", r"πρασιν\w*|prasin\w*|green"), ("lightblue", r"γαλαζι\w*|γαλαν\w*|gala[zn]i?\w*|light ?blue|cyan"),
         ("blue", r"μπλε|mple|ble|blue"), ("purple", r"μωβ|μοβ|μωφ|μοφ|mov|mob|mvb|mwb|λιλα|βιολετι|purple|violet"), ("pink", r"ροζ|φουξια|roz|pink"), ("gray", r"γκρι\w*|ασημι|gkri|gr[ae]y"), ("black", r"μαυρ\w*|ma[vu]r\w*|black")]
BE = re.compile(r"\b(?:γιν[εω]|γινεισ|γινει|εισαι|μεινε|μεινεισ|εχεισ|εχει|εχε|αλλαζε|αλλαζεισ|αλλαζει|αλλαξε|αλλαξεισ|βαψου|become|be|stay|turn yourself|change only|keep)\b")
FILL = re.compile(r"\b(?:θελω|μπορεισ|να|σε|παρακαλω|μονο|μοναχα|και|κι|η|το|τα|αυτα|χρωμα|χρωματα|χρωματοσ|σου|σταθερ\w*|συνεχεια|παντα|μη|μην|δεν|αλλο|πια|τωρα|αναμεσα|"
                  r"i|want|you|to|can|please|only|just|and|or|the|colou?rs?|always|dont|do|not|change|between|self)\b")
last = (0.0, None)


def parse(t: str) -> list[str] | None:
    """t in plain() letters. ['red'] stays, two or more take turns, [] = all of them again, ['now'] = the colour of this moment."""
    t = " ".join(re.sub(r"[^\w ]", " ", t.replace("'", "")).split())
    if len(t.split()) > 24 or not BE.search(t):
        return None
    if re.search(r"ολα τα χρωματα|πολλα χρωματα|all (?:the )?colou?rs|χρωματα οπωσ (?:ησουν|πριν|ηταν|εισαι|ειναι)", t):
        return []
    found, rest = [], t
    for name, stem in STEMS:
        if m := re.search(rf"\b(?:{stem})\b", rest):
            found.append((m.start(), name))
            rest = re.sub(rf"\b(?:{stem})\b", lambda x: " " * len(x[0]), rest)
    if FILL.sub(" ", BE.sub(" ", rest)).split():
        return None  # it speaks about something else
    if not found:
        return ["now"] if re.search(r"\b(?:μη|μην|dont|not)\b", t) and re.search(r"χρωμα|colou?r", t) else None
    return [n for _, n in sorted(found)]


PET = r"\b(?:ζωακι|zvaki|zoaki|zwaki|πλασματακι|pet|creature)\b"
OTHER = r"\b(?:κουμπι|κουμπακι|koumpi|μπαρακι|πλαισιο|περιγραμμα|σταγονα|αλλο|button|border|frame|other)\b"
BOTH = r"\b(?:(?:και )?τα δυο|και τα 2|μαζι|both)\b"
VERB = re.compile(r"\b(?:καν\w*|βαψ\w*|βαλ\w*|αλλαξ\w*|kan[eo]\w*|valt?e|vale|make|paint|turn|το|στο|ενα|xroma|xrvma|to|kai|mono)\b")


def where(t: str) -> dict | None:
    """{'pet': ['pink'], 'other': ['blue']} when they say which part gets the colour: the creature, the button with its field, or both."""
    t = " ".join(re.sub(r"[^\w ]", " ", t.replace("'", "")).split())
    clean = re.sub(rf"\b(?:και )?(?:οχι|χωρισ|not)(?: (?:και|το|the))* (?:{PET}|{OTHER})", " ", t)
    parts = sorted([(m.start(), "pet") for m in [re.search(PET, clean)] if m] + [(m.start(), "other") for m in [re.search(OTHER, clean)] if m])
    both = re.search(BOTH, clean)
    if len(t.split()) > 18 or clean == t and not both and [p for _, p in parts] in ([], ["pet"]) or not parts and not both:
        return None  # nothing about the button: pet.parse and parse know the rest
    rest, found = clean, []
    if every := re.search(r"ολα τα χρωματα|πολλα χρωματα|all (?:the )?colou?rs", rest):
        rest = rest.replace(every[0], " ")
    for name, stem in STEMS:
        if m := re.search(rf"\b(?:{stem})\b", rest):
            found.append((m.start(), name))
            rest = re.sub(rf"\b(?:{stem})\b", lambda x: " " * len(x[0]), rest)
    for x in (BOTH, PET, OTHER, VERB, BE, FILL):
        rest = re.sub(x, " ", rest)
    if rest.split() or not found and not every:
        return None
    names = [n for _, n in sorted(found)]
    if len(parts) == 2 and len(names) == 2:  # "the creature purple and the button pink"
        return {parts[0][1]: names[:1], parts[1][1]: names[1:]}
    return {p: names for p in (("pet", "other") if both else [p for _, p in parts])}


def chosen() -> list[str]:
    """What the person chose. The button, the drop and the field are separate programs, so each looks at the file twice a second."""
    global last
    if time.time() - last[0] > 0.5 or last[1] is None:
        try:
            names = [n for n in json.loads(KEEP.read_text(encoding="utf-8")).get("tone", []) if n in PAIRS]
        except (OSError, ValueError, AttributeError):
            names = last[1] or []
        last = time.time(), names
    return last[1]


def pairs() -> list[tuple]:
    return [PAIRS[n] for n in chosen()]


if __name__ == "__main__":
    import screen as s
    for q in sys.argv[1:] or ["γίνε κόκκινο", "θέλω να γίνεις κόκκινο και να είσαι μόνο κόκκινο να μην αλλάζεις", "άλλαζε μόνο πορτοκαλί και μπλε", "να αλλάζεις μόνο σε αυτά τα χρώματα, πορτοκαλί και μπλε", "να έχεις μόνο μπλε χρώμα",
                              "μην αλλάζεις χρώμα", "να έχεις όλα τα χρώματα", "να αλλάζεις χρώματα όπως πριν", "be red", "κάνε την κάρτα κόκκινη", "βάλε το ποντίκι κόκκινο", "γίνε καλύτερος", "είσαι κόκκινο αυτοκίνητο", "θέλω να γίνει το φόντο μπλε", "τι χρώμα είσαι;"]:
        print(parse(s.plain(q)), " ", q)
