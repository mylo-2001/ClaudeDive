"""The creature: its colours and how it is drawn. Only drawing, the same on Windows, Linux and Mac."""
from __future__ import annotations

import math

import fx
import look
import tone

CLAY = (217, 119, 87)
SKIN = CLAY if look.NOW["set"] == "ocean" else tuple(min(255, c + 105) for c in look.PANEL[4]) if sum(look.DARK) < 380 else look.PANEL[4]  # with the colours of /look


def body(names: list[str], now: float, still: bool) -> tuple:
    """Its colour now: its own, one that stays, or several that melt into each other."""
    row = [p[1] for p in fx.LISTEN + fx.WORK] if names == ["all"] else [tone.PAIRS[n][1] for n in names if n in tone.PAIRS]
    if not row:
        return (*CLAY, 255)
    i, k = divmod(0 if still else now / 2.2, 1)
    k = min(1, k * 2)
    k = k * k * (3 - 2 * k)
    return (*(round(a + (b - a) * k) for a, b in zip(row[int(i) % len(row)], row[int(i + 1) % len(row)])), 255)


FACES = {"work": "think", "done": "happy", "listen": "listen", "stop": "oops", "yours": "wait"}  # mood of ClaudeDive -> face
DARK, WHITE, PINK = (45, 42, 40, 255), (255, 255, 255, 255), (222, 38, 84, 255)


def figure(d, cx: float, cy: float, z: float, skin: tuple, face: str, walking: bool, now: float, still: bool, sits: bool = False) -> None:
    """The creature in units of its SVG (24 x 24, z pixels each). The face is in the eyes, the arms and a small sign over the head."""
    t = 0 if still else now
    cy += 2 * z if sits else 0
    hop = {"happy": 2.2 * abs(math.sin(t * 7)), "love": 1.6 * abs(math.sin(t * 5)), "listen": 0.5 + 0.5 * math.sin(t * 3)}.get(face, 0)
    shake = 0.5 * math.sin(t * 22) if face == "oops" and t % 2 < 0.5 else 0

    def box(x1, y1, x2, y2, fill=skin, up=hop):
        a, b = cx + (x1 - 12 + shake) * z, cy + (y1 - 12.5 - up) * z
        d.rectangle((a, b, max(a, cx + (x2 - 12 + shake) * z - 1), max(b, cy + (y2 - 12.5 - up) * z - 1)), fill=fill)  # at least one point, also while it grows out of nothing
    lift = {"happy": 3.2 + 1.2 * math.sin(t * 14), "love": 2.0, "oops": -2.2, "sleep": -1.6}.get(face, 0)
    wave = 1.8 * math.sin(t * 6) if face == "listen" else 0
    box(0, 10.95 - lift - wave, 3.1, 14.05 - lift - wave)
    box(20.9, 10.95 - (4 if face == "think" else lift) + wave, 24, 14.05 - (4 if face == "think" else lift) + wave)
    if look.PET == "cat":  # pointed ears and a tail that sways
        for i in range(3):
            box(3 + i * 0.9, 4 - i * 1.1, 8 - i * 1.2, 5.2 - i * 1.1), box(16 + i * 1.2, 4 - i * 1.1, 21 - i * 0.9, 5.2 - i * 1.1)
        sway = 0.8 * math.sin(t * 3)
        box(21, 14.6, 23.4, 16.4), box(22.2 + sway, 6.4, 24 + sway, 9.6)
    elif look.PET == "bunny":  # long ears, one of them bends
        bend = 0.7 * math.sin(t * 2.4)
        box(5.4, -1.8, 8.6, 5.2), box(15.4, 0.2, 18.6, 5.2), box(16.4 + bend, -1.8, 19.6 + bend, 0.4)
        box(6.4, -0.6, 7.6, 4, (*(round(c + (255 - c) * 0.5) for c in skin[:3]), 255))
    elif look.PET == "robot":  # an aerial with a light, and a plate
        box(11.4, 1.6, 12.6, 5), box(10.6, 0, 13.4, 2, (255, 214, 120, 255) if still or int(t * 2) % 2 else (240, 120, 60, 255))
        box(1.8, 7, 3.2, 10), box(20.8, 7, 22.2, 10)
    elif look.PET == "octopus":  # a round head and more arms
        box(5, 3, 19, 5.2), box(8, 1.6, 16, 3.2)
        for i, x in enumerate((9.6, 12.9)):
            box(x, 17, x + 1.5, 20.4 - 1.2 * max(0, math.sin(t * 5 + i * 2)))
    box(3, 5, 21, 17.1)
    for x in (1.6, 6.2, 14.6, 19.2) if sits else ():  # sitting: the feet point forward
        box(x, 16.4, x + 3.2, 18, up=max(0, hop - 0.4))  # in a jump they come along
    for i, x in enumerate(() if sits else (4.5, 7.5, 15, 18)):
        up = 1.3 * max(0, math.sin(t * 9 + i * math.pi * 1.5)) if walking else 0
        box(x, 17, x + 1.5, 20 - up, up=0 if hop < 0.1 else hop)
    shut = not still and now % 4.3 < 0.13
    for side, x in ((-1, 5.8), (1, 16.3)):
        if face in ("happy", "love") and face != "love":  # ^ ^
            box(x - 0.6, 9.2, x + 0.4, 10.4, DARK), box(x + 0.4, 8.2, x + 1.6, 9.3, DARK), box(x + 1.6, 9.2, x + 2.6, 10.4, DARK)
        elif face == "love":  # small hearts
            box(x - 0.6, 7.8, x + 0.6, 9.4, PINK), box(x + 1.4, 7.8, x + 2.6, 9.4, PINK), box(x - 0.6, 8.6, x + 2.6, 9.8, PINK), box(x + 0.4, 9.8, x + 1.6, 10.9, PINK)
        elif face == "sleep" or shut:
            box(x - 0.4, 9.6, x + 2.4, 10.4, DARK)
        elif face == "think":  # looks up and to the side
            box(x - 0.2, 6.6, x + 2.6, 9.8, WHITE), box(x + 1.0, 6.6, x + 2.6, 8.3, DARK)
        elif face == "wait":  # looks at the person's mouse hand and back
            box(x - 0.4, 7.6, x + 2.8, 10.6, WHITE), box(x + (1.2 if t % 3 < 1.6 else -0.4), 8.4, x + (2.8 if t % 3 < 1.6 else 1.2), 10.2, DARK)
        elif face == "listen":  # wide open
            box(x - 0.4, 7.0, x + 2.2, 11.2, DARK), box(x + 0.9, 7.6, x + 1.8, 8.6, WHITE)
        elif face == "oops":  # worried brows
            box(x, 8.8, x + 2, 11, DARK)
            for j in range(3):
                box(x - 0.4 + j, 7.2 - side * (1 - j) * 0.6, x + 0.6 + j, 7.9 - side * (1 - j) * 0.6, DARK)
        else:
            box(x, 7.9, x + 2, 10.95, DARK)
    if face == "happy":
        box(4.2, 11.4, 6.0, 12.4, PINK), box(18, 11.4, 19.8, 12.4, PINK)
    elif face == "think":
        for i in range(3):
            if still or int(t * 3) % 4 > i:
                box(16.5 + i * 2.6, 1.6, 18 + i * 2.6, 3.1)
    elif face == "love":
        y = 1.5 - (t * 1.5) % 2.5
        box(10.4, y, 11.6, y + 1.4, PINK), box(12.4, y, 13.6, y + 1.4, PINK), box(10.4, y + 0.8, 13.6, y + 1.8, PINK), box(11.4, y + 1.8, 12.6, y + 2.8, PINK)
    elif face == "oops":  # a drop of sweat
        box(21.6, 3.4 + (t * 2) % 2, 22.8, 5.4 + (t * 2) % 2, (110, 180, 235, 255))
    elif face == "sleep":
        for i in range(2):
            x, y = 18 + i * 3.4, 2.4 - i * 2.4 - (t * 0.6) % 1
            box(x, y, x + 2.2, y + 0.6), box(x + 1.2, y + 0.6, x + 2, y + 1.1), box(x + 0.3, y + 1.1, x + 1.1, y + 1.6), box(x, y + 1.6, x + 2.2, y + 2.2)


