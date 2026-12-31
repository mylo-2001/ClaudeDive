"""Linux and Mac: "play it yourself". The thinking is play.py; here are the eyes and the hands.
Only the window that was in front, after a yes. The keys go only while it is in front. The first key, click or real movement of the person ends it at once.
Not in a browser: there a key may land in a field, and that cannot be told apart quickly enough."""
from __future__ import annotations

import struct
import sys
import threading
import time
from collections import deque
from types import SimpleNamespace

import numpy as np

import lang
import play
import screen as s
from backends.base import Stop as Refused
from rules import Stop, plain

say, MAC = lang.say, sys.platform == "darwin"
BROWSER = ("firefox", "chrom", "msedge", "microsoft-edge", "microsoft edge", "safari", "brave", "opera", "vivaldi", "librewolf", "epiphany", "zen", "arc", "webkit", "falkon", "konqueror")
OFFICE = ("soffice", "libreoffice", "word", "excel", "powerpoint", "pages", "numbers", "keynote", "finder", "nautilus", "nemo", "dolphin", "thunar", "gedit", "kate", "mousepad", "textedit", "notes", "messages", "calendar", "evolution",
          "geary", "preview", "evince", "okular", "steam", "lutris", "signal", "skype", "element", "gimp", "inkscape", "krita", "blender", "photos", "music")
EYES: list = []  # the reader of windows, for the tests too


def reader():
    if EYES:
        return EYES[0]
    if MAC:
        from backends.mac.desktop import desktop
    else:
        from backends.linux.pick import desktop
    return desktop


def fits(h: int, private) -> None:
    d = reader()
    if not MAC and not EYES and type(d).__name__ == "Wayland":
        raise Stop(say("Σε Wayland δεν μπορώ να παίξω: δεν βλέπω την εικόνα του παιχνιδιού και δεν πατάω πλήκτρα. Σε συνεδρία X11 γίνεται.", "On Wayland I cannot play: I do not see the picture of the game and press no keys. In an X11 session I can."))
    app, title = plain(d.exe(h)), plain(d.title(h))
    base = app.rsplit("/", 1)[-1].removesuffix(".exe").removesuffix(".bin")
    if private(h) or base in play.WORK or any(x in base for x in (*BROWSER, *OFFICE)):
        raise Stop(say("Σε αυτό το παράθυρο δεν παίζω. Άνοιξε το παιχνίδι μπροστά, όχι σε browser.", "I do not play in this window. Bring the game to the front, not one in a browser."))
    if play.MATCH.search(base) or play.MATCH.search(title):
        raise Stop(say("Εκεί παίζουν και άλλοι: αν παίξω εγώ, μπορεί να κλείσουν τον λογαριασμό σου. Παίζω σε παιχνίδια για έναν.", "Others play there too: if I play, they may close your account. I play games for one."))


def filmed(h: int):
    try:
        return reader().film(h)
    except Exception as e:  # noqa: BLE001 - an older Mac: then one picture after the other
        print("  (no running picture:", type(e).__name__, " ".join(str(e).split())[:60], "…", " ".join(str(e).split())[-200:], ")", flush=True)
        return None


class Eye:
    """The picture of the window itself, small. What lies over it is not in it."""

    def __init__(self, size: tuple[int, int], h: int, film=None):
        self.size, self.h, self.film, self.off = size, h, film, threading.Event()
        if MAC and not film:
            threading.Thread(target=self.open, daemon=True).start()

    def open(self) -> None:
        """Beside the game, because it takes a while: keys are let go and the person is watched meanwhile. Not before the window kept its size for a moment."""
        off = self.off
        if off.wait(.8):
            return
        film = filmed(self.h)
        if not off.is_set():
            self.film = film
        elif film:
            film.close()
        if film and off.is_set():  # it ended in this very moment
            self.close()

    def look(self, box, fine: bool = False) -> np.ndarray:
        import cv2
        if self.film and self.film.size != tuple(box[2:]):  # the window has another size: the film still shows the old one
            self.close()
            self.off = threading.Event()
            threading.Thread(target=self.open, daemon=True).start()
        if self.film:
            try:
                return cv2.resize(self.film.now(), self.size, interpolation=cv2.INTER_AREA if fine else cv2.INTER_NEAREST)[:, :, ::-1].copy()
            except Exception:  # noqa: BLE001 - it ended: the single pictures say why, or go on
                self.close()
        for again in (True, False):  # a busy Mac sometimes gives no picture for a moment
            try:
                im = np.asarray(reader().picture(self.h).convert("RGB"))
                break
            except Exception as e:  # noqa: BLE001 - whatever the system says, without a picture there is no game
                if not again:
                    raise Stop(str(e)[:200]) from None
                time.sleep(.1)
        return cv2.resize(im, self.size, interpolation=cv2.INTER_AREA if fine else cv2.INTER_NEAREST)

    def above(self, *a) -> list:
        return []

    def close(self) -> None:
        self.off.set()
        film, self.film = self.film, None
        if film:
            film.close()


