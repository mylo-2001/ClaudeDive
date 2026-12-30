"""Linux and Mac: the real mouse and keyboard for touch.py, in one window. The base is the one that plays games (gamer.py): it also notices the person."""
from __future__ import annotations

import time

import gamer
from rules import Stop

say, MAC = gamer.say, gamer.MAC


class Common:
    pace = 1.0  # 2.5 with /speed slow, half with turbo

    def ready(self, wait: float = 4) -> None:
        """Brings the window to the front and waits until it has the keyboard."""
        if self.still():
            return
        self.raise_()
        end, again = time.time() + wait, time.time() + 1
        while not self.still():
            if time.time() > again:
                again = time.time() + 1
                self.raise_()
            if time.time() > end:
                raise Stop(say("Δεν μπορώ να φέρω αυτό το παράθυρο μπροστά. Φέρε το εσύ και πες το ξανά.", "I cannot bring this window to the front. Bring it there yourself and say it again."))
            time.sleep(.1)

    def back(self) -> None:
        self.ready()
        self.person()  # the click that said yes was theirs
        self.odd.clear()
        self.looked = 0.0

    def free(self, places: list) -> bool:
        """Nothing else lies over these places. The pointer goes there to find out."""
        for x, y in places:
            self.glide(x, y)
            if not self.under(x, y):
                return False
        return True

    def glide(self, x: int, y: int, took: float = .16) -> None:
        a, b = self.cursor()
        n = max(1, min(14, round(((x - a) ** 2 + (y - b) ** 2) ** .5 / 25)))
        for i in range(1, n + 1):
            t = i / n
            t = t * t * (3 - 2 * t)
            self.to(round(a + (x - a) * t), round(b + (y - b) * t))
            time.sleep(took * self.pace / n)

    def click(self, x: int, y: int, times: int = 1, right: bool = False) -> None:
        self.to(x, y)
        time.sleep(.03)
        for i in range(times):
            self.button_(x, y, True, right, i + 1)
            try:
                time.sleep(.04)
            finally:
                self.button_(x, y, False, right, i + 1)
            time.sleep(.05)

    def drag(self, x1: int, y1: int, x2: int, y2: int, yours) -> None:
        self.to(x1, y1)
        time.sleep(.05)
        self.button_(x1, y1, True, False, 1)
        at = x1, y1
        try:
            for i in range(1, 25):
                yours()
                at = round(x1 + (x2 - x1) * i / 24), round(y1 + (y2 - y1) * i / 24)
                self.to(*at)
                time.sleep(.016)
            time.sleep(.08)
        finally:
            self.button_(*at, False, False, 1)


