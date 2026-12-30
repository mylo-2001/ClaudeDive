"""Puts a value straight into a control and reads it back, instead of moving the mouse there: faster, and the old value is
known, so a whole job can be put back. Also: jobs that worked are done again without asking Claude (`Known`)."""
from __future__ import annotations

import ctypes
import re
import time
from ctypes import byref, c_double, c_int, c_void_p

import screen as s
import uia

VALUE, RANGE, EXPAND, ITEM, TEXT, TOGGLE, SCROLL = 10002, 10003, 10005, 10010, 10014, 10015, 10017
ROWS = ("ListItem", "TreeItem", "DataItem", "TabItem", "RadioButton")
YES = re.compile(r"true|on|yes|1|ναι")
uia.oleaut.SysAllocString.restype = c_void_p
uia.oleaut.SysAllocString.argtypes = [ctypes.c_wchar_p]
uia.oleaut.SysFreeString.argtypes = [c_void_p]


# ---------- UI Automation patterns ----------
def pattern(e: c_void_p, which: int) -> c_void_p | None:
    p = c_void_p()
    try:
        uia.call(e, 16, which, byref(p))  # GetCurrentPattern
    except OSError:
        return None
    return p if p else None


def text_of(p: c_void_p, index: int, *args) -> str:
    b = c_void_p()
    uia.call(p, index, *args, byref(b))
    try:
        return ctypes.wstring_at(b.value) if b.value else ""
    finally:
        uia.oleaut.SysFreeString(b)


def number(p: c_void_p, index: int, kind=c_int):
    n = kind()
    uia.call(p, index, byref(n))
    return n.value


def put_text(p: c_void_p, text: str) -> None:
    b = c_void_p(uia.oleaut.SysAllocString(text))
    try:
        uia.call(p, 3, b)
    finally:
        uia.oleaut.SysFreeString(b)


def quick(e: c_void_p, text: str | None = None) -> bool:
    """Older programs (Win32, WinForms) let the usual way wait two seconds for each value and each tick. Their own older way does not. text: None presses it. False: not one of them, or it did not work."""
    import pointer
    if pointer.kind_of(e) not in ("Win32", "WinForm") or not (p := pattern(e, 10018)):
        return False
    try:
        if text is None:
            uia.call(p, 4)  # DoDefaultAction
        else:
            b = c_void_p(uia.oleaut.SysAllocString(text))
            try:
                uia.call(p, 5, b)  # SetValue
            finally:
                uia.oleaut.SysFreeString(b)
        return True
    except OSError:
        return False
    finally:
        uia.release(p)


def put_number(p: c_void_p, x: float) -> None:
    f = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(c_void_p)))[0][3]
    if (hr := ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, c_double)(f)(p, x)) < 0:
        raise OSError(f"0x{hr & 0xFFFFFFFF:08X}")