class Hold(play.Hold):
    """Keys and buttons that are down. Everything is let go at the end, whatever happens."""

    def __init__(self, h: int):
        self.h, self.down, self.sent, self.was, self.odd = h, {}, deque(maxlen=60), deque(maxlen=4), deque(maxlen=4)
        self.looked, self.front = 0.0, True
        self.begin()

    def still(self) -> bool:
        """Is the game in front, and does it have the keyboard?"""
        raise NotImplementedError

    def person(self) -> str:
        """'key' or 'move' when an input came that is not ours."""
        raise NotImplementedError

    def mine(self) -> str:
        if s.HALT.is_set():
            return "stop"
        if time.time() - self.looked > .2:
            self.looked, self.front = time.time(), self.still()
        if not self.front:
            return "away"
        who = self.person()
        if who == "move":  # a table that shakes is not a hand
            self.odd.append(play.tick())
        return "person" if who == "key" or len(self.odd) == 4 and play.tick() - self.odd[0] < 600 else ""

    def end(self) -> None:
        pass


class Linux(Hold):
    NAMES = {"space": 0x20, "shift": 0xffe1, "ctrl": 0xffe3, "enter": 0xff0d, "tab": 0xff09, "esc": 0xff1b, "up": 0xff52, "down": 0xff54, "left": 0xff51, "right": 0xff53}

    def begin(self) -> None:
        from Xlib import display
        from Xlib.ext import xinput
        self.last: list[int] = []  # what was still down when the game ended
        self.d, self.news = display.Display(), display.Display()  # two lines: the news must not wait for an answer
        if not self.d.has_extension("XTEST") or not self.news.has_extension("XInputExtension"):
            raise Stop(say("Αυτή η επιφάνεια εργασίας δεν με αφήνει να παίξω με ασφάλεια.", "This desktop does not let me play safely."))
        self.news.xinput_query_version()
        self.raws = {xinput.RawKeyPress: "key", xinput.RawButtonPress: "key", xinput.RawMotion: "move"}
        self.ours = {x.deviceid for x in self.news.xinput_query_device(xinput.AllDevices).devices if "XTEST" in x.name}
        self.news.screen().root.xinput_select_events([(xinput.AllMasterDevices, sum(1 << k for k in self.raws))])
        self.news.sync()

    def still(self) -> bool:
        d = reader()
        top = d.stack()
        return bool(top) and top[0] == self.h and bool(d.focus(self.h))

    def person(self) -> str:
        found = ""
        for _ in range(200):
            if not self.news.pending_events():
                break
            e = self.news.next_event()
            kind = self.raws.get(getattr(e, "evtype", None))
            if kind and isinstance(e.data, bytes) and len(e.data) >= 12 and struct.unpack_from("=H", e.data, 10)[0] not in self.ours:
                found = "key" if "key" in (kind, found) else kind
        return found

    def send(self, *a, **k) -> None:
        from Xlib.ext import xtest
        xtest.fake_input(self.d, *a, **k)
        self.d.flush()

    def key(self, name: str, up: bool) -> None:
        from Xlib import X
        if code := self.d.keysym_to_keycode(self.NAMES.get(name) or ord(name)):
            self.send(X.KeyRelease if up else X.KeyPress, code)

    def let(self, now: float = 9e18) -> None:
        if now == 9e18:
            self.last = [c for k in self.down if k[0] == "k" and (c := self.d.keysym_to_keycode(self.NAMES.get(k[2:]) or ord(k[2:])))]
        super().let(now)

    def mouse(self, flags: int, dx: int = 0, dy: int = 0) -> None:
        from Xlib import X
        if flags == 1:
            return self.send(X.MotionNotify, True, x=dx, y=dy)
        return self.send(X.ButtonPress if flags in (2, 8) else X.ButtonRelease, 1 if flags in (2, 4) else 3)

    def under(self, x: int, y: int) -> bool:
        """Is it really the game that a click there meets, and not a message that came over it?"""
        root = self.d.screen().root
        there, win = root.query_pointer().child, self.d.create_resource_object("window", self.h)
        for _ in range(20):
            up = win.query_tree().parent
            if not up or up == root:
                break
            win = up
        return bool(there) and there.id == win.id

    def put(self, x: int, y: int) -> None:
        from Xlib import X
        self.send(X.MotionNotify, x=x, y=y)

    def cursor(self) -> tuple[int, int]:
        p = self.d.screen().root.query_pointer()
        return p.root_x, p.root_y

    def end(self) -> None:
        from Xlib import X
        try:
            for _ in range(5):  # the desktop itself says which keys are down: none of ours may stay so
                self.d.sync()
                keys = self.d.query_keymap()
                left = [c for c in self.last if keys[c >> 3] >> (c & 7) & 1]
                if not left:
                    break
                print("  (still down after the game, let go again:", left, ")", flush=True)
                for c in left:
                    self.send(X.KeyRelease, c)
                time.sleep(.05)
        finally:
            self.d.close(), self.news.close()


