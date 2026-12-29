"""ClaudeDive's own pointer. It presses a control through Windows itself, so the person's mouse stays where it is and the window they work in stays in front.
What cannot be pressed that way (drawings, games, dragging) still goes through the real mouse in screen.py."""
from __future__ import annotations

import ctypes
import queue
import threading
import time
from types import SimpleNamespace

import screen as s

INVOKE, EXPAND, ITEM, TOGGLE, SCROLL, LEGACY = 10000, 10005, 10010, 10015, 10017, 10018
WAYS = {"Button": (INVOKE, TOGGLE, EXPAND), "SplitButton": (INVOKE, EXPAND), "Hyperlink": (INVOKE,), "MenuItem": (EXPAND, INVOKE), "TabItem": (ITEM, INVOKE), "CheckBox": (TOGGLE,),
        "RadioButton": (ITEM,), "ComboBox": (EXPAND,), "ListItem": (ITEM, INVOKE), "TreeItem": (ITEM, INVOKE), "DataItem": (ITEM,)}
tried: dict[tuple, tuple] = {}  # when a control was pressed and how the window looked before: when that changed nothing, the real mouse does it the next time
last = (0, 0.0)  # the window it worked in, and when


class Pointer(threading.Thread):
    """An arrow with a small name on it, drawn above everything. Clicks go through it."""

    def __init__(self):
        super().__init__(daemon=True)
        self.q: queue.Queue = queue.Queue()
        self.at: tuple | None = None
        self.when = 0.0

    def go(self, x: int, y: int) -> None:
        """Comes back when the arrow is there."""
        there = threading.Event()
        self.q.put((x, y, there))
        there.wait(0.7)

    @staticmethod
    def picture(k: float, left: bool = False, up: bool = False):
        """The tip is in the middle; the name lies where there is room for it."""
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
        q = 4 * k
        im = Image.new("RGBA", (round(190 * q), round(110 * q)))
        d = ImageDraw.Draw(im)
        arrow = [(x + 89, y + 49) for x, y in ((6, 6), (6, 27), (11.6, 22.2), (15.6, 31), (19.6, 29.2), (15.8, 20.6), (23, 20))]
        d.polygon([(x * q, y * q) for x, y in arrow], fill="#D97757")
        d.line([(x * q, y * q) for x, y in [*arrow, arrow[0], arrow[1]]], fill="white", width=round(1.9 * q), joint="curve")
        f = ImageFont.truetype("seguisb.ttf", round(11.5 * q))
        wide = f.getlength("Claude") + 14 * q
        x, y = 89 * q - wide if left else 111 * q, (29 if up else 81) * q
        d.rounded_rectangle((x, y, x + wide, y + 18 * q), 9 * q, fill="#D97757")
        d.text((x + 7 * q, y + 9 * q), "Claude", font=f, fill="white", anchor="lm")
        a = np.asarray(im.resize((round(190 * k), round(110 * k)), Image.LANCZOS), np.float32)
        return a[..., :3] / 255 * (a[..., 3:] / 255), a[..., 3] / 255

    def run(self) -> None:
        import fx
        import numpy as np
        k = max(1.0, ctypes.windll.user32.GetDpiForSystem() / 96)
        looks = {}  # the four places of the name
        rgb, alpha = looks[False, False] = self.picture(k)
        tx, ty, n = 95 * k, 55 * k, round(56 * k)
        arrow, ring = fx.Layer(rgb.shape[1], rgb.shape[0]), fx.Layer(n, n)
        yy, xx = np.mgrid[0:n, 0:n]
        far = np.hypot(xx - n / 2, yy - n / 2)
        clay = np.array((217, 119, 87), np.float32) / 255
        still = fx.calm()
        while True:
            try:
                x, y, there = self.q.get(timeout=0.1)
            except queue.Empty:  # its windows must go on answering Windows, or whoever reads their title waits for ever
                msg = s.w.MSG()
                while s.u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    s.u.DispatchMessageW(ctypes.byref(msg))
                continue
            x0, y0 = self.at if self.at and time.time() - self.when < 4 else s.Hands.cursor()  # after a pause it comes from the person's mouse again, not from an old place
            _, _, right, low = fx.monitor(x, y)
            place = x + 82 * k > right, y + 46 * k > low
            if place not in looks:
                looks[place] = self.picture(k, *place)
            rgb, alpha = looks[place]
            t0, long = time.time(), 0 if still else min(0.32, 0.12 + np.hypot(x - x0, y - y0) / 4000)
            while (t := time.time() - t0) < long:
                e = fx.ease(t / long)
                arrow.put(rgb, alpha, round(x0 + (x - x0) * e - tx), round(y0 + (y - y0) * e - ty))
                time.sleep(1 / 90)
            self.at = x, y
            arrow.put(rgb, alpha, round(x - tx), round(y - ty))
            there.set()
            t0 = time.time()
            while (t := time.time() - t0) < 1.7 and self.q.empty():
                if t < 0.4 and not still:
                    r = (6 + 18 * fx.ease(t / 0.4)) * k
                    a = np.clip(1.6 * k - np.abs(far - r), 0, 1) * (1 - t / 0.4)
                    ring.put(clay * a[..., None], a, x - n // 2, y - n // 2)
                elif t < 0.46:
                    ring.put(clay * far[..., None] * 0, far * 0, x - n // 2, y - n // 2)
                if t > 1.4:
                    arrow.put(rgb, alpha, round(x - tx), round(y - ty), 1 - (t - 1.4) / 0.3)
                time.sleep(1 / 60)
            ring.put(clay * far[..., None] * 0, far * 0, x - n // 2, y - n // 2)
            self.when = time.time()
            if self.q.empty():
                arrow.put(rgb * 0, alpha * 0, round(x - tx), round(y - ty))


one: Pointer | None = None


def show(x: int, y: int) -> None:
    global one
    if not one or not one.is_alive():
        one = Pointer()
        one.start()
    one.go(x, y)


OLD = ("ListItem", "TreeItem", "DataItem", "RadioButton", "ComboBox", "TabItem")  # in old Windows programs these change on the screen without the program noticing


def kind_of(e) -> str:
    """'Win32', 'WinForm', 'WPF', 'XAML', 'Chrome' ... or ''."""
    import uia
    v = uia.VARIANT()
    try:
        uia.call(e, 10, 30024, uia.byref(v))  # GetCurrentPropertyValue(FrameworkId)
        return ctypes.wstring_at(v.p) if v.vt == 8 and v.p else ""
    except OSError:
        return ""
    finally:
        uia.oleaut.VariantClear(uia.byref(v))


def press(h: int, c: dict) -> bool:
    """Through the control itself. False: it has no such way, nothing was done."""
    import direct
    import uia
    did = []

    def use(e, _) -> bool:
        if c["type"] in OLD and kind_of(e) in ("Win32", "WinForm", ""):
            return False
        if c["type"] == "Button" and kind_of(e) in ("Win32", "WinForm") and (p := direct.pattern(e, LEGACY)):
            try:  # their Invoke waits two seconds before the button goes down, this one does not
                did.append(1)
                uia.call(p, 4)  # DoDefaultAction
                return True
            except OSError:
                did.clear()
            finally:
                uia.release(p)
        for way in WAYS[c["type"]]:
            p = direct.pattern(e, way)
            if not p:
                continue
            try:
                if way == EXPAND:
                    state = direct.number(p, 5)
                    if state == 3:  # nothing to open
                        continue
                    did.append(1)
                    uia.call(p, 4 if state == 1 else 3)
                else:
                    did.append(1)
                    uia.call(p, 3)
                return True
            except OSError:
                did.clear()
            finally:
                uia.release(p)
        return False

    def work() -> None:
        try:
            got.append(bool(direct.each(h, direct.same(h, c), use)))
        except OSError:
            got.append(False)
    got: list[bool] = []
    t = threading.Thread(target=work, daemon=True)
    t.start()
    own = lambda: {x for x in s.windows() if s.pid_of(x) == s.pid_of(h)}
    there, end = own(), time.time() + 3.0
    while t.is_alive() and time.time() < end:  # some programs take two seconds before the button really goes down: leaving earlier would judge too soon
        t.join(0.1)
        if did and t.is_alive() and own() - there:  # a dialog that opened keeps the call waiting until it is closed
            break
    return got[0] if got else bool(did)  # a dialog that opened keeps the call waiting: it was pressed


def under(items: list[dict], x: int, y: int) -> dict | None:
    """The smallest thing to press at a point of the window."""
    fit = [c for c in items if c["type"] in WAYS and c["rect"][0] <= x < c["rect"][0] + c["rect"][2] and c["rect"][1] <= y < c["rect"][1] + c["rect"][3]]
    return min(fit, key=lambda c: c["rect"][2] * c["rect"][3], default=None)


def click(h: int, step: dict) -> bool:
    """One click without the mouse. False: the mouse has to do it. The same checks as in screen.work()."""
    global last
    if s.exe(h) in s.NO_HANDS or s.u.IsIconic(ctypes.c_void_p(h)) or s.popups(h):
        return False
    items, v = s.controls(h), step["click"]
    r, c = s.locate(v, items)
    x, y = r[0] + r[2] // 2, r[1] + r[3] // 2
    if isinstance(v, list):
        c = under(items, *v[:2])
        x, y = v[:2]
    if not c or c["type"] not in WAYS or not c["enabled"]:
        return False
    s.guard(h, c, items, v, step.get("approved"))
    key = (h, c["type"], c["name"], tuple(c["rect"]))
    looks = hash(tuple((i["name"], i["type"], i["enabled"], i["focus"], *i["rect"]) for i in items))
    when, before = tried.get(key, (0, 0))
    if time.time() - when < 12 and before == looks:
        return False
    if s.HALT.is_set():
        raise s.Stop("stopped by voice")
    x0, y0, _, _ = s.rect(h)
    front = s.u.GetForegroundWindow()
    friend = s.Companion(True)
    friend.tell("click", c["name"][:40], str(step.get("say", "")))
    show(x0 + x, y0 + y)
    ok = press(h, c)
    if ok:
        tried[key] = time.time(), looks
        last = h, time.time()
        friend.tell("done")
        time.sleep(0.12)
        now = s.u.GetForegroundWindow()
        if front and now != front and s.pid_of(front) != s.pid_of(h) == s.pid_of(now):  # the program came forward by itself: the person gets their window back
            try:
                s.Hands.front(SimpleNamespace(h=front, pid=s.pid_of(front)))
            except s.Stop:
                pass
    friend.close()
    return ok


def scroll(h: int, step: dict) -> bool:
    """Scrolls the largest part of the window that can move, wherever the mouse is."""
    global last
    import direct
    import uia
    if "at" in step or s.exe(h) in s.NO_HANDS or s.u.IsIconic(ctypes.c_void_p(h)):
        return False
    items = sorted((c for c in s.controls(h) if c["type"] in ("Document", "List", "Tree", "DataGrid", "Pane", "Group", "Table", "Edit", "Custom")), key=lambda c: -c["rect"][2] * c["rect"][3])[:6]
    n = int(step["scroll"])

    def use(e, _) -> bool:
        p = direct.pattern(e, SCROLL)
        if not p:
            return False
        try:
            if not direct.number(p, 10):
                return False
            was = direct.number(p, 6, ctypes.c_double)
            for _ in range(min(40, abs(n) * 3)):
                if s.HALT.is_set():
                    raise s.Stop("stopped by voice")
                uia.call(p, 3, 2, 4 if n < 0 else 1)
                time.sleep(0.012)
            return abs(direct.number(p, 6, ctypes.c_double) - was) > 0.01 or was in (0.0, 100.0)
        except OSError:
            return False
        finally:
            uia.release(p)
    for c in items:
        try:
            if direct.each(h, direct.same(h, c), use):
                last = h, time.time()
                return True
        except OSError:
            continue
    return bool(items) and wheel(h, items[0]["rect"], n)


def wheel(h: int, r: list[int], n: int) -> bool:
    """The turn of a wheel sent to the window itself, for programs without the scroll pattern. The mouse stays where it is."""
    global last
    look = lambda: hash(tuple((i["name"], *i["rect"]) for i in s.controls(h)))
    x0, y0, _, _ = s.rect(h)
    x, y = x0 + r[0] + r[2] // 2, y0 + r[1] + min(r[3] // 2, 400)
    u, at = s.u, ctypes.c_void_p(h)
    u.ChildWindowFromPointEx.restype = ctypes.c_void_p
    while True:  # the innermost part below that point
        p = s.w.POINT(x, y)
        u.ScreenToClient(at, ctypes.byref(p))
        deeper = u.ChildWindowFromPointEx(at, p, 1 | 2 | 4)
        if not deeper or deeper == at.value:
            break
        at = ctypes.c_void_p(deeper)
    before = look()
    for _ in range(min(20, abs(n))):
        if s.HALT.is_set():
            raise s.Stop("stopped by voice")
        u.PostMessageW(at, 0x20A, ctypes.c_size_t(((120 if n > 0 else -120) & 0xFFFF) << 16), ctypes.c_ssize_t((y & 0xFFFF) << 16 | x & 0xFFFF))
        time.sleep(0.03)
    time.sleep(0.25)
    if look() == before:
        return False
    last = h, time.time()
    return True


def mine(h: int) -> int:
    """The window of the running job, when the person went on to something else while the pointer worked there."""
    then, when = last
    if then and then != h and time.time() - when < 25 and s.u.IsWindow(ctypes.c_void_p(then)) and not s.u.IsIconic(ctypes.c_void_p(then)) and s.pid_of(then) != s.pid_of(h):
        return then
    return h
