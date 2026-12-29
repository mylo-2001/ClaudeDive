"""/look: how ClaudeDive itself looks. Ready colour sets, a size and which creature sits on the screen.
Every window of ClaudeDive reads the choice once, when it opens; the letters of each set were measured against their ground (at least 4.5 to 1; the clay button of the ocean set is the one from before)."""
from __future__ import annotations

import json
import os
import re
import sys

import lang
from tone import KEEP

say = lang.say
# for the field, the list and the bubble: ground, line, letters, soft, faint, low water, high water, letters on the water
# for the windows with questions: paper, letters, soft letters, line, main button, its deep colour, second colour
SETS = {
    "ocean": (say("Ωκεανός", "Ocean"), "ωκεανοσ θαλασσα okeanos ocean ozean oceano sea κανονικο default",
              ((30, 30, 34), (52, 52, 60), (246, 245, 240), (176, 175, 184), (140, 139, 150), (20, 84, 118), (28, 122, 168), (246, 251, 254)),
              ((250, 249, 245), (28, 27, 26), (94, 92, 86), (225, 222, 212), (217, 119, 87), (176, 74, 44), (28, 122, 168))),
    "night": (say("Νύχτα", "Night"), "νυχτα nixta nyxta night nacht nuit noche notte noite σκουρο μαυρο dark skouro",
              ((14, 15, 26), (42, 44, 68), (240, 241, 252), (172, 175, 204), (136, 140, 176), (52, 46, 118), (92, 82, 196), (240, 238, 255)),
              ((22, 23, 36), (240, 241, 252), (176, 179, 206), (56, 58, 84), (150, 138, 244), (108, 94, 214), (146, 170, 255))),
    "light": (say("Φωτεινό", "Light"), "φωτεινο ασπρο λευκο foteino aspro light hell clair claro chiaro white",
              ((252, 252, 250), (222, 220, 212), (28, 27, 26), (88, 86, 82), (112, 110, 104), (206, 230, 242), (150, 204, 228), (28, 52, 66)),
              ((255, 255, 255), (24, 24, 24), (86, 86, 86), (222, 222, 222), (28, 122, 168), (16, 88, 128), (28, 122, 168))),
    "rose": (say("Ροζ", "Rose"), "ροζ roz rose pink rosa",
             ((46, 24, 38), (82, 46, 68), (255, 240, 247), (226, 178, 204), (196, 142, 172), (128, 34, 82), (190, 56, 122), (255, 236, 246)),
             ((255, 246, 250), (52, 22, 38), (122, 74, 98), (244, 212, 228), (200, 58, 126), (150, 34, 92), (150, 34, 92))),
    "forest": (say("Δάσος", "Forest"), "δασοσ πρασινο dasos prasino forest green wald foret bosque foresta floresta",
               ((20, 32, 27), (44, 64, 54), (238, 246, 240), (170, 194, 180), (134, 162, 146), (22, 84, 58), (24, 120, 80), (228, 248, 236)),
               ((247, 250, 245), (20, 34, 26), (74, 96, 82), (214, 226, 214), (24, 120, 80), (14, 84, 54), (24, 120, 80))),
}
SIZES = {"small": (say("Μικρό", "Small"), "μικρο μικροτερο mikro small klein petit pequeno piccolo smaller", 0.88), "normal": (say("Κανονικό", "Normal"), "μεσαιο κανονικο μεγεθοσ normal medium mittel", 1.0),
         "large": (say("Μεγάλο", "Large"), "μεγαλο μεγαλυτερο megalo large big gross grand grande bigger", 1.2)}
PETS = {"crab": (say("Καβουράκι", "Little crab"), "καβουρακι καβουρι kavouri kavouraki crab krabbe crabe cangrejo granchio caranguejo"), "cat": (say("Γατάκι", "Kitten"), "γατακι γατα gata gataki cat kitten katze chat gato gatto"),
        "bunny": (say("Κουνελάκι", "Bunny"), "κουνελακι κουνελι kouneli kounelaki bunny rabbit hase lapin conejo coniglio coelho"), "robot": (say("Ρομπότ", "Robot"), "ρομποτ robot roboter robo"),
        "octopus": (say("Χταποδάκι", "Octopus"), "χταποδι χταποδακι xtapodi octopus krake poulpe pulpo polpo polvo")}