class Mac(Hold):
    """The keys go to the program of the game itself, so they cannot land anywhere else."""
    KEYS = {**dict(zip("asdfhgzxcv", range(10))), "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25, "7": 26, "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35,
            "l": 37, "j": 38, "k": 40, "n": 45, "m": 46, "enter": 36, "tab": 48, "space": 49, "esc": 53, "shift": 56, "ctrl": 59, "left": 123, "right": 124, "down": 125, "up": 126}

    def begin(self) -> None:
        import ApplicationServices as ax
        import Quartz
        if not ax.AXIsProcessTrusted():
            raise Stop(say("Άνοιξε πρώτα την «Προσβασιμότητα» για το ClaudeDive στις Ρυθμίσεις του Mac.", "First turn on “Accessibility” for ClaudeDive in the settings of the Mac."))
        self.q, self.pid, self.button = Quartz, reader().pid_of(self.h), None
        self.source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStatePrivate)
        self.last = self.count()

    def count(self) -> tuple[int, int]:
        """What came from the real keyboard and mouse. Ours is given in behind that place and is not counted."""
        q, n = self.q, lambda k: self.q.CGEventSourceCounterForEventType(self.q.kCGEventSourceStateHIDSystemState, k)
        return n(q.kCGEventKeyDown) + n(q.kCGEventLeftMouseDown) + n(q.kCGEventRightMouseDown), n(q.kCGEventMouseMoved)

    def still(self) -> bool:
        import ApplicationServices as ax
        every = ax.AXUIElementCreateSystemWide()  # asked anew each time; NSWorkspace knows of a change only in a program with a loop of events
        ax.AXUIElementSetMessagingTimeout(every, .3)
        bad, app = ax.AXUIElementCopyAttributeValue(every, "AXFocusedApplication", None)
        if bad or app is None:
            return False
        bad, pid = ax.AXUIElementGetPid(app, None)
        return not bad and pid == self.pid and self.foremost()

    def foremost(self) -> bool:
        """While a window is filmed the Mac itself puts a small sign into its title bar. It counts as a window of the game; anything else in front is another window."""
        d = reader()
        try:
            for w in d.windows():
                if w == self.h:
                    return True
                (x, y, wide, high), (a, b, c, e) = d.rect(self.h), d.rect(w)
                if d.pid_of(w) != self.pid or c > 120 or e > 30 or not (x <= a and a + c <= x + wide and y <= b and b + e <= y + 34):
                    return False
        except Refused:  # one of them closed meanwhile: the next look tells
            pass
        return False

    def person(self) -> str:
        was, self.last = self.last, self.count()
        return "key" if self.last[0] != was[0] else "move" if self.last[1] != was[1] else ""

    def key(self, name: str, up: bool) -> None:
        self.q.CGEventPostToPid(self.pid, self.q.CGEventCreateKeyboardEvent(self.source, self.KEYS[name], not up))

    def mouse(self, flags: int, dx: int = 0, dy: int = 0) -> None:
        q, at = self.q, self.cursor()
        if flags == 1:
            at, kind, b = (at[0] + dx, at[1] + dy), {0: q.kCGEventLeftMouseDragged, 1: q.kCGEventRightMouseDragged}.get(self.button, q.kCGEventMouseMoved), self.button or 0
        else:
            b = 0 if flags in (2, 4) else 1
            kind = {2: q.kCGEventLeftMouseDown, 4: q.kCGEventLeftMouseUp, 8: q.kCGEventRightMouseDown, 16: q.kCGEventRightMouseUp}[flags]
            self.button = b if flags in (2, 8) else None
        e = q.CGEventCreateMouseEvent(self.source, kind, at, b)
        if flags == 1:
            q.CGEventSetIntegerValueField(e, q.kCGMouseEventDeltaX, dx), q.CGEventSetIntegerValueField(e, q.kCGMouseEventDeltaY, dy)
        q.CGEventPost(q.kCGSessionEventTap, e)

    def under(self, x: int, y: int) -> bool:
        """What the Mac itself finds at that point. Many games say nothing about their inside: then the window in front counts."""
        import ApplicationServices as ax
        every = ax.AXUIElementCreateSystemWide()
        ax.AXUIElementSetMessagingTimeout(every, .15)
        bad, there = ax.AXUIElementCopyElementAtPosition(every, x, y, None)
        if bad or there is None:
            return True
        bad, pid = ax.AXUIElementGetPid(there, None)
        return bool(bad) or pid == self.pid

    def put(self, x: int, y: int) -> None:
        self.q.CGEventPost(self.q.kCGSessionEventTap, self.q.CGEventCreateMouseEvent(self.source, self.q.kCGEventMouseMoved, (x, y), 0))

    def cursor(self) -> tuple[int, int]:
        p = self.q.CGEventGetLocation(self.q.CGEventCreate(None))
        return int(p.x), int(p.y)


