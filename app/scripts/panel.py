"""The two windows where the person gives permission. Both are real windows: only a click (or key) of the person answers.
  panel.py '{"mode": "agree", "have": {...}}'                 what the helper may use; prints {"agree": {...}} or {"no": 1}
  panel.py '{"mode": "ask", "what": "Send", "app": "...", "at": [x, y]}'   one action; prints {"yes": 1} or {"no": 1}"""
from __future__ import annotations

import lang
import ctypes
import json
import math
import sys
import time
import tkinter as tk
from ctypes import wintypes as w

from PIL import Image, ImageDraw, ImageFont, ImageTk

import button
import card
import fx

u = ctypes.windll.user32
el = button.GREEK
import look

PAPER, INK, SOFT, LINE, CLAY, DEEP, TEAL = look.PANEL
GREY = tuple((a + b) // 2 for a, b in zip(SOFT, LINE)) if look.NOW["set"] != "ocean" else (150, 147, 138)
say = lang.say
PARTS = [
    ("screen", say("Οθόνη, ποντίκι και πληκτρολόγιο", "Screen, mouse and keyboard"),
     say("Βλέπω το παράθυρο που δουλεύουμε και κάνω ό,τι μου ζητάς. Χρειάζεται για να δουλέψω.", "I see the window we work in and do what you ask. Needed to work at all.")),
    ("mic", say("Μικρόφωνο", "Microphone"),
     say("Μόνο όσο το κουμπί είναι ανοιχτό. Ο ήχος μένει εδώ και δεν αποθηκεύεται.", "Only while the button is on. The sound stays here and is not kept.")),
    ("camera", say("Κάμερα", "Camera"),
     say("Μία φωτογραφία όταν το ζητήσεις, με 3-2-1 στην οθόνη. Μετά τη σβήνω.", "One photo when you ask, with 3-2-1 on the screen. Then it is deleted.")),
    ("eyes", say("Ζωντανή κάμερα", "Live camera"),
     say("Σε βλέπω όσο το παράθυρο της κάμερας είναι ανοιχτό. Το βίντεο μένει εδώ. Στο Claude πάνε μόνο εικόνες όταν ρωτάς, παίζουμε ή περιμένω κάτι.",
         "I see you while the camera window is open. The video stays here. Only pictures go to Claude, when you ask, we play or I wait for something.")),
    ("browsers", say("Chrome, Edge και άλλοι browsers", "Chrome, Edge and other browsers"),
     say("Να δουλεύω και σε ιστοσελίδες, με τους λογαριασμούς που έχεις ανοιχτούς. Κάθε κείμενο το διαβάζεις πριν το γράψω. Σε mail, τράπεζες, πληρωμές και σελίδες σύνδεσης ρωτάω σε κάθε βήμα. Πληρώνω μόνο με κάρτα που έχεις ήδη αποθηκεύσει, αφού δεις το ποσό και πατήσεις ναι.", "To work on web pages too, with the accounts you are signed in to. You read every text before I write it. On mail, bank, payment and sign-in pages I ask before every step. I pay only with a card you have saved there, after you saw the amount and pressed yes.")),
    ("files", say("Αρχεία και ρυθμίσεις των Windows", "Files and Windows settings"),
     say("Ανοίγω, φτιάχνω και μετακινώ αρχεία σε όλο το PC. Για να σβήσω κάτι ρωτάω κάθε φορά.", "I open, create and move files on the whole PC. Before I delete anything I ask, every time.")),
    ("code", say("VS Code και Claude Code", "VS Code and Claude Code"),
     say("Γράφω prompt, κώδικα και εντολές. Πριν ξεκινήσει κάτι, σου δείχνω τι ακριβώς και ρωτάω.", "I write prompts, code and commands. Before anything starts I show you exactly what, and ask.")),
    ("skills", say("Τα skills μου", "My skills"),
     say("Διαβάζω τα skills που έχεις στο Claude Code και διαλέγω ένα ή δύο όταν φτιάχνω σελίδες. Νέα γράφω ή κατεβάζω μόνο αφού πεις ναι. Όσα διαβάζω πάνε στο Claude σου.",
         "I read the skills you have in Claude Code and choose one or two when I make pages. I write or download new ones only after your yes. What I read goes to your Claude.")),
    ("links", say("Συνδέσεις και αναζήτηση", "Connections and search"),
     say("Διαβάζω Gmail, Ημερολόγιο, Drive, GitHub και ό,τι άλλο έχεις συνδέσει στο Claude, και ψάχνω στο ίντερνετ. Πριν στείλω ή αλλάξω κάτι, σου το δείχνω και ρωτάω.",
         "I read Gmail, Calendar, Drive, GitHub and whatever else is connected to your Claude, and search the web. Before I send or change anything I show it and ask.")),
    ("memory", say("Μνήμη", "Memory"),
     say("Κρατάω όσα μου λες με «θυμήσου», σε ένα αρχείο σε αυτό το PC.", "I keep what you tell me to remember, in one file on this PC.")),
    ("recall", say("Μνήμη οθόνης", "Memory of the screen"),
     say("Θυμάμαι για 2 ώρες τίτλους και κείμενο από τα παράθυρα, για να ρωτάς «ποιο ήταν αυτό που έβλεπα». Μένουν στη μνήμη του PC και σβήνουν όταν κλείσω. Στο Claude πάνε μόνο λίγα, όταν ρωτήσεις.",
         "For 2 hours I remember titles and words of windows, so you can ask “what was that page I saw”. They stay in the memory of this PC and are gone when I close. Only a few go to Claude, when you ask.")),
    ("obsidian", say("Μνήμη στο Obsidian", "Memory in Obsidian"),
     say("Όταν το ζητήσεις, γράφω όσα μαθαίνω για σένα και όσα συζητάμε, μόνο στον φάκελο ClaudeDive του vault σου. Τα βλέπεις, τα αλλάζεις, τα σβήνεις.",
         "When you ask for it, I write what I learn about you and what we talk about, only in the folder ClaudeDive of your vault. You see it, change it, delete it.")),
    ("tv", say("Τηλεόραση", "TV"),
     say("Τηλεχειριστήριο για Google TV και Android TV στο ίδιο Wi-Fi. Μόλις το ανοίξεις, η τηλεόραση δείχνει έναν κωδικό και ανοίγω παράθυρο να τον γράψεις.",
         "A remote for Google TV and Android TV in the same Wi-Fi. When you turn it on, the TV shows a code and I open a window where you type it.")),
    ("splash", say("Βουτιά στο άνοιγμα", "Dive at the start"),
     say("Το ζωάκι βουτάει στο νερό όταν ανοίγω και όταν κλείνω. Αν σε κουράζει, κλείσ' το από εδώ. Οι υπόλοιπες κινήσεις μένουν.", "The creature dives into the water when I open and when I close. If you get tired of it, turn it off here. The other movements stay.")),
    ("booth", say("Photo Booth Pro", "Photo Booth Pro"),
     say("Πατάω τα κουμπιά του για φωτογραφίες, βίντεο και εφέ όταν το λες. Όσο είναι ανοιχτό, σε βλέπω αν με ρωτήσεις. Τα αρχεία μένουν στη δική του συλλογή.",
         "I press its buttons for photos, videos and effects when you say so. While it is open I see you if you ask me. The files stay in its own gallery.")),
]
NOTES = [
    say("Το Obsidian και το Photo Booth Pro τα φτιάχνουν άλλοι και έχουν δικούς τους όρους. Δεν τα έχεις ή δεν ξέρεις πώς; Πες «βοήθησέ με να εγκαταστήσω το Obsidian» και σε βοηθάει το Claude Code.",
        "Obsidian and Photo Booth Pro are made by others and have their own terms. You do not have them or do not know how? Say “help me install Obsidian” and Claude Code helps you."),
    say("Όταν χρειάζεται σκέψη, η εικόνα του παραθύρου, τα ονόματα των κουμπιών, το αίτημα και η φωτογραφία πάνε στην Anthropic, "
        "με τον δικό σου λογαριασμό Claude.", "When it needs thinking, the picture of the window, the names of its buttons, your request and the photo go to Anthropic, on your own Claude account."),
    say("Πριν στείλω, δημοσιεύσω ή σβήσω κάτι, σε ρωτάω. Κωδικούς, πληρωμές, εγκαταστάσεις και αποδοχή όρων τα κάνεις πάντα εσύ.",
        "Before I send, publish or delete, I ask. Passwords, payments, installs and accepting terms are always yours."),
    say("Κουνάς το ποντίκι και σταματάω. Αλλάζεις γνώμη όποτε θέλεις: γράψε /άδειες.", "Move the mouse and I stop. Change your mind any time: type /permissions."),
]


WHOLE, ROWS = ("pay", "page", "personal", "claude", "command", "skill", "away", "update", "routine", "live", "meeting", "recipe", "share", "undo", "mcp", "plugin", "tidy", "hidden", "heal", "redo", "close", "kill", "home", "tv", "again", "team", "local", "server", "upload", "afar", "battle"), 15  # questions that show all of their text, and the lines of one page


class Panel:
    def __init__(self, o: dict):
        self.o, self.ask, self.still = o, o["mode"] == "ask", fx.calm()
        at = o.get("at")
        if not at:
            p = w.POINT()
            u.GetCursorPos(ctypes.byref(p))
            at = (p.x, p.y)
        x1, y1, x2, y2 = card.work_area(*at)
        u.MonitorFromPoint.restype = ctypes.c_void_p
        dx, dy = w.UINT(96), w.UINT(96)
        ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(u.MonitorFromPoint(w.POINT(int(at[0]), int(at[1])), 2)), 0, ctypes.byref(dx), ctypes.byref(dy))
        self.k = min(dx.value / 96 * look.ZOOM, (y2 - y1 - 30) / (860 if self.ask else 600))
        self.fonts = {}
        self.page, self.pages = 0, 1
        self.on = {n: bool(o.get("have", {}).get(n, n == "splash")) for n, _, _ in PARTS} | {"screen": True}
        self.knob = {n: float(v) for n, v in self.on.items()}
        self.warm: dict[str, float] = {}
        self.hot, self.down, self.focus, self.keys, self.answer, self.out = "", "", -1, False, {"no": 1}, None
        self.base = None
        self.W = 400 if self.ask else 1616
        if not self.ask:  # as large as the screen allows, in every language
            k, self.k = self.k, 1.0
            self.lay()
            self.k, self.fonts = min(k, (y2 - y1 - 30) / self.H, (x2 - x1 - 30) / self.W), {}
        self.lay()
        W, H = round(self.W * self.k), round(self.H * self.k)
        if self.ask:
            x, y = min(max(at[0] - W // 2, x1 + 10), x2 - W - 10), min(max(at[1], y1 + 10), y2 - H - 10)
        else:
            x, y = (x1 + x2 - W) // 2, (y1 + y2 - H) // 2
        self.x, self.y, self.w, self.h = int(x), int(y), W, H
        r = self.root = tk.Tk()
        r.title("ClaudeDive")
        r.overrideredirect(True)
        r.attributes("-topmost", True, "-alpha", 0.0)
        r.geometry(f"{W}x{H}+{self.x}+{self.y}")
        self.view = tk.Label(r, bd=0, highlightthickness=0)
        self.view.pack()
        r.update_idletasks()
        h = ctypes.c_void_p(u.GetAncestor(ctypes.c_void_p(r.winfo_id()), 2))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 33, ctypes.byref(ctypes.c_int(2)), 4)  # round corners and a shadow from Windows
        if self.ask:  # the app in front stays in front, so an open menu or dialog does not change under the question
            u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x8000000)
        else:
            r.focus_force()
        r.bind("<Motion>", lambda e: self.over(e.x, e.y))
        r.bind("<Leave>", lambda e: self.over(-1, -1))
        r.bind("<Button-1>", lambda e: (self.over(e.x, e.y), setattr(self, "down", self.hot)))
        r.bind("<ButtonRelease-1>", lambda e: (self.over(e.x, e.y), self.press(self.hot) if self.hot and self.hot == self.down else None, setattr(self, "down", "")))
        r.bind("<Tab>", lambda e: self.step(-1 if e.state & 1 else 1))
        r.bind("<space>", lambda e: self.key())
        r.bind("<Return>", lambda e: self.key())
        r.bind("<Escape>", lambda e: self.press("no"))
        r.bind("<Alt-F4>", lambda e: self.press("no"))
        self.born = self.then = time.time()
        r.after(1, self.tick)
        r.mainloop()
        print(json.dumps(self.answer), flush=True)

    # --- where everything is
    def font(self, size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = size, bold
        if key not in self.fonts:
            self.fonts[key] = ImageFont.truetype("seguisb.ttf" if bold else "segoeui.ttf", round(size * self.k))
        return self.fonts[key]

    def wrap(self, text: str, size: float, wide: float, bold: bool = False) -> list[str]:
        lines, f = [""], self.font(size, bold)
        words = []
        for word in text.split():  # a word wider than the card goes on in the next line: nothing may stand outside of it
            while f.getlength(word) > wide * self.k and len(word) > 1:
                n = next(i for i in range(1, len(word) + 1) if f.getlength(word[:i + 1]) > wide * self.k)
                words.append(word[:n])
                word = word[n:]
            words.append(word)
        for word in words:
            if lines[-1] and f.getlength(lines[-1] + " " + word) > wide * self.k:
                lines.append(word)
            else:
                lines[-1] = (lines[-1] + " " + word).strip()
        return lines

    def whole(self, put, y: float) -> float:
        """Every word that the yes is for. What does not fit goes on over the next pages, and only the last one has the yes."""
        rows = [x for line in self.o["what"].split("\n") for x in self.wrap(line, 13.5, 296)]
        self.pages = max(1, -(-len(rows) // ROWS))
        for line in rows[self.page * ROWS:(self.page + 1) * ROWS]:
            put(line or " ", 78, y, 13.5, INK, 400)
            y += 13.5 * 1.35
        return y if self.pages == 1 else y + (ROWS - len(rows[self.page * ROWS:(self.page + 1) * ROWS])) * 13.5 * 1.35  # the window keeps its size

    def lay(self) -> None:
        """Every text with its place, and every button with its rectangle, in units of 100%."""
        self.texts, self.spots, self.lines = [], {}, []

        def put(text, x, y, size, color, wide, bold=False, gap=1.35):
            for line in self.wrap(text, size, wide, bold):
                self.texts.append((line, x, y, size, color, bold))
                y += size * gap
            return y
        if self.ask:
            name = " ".join(self.o["what"].strip("'").split())
            long = len(name) > 60  # then all of it stands below, because the end may be what matters
            what = "" if name == "?" else say("αυτό", "this") if long else f"«{name}»"
            kind = self.o.get("kind")
            y = put({"pay": say("Να το πατήσω; Πληρώνει ή παραγγέλνει.", "Press this? It pays or orders."), "personal": say("Να δουλέψω σε αυτή τη σελίδα;", "Work on this page?"), "page": say("Να το γράψω στη σελίδα;", "Write this on the page?"), "delete": say(f"Να σβήσω {what};", f"Delete {what}?"), "run": say(f"Να ανοίξω το πρόγραμμα {what};", f"Start the program {what}?"),
                          "battle": say("Σε προκαλούν σε μάχη. Δέχεσαι;", "You are challenged to a battle. Do you accept?"), "local": say("Να δουλέψω με δικό σου μοντέλο;", "Work with your own model?"), "close": say("Να το κλείσω;", "Close it?"), "kill": say("Να το τερματίσω;", "End it?"), "home": say("Να το προσθέσω;", "Add this?"), "again": say("Να το ξαναβάλω;", "Put it on again?"), "redo": say("Να το ξανακάνω;", "Do this again?"), "tv": say("Να συνδεθώ με την τηλεόραση;", "Connect to this TV?"), "team": say("Να ξεκινήσουν;", "Shall they start?"), "hidden": say("Να το στείλω αυτό;", "Send this?"), "server": say("Να συνδεθώ με αυτόν τον server;", "Connect to this server?"), "upload": say("Να ανέβει αυτό το βίντεο;", "Upload this video?"), "afar": say("Να ανοίξω τον δρόμο για το κινητό;", "Open the way for your phone?"), "heal": say("Να κρατήσω τη διόρθωση;", "Keep the repair?"), "claude": say("Να το ξεκινήσω στο Claude Code;", "Start this in Claude Code?"), "command": say("Να τρέξω αυτή την εντολή;", "Run this command?"), "link": say("Να το κάνω;", "Shall I do this?"), "routine": say("Να το προγραμματίσω;", "Schedule this?"), "tidy": say("Να τα τακτοποιήσω έτσι;", "Sort them like this?"), "live": say("Να κοιτάω ζωντανά;", "Shall I watch live?"), "meeting": say("Να κρατήσω σημειώσεις;", "Shall I take notes?"), "recipe": say("Συνταγή από άλλον", "A recipe from somebody else"), "share": say("Να γίνει αρχείο για άλλους;", "Make a file for others?"), "undo": say("Να το γυρίσω πίσω;", "Put this back?"), "mcp": say("Να το συνδέσω;", "Connect this?"), "plugin": say("Να το κάνω στα plugins;", "Do this to your plugins?"), "skill": say("Να το βάλω στα skills σου;", "Add this to your skills?"), "update": say("Να βάλω τη νέα έκδοση;", "Install the new version?"), "away": say("Να το βγάλω από τα skills σου;", "Take this out of your skills?")}.get(
                kind, say(f"Να πατήσω {what or 'αυτό το κουμπί χωρίς όνομα'};", f"Press {what or 'this button without a name'}?")), 78, 18, 17, INK, 296, True)
            if kind in WHOLE or long and kind != "link":  # all of it, so the yes is for what is really written here
                y = self.whole(put, y + 3) + 4
            if kind == "link":  # every word of it: longer things never get here
                for line in self.o["what"].split("\n"):
                    y = put(line or " ", 78, y + 2, 13.5, INK, 296)
            y = put(self.o.get("app", "")[:260] if kind else say("Στο ", "In ") + self.o.get("app", "")[:60], 78, y + 2, 13, SOFT, 296) + (2 if kind == "delete" else 14)
            if kind == "delete":
                y = put(say("Πάει στον Κάδο, από εκεί γυρίζει πίσω.", "It goes to the Recycle Bin and can come back."), 78, y, 13, SOFT, 296) + 14
            self.spots["no"], self.spots["yes"] = (20, y, 170, 40), (200, y, 180, 40)
            self.H = y + 58
            return
        y = put(say("Τι μπορεί να χρησιμοποιεί το ClaudeDive", "What ClaudeDive may use"), 92, 24, 20, INK, 420, True)
        y = put(say("Διάλεξε εσύ. Τίποτα δεν ανοίγει πριν πατήσεις «Συμφωνώ».", "You choose. Nothing opens before you press “I agree”."), 92, y + 1, 13.5, SOFT, 420)
        y = max(y, 84) + 12
        for i in range(0, len(PARTS), 4):  # four side by side, so the window fits a small screen
            self.lines.append(y)
            top, ends = y, []
            for j, (name, title, text) in enumerate(PARTS[i:i + 4]):
                x = 28 + j * (self.W // 4)
                ends.append(put(text, x, put(title, x, top + 10, 15, INK, 296, True) + 1, 13, SOFT, 300) + 10)
            y = max(ends)
            for j, (name, _, _) in enumerate(PARTS[i:i + 4]):
                self.spots[name] = (14 + j * (self.W // 4), top + 3, self.W // 4 - 22, y - top - 5)
        self.lines.append(y)
        y += 10
        for text in NOTES:
            y = put(text, 28, y, 13, SOFT, self.W - 56) + 6
        y += 8
        self.spots["all"], self.spots["no"], self.spots["yes"] = (20, y, 170, 42), (self.W - 332, y, 140, 42), (self.W - 180, y, 160, 42)
        self.H = y + 60

    # --- the person
    def over(self, x: float, y: float) -> None:
        x, y = x / self.k, y / self.k
        self.hot = next((n for n, (a, b, c, d) in self.spots.items() if a <= x < a + c and b <= y < b + d and n != "screen"), "")
        self.root.configure(cursor="hand2" if self.hot else "")

    def step(self, way: int) -> str:
        names = [n for n in self.spots if n != "screen"]
        self.focus, self.keys = (self.focus + way if self.keys else 0 if way > 0 else -1) % len(names), True
        return "break"

    def key(self) -> None:
        if self.keys:
            self.press([n for n in self.spots if n != "screen"][self.focus])

    def press(self, name: str) -> None:
        if self.out or time.time() - self.born < 0.5:  # a click that was already on its way is not an answer
            return
        if name in self.on:
            self.on[name] = not self.on[name]
        elif name == "all":
            self.on = {**dict.fromkeys(self.on, not all(v for n, v in self.on.items() if n != "recall")), "recall": self.on["recall"], "screen": True}  # the memory of the screen is only ever turned on by itself
        elif name == "yes" and self.page < self.pages - 1:
            self.page += 1
            self.born = time.time()  # a double click must not also press the yes that comes now
            self.lay()
            self.base = None
        elif name in ("yes", "no"):
            self.answer = {"no": 1} if name == "no" else {"yes": 1} if self.ask else {"agree": self.on}
            self.out = time.time()

    # --- the picture
    def tick(self) -> None:
        now = time.time()
        dt, self.then = min(0.05, now - self.then), now
        move = 1.0 if self.still else min(1, dt * 14)
        names = [n for n in self.spots if n != "screen"]
        for n in names:
            goal = 1.0 if self.hot == n else 0.0
            self.warm[n] = goal if abs(goal - self.warm.get(n, 0)) < 0.01 else self.warm.get(n, 0) + (goal - self.warm.get(n, 0)) * move
            if n in self.on:
                self.knob[n] += (self.on[n] - self.knob[n]) * move
        if self.ask and now - self.born > 30 and not self.out:
            self.out = now
        grow = 1.0 if self.still else fx.glide((now - self.born) / 0.3)
        if self.out:
            grow = 0.0 if self.still else 1 - fx.glide((now - self.out) / 0.2)
            if grow <= 0.01:
                return self.root.destroy()
        self.paint(now)
        self.root.geometry(f"+{self.x}+{self.y + round(14 * (1 - grow) * self.k)}")
        self.root.attributes("-alpha", grow)
        self.root.after(16 if self.hot or grow < 1 else 33, self.tick)

    def paint(self, now: float) -> None:
        k, n = self.k, 3
        z = k * n
        if not self.base:
            self.base = Image.new("RGB", (self.w, self.h), PAPER)
            d = ImageDraw.Draw(self.base)
            for y in self.lines:
                d.line((28 * k, y * k, self.w - 28 * k, y * k), fill=LINE, width=1)
            for text, x, y, size, color, bold in self.texts:
                d.text((x * k, y * k), text, font=self.font(size, bold), fill=color)
        im = self.base.copy()

        def piece(x, y, wide, tall, draw, ground=PAPER):
            """A small part drawn three times larger, for smooth edges."""
            X, Y, W, H = round(x * k), round(y * k), round(wide * k), round(tall * k)
            p = Image.new("RGB", (W * n, H * n), ground)
            draw(ImageDraw.Draw(p), W * n, H * n)
            im.paste(p.resize((W, H), Image.Resampling.BOX), (X, Y))

        live = sum(self.on.values()) / len(self.on)

        def friend(d, W, H):  # it looks at the question and hops when the mouse is over yes
            button.creature(d, W / 2, H / 2 + 3 * z, (1.75 if self.ask else 2.1) * z, CLAY, PAPER, not self.ask and live > 0.9, now, self.warm.get("yes", 0), 0.25, self.still)
        piece(*((16, 12, 54, 56) if self.ask else (24, 20, 60, 60)), friend)

        focus = [m for m in self.spots if m != "screen"][self.focus] if self.keys else ""
        mix = lambda a, b, t: tuple(round(p + (q - p) * t) for p, q in zip(a, b))
        for name in self.on if not self.ask else ():
            t, (x, y, wide, tall) = self.knob[name], self.spots[name]

            def switch(d, W, H, t=t, name=name):
                locked = name == "screen"
                d.rounded_rectangle((2 * z, 2 * z, W - 2 * z, H - 2 * z), (H - 4 * z) / 2, fill=mix(GREY, (133, 160, 172) if locked else TEAL, t))
                r, pull = H / 2 - 5 * z, math.sin(math.pi * min(1, max(0, t))) * 4 * z
                cx = 2 * z + (H - 4 * z) / 2 + t * (W - H)
                d.rounded_rectangle((cx - r - pull, H / 2 - r, cx + r + pull, H / 2 + r), r, fill=(255, 255, 255))
                if focus == name or self.warm.get(name, 0) > 0.05:
                    d.rounded_rectangle((0, 0, W - 1, H - 1), H / 2, outline=INK if focus == name else mix(PAPER, TEAL, self.warm[name]), width=round(1.3 * z))
            piece(x + wide - 64, y + tall / 2 - 15, 50, 30, switch)
        labels = {"no": say("Όχι", "No") if self.ask else say("Όχι τώρα", "Not now"), "yes": {"pay": say("Ναι, πλήρωσε", "Yes, pay"), "page": say("Ναι, γράψε το", "Yes, write it"), "battle": say("Ναι, πάμε!", "Yes, let’s go!"), "delete": say("Ναι, σβήσ’ το", "Yes, delete it"), "run": say("Ναι, άνοιξέ το", "Yes, start it"), "claude": say("Ναι, ξεκίνα", "Yes, start"), "routine": say("Ναι", "Yes"), "tidy": say("Ναι, εφαρμογή", "Yes, do it"), "live": say("Ναι, κοίτα", "Yes, watch"), "meeting": say("Ναι, συμφωνούν όλοι", "Yes, all agree"), "recipe": say("Ναι", "Yes"), "share": say("Ναι", "Yes"), "undo": say("Ναι, γύρισέ το", "Yes, put it back"), "skill": say("Ναι, βάλ' το", "Yes, add it"), "update": say("Ναι, βάλ' τη", "Yes, install it"), "away": say("Ναι, βγάλ' το", "Yes, take it out"), "command": say("Ναι, τρέξ’ την", "Yes, run it"), "link": say("Ναι, κάν’ το", "Yes, do it"), "hidden": say("Ναι, στείλ’ το", "Yes, send it"), "server": say("Ναι, συνδέσου", "Yes, connect"), "upload": say("Ναι, ανέβασέ το", "Yes, upload it"), "afar": say("Ναι, άνοιξέ τον", "Yes, open it"), "close": say("Ναι, κλείσ’ το", "Yes, close it"), "kill": say("Ναι, τερμάτισέ το", "Yes, end it"), "heal": say("Ναι, κράτα το", "Yes, keep it"), "again": say("Ναι", "Yes"), "redo": say("Ναι, κάν’ το", "Yes, do it")}.get(self.o.get("kind"), say("Ναι", "Yes") if self.o.get("kind") in WHOLE else say("Ναι, πάτα το", "Yes, press it")) if self.ask else say("Συμφωνώ", "I agree"),
                  "all": say("Κλείσ’ τα όλα", "All off") if all(v for n, v in self.on.items() if n != "recall") else say("Άνοιξέ τα όλα", "Turn all on")}
        if self.page < self.pages - 1:
            labels["yes"] = say(f"Συνέχεια {self.page + 1}/{self.pages}", f"Go on {self.page + 1}/{self.pages}")
        for name, text in labels.items():
            if name not in self.spots:
                continue
            x, y, wide, tall = self.spots[name]
            t, main = self.warm.get(name, 0), name == "yes"
            low, high = (DEEP, (28, 100, 134) if look.NOW["set"] == "ocean" else mix(DEEP, (0, 0, 0), 0.28)) if main else (PAPER, mix(PAPER, LINE, 0.62))

            def plate(d, W, H, t=t, main=main, low=low, high=high, name=name):  # the other colour rises like water, as on the button
                box, r = (2 * z, 2 * z, W - 2 * z, H - 2 * z), 11 * z
                mask = Image.new("L", (W, H))
                ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
                fill = Image.new("RGB", (W, H), low)
                if t > 0.01:
                    top = H * (1 - t * 1.08)
                    f = ImageDraw.Draw(fill)
                    wave = 0 if self.still else 3 * z * math.sin(math.pi * min(1, t))
                    f.polygon([(0, H), *((X, top + wave * math.sin(X / (9 * z) + now * 7)) for X in range(0, W + 1, 6)), (W, H)], fill=high)
                d._image.paste(fill, (0, 0), mask)
                if not main and name != "all":
                    d.rounded_rectangle(box, r, outline=GREY, width=round(1.2 * z))
                if focus == name:
                    d.rounded_rectangle((0, 0, W - 1, H - 1), r + 2 * z, outline=INK, width=round(1.4 * z))
            piece(x, y, wide, tall, plate)
            f = self.font(14.5, main)
            d = ImageDraw.Draw(im)
            d.text(((x + wide / 2) * k, (y + tall / 2 - (0.6 if self.down == name else 1)) * k), text, font=f, fill=(255, 255, 255) if main else INK, anchor="mm")
        self.photo = ImageTk.PhotoImage(im)
        self.view.configure(image=self.photo)


if __name__ == "__main__":
    Panel(json.loads(sys.argv[1] if sys.argv[1] != "-" else sys.stdin.buffer.read()))  # a long list does not fit in an order