def chosen() -> dict:
    try:
        x = json.loads(KEEP.read_text(encoding="utf-8")).get("skin")
    except (OSError, ValueError, AttributeError):
        x = None
    x = x if isinstance(x, dict) else {}
    return {"set": x.get("set") if x.get("set") in SETS else "ocean", "size": x.get("size") if x.get("size") in SIZES else "normal", "pet": x.get("pet") if x.get("pet") in PETS else "crab"}


if sys.platform.startswith("linux") or os.environ.get("CLAUDEDIVE_MATERIAL") == "terminal":  # there its first colours are those of a terminal
    SETS["ocean"] = (*SETS["ocean"][:2], ((13, 20, 22), (40, 58, 62), (223, 231, 228), (160, 180, 176), (132, 152, 148), (16, 70, 84), (24, 112, 128), (240, 250, 248)),
                     ((13, 20, 22), (223, 231, 228), (160, 180, 176), (44, 64, 68), (217, 119, 87), (176, 74, 44), (94, 214, 190)))
NOW = chosen()
DARK, LINE, INK, SOFT, FAINT, LOW, HIGH, LIT = SETS[NOW["set"]][2]
PANEL = SETS[NOW["set"]][3]
ZOOM = SIZES[NOW["size"]][2]
PET = NOW["pet"]
BUBBLE = DARK if sum(DARK) < 380 else (30, 30, 34)  # its words are always white
hexa = lambda c: "#%02x%02x%02x" % tuple(c)


def rows(now: dict | None = None) -> list[list[str]]:
    now = now or chosen()
    here = lambda a, b: say("τώρα · ", "now · ") if now[a] == b else ""
    return ([[x[0], here("set", n) + say("χρώματα", "colours"), n] for n, x in SETS.items()] + [[x[0], here("pet", n) + say("το ζωάκι στην οθόνη", "the creature on the screen"), n] for n, x in PETS.items()]
            + [[x[0], here("size", n) + say("μέγεθος", "size"), n] for n, x in SIZES.items()])


def understand(text: str) -> dict:
    """{'set': 'rose', 'pet': 'cat'} from free words."""
    import screen
    t, out = screen.plain(text), {}
    words = set(re.findall(r"\w+", t))
    for part, table in (("pet", PETS), ("size", SIZES), ("set", SETS)):
        for name, x in table.items():
            if (words & set(x[1].split()) or name in words or screen.plain(x[0]) in t) and part not in out and not (part == "set" and name == "ocean" and "size" in out and not words & {"ωκεανοσ", "ocean", "okeanos"}):
                out[part] = name
    return out


def do(live, text: str) -> None:
    from screen import Stop
    was = chosen()
    if not text.strip():
        live.wish = ("look", __import__("time").time())
        return live.answer("\n".join(f"{x[0]}: {x[1]}" for x in rows(was)) + say("\nΠες μου τι θέλεις, π.χ. νύχτα με γατάκι.", "\nTell me what you want, like: night with a kitten."), hold=24)
    new = understand(text)
    if not new:
        raise Stop(say("Δεν το έχω. Γράψε /εμφάνιση για να δεις τι υπάρχει", "I do not have that. Write /look to see what there is"))
    wear(live, was | new)
    live.back = lambda: wear(live, was)


def wear(live, skin: dict) -> None:
    """Every part of ClaudeDive opens again with it, as after a change of language."""
    live.keep["skin"] = skin
    live.save()
    live.anew, live.born = live.on, 0.0
    live.show(" · ".join((SETS[skin["set"]][0], PETS[skin["pet"]][0], SIZES[skin["size"]][0])), "done")