def each(hwnd: int, pick, use, inside: c_void_p | None = None, every=None):
    """Runs use(element, info) on the first control for which pick(info) is true, also when it is scrolled out of view. None: not there."""
    uia.ole.CoInitializeEx(None, 0)
    o = [c_void_p() for _ in range(5)]
    api, root, req, cond, arr = o
    try:
        if uia.ole.CoCreateInstance(byref(uia.GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1, byref(uia.GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(api)) < 0:
            return None
        if not inside:
            uia.call(api, 6, c_void_p(hwnd), byref(root))
        uia.call(api, 20, byref(req))
        for p in uia.PROPS:
            uia.call(req, 3, p)
        uia.call(api, 18, byref(cond))
        for left in (3, 2, 1, 0):  # the app may be redrawing at this moment
            try:
                uia.call(inside or root, 8, 4, cond, req, byref(arr))
                break
            except OSError:
                if not left:
                    raise
                __import__("time").sleep(.12)
        n = c_int()
        uia.call(arr, 3, byref(n))
        for i in range(min(n.value, 4000)):
            e = c_void_p()
            uia.call(arr, 4, i, byref(e))
            try:
                try:
                    c = {"name": uia.value(e, uia.NAME) or "", "type": uia.TYPES.get(uia.value(e, uia.TYPE), "Other"), "id": uia.value(e, uia.AUTO_ID) or "",
                         "rect": uia.value(e, uia.RECT), "password": bool(uia.value(e, uia.PASSWORD)), "enabled": bool(uia.value(e, uia.ENABLED)), "focus": bool(uia.value(e, uia.FOCUS))}
                except OSError:  # it disappeared while the app was redrawing; the others are still good
                    continue
                if every and every[0](c):  # (which, what to do with each): all of them, not only the first
                    every[1](e, c)
                if pick(c):
                    return use(e, c)
            finally:
                uia.release(e)
        return None
    finally:
        for x in reversed(o):
            uia.release(x)


def same(h: int, c: dict):
    """The live control for a row of screen.controls()."""
    x0, y0, _, _ = s.rect(h)
    r = [c["rect"][0] + x0, c["rect"][1] + y0, *c["rect"][2:]]
    return lambda k: k["type"] == c["type"] and k["name"] == c["name"] and k["id"] == c["id"] and k["rect"] == r


def named(c: dict):
    """The same control later, when the window may have moved."""
    return lambda k: k["type"] == c["type"] and k["name"] == c["name"] and k["id"] == c["id"]


def read(e: c_void_p, kind: str):
    """What is in the control now, or None when it does not say."""
    try:
        if kind in ("CheckBox", "Button") and (p := pattern(e, TOGGLE)):
            return number(p, 4) == 1
        if kind in ROWS and (p := pattern(e, ITEM)):
            return bool(number(p, 6))
        if p := pattern(e, RANGE):
            return number(p, 4, c_double)
        if p := pattern(e, VALUE):
            return text_of(p, 4)
        if p := pattern(e, TEXT):
            r = c_void_p()
            uia.call(p, 7, byref(r))
            try:
                return text_of(r, 12, 200000)
            finally:
                uia.release(r)
    except OSError:
        pass
    return None


def flat(t) -> str:
    return re.sub(r"\s+", " ", str(t).replace("\r", "\n")).strip()


def put(e: c_void_p, c: dict, to) -> bool:
    """True when the control now holds `to`."""
    kind = c["type"]
    if kind in ("CheckBox", "Button"):
        p, want = pattern(e, TOGGLE), bool(YES.fullmatch(str(to).lower()))
        for _ in range(3):  # a box with three states needs two
            if not p or read(e, kind) is want:
                break
            was = read(e, kind)
            quick(e) or uia.call(p, 3)
            for _ in range(12):  # a web page shows the tick a moment later; a second press too early takes it off again
                if read(e, kind) is not was:
                    break
                time.sleep(0.04)
        return bool(p) and read(e, kind) is want
    if kind in ROWS:
        if not (p := pattern(e, ITEM)):
            return False
        if q := pattern(e, SCROLL):
            try:
                uia.call(q, 3)
            except OSError:
                pass
        uia.call(p, 3)
        return read(e, kind) is True
    if (p := pattern(e, RANGE)) and not number(p, 5):
        try:
            x = float(str(to).replace(",", ".").rstrip("% "))
        except ValueError:
            return False
        put_number(p, min(number(p, 6, c_double), max(number(p, 7, c_double), x)))
        return abs(number(p, 4, c_double) - x) < 0.51
    if kind == "ComboBox" and (q := pattern(e, EXPAND)):
        want, old = s.plain(str(to)).strip(), read(e, kind)
        uia.call(q, 3)
        time.sleep(0.05)
        try:
            for test in (lambda n: n == want, lambda n: n.startswith(want)):
                if each(0, lambda k: k["type"] == "ListItem" and test(s.plain(k["name"]).strip()), lambda x, k: put(x, k, True), e):
                    break
        finally:
            uia.call(q, 4)
        for _ in range(12):  # the box shows the new choice a moment later
            now = read(e, kind)
            if now is not None and s.plain(str(now)).strip().startswith(want):
                return True
            time.sleep(0.04)
        if now != old or not (p := pattern(e, VALUE)) or number(p, 5):
            return False
    if (p := pattern(e, VALUE)) and not number(p, 5):
        if kind != "Edit" or not quick(e, str(to)) or flat(read(e, kind)) != flat(to):
            put_text(p, str(to))
        for _ in range(10):  # pages answer a moment later
            if flat(read(e, kind)) == flat(to):
                return True
            time.sleep(0.04)
        return False
    return False


# ---------- steps ----------
def may_touch(h: int, by_hand: bool = False) -> None:
    if s.HALT.is_set():
        raise s.Stop("stopped by voice")
    if s.exe(h) in s.NO_HANDS | s.SECRET:
        raise s.Stop(f"'{s.exe(h)}' can be looked at but not used")
    if not by_hand:
        s.person_only(h)


def field(h: int, target) -> dict:
    """The control a step means. When a label and its box share a name, the box is meant."""
    items = s.controls(h)
    if isinstance(target, str):
        t = s.plain(target).strip()
        hits = [c for c in items if s.plain(c["name"]).strip() == t and c["type"] in ("Edit", "ComboBox", "CheckBox", "RadioButton", "Slider", "Spinner", "Document")]
        if len(hits) == 1:
            return hits[0]
    c = s.locate(target, items)[1]
    if not c:
        raise s.Stop(f"no control called {target}; look again")
    return c


def set_(h: int, target, to, by_hand) -> tuple:
    """Puts `to` in a control. Returns (label, way back or None, type). by_hand(step) does it with mouse and keyboard where the app wants that."""
    may_touch(h, True)
    c = field(h, target)
    if c["type"] in ("RadioButton", "TabItem", "ListItem", "TreeItem") and YES.fullmatch(str(to).lower()) and s.exe(h) not in s.BROWSERS:
        return pick(h, c["name"])
    if c["password"]:
        raise s.Stop("password boxes are filled by the person")
    if not c["enabled"]:
        raise s.Stop(f"{c['type']} '{c['name']}' is disabled")
    if c["type"] not in ("Edit", "ComboBox", "Document", "Slider", "Spinner"):
        s.guard(h, c, s.controls(h), target, None)  # a tick can accept terms: the same check as for a click
    old, done = None, False
    if s.exe(h) not in s.BROWSERS:  # a web page often misses a value that was not typed
        try:
            old, done = each(h, same(h, c), lambda e, k: (read(e, k["type"]), put(e, k, to))) or (None, False)
        except OSError:
            done = False
    else:
        try:
            old = each(h, same(h, c), lambda e, k: read(e, k["type"]))
        except OSError:
            old = None
    if not done and old is not None and s.exe(h) not in s.BROWSERS:  # some controls answer late: look once more before the mouse is used
        time.sleep(0.15)
        now = each(h, named(c), lambda e, k: read(e, k["type"]))
        done = isinstance(now, str) and now != old and s.plain(flat(now)).startswith(s.plain(flat(to)))
    if not done:
        if c["type"] in ("Edit", "Document"):
            by_hand({"type": str(to), "into": target, "replace": True})
        elif c["type"] in ("CheckBox", "RadioButton", *ROWS):
            want = bool(YES.fullmatch(str(to).lower()))
            for _ in range(2):  # the first click can be lost on closing an open list
                if old is want:
                    break
                by_hand({"click": target})
                time.sleep(0.12)
                now = each(h, named(c), lambda e, k: read(e, k["type"]))
                if now is None or now is want:
                    break
            else:
                if old is not want:
                    raise s.Stop(f"no control called that way changed: look at {c['type']} '{c['name']}'")
        elif c["type"] == "ComboBox" and s.exe(h) in s.BROWSERS:  # a list of a page takes the letters while it is closed; no Enter, which could send the page
            if s.popups(h):
                by_hand({"keys": "esc"})
                time.sleep(0.15)
            each(h, same(h, c), lambda e, k: uia.call(e, 3))  # SetFocus
            time.sleep(0.05)
            if not any(x["focus"] and named(c)(x) for x in s.controls(h)):  # another page came to the front: the letters would land there
                raise s.Stop(f"no control called that way took the focus: look, open {c['type']} '{c['name']}' and click the option")
            by_hand({"type": str(to)})
            for _ in range(10):
                time.sleep(0.05)
                now = each(h, named(c), lambda e, k: read(e, k["type"]))
                if s.plain(flat(now)).startswith(s.plain(flat(to))):
                    break
            else:
                raise s.Stop(f"no control called that way took '{to}': look, open {c['type']} '{c['name']}' and click the option")
        else:
            raise s.Stop(f"no control called that way takes '{to}': use the mouse or the keys for {c['type']} '{c['name']}'")
    return c["name"] or c["id"], None if old is None or c["type"] in ROWS else back(h, c, old, to), c["type"]


def back(h: int, c: dict, old, new):
    """The way back of one value. It does nothing when the person changed it since."""
    def undo() -> bool:
        if not s.u.IsWindow(c_void_p(h)):
            return False

        def go(e, k):
            now = read(e, k["type"])
            mine = now is bool(YES.fullmatch(str(new).lower())) if isinstance(old, bool) else abs(now - float(str(new).replace(',', '.').rstrip('% '))) < 0.51 if isinstance(old, float) else flat(now) == flat(new) or k["type"] == "ComboBox"
            return put(e, k, "true" if old is True else "false" if old is False else old) if mine else False
        try:
            return bool(each(h, named(c), go))
        except (OSError, TypeError, ValueError):
            return False
    return undo


def chosen(h: int, kind: str) -> list[dict]:
    """The options or tabs that are chosen now, to know what to go back to."""
    out = []
    for c in [c for c in s.controls(h) if c["type"] == kind and c["name"]][:12]:
        try:
            if each(h, same(h, c), lambda e, k: read(e, k["type"])):
                out.append(c)
        except OSError:
            continue
    return out


def pick(h: int, name: str) -> tuple:
    """Chooses a row, tab or option by its name, also one that is scrolled out of view."""
    may_touch(h)
    want = s.plain(str(name)).strip()
    for test in (lambda n: n == want, lambda n: re.search(rf"(?<!\w){re.escape(want)}(?!\w)", n) is not None):
        hits = []
        each(h, lambda k: k["type"] in ROWS and k["enabled"] and test(s.plain(k["name"]).strip()) and hits.append(k), lambda e, k: None)
        if len({(k["name"], k["type"]) for k in hits}) > 1:
            raise s.Stop(f"'{name}' matches {len(hits)} controls: " + "; ".join(k["name"][:40] for k in hits[:6]))
        if hits:
            c = hits[0]
            if c["type"] != "TabItem":  # a tab only shows another page, also when it is called "Order"
                s.guard(h, c, s.controls(h), str(name), None)
            before = chosen(h, c["type"]) if c["type"] in ("TabItem", "RadioButton") else []
            if s.exe(h) in s.BROWSERS or not each(h, named(c), lambda e, k: put(e, k, True)):
                raise s.Stop(f"no control called '{name}' can be chosen directly: click it")
            return c["name"], (lambda: bool(each(h, named(before[0]), lambda e, k: put(e, k, True)))) if len(before) == 1 and before[0]["name"] != c["name"] else None, c["type"]
    raise s.Stop(f"no control called '{name}' in a list here")


def change(h: int, old: str, new: str, where, by_hand) -> tuple:
    """Replaces words inside a longer text and leaves the rest alone. The words must be there exactly once."""
    may_touch(h)
    if not old.strip():
        raise s.Stop("no control called: say which words to change")
    items = [c for c in s.controls(h) if c["type"] in ("Edit", "Document") and not c["password"]]
    items = [field(h, where)] if where else sorted(items, key=lambda c: -c["rect"][2] * c["rect"][3])
    for c in items:
        text = each(h, same(h, c), lambda e, k: read(e, k["type"]))
        n = str(text or "").count(old)
        if n > 1:
            raise s.Stop(f"'{old[:30]}' matches {n} controls: give more of the words around it")
        if n:
            break
    else:
        raise s.Stop(f"no control called or holding '{old[:30]}'")

    def swap(e, k) -> bool:
        p = pattern(e, TEXT)
        if p:  # marked and typed over: formatting and the app's own undo stay
            doc, hit, b = c_void_p(), c_void_p(), c_void_p(uia.oleaut.SysAllocString(old))
            try:
                uia.call(e, 3)  # SetFocus
                uia.call(p, 7, byref(doc))
                uia.call(doc, 8, b, 0, 0, byref(hit))
                if hit:
                    uia.call(hit, 16)
                    by_hand({"type": new} if new else {"keys": "delete"})
                    return True
            except OSError:
                pass
            finally:
                uia.oleaut.SysFreeString(b)
                uia.release(hit)
                uia.release(doc)
        p = pattern(e, VALUE)
        if p and not number(p, 5):
            put_text(p, str(text).replace(old, new))
            return True
        return False
    if not each(h, same(h, c), swap):
        raise s.Stop(f"no control called that way lets words be changed: mark '{old[:20]}' and type over it")
    time.sleep(0.08)
    now = each(h, named(c), lambda e, k: read(e, k["type"]))
    if now is not None and new not in str(now):
        raise s.Stop(f"the words did not appear in '{c['name']}'")
    return old, lambda: bool(change(h, new, old, None, by_hand)) if new and s.u.IsWindow(c_void_p(h)) else False


def page(h: int) -> str | None:
    """The text of the document where the next letters would land. None: it is no document, "": empty, "?": not readable."""
    c = next((c for c in s.controls(h) if c["focus"] and (c["type"] == "Document" or c["type"] == "Edit" and c["rect"][3] > 90)), None)
    if not c:
        return "?" if s.exe(h) == "winword" else None
    try:
        t = each(h, same(h, c), lambda e, k: read(e, k["type"]))
    except OSError:
        t = None
    return "?" if t is None else str(t).strip()


# ---------- jobs that worked are done again at once ----------
NUM = r"\d+(?:[.,]\d+)?"
LOOSE = re.compile(r"\b(αυτο|αυτα|εκεινο|ιδιο|ιδια|ξανα|παλι|ακομα|επομεν\w*|προηγουμεν\w*|λιγο|this|that|same|again|next|previous)\b")


def shape(t: str) -> str:
    return " ".join(re.sub(r"[^\w\s,.%€-]", " ", s.plain(t)).split()).strip(" .,")


def stem(name: str, sentence: str) -> bool:
    """The name was said, in whatever case or gender."""
    said = sentence.split()
    return all(any(x[:4] == y[:4] for y in said) for x in shape(name).split() if len(x) > 2) and bool(shape(name))


class Known:
    """Only jobs made of named, checked steps whose values were said by the person. Values themselves are not kept: a place for them is."""

    def __init__(self, keep: dict):
        self.keep, self.last, self.at = keep, None, 0.0

    def learn(self, app: str, said: str, steps: list[tuple[dict, str]]) -> bool:
        """steps: each with the type of the control it went to."""
        t = shape(said)
        if not steps or len(steps) > 8 or len(t) > 160 or LOOSE.search(t) or app in s.BROWSERS:
            return False
        rule, out, slots = re.escape(t).replace(r"\ ", " ").replace(r"\,", ",").replace(r"\-", "-"), [], 0
        for st, kind in steps:
            if set(st) == {"set", "to"} and isinstance(st["set"], str):
                to = str(st["to"])
                v = shape(to)
                if to.lower() in ("true", "false"):
                    if not stem(st["set"], t):
                        return False
                    out.append(st)
                    continue
                hits = len(re.findall(rf"(?<![\w.,]){re.escape(v)}(?![\w])", t)) if v else 0
                if re.fullmatch(NUM, v) and hits == 1:
                    rule = re.sub(rf"(?<![\w.,\\(]){re.escape(v)}(?![\w])", lambda m: rf"(?P<v{slots}>{NUM})", rule, count=1)
                    out.append({"set": st["set"], "to": f"\0{slots}"})
                    slots += 1
                elif kind == "ComboBox" and stem(to, t):
                    out.append(st)  # an option of the app, not something about the person
                else:
                    return False  # free words, like a name: they are not kept, and where they end cannot be known
            elif set(st) == {"pick"} and set(shape(st["pick"]).split()) <= set(t.split()) or set(st) == {"click"} and isinstance(st["click"], str):
                out.append(st)
            elif set(st) == {"menu"} and stem(st["menu"][-1], t):
                out.append(st)
            else:
                return False
        ends = out[-1]
        if "click" in ends and not stem(ends["click"], t):
            return False
        jobs = [j for j in self.keep.get("known", []) if (j["app"], j["rule"]) != (app, rule)]
        self.last, self.at = {"app": app, "rule": rule, "steps": out}, time.time()
        self.keep["known"] = [*jobs, self.last][-120:]
        return True

    def find(self, app: str, said: str) -> list[dict] | None:
        t = shape(said)
        for j in reversed(self.keep.get("known", [])):
            if j["app"] == app and (m := re.fullmatch(j["rule"], t)):
                self.last, self.at = j, time.time()
                got = m.groupdict()
                return [{**st, "to": got["v" + st["to"][1:]]} if str(st.get("to", "")).startswith("\0") else dict(st) for st in j["steps"]]
        return None

    def wrong(self) -> None:
        """The person did not like the last one: it is thought about again next time."""
        if self.last and time.time() - self.at < 90:
            self.keep["known"] = [j for j in self.keep.get("known", []) if j is not self.last]
            self.last = None


# ---------- writing in documents ----------
DOCS = {"winword", "notepad", "notepad++", "wordpad", "soffice", "soffice.bin"}
HERE = re.compile(r"\b(εδω|απο κατω|παρακατω|στο τελοσ|στην αρχη|συνεχισε|προσθεσε|συμπληρωσε|μεσα στο|στο (?:κειμενο|εγγραφο|αρχειο)|here|below|at the end|continue|add|in (?:this|the) (?:text|document))\b")


def not_ours(h: int, said: str, ours: dict) -> bool:
    """A document of the person with text in it, and they did not say to write in it."""
    if s.exe(h) not in DOCS or HERE.search(s.plain(said)):
        return False
    t = page(h)
    return bool(t) and flat(t) != ours.get(h)


# ---------- menus ----------
class Child(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("pad", ctypes.c_ushort * 3), ("n", ctypes.c_longlong), ("more", ctypes.c_longlong)]


def points(x: int) -> dict[str, tuple[int, int]]:
    """Name -> place on the screen for the entries of an open menu that UI Automation does not list. Read with the older MSAA, row by row."""
    uia.ole.CoInitializeEx(None, 0)
    acc, out = ctypes.windll.oleacc, {}
    acc.AccessibleObjectFromPoint.argtypes = [s.w.POINT, c_void_p, c_void_p]
    left, top, wide, high = s.rect(x)
    for y in range(top + 6, min(top + high, top + 900), 7):
        e, child, b = c_void_p(), Child(), c_void_p()
        if acc.AccessibleObjectFromPoint(s.w.POINT(left + wide // 2, y), byref(e), byref(child)) or not e:
            continue
        try:
            f = ctypes.cast(e, ctypes.POINTER(ctypes.POINTER(c_void_p)))[0][10]  # get_accName
            if not ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, Child, c_void_p)(f)(e, child, byref(b)) and b.value:
                name = ctypes.wstring_at(b.value)
                uia.oleaut.SysFreeString(b)
                if name and not name.endswith("DropDown"):
                    out.setdefault(name, (left + wide // 2, y + 3))
        finally:
            uia.release(e)
    return out


def press(h: int, name: str, last: bool) -> bool:
    """Opens a menu, or runs its entry, without the mouse: a mouse that travels closes menus. Runs aside, because an entry that opens a dialog answers only when that is closed."""
    import threading
    got = []

    def go():
        def use(e, k):
            p = None if last else pattern(e, EXPAND)
            if p or last and (p := pattern(e, 10000)):  # Invoke
                got.append(True)
                uia.call(p, 3)
            return True
        for x in (*s.popups(h), h):
            try:
                if each(x, lambda k: k["type"] == "MenuItem" and k["enabled"] and k["name"] == name, use):
                    return
            except OSError:
                continue
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(1.2)
    return bool(got)


def entries(h: int) -> list[str]:
    """Every menu entry that can be seen now. Some programs keep open menus under their own window, others in a window apart."""
    out = []
    for x in (*s.popups(h), h):
        try:
            out += [c["name"] for c in uia.controls(x, 400) if c["type"] == "MenuItem" and c["name"] and c["enabled"] and c["name"] not in ("Σύστημα", "System")]
        except OSError:
            continue
    return list(dict.fromkeys(out))


def shut(h: int) -> None:
    for _ in range(4):
        if not s.popups(h):
            return
        s.run(h, [{"keys": "esc"}], 3, False, False)
        time.sleep(0.06)


def free(h: int, name: str) -> bool:
    """An entry that cannot open may be the action itself: it is run only when a click on it needs no question. Raises otherwise."""
    items = s.controls(h)
    s.guard(h, next((c for c in items if c["type"] == "MenuItem" and c["name"] == name), {"name": name, "type": "MenuItem", "rect": [0, 0, 1, 1], "id": ""}), items, name, None)
    return True


def opened(h: int, name: str, run: bool = True) -> list[str]:
    before, open_, end = entries(h), len(s.popups(h)), time.time() + 1.0
    if press(h, name, False) or run and free(h, name) and press(h, name, True):
        while time.time() < end:
            time.sleep(0.05)
            if now := [n for n in entries(h) if n not in before]:
                return now
            if len(s.popups(h)) > open_:  # it is there and says nothing about itself
                end = min(end, time.time() + 0.15)
    return []


def bar(h: int) -> list[str]:
    return entries(h)[:12]


def tree(h: int) -> str:
    """Every menu with what is in it, one level deep."""
    may_touch(h)
    out = []
    for top in bar(h):
        inside = opened(h, top, False)  # only looking: nothing is run
        out.append(f"{top}: {', '.join(inside[:30]) or 'empty'}")
        shut(h)
    return "\n".join(out)


def menu(h: int, path: list[str], unasked=lambda name: False) -> str:
    """Goes through a menu by its names, for example ["File", "Export", "PDF"]. The last entry gets the same check as a click."""
    may_touch(h)
    shut(h)
    here = bar(h)
    for i, want in enumerate(path):
        w = s.plain(str(want)).strip(" .…")
        hit = next((n for n in here if s.plain(n).strip(" .…") == w), None) or next((n for n in here if s.plain(n).startswith(w)), None)
        if not hit:
            shut(h)
            raise s.Stop(f"no control called '{want}' in the menu {' > '.join(path[:i]) or 'bar'}; there is: {', '.join(here[:30])}")
        if unasked(hit):  # a part of the name is enough to find it, so the whole name is what counts
            shut(h)
            raise s.Stop(f"'{hit}' was not run: nobody asked to save")
        if i == len(path) - 1:
            items = s.controls(h)
            c = next((c for c in items if c["type"] == "MenuItem" and c["name"] == hit), None)
            try:
                s.guard(h, c, items, hit, None)
            except (s.Ask, s.Stop):
                shut(h)
                raise
            if not press(h, hit, True):
                raise s.Stop(f"no control called '{hit}' can be chosen directly: click it")
            return hit
        try:
            here = opened(h, hit)
        except (s.Ask, s.Stop):
            shut(h)
            raise
        if not here:
            if len(open_ := s.popups(h)) > i:  # it is open, but the program does not list what is in it
                there = points(open_[-1])
                last = s.plain(str(path[-1])).strip(" .…")
                name = next((n for n in there if s.plain(n).strip(" .…") == last), None)
                if i == len(path) - 2 and name:
                    x0, y0, _, _ = s.rect(h)
                    try:
                        s.guard(h, {"name": name, "type": "MenuItem", "rect": [0, 0, 1, 1], "id": ""}, s.controls(h), name, None)
                    except (s.Ask, s.Stop):
                        shut(h)
                        raise
                    s.run(h, [{"click": [there[name][0] - x0, there[name][1] - y0]}], 3, False, False)
                    return name
                if there and i == len(path) - 2:
                    shut(h)
                    raise s.Stop(f"no control called '{path[-1]}' in the menu {' > '.join(path[:-1])}; there is: {', '.join(there)}")
                return ""  # Claude reads it from the picture
            raise s.Stop(f"no control called that way opens: click '{hit}' and look")
    return ""
