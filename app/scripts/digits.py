"""Numbers on everything that can be pressed: 'δείξε αριθμούς', then 'το 7'. For buttons without a name, or when words were not clear.
The numbers are only a way to point: the click goes through the same checks as every other one."""
from __future__ import annotations

import re
import time

import screen as s

UNITS = dict(zip("ενα δυο τρια τεσσερα πεντε εξι εφτα οκτω εννια δεκα εντεκα δωδεκα δεκατρια δεκατεσσερα δεκαπεντε δεκαεξι δεκαεφτα δεκαοκτω δεκαεννια".split(), range(1, 20))) \
    | {"μια": 1, "ενασ": 1, "επτα": 7, "οχτω": 8, "εννεα": 9, "δεκαεπτα": 17, "δεκαοχτω": 18} \
    | dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))
TENS = {"εικοσι": 20, "τριαντα": 30, "σαραντα": 40, "πενηντα": 50, "εξηντα": 60, "εβδομηντα": 70, "ογδοντα": 80, "ενενηντα": 90}
ON: dict = {}  # what is numbered now: {"h": window, "items": [...], "till": time}
LONG = 60


def number(t: str) -> int:
    if t.isdigit():
        return int(t)
    a = t.split()
    if len(a) == 2 and a[0] in TENS and 0 < UNITS.get(a[1], 0) < 10:
        return TENS[a[0]] + UNITS[a[1]]
    return (TENS.get(t) or UNITS.get(t, 0)) if len(a) == 1 else 0


def parse(t: str) -> str:
    """'show', 'hide', 'click 7', 'double 7', 'right 7' or ''."""
    t = re.sub(r"\W+$", "", t)
    if re.search(r"^(?:δειξε|βαλε|εμφανισε|show|dikse|deikse)\b(?: μου| me)?(?: τουσ| τα| the)? (?:αριθμουσ|νουμερα|numbers|arithmous|noumera)(?: (?:στα|πανω στα|σε ολα τα|on the) (?:κουμπια|παντα|buttons))?$", t):
        return "show"
    if re.search(r"^(?:κρυψε|σβησε|βγαλε|hide|clear)\b(?: τουσ| τα| the)? (?:αριθμουσ|νουμερα|numbers)$", t):
        return "hide"
    if not ON or time.time() > ON["till"]:
        return ""
    m = re.match(r"(?:(?P<two>διπλο κλικ|double click)|(?P<right>δεξι κλικ|right click)|πατα|πατησε|κλικ|διαλεξε|ανοιξε|click|press)?(?: ?(?:στο|το|the|on))?(?: ?(?:νουμερο|αριθμο|number))? ?(?P<n>[\w ]+)$", t)
    n = number(m["n"].strip()) if m else 0
    return f"{'double' if m['two'] else 'right' if m['right'] else 'click'} {n}" if 0 < n <= len(ON["items"]) else ""


def pick(h: int) -> list[dict]:
    """What can be pressed, in reading order, each place once."""
    _, _, ww, hh = s.rect(h)
    out: list[dict] = []
    for c in s.controls(h):
        x, y, w, t = c["rect"]
        if c["type"] not in s.CLICKABLE or not c["enabled"] or c["password"] or w < 8 or t < 8 or w * t > ww * hh * 0.5 or not (-4 <= x < ww - 6 and -4 <= y < hh - 6):
            continue
        if any(abs(x - o["rect"][0]) < 9 and abs(y - o["rect"][1]) < 9 and abs(w - o["rect"][2]) < 14 for o in out):
            continue
        out.append(c)
    return sorted(out, key=lambda c: (round((c["rect"][1] + c["rect"][3] / 2) / 18), c["rect"][0]))[:99]


def show(h: int) -> int:
    """Draws the numbers over the window and returns how many there are."""
    from PIL import Image, ImageDraw, ImageFont
    items = pick(h)
    if not items:
        return 0
    x0, y0, ww, hh = s.rect(h)
    q, font = 3, ImageFont.truetype("seguisb.ttf", 15 * 3)
    im = Image.new("RGBA", (ww, hh))
    taken: list[tuple] = []
    for i, c in enumerate(items, 1):
        x, y, w, t = c["rect"]
        wide, high = round(font.getlength(str(i)) / q) + 13, 22
        a, b = max(0, x - 5), max(0, y - 7)
        while any(abs(a - o[0]) < (wide + o[2]) / 2 and abs(b - o[1]) < 18 for o in taken) and a < x + w + 40:
            a += 6
        a, b = min(a, ww - wide), min(b, hh - high)
        taken.append((a, b, wide))
        one = Image.new("RGBA", (wide * q, high * q))
        d = ImageDraw.Draw(one)
        d.rounded_rectangle((0, 0, wide * q - 1, high * q - 1), 8 * q, fill="#FFFFFF")
        d.rounded_rectangle((q * 1.5, q * 1.5, wide * q - 1 - q * 1.5, high * q - 1 - q * 1.5), 7 * q, fill="#B04A2C")
        d.text((wide * q / 2, high * q / 2), str(i), font=font, fill="white", anchor="mm")
        one = one.resize((wide, high), Image.LANCZOS)
        im.alpha_composite(one, (int(a), int(b)))
    f = s.STATE / "digits.png"
    im.save(f)
    ON.clear()
    ON.update(h=h, items=items, till=time.time() + LONG, at=(x0, y0, ww, hh))
    s.draw([{"kind": "image", "file": str(f), "at": [x0, y0, ww, hh]}], LONG)
    return len(items)


def place(n: int) -> list[int]:
    """The middle of number n, only while the window still looks as it did."""
    h, c = ON["h"], ON["items"][n - 1]
    if tuple(s.rect(h)) != ON["at"]:
        raise s.Stop("the window moved, show the numbers again")
    x, y, w, t = c["rect"]
    if not any(o["name"] == c["name"] and o["type"] == c["type"] and abs(o["rect"][0] - x) < 6 and abs(o["rect"][1] - y) < 6 for o in s.controls(h)):
        raise s.Stop("the window changed, show the numbers again")
    return [x + w // 2, y + t // 2]