class Player(play.Player):
    def __init__(self, live, h: int, order: str, private, minds: int = 3):
        super().__init__(live, h, order, minds)
        self.private, self.eyes, self.fitted = private, self.see, 0.0

    def see(self, size: tuple[int, int]) -> Eye:
        film, self.film = self.film, None  # the one that was opened before the game began, only once
        return Eye(size, self.h, film)

    film = None

    def place(self) -> tuple[int, int, int, int]:
        return tuple(reader().rect(self.h))

    def fit(self) -> None:
        if time.time() - self.fitted > .5:
            fits(self.h, self.private)
            self.fitted = time.time()

    def run(self, going=lambda: True) -> str:
        fits(self.h, self.private)
        hold = self.hold = (Mac if MAC else Linux)(self.h)
        minds = []
        try:
            if MAC:  # before the first key: the Mac may ask the person about it with a window of its own
                self.film = filmed(self.h)
            end = time.time() + 8
            while going() and not hold.still():
                if time.time() > end:
                    raise Stop(say("Φέρε το παιχνίδι μπροστά και πες το ξανά.", "Bring the game to the front and say it again."))
                time.sleep(.2)
            hold.person()  # the click that said yes, or that brought the game to the front
            minds = [play.Mind(i, self.model) for i in range(self.count)]
            return self.play(minds, hold, going)
        finally:
            try:
                hold.let()
            finally:
                try:
                    for x in (self.eye, self.film):  # nothing is filmed after the game
                        if x:
                            x.close()
                finally:
                    for m in minds:
                        m.stop()
                    hold.end()

    def may_key(self, key: str) -> bool:
        return key != "ctrl" and self.hold.still()  # with a letter it would be an order to the program: close, save, send

    def may(self, hold: Hold) -> bool:
        (x, y), (a, b, w, h) = hold.cursor(), self.place()
        top = 0 if not MAC else 32  # the bar with the red button
        return a < x < a + w and b + top < y < b + h and hold.still() and hold.under(x, y)


def do(live, order: str, host) -> None:
    if not host.right("hands") or not host.right("look"):
        host.rights()
        raise Stop(say("Άνοιξε το «Να δουλεύω σε ένα πρόγραμμα» και το «Ένα παράθυρο που διαλέγεις» στις άδειες, και πες το ξανά.", "Turn on “To work in a program” and “A window you choose” in the permissions, and say it again."))
    one = host.front()
    if not one:
        raise Stop(say("Φέρε πρώτα το παιχνίδι μπροστά.", "First bring the game to the front."))
    fits(one["id"], host.private)
    if not host.sure(say(f"Να παίξω στο «{one['title'][:60]}»; Πατάω πλήκτρα και στέλνω εικόνες του στο Claude. Άγγιξε κάτι και σταματάω.", f"Shall I play in “{one['title'][:60]}”? I press keys and send pictures of it to Claude. Touch anything and I stop.")):
        raise Stop(say("Εντάξει, δεν παίζω.", "All right, I do not play."))
    going = lambda: live.turn == 0 and host.right("hands") and host.right("look")

    def says(told: str, words=None) -> None:
        live.j["now"] = told[:90]
    live.game_says = says
    live.answer(Player(live, one["id"], order, host.private).run(going) or say("Σταμάτησα", "I stopped"))
