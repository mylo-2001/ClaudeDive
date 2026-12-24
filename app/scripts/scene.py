"""Remembers the last subtitles of a film (only in memory, never on the disk), to explain what just happened; and small jokes."""
from __future__ import annotations

import ctypes
import random
import re
import threading
import time
from collections import deque
from ctypes import wintypes as w
from pathlib import Path

import numpy as np
from PIL import Image, ImageGrab

import screen as s
import watch

ASKS = re.compile(r"δεν (?:το |την |τον )?(?:καταλαβα|επιασα|πιανω|καταλαβαινω)|εξηγησ|τι (?:εγινε|συνεβη|συμβαινει|ειπε|ειπαν|παιχτηκε|εννοει)|ποιοσ ειναι αυτ|ποια ειναι αυτ|γιατι (?:το |την |τον )?(?:εκαν|ειπ|κλαι|εφυγ|θυμωσ)|"
                  r"what (?:happened|did (?:he|she|they) say|is going on)|who is (?:he|she|that|this)|explain|didn.?t get")
JOKES = {
    "romance": ["Πάρε χαρτομάντιλα, ξέρω τι θα γίνει στο τέλος!", "Σοκολάτες έτοιμες; Θα τις χρειαστείς!", "Αν κλάψεις, εγώ δεν είδα τίποτα.", "Ένα επεισόδιο είπες, ε; Σε πιστεύω…"],
    "film": ["Πάρε πατατάκια, ξεκινάμε!", "Ποπ κορν έτοιμα; Σβήνω τα φώτα… αν μπορούσα.", "Κινητό στο αθόρυβο, εγώ θα κάνω ησυχία.", "Πάρε κάτι να τσιμπάς, έχει δρόμο αυτό!"],
    "scary": ["Κράτα μαξιλάρι, θα το χρειαστείς!", "Αν τρομάξεις, πάτησε παύση. Δεν θα το πω σε κανέναν."],
    "song": ["Δυνάμωσέ το, οι γείτονες το αγαπούν κι αυτοί!", "Καλή επιλογή. Χορεύω, απλώς δεν φαίνεται.", "Αυτό θα σου κολλήσει όλη μέρα."],
    "video": ["Ένα βίντεο μόνο, ε; Έτσι αρχίζουν όλα…", "Πάρε ποπ κορν, κι ας είναι τρία λεπτά."]} if s.Companion.GREEK else {
    "romance": ["Get the tissues, I know how this ends!"], "film": ["Grab the popcorn, here we go!"], "scary": ["Keep a pillow close!"], "song": ["Turn it up, the neighbours love it too!"], "video": ["Just one video, right?"]}
last_joke = ""


def joke(kind: str) -> str:
    """Never the same one twice in a row."""
    global last_joke
    last_joke = random.choice([j for j in JOKES[kind] if j != last_joke] or JOKES[kind])
    return last_joke


def mine(h: int, box: tuple) -> bool:
    """Only the film itself may be on the picture: another window over it stops the reading."""
    s.u.WindowFromPoint.restype, s.u.GetAncestor.restype = ctypes.c_void_p, ctypes.c_void_p
    for part in (.3, .5, .7):
        p = w.POINT(int(box[0] + (box[2] - box[0]) * part), (box[1] + box[3]) // 2)
        if s.u.GetAncestor(ctypes.c_void_p(s.u.WindowFromPoint(p)), 2) != h:
            return False
    return True


class Subtitles(threading.Thread):
    """While Netflix plays: each new subtitle as a small strip. Nothing else is kept, and it ends with the film."""

    def __init__(self, title: str = ""):
        super().__init__(daemon=True)
        self.title, self.rows, self.over = title, deque(maxlen=24), False

    def run(self) -> None:
        before, quiet, n = None, 0, 0
        while not self.over and quiet < 20:
            time.sleep(.8)
            if n % 36 == 0:
                quiet = 0 if any(p[1] == "Playing" and "netflix" in p[0].lower() for p in watch.player("list")) else quiet + 1
            n += 1
            h = next((h for h in s.windows() if s.exe(h) in watch.spot.BROWSERS and "netflix" in s.plain(s.title(h)) and not s.u.IsIconic(ctypes.c_void_p(h))), 0)
            if not h:
                quiet += 1
                continue
            x, y, ww, hh = s.rect(h)
            box = (x + ww // 8, y + int(hh * .66), x + ww - ww // 8, y + int(hh * .91))
            if not mine(h, box):
                continue
            im = ImageGrab.grab(box, all_screens=True).convert("L")
            mask = np.asarray(im.resize((160, 48))) > 190
            if not 12 < mask.sum() < 2600 or before is not None and (mask ^ before).sum() < 0.25 * max(mask.sum(), before.sum()):
                continue
            before = mask
            self.rows.append((time.time(), im.resize((560, round(560 * im.height / im.width)))))

    def sheet(self, h: int) -> Image.Image:
        """The last subtitles from old to new in two columns, and the film as it is now under them."""
        rows = [im for at, im in self.rows if time.time() - at < 240][-16:]
        now = Image.new("RGB", (1120, 1))
        f = s.STATE / "scene.png"
        try:
            s.picture(h, f)
            with Image.open(f) as p:
                now = p.convert("RGB").resize((1120, round(1120 * p.height / p.width)))
        finally:
            Path(f).unlink(missing_ok=True)
        high = max((im.height for im in rows), default=0)
        half = (len(rows) + 1) // 2
        out = Image.new("RGB", (1120, high * half + now.height + 12), "black")
        for i, im in enumerate(rows):
            out.paste(im, (560 * (i // half), high * (i % half)))
        out.paste(now, (0, high * half + 12))
        return out