class Linux(Common, gamer.Linux):
    KEYS = {"enter": 0xff0d, "tab": 0xff09, "esc": 0xff1b, "space": 0x20, "up": 0xff52, "down": 0xff54, "left": 0xff51, "right": 0xff53, "home": 0xff50, "end": 0xff57, "pageup": 0xff55, "pagedown": 0xff56,
            "backspace": 0xff08, "delete": 0xffff, **{f"f{i}": 0xffbd + i for i in range(1, 13)}, "ctrl": 0xffe3, "shift": 0xffe1, "alt": 0xffe9}
    spare = None

    def raise_(self) -> None:
        from Xlib import X
        from Xlib.protocol import event
        root = self.d.screen().root
        root.send_event(event.ClientMessage(window=self.d.create_resource_object("window", self.h), client_type=self.d.intern_atom("_NET_ACTIVE_WINDOW"), data=(32, [2, X.CurrentTime, 0, 0, 0])),
                        event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        self.d.sync()

    def to(self, x: int, y: int) -> None:
        self.put(x, y)
        self.d.sync()

    def button_(self, x: int, y: int, down: bool, right: bool, n: int) -> None:
        self.mouse((8 if down else 16) if right else (2 if down else 4))
        self.d.sync()

    def scroll(self, x: int, y: int, lines: int) -> None:
        from Xlib import X
        self.to(x, y)
        for _ in range(abs(lines)):
            for kind in (X.ButtonPress, X.ButtonRelease):
                self.send(kind, 5 if lines > 0 else 4)
            time.sleep(.02)

    def code(self, sym: int) -> tuple[int, bool]:
        """(key, with shift). A letter that is not on this keyboard gets a key that is free, for that moment."""
        for code, i in self.d.keysym_to_keycodes(sym):
            if i in (0, 1):
                return code, i == 1
        if self.spare is None:
            low, high = self.d.display.info.min_keycode, self.d.display.info.max_keycode
            table = self.d.get_keyboard_mapping(low, high - low + 1)
            self.spare = next((low + i for i in range(len(table) - 1, -1, -1) if not any(table[i])), 0)
            if not self.spare:
                raise Stop(say("Αυτό το πληκτρολόγιο δεν έχει χώρο για αυτά τα γράμματα.", "This keyboard has no room for these letters."))
        self.map(sym)
        return self.spare, False

    def map(self, sym: int) -> None:
        self.d.change_keyboard_mapping(self.spare, [[sym] * 2])
        self.d.sync()
        time.sleep(.03)  # the program learns of the new letter first

    def press_(self, code: int, held: list[int]) -> None:
        from Xlib import X
        down = []
        try:
            for c in [*held, code]:
                self.send(X.KeyPress, c)
                down.append(c)
        finally:
            for c in reversed(down):
                self.send(X.KeyRelease, c)
            self.d.sync()

    def type(self, text: str, yours) -> None:
        shift = self.d.keysym_to_keycode(self.KEYS["shift"])
        for c in text:
            self.looked = 0.0  # another window may come in front between two letters
            yours()
            sym = self.KEYS["enter"] if c == "\n" else self.KEYS["tab"] if c == "\t" else ord(c) if ord(c) < 0x100 else 0x1000000 | ord(c)
            code, up = self.code(sym)
            self.press_(code, [shift] if up else [])
            time.sleep(.03 if code == self.spare else .006)

    def keys(self, combo: str) -> None:
        *mods, last = combo.split("+")
        code, up = self.code(self.KEYS.get(last) or ord(last))
        held = [self.d.keysym_to_keycode(self.KEYS[m]) for m in mods]
        self.press_(code, held + ([self.d.keysym_to_keycode(self.KEYS["shift"])] if up and "shift" not in mods else []))

    def end(self) -> None:
        try:
            if self.spare:
                time.sleep(.1)
                self.map(0)
        finally:
            super().end()


class Mac(Common, gamer.Mac):
    CODES = {**gamer.Mac.KEYS, "i": 34, "p": 35, "backspace": 51, "delete": 117, "home": 115, "end": 119, "pageup": 116, "pagedown": 121,
             **dict(zip((f"f{i}" for i in range(1, 13)), (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111)))}

    def raise_(self) -> None:
        import ApplicationServices as ax
        from AppKit import NSRunningApplication
        app = ax.AXUIElementCreateApplication(self.pid)
        ax.AXUIElementSetMessagingTimeout(app, 1)
        want = tuple(gamer.reader().rect(self.h))
        bad, tops = ax.AXUIElementCopyAttributeValue(app, "AXWindows", None)
        for x in () if bad else tops or ():
            _, a = ax.AXUIElementCopyAttributeValue(x, "AXPosition", None)
            _, b = ax.AXUIElementCopyAttributeValue(x, "AXSize", None)
            if a is None or b is None:
                continue
            (_, p), (_, z) = ax.AXValueGetValue(a, ax.kAXValueCGPointType, None), ax.AXValueGetValue(b, ax.kAXValueCGSizeType, None)
            if (round(p.x), round(p.y), round(z.width), round(z.height)) == want:
                ax.AXUIElementPerformAction(x, "AXRaise")
        ax.AXUIElementSetAttributeValue(app, "AXFrontmost", True)  # a Mac listens to this also when we are not in front ourselves
        if it := NSRunningApplication.runningApplicationWithProcessIdentifier_(self.pid):
            it.activateWithOptions_(2)

    def to(self, x: int, y: int) -> None:
        q = self.q
        kind = {0: q.kCGEventLeftMouseDragged, 1: q.kCGEventRightMouseDragged}.get(self.button, q.kCGEventMouseMoved)
        q.CGEventPost(q.kCGSessionEventTap, q.CGEventCreateMouseEvent(self.source, kind, (x, y), self.button or 0))

    def button_(self, x: int, y: int, down: bool, right: bool, n: int) -> None:
        q = self.q
        kind = (q.kCGEventRightMouseDown if down else q.kCGEventRightMouseUp) if right else (q.kCGEventLeftMouseDown if down else q.kCGEventLeftMouseUp)
        self.button = int(right) if down else None
        e = q.CGEventCreateMouseEvent(self.source, kind, (x, y), int(right))
        q.CGEventSetIntegerValueField(e, q.kCGMouseEventClickState, n)
        q.CGEventPost(q.kCGSessionEventTap, e)

    def scroll(self, x: int, y: int, lines: int) -> None:
        self.to(x, y)
        for _ in range(abs(lines)):
            self.q.CGEventPost(self.q.kCGSessionEventTap, self.q.CGEventCreateScrollWheelEvent(self.source, self.q.kCGScrollEventUnitLine, 1, -1 if lines > 0 else 1))
            time.sleep(.02)

    def strike(self, code: int, flags: int = 0, text: str = "") -> None:
        for down in (True, False):
            e = self.q.CGEventCreateKeyboardEvent(self.source, code, down)
            self.q.CGEventSetFlags(e, flags)
            if text:
                self.q.CGEventKeyboardSetUnicodeString(e, len(text.encode("utf-16-le")) // 2, text)
            self.q.CGEventPostToPid(self.pid, e)
            time.sleep(.004)

    def type(self, text: str, yours) -> None:
        for c in text:
            self.looked = 0.0  # another window may come in front between two letters
            yours()
            self.strike(self.CODES["enter"]) if c == "\n" else self.strike(self.CODES["tab"]) if c == "\t" else self.strike(0, 0, c)
            time.sleep(.004)

    def keys(self, combo: str) -> None:
        *mods, last = combo.split("+")
        q = self.q
        flags = sum({"cmd": q.kCGEventFlagMaskCommand, "ctrl": q.kCGEventFlagMaskControl, "alt": q.kCGEventFlagMaskAlternate, "shift": q.kCGEventFlagMaskShift}[m] for m in mods)
        if last not in self.CODES:
            raise Stop(say("Δεν ξέρω αυτό το πλήκτρο.", "I do not know this key."))
        self.strike(self.CODES[last], flags)


def hand(h: int):
    return (Mac if MAC else Linux)(h)
