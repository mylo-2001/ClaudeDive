"""Finds a site that is already open in a browser tab and goes there, instead of opening it a second time."""
from __future__ import annotations

import ctypes
import re
import time
from ctypes import byref, c_int, c_void_p
from types import SimpleNamespace
from urllib.parse import urlsplit

import screen as s
import uia

TAB, EDIT, NAME, VALUE, SELECTION = 50019, 50004, 30005, 30045, 10010
TITLES = {"youtube.com": r"youtube", "facebook.com": r"facebook", "mail.google.com": r"gmail", "instagram.com": r"instagram", "tiktok.com": r"tiktok",
          "github.com": r"github", "linkedin.com": r"linkedin", "maps.google.com": r"google maps|χαρτεσ google", "netflix.com": r"netflix"}
SAME_TAB = {"youtube.com", "tiktok.com"}  # a new search there replaces the page; elsewhere it could throw away what the person wrote


def each(h: int, kind: int, use) -> object:
    """Calls use(element, name, rect) for the elements of one type in a window, until it returns something."""
    uia.ole.CoInitializeEx(None, 0)
    o, root, req, cond, arr = (c_void_p() for _ in range(5))
    try:
        if uia.ole.CoCreateInstance(byref(uia.GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1,
                                    byref(uia.GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(o)) < 0:
            return None
        uia.call(o, 6, c_void_p(h), byref(root))
        uia.call(o, 20, byref(req))
        for p in (NAME, uia.RECT, uia.OFFSCREEN):
            uia.call(req, 3, p)
        v = uia.VARIANT()
        v.vt, v.i = 3, kind
        uia.call(o, 23, uia.TYPE, byref(v), byref(cond))
        uia.call(root, 8, 4, cond, req, byref(arr))
        n = c_int()
        uia.call(arr, 3, byref(n))
        for i in range(n.value):
            e = c_void_p()
            try:
                uia.call(arr, 4, i, byref(e))
                if got := use(e, uia.value(e, NAME) or "", uia.value(e, uia.RECT) or [0, 0, 0, 0]):
                    return got
            except OSError:
                continue
            finally:
                uia.release(e)
    except OSError:
        return None
    finally:
        for x in (arr, cond, req, root, o):
            uia.release(x)
    return None


def select(e: c_void_p) -> bool:
    p = c_void_p()
    uia.call(e, 16, SELECTION, byref(p))
    if not p:
        return False
    try:
        uia.call(p, 3)
        return True
    finally:
        uia.release(p)


def small(h: int) -> bool:
    return bool(s.u.IsIconic(c_void_p(h)))


def peek(h: int) -> bool:
    """A minimised browser does not say which tabs it has, so it is shown for a moment, without taking the keyboard. True: it was minimised."""
    if not small(h):
        return False
    s.u.ShowWindow(c_void_p(h), 4)
    end = time.time() + 1.5
    while time.time() < end and not names(h):
        time.sleep(0.05)
    return True


def hide(h: int, was: bool) -> None:
    if was:
        s.u.ShowWindow(c_void_p(h), 7)


def focus_page(h: int) -> None:
    each(h, 50030, lambda e, name, r: uia.call(e, 3) or True)


def top_of(h: int) -> int:
    """Where the page begins, in pixels of the screen. The bar of the browser is above it; a field of a page can have its name but not its place."""
    return each(h, 50030, lambda e, name, r: r[1] if r[2] > 80 and r[3] > 30 else None) or 0  # the page comes before the frames in it


def url_of(h: int) -> str:
    """What the address bar says."""
    top, up, got = top_of(h), s.rect(h)[1], []

    def use(e, name, r):
        if not top or r[3] < 2 or r[1] < up - 10 or r[1] + r[3] > top + 2 or e and uia.value(e, uia.OFFSCREEN) or not re.search(r"address|διευθυνσ|adress|direcci|indirizz|endereco|\burl\b", s.plain(name)):
            return None
        v = uia.VARIANT()
        uia.call(e, 10, VALUE, byref(v))
        try:
            if v.vt == 8 and v.p:
                got.append(ctypes.wstring_at(v.p))
        finally:
            uia.oleaut.VariantClear(byref(v))
    each(h, EDIT, use)
    url = got[0] if len(set(got)) == 1 else ""  # two that could be the bar: nobody can say which one is
    return url if "//" in url else "https://" + url


def address(h: int) -> str:
    """The host in the address bar."""
    return host(url_of(h))


SMALL = set("το τα τη την τον του τησ των ο η οι να μου με και στο στη στην απο ενα μια τραγουδι κομματι βιντεο youtube a an the of to by and song video official".split())


def same(name: str, title: str) -> bool:
    """Is this the song or video that was asked for? Every word of the request is in the title; one may miss when there are four or more."""
    want, have = [x for x in re.findall(r"\w+", s.plain(name)) if x not in SMALL], s.plain(title)
    return bool(want) and sum(x in have for x in want) >= len(want) - (len(want) > 3)


def video(name: str, among: list[int] | None = None) -> int:
    """The window where this YouTube video is open already, also a minimised one, with its tab chosen. 0: it is not open."""
    for h in sorted(among if among is not None else s.windows(), key=small):  # the minimised ones last
        if s.exe(h) not in s.BROWSERS:
            continue
        was = peek(h)
        top = s.rect(h)[1]
        fits = lambda x, r: r[1] - top < 160 and r[2] > 1 and "youtube" in s.plain(x) and same(name, x)
        count, now = [], []
        each(h, TAB, lambda e, x, r: count.append(x) if fits(x, r) else None)
        if not count:
            hide(h, was)
            continue
        before = s.title(h).rsplit(" - ", 1)[0]
        for n in range(len(count)):
            seen = iter(range(99))
            each(h, TAB, lambda e, x, r: fits(x, r) and next(seen) == n and select(e))
            end = time.time() + 1.5
            while time.time() < end:
                if re.search(r"/watch|/shorts/|youtu\.be/", url_of(h)) and same(name, s.title(h)):  # a page of results has the same words
                    return h
                time.sleep(0.1)
        each(h, TAB, lambda e, x, r: r[1] - top < 160 and x and before.startswith(x[:30]) and select(e))
        hide(h, was)
    return 0


def host(url: str) -> str:
    try:
        name = (urlsplit(url).hostname or "").removeprefix("www.").removeprefix("m.")
    except ValueError:
        return ""
    return "maps.google.com" if name == "google.com" and urlsplit(url).path.startswith("/maps") else name


def names(h: int) -> list[str]:
    """The titles of the tabs of a browser window, without touching it."""
    top, out = s.rect(h)[1], []
    each(h, TAB, lambda e, name, r: out.append(name) if r[1] - top < 160 and r[2] > 1 else None)
    return out


def go(url: str, browser: str = "", among: list[int] | None = None) -> bool:
    """True when the site was open and is now in front, at this page."""
    site = host(url)
    title = TITLES.get(site) or re.escape(site.split(".")[-2] if "." in site else site)
    part = urlsplit(url)
    home = not part.query and part.path.strip("/") == "" or site == "maps.google.com" and not part.query and part.path in ("", "/", "/maps")
    if not site or not home and site not in SAME_TAB:
        return False
    fits = lambda name: re.search(rf"\b(?:{title})\b", s.plain(name))
    for h in sorted(among if among is not None else s.windows(), key=small):
        if s.exe(h) not in s.BROWSERS or browser and s.exe(h) != browser:
            continue
        was = peek(h)
        if not (fits(s.title(h)) and address(h) == site):
            before, top, found = s.title(h), s.rect(h)[1], False
            for n in range(sum(bool(fits(x)) for x in names(h))):
                seen = iter(range(99))
                each(h, TAB, lambda e, name, r: fits(name) and r[1] - top < 160 and r[2] > 1 and next(seen) == n and select(e))
                end = time.time() + 1.5
                while time.time() < end and not (found := address(h) == site):
                    time.sleep(0.1)
                if found:
                    break
            if not found:  # only the title looked like it: back to the tab that was there
                old = before.rsplit(" - ", 1)[0]
                if s.title(h) != before:
                    each(h, TAB, lambda e, name, r: r[1] - top < 160 and name and old.startswith(name[:30]) and select(e))
                hide(h, was)
                continue
        try:
            s.Hands.front(SimpleNamespace(h=h, pid=s.pid_of(h)))
            if not home:
                with s.by_person():  # an address of our own, in the bar of the browser
                    s.run(h, [{"keys": "ctrl+l"}, {"type": url}, {"keys": "enter", "approved": True}], 6, False, False)
        except s.Stop:
            return False
        return True
    return False
