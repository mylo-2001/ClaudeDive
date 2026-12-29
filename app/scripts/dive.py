"""The opening when the icon is pressed: the creature jumps out of the place of the click, dives into a pool of light, and the name comes up.
About two seconds. It takes no click and no key, and is left out when Windows is set to show no animations.
  dive.py [X Y [WORD]]    plays it once; with 'bye' or 'later' the creature leaves: the same dive with another word
  dive.py sheet FILE      pictures of its moments, for looking at it without a screen"""
from __future__ import annotations

import copy
import ctypes
import json
import math
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes as w
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import crab
import fx
import term
if os.name == "nt":
    import monitors
else:
    import veil as monitors

W, H, LONG = 620, 560, 2.5  # size in points; seconds
HIT = 0.80  # it touches the water
FLAT = 0.30  # how flat the pool lies
DEEP, LIGHT = (8, 58, 120), (122, 238, 236)  # the water: cold, so the warm creature stands out


def soft(t: float, a: float, b: float) -> float:
    t = min(1.0, max(0.0, (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def spring(t: float) -> float:
    """0 to 1 with a small swing past the end."""
    return 0.0 if t <= 0 else 1 - math.exp(-7 * t) * math.cos(11 * t)


class Dive:
    def __init__(self, k: float, side: int = 1, colors: list[str] | None = None, word: str = "ClaudeDive"):
        self.k, self.side = k, side
        self.w, self.h = round(W * k), round(H * k)
        self.start = np.array((W / 2 - side * 130, 210.0))
        self.pool = np.array((W / 2, 400.0))
        z = 3.4 * k * 2  # drawn twice as large, so it stays sharp when it turns
        self.skins = []
        for face in ("happy", "listen"):
            im = Image.new("RGBA", (round(34 * z), round(34 * z)))
            skin = crab.body(colors or [], 0, True)
            crab.figure(ImageDraw.Draw(im), im.width / 2, im.height / 2, z, skin, face, False, 0.4, face != "happy", False)
            a = np.asarray(im, np.float32) / 255
            a[..., :3] *= a[..., 3:]
            self.skins.append(a)
        self.deep, self.light = np.array(DEEP, np.float32) / 255, np.array(LIGHT, np.float32) / 255
        r = random.Random(7)
        self.drops = [(r.uniform(-1, 1), r.uniform(150, 480), r.uniform(1.8, 7.5), r.uniform(0, .10), r.random()) for _ in range(60)]
        size = round(62 * k)
        while (font := ImageFont.truetype(fx.FONT, size)).getlength(word) > 400 * k:
            size -= 2
        self.letters, x = [], 0.0
        for i, c in enumerate(word):
            wide = font.getlength(c)
            im = Image.new("L", (math.ceil(wide) + round(16 * k), round(92 * k)))
            ImageDraw.Draw(im).text((8 * k, 6 * k), c, font=font, fill=255)
            edge = round(9 * k)
            a = np.pad(np.asarray(im, np.float32) / 255, edge)
            shade = np.clip(cv2.GaussianBlur(a, (0, 0), 4.5 * k) * .62, 0, 1)  # readable on every wallpaper
            px = np.empty((*a.shape, 4), np.float32)
            for j in range(3):
                px[..., j] = self.deep[j] * .35 * shade * (1 - a) + a
            px[..., 3] = shade * (1 - a) + a
            self.letters.append((px, x - 8 * k - edge))
            x += wide
        self.wide = x

    def over(self, px: np.ndarray, x: float, y: float) -> None:
        """Lays a picture (colour already multiplied by alpha) on the canvas."""
        x, y = round(x), round(y)
        a, b, c, d = max(0, x), max(0, y), min(self.w, x + px.shape[1]), min(self.h, y + px.shape[0])
        if a < c and b < d:
            part, on = np.ascontiguousarray(px[b - y:d - y, a - x:c - x], np.float32), np.ascontiguousarray(self.c[b:d, a:c])
            cv2.multiply(on, cv2.merge([1 - part[..., 3]] * 4), dst=on)
            cv2.add(on, part, dst=on)
            self.c[b:d, a:c] = on

    def water(self, t: float) -> None:
        k, grow = self.k, spring((t - .28) * 1.5) * (1 - soft(t, 2.05, 2.42))
        if grow <= 0.02:
            return
        cx, cy = self.pool * k
        rx = 172 * k * grow
        ry = rx * FLAT
        wide, high = round(rx * 3), round(ry * 3.8)
        n = max(1.0, wide / 230)  # worked out small and drawn large: water is soft anyway
        yy, xx = np.mgrid[-1.9:1.9:complex(max(8, round(high / n))), -1.5:1.5:complex(max(8, round(wide / n)))].astype(np.float32)
        r, turn = np.sqrt(xx * xx + yy * yy) + 1e-5, np.arctan2(yy, xx)
        since = max(0.0, t - HIT)
        stir = (.04 + .07 * math.exp(-2.4 * since)) if since else .02
        edge = 1 + stir * (np.sin(turn * 5 + t * 6) * .5 + np.sin(turn * 3 - t * 4) * .5)
        far = np.clip(1 - r, 0, 1)
        wave = .09 * np.sin(r * 17 - t * 9) * far
        for born in (0, .17, .36, .6) if since else ():
            if since > born:
                at = (since - born) * 1.35
                wave += np.exp(-((r - at) * 12) ** 2) * math.exp(-1.7 * (since - born)) * .9
        light = np.sin(xx * 9 + np.sin(yy * 7 + t * 3) * 1.6 + t * 2.2) * np.sin(yy * 11 - t * 2.6 + np.sin(xx * 6) * 1.3)  # light that plays on the bottom
        lit = np.clip(.10 + .50 * far ** 1.4 + .85 * wave + .20 * np.clip(light, 0, 1) ** 3 * far ** .4 + .30 * np.clip(-yy, 0, 1) * np.clip(r, 0, 1) ** 4, 0, 1)
        inside = np.clip((edge - r) * 26 + .5, 0, 1)
        glow = np.clip(1.5 - r, 0, 1) ** 2 * (.34 + .5 * math.exp(-5 * since) * bool(since))
        alpha = np.maximum(inside * .95, glow * (1 - inside)) * min(1, grow * 1.4)
        rim = np.exp(-((r - edge) * 34) ** 2) * .85 * alpha
        px = np.empty((*r.shape, 4), np.float32)
        for i in range(3):
            px[..., i] = np.minimum((self.deep[i] * (1 - lit) + self.light[i] * lit) * alpha + rim * .8, alpha)
        px[..., 3] = alpha
        self.over(np.clip(cv2.resize(px, (wide, high), interpolation=cv2.INTER_CUBIC), 0, 1), cx - wide / 2, cy - high / 2)

    def body(self, t: float) -> None:
        """Out of the click, up in an arc, head first into the pool."""
        if t > HIT + .16:
            return
        k, out = self.k, spring(t * 4.2)
        f = soft(t, .16, .30) * .12 + np.clip((t - .22) / (HIT - .22), 0, 1) * .88
        x = self.start[0] + (self.pool[0] - self.start[0]) * f
        low, high = self.start[1], self.pool[1] + 6
        y = low + (high - low) * f - 4 * 150 * f * (1 - f)
        if t > HIT:
            y += (t - HIT) * 620
        crouch = math.sin(np.clip((t - .10) / .16, 0, 1) * math.pi) * .20
        turn = -self.side * 180 * soft(t, .36, .74)
        long = 1 + .16 * soft(t, .55, HIT)
        a = self.skins[0 if .30 < t else 1]
        s = .5 * max(out, .02)
        room = round(150 * k)
        left, top = round(x * k) - room // 2, round((y + 14 * crouch) * k) - room // 2
        m = np.array([[1, 0, x * k - left], [0, 1, (y + 14 * crouch) * k - top], [0, 0, 1]]) @ np.array([[math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0], [-math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0], [0, 0, 1]]) \
            @ np.array([[s * (1 + crouch) / long ** .5, 0, 0], [0, s * (1 - crouch) * long, 0], [0, 0, 1]]) @ np.array([[1, 0, -a.shape[1] / 2], [0, 1, -a.shape[0] / 2], [0, 0, 1]])
        px = cv2.warpAffine(a, m[:2], (room, room), flags=cv2.INTER_AREA if s < .3 else cv2.INTER_LINEAR)
        line = round((self.pool[1] + 4) * k)
        if t > HIT - .12:  # what is under the surface is gone
            px[max(0, line - top):] = 0
        self.over(px, left, top)

    def splash(self, t: float) -> None:
        s = t - HIT
        if not 0 < s < 1.1:
            return
        k, (cx, cy) = self.k, self.pool
        left, top, wide, high = round((cx - 220) * k), round((cy - 205) * k), round(440 * k), round(235 * k)
        at = lambda x, y: (round((x * k - left) * 16), round((y * k - top) * 16))
        draw, shine = np.zeros((high, wide), np.uint8), np.zeros((high, wide), np.uint8)
        if s < .46:  # the crown that the water throws up around it
            up, rx = math.sin(min(1, s / .46) * math.pi) ** .8, 22 + 150 * s
            for back in (1, 0):
                row = [at(cx + rx * math.cos(a), cy + rx * FLAT * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, 40)] if back else [at(cx + rx * math.cos(a), cy + rx * FLAT * math.sin(a)) for a in np.linspace(math.pi, 0, 40)]
                tips = [at(cx + rx * (1.12 + .30 * up) * math.cos(a), cy + rx * FLAT * math.sin(a) - up * (62 if back else 40) * (.35 + .65 * abs(math.sin(a * 6.5 + back)) ** .7)) for a in (np.linspace(2 * math.pi, math.pi, 90) if back else np.linspace(0, math.pi, 90))]
                cv2.fillPoly(draw, [np.array(row + tips, np.int32)], 120 if back else 175, cv2.LINE_AA, 4)
        for way, up, size, late, lucky in self.drops:
            q = s - late
            if q <= 0:
                continue
            x, y = cx + way * (24 + 165 * q), cy - (up * q - 640 * q * q)
            if y > cy + 8 + abs(way) * 8:
                continue
            fast = up - 1280 * q
            size *= 1 - .4 * min(1, q)
            tall = 1 + min(1.3, abs(fast) / 400)
            lean = math.degrees(math.atan2(way * 165, abs(fast) + 40)) * (1 if fast > 0 else -1)
            cv2.ellipse(draw, at(x, y), (round(size * k * 16 / tall ** .5), round(size * k * 16 * tall ** .6)), lean, 0, 360, 235, -1, cv2.LINE_AA, 4)
            if size > 3:
                cv2.circle(shine, at(x - size * .28, y - size * .35), round(size * k * 16 * .34), 230, -1, cv2.LINE_AA, 4)
        a, b = draw.astype(np.float32)[..., None] / 255, shine.astype(np.float32)[..., None] / 255
        color = self.light * .72 + self.deep * .28
        most = np.maximum(a, b)[..., 0]
        self.over(cv2.merge([*(np.minimum(color[i] * a[..., 0] + b[..., 0] * .8, most) for i in range(3)), most]), left, top)

    def name(self, t: float) -> None:
        k, line = self.k, (self.pool[1] - 4) * self.k
        gone = soft(t, 1.98, 2.34)
        for i, (a, x) in enumerate(self.letters):
            up = spring((t - HIT - .10 - i * .035) * 1.7)
            if up <= 0:
                continue
            y = line - (112 * k) * up * (1 - gone) + 34 * k * gone - 4 * k * math.sin(t * 5 - i * .6) * min(1, up) * (1 - gone)
            y -= round(9 * k)
            seen = max(0, min(a.shape[0], round(line - y)))  # under the surface it is not there yet
            if seen:
                self.over(a[:seen] * (1 - gone), self.pool[0] * k - self.wide / 2 + x, y)

    def ready(self, t: float) -> bytes:
        """The picture as Windows wants it. Works on a copy, so several can be drawn at once."""
        return cv2.cvtColor(cv2.convertScaleAbs(copy.copy(self).frame(t), alpha=255), cv2.COLOR_RGBA2BGRA).tobytes()

    def frame(self, t: float) -> np.ndarray:
        self.c = np.zeros((self.h, self.w, 4), np.float32)
        self.water(t)
        if fx.TERM:  # the water is made of characters; the creature and the name stay clear
            self.splash(t)
            r, k = self.pool * self.k, self.k
            cut = slice(max(0, round(r[1] - 205 * k)), round(r[1] + 95 * k)), slice(max(0, round(r[0] - 268 * k)), round(r[0] + 268 * k))  # all the water there is
            rgb, a = self.c[cut][..., :3], self.c[cut][..., 3]
            term.drop(rgb, a, a, t, k=max(1, round(self.k * 1.3)), alone=True)
        self.name(t)
        self.body(t)
        fx.TERM or self.splash(t)
        cv2.min(self.c, cv2.merge([self.c[..., 3]] * 4), dst=self.c)  # more colour than alpha would turn to wrong colours on a bright wallpaper
        return self.c


def color() -> list[str]:
    try:
        return json.loads((Path.home() / ".claude/skills-data/copilot.json").read_text(encoding="utf-8")).get("pet_color") or []
    except (OSError, ValueError, AttributeError):
        return []


def density(x: int, y: int) -> float:
    if os.name != "nt":
        return monitors.scale()
    far = ctypes.c_uint(96)
    ctypes.windll.user32.MonitorFromPoint.restype = ctypes.c_void_p
    ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(ctypes.windll.user32.MonitorFromPoint(w.POINT(x, y), 2)), 0, ctypes.byref(far), ctypes.byref(ctypes.c_uint()))
    return far.value / 96


def play(x: int, y: int, word: str = "ClaudeDive") -> int:
    """Returns how many pictures were shown."""
    area = next((a for a in monitors.areas() if a[0] <= x < a[2] and a[1] <= y < a[3]), monitors.areas()[0])
    d = Dive(density(x, y), 1 if x < (area[0] + area[2]) / 2 else -1, color(), word)
    left = max(area[0], min(area[2] - d.w, round(x - d.start[0] * d.k)))
    top = max(area[1], min(area[3] - d.h, round(y - d.start[1] * d.k)))
    cv2.setNumThreads(1)
    layer, n, pace = fx.Layer(d.w, d.h), 0, 1 / 45
    with ThreadPoolExecutor(6) as pool:  # each picture is started a little before its time
        jobs, begin, last = {}, time.perf_counter() + .06, round(LONG / pace)
        i = started = 0
        while i <= last:
            while started <= min(last, i + 9):
                jobs[started] = pool.submit(d.ready, started * pace)
                started += 1
            picture = jobs.pop(i).result()
            wait = begin + i * pace - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            layer.raw(picture, left, top)
            n += 1
            on = max(i + 1, int((time.perf_counter() - begin) / pace))  # late: leave some out, never play slower
            for x in range(i + 1, min(on, started)):
                jobs.pop(x).cancel()
            started, i = max(started, on), on
    return n


if __name__ == "__main__":
    if sys.argv[1:2] == ["sheet"]:
        d = Dive(1.0, 1, sys.argv[4:], sys.argv[3] if len(sys.argv) > 3 else "ClaudeDive")
        at = (.08, .24, .42, .60, .76, .84, .94, 1.08, 1.3, 1.7, 2.15, 2.32)
        big = Image.new("RGB", (6 * 400, 2 * 361), (30, 60, 80))
        begin = time.perf_counter()
        for i, t in enumerate(at):
            c = d.frame(t)
            back = np.linspace((.16, .30, .42), (.75, .62, .45), d.h, dtype=np.float32)[:, None]
            big.paste(Image.fromarray(((c[..., :3] + back * (1 - c[..., 3:])) * 255).astype(np.uint8)).resize((398, 359)), (i % 6 * 400, i // 6 * 361))
        print("ms a picture", round((time.perf_counter() - begin) * 1000 / len(at), 1))
        big.save(sys.argv[2])
    elif not fx.calm():
        p = fx.cursor()
        x, y = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (p.x, p.y)
        import lang
        word = {"bye": lang.say("Αντίο!", "Goodbye!"), "later": lang.say("Τα λέμε!", "See you!")}.get(sys.argv[3] if len(sys.argv) > 3 else "", "ClaudeDive")
        print(play(x, y, word), "pictures")