def creature(d, cx, cy, z, body, hole, on, now, warm, seen, still) -> None:
    """The Claude Code creature, from the rectangles of its SVG (24 x 24 units, z pixels each), so every part can move."""
    step = 0 if still else now * 9
    hop = 0 if still else (1.6 * warm * abs(math.sin(now * 8)) if not on else 1.5 * min(1, seen * 1.5))
    shut = not still and now % 4.3 < 0.13

    def box(x1, y1, x2, y2, fill):
        a, b = cx + (x1 - 12) * z, cy + (y1 - 12.5 - hop) * z
        d.rectangle((a, b, max(a, cx + (x2 - 12) * z - 1), max(b, cy + (y2 - 12.5 - hop) * z - 1)), fill=fill)
    wave = 1.6 * min(1, seen * 1.5) * math.sin(step * 1.3) if on else 0
    box(0, 10.95 - wave, 3.1, 14.05 - wave, body)
    box(20.9, 10.95 + wave, 24, 14.05 + wave, body)
    box(3, 5, 21, 17.1, body)
    for i, x in enumerate((4.5, 7.5, 15, 18)):  # legs: they walk while it listens
        up = 1.3 * max(0, math.sin(step + i * math.pi / 2 * 3)) if on and not still else 0
        box(x, 17, x + 1.5, 20 - up, body)
    for x in (6, 16.5):
        box(x - 0.2, 9.2 if shut else 7.9, x + 1.8, 9.9 if shut else 10.95, (*hole, 255))


def dots(d, x, y, z, seen, now, still, fill) -> None:
    """Three dots that stretch with the voice; z pixels for one unit."""
    q = 1.7 * z
    for i in (-1, 0, 1):
        wave = 0 if still else 0.5 + 0.5 * math.sin(now * 4 - i * 1.1)
        tall = q + q * 0.4 * wave + min(0.75, seen * 1.5) * (1 if i == 0 else 0.7) * 9 * z
        d.rounded_rectangle((x + i * q * 3.2 - q, y - tall, x + i * q * 3.2 + q, y + tall), q, fill=fill)
