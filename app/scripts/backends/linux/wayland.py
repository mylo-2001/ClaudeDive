"""Wayland. Programs may not look at each other's windows or press in them there, so everything comes from the accessibility service:
which windows are open, what they are called and which one is in front. There is no picture of a window and no place on the screen."""
from __future__ import annotations

import hashlib
import os
import re
import threading
from pathlib import Path

from ..base import Capabilities, ReadOnly, Stop, protected

NO_PICTURE = "On Wayland no program may take a picture of another window by itself"
TOPS = {"frame", "window", "dialog", "alert", "file chooser", "color chooser", "font chooser"}
DESKTOP = {"gnome-shell", "plasmashell", "plasma-desktop", "cosmic-panel", "cosmic-osd", "waybar", "swaybg", "mako", "xfce4-panel", "budgie-panel"}  # the desktop itself, not a program of the person
OWN = {"", "screen-copilot", "ClaudeDive", "ClaudeDive Visualizer"}
ACTIVE, ICONIFIED, SHOWING, VISIBLE = 1, 15, 25, 30  # the numbers of the states in AT-SPI


def _call(bus, name, path, face, what, sign="", *body, wait=2):
    from jeepney import DBusAddress, new_method_call
    r = bus.send_and_get_reply(new_method_call(DBusAddress(path, name, face), what, sign or None, body), timeout=wait)
    if r.header.message_type.name != "method_return":
        raise LookupError(what, str(r.header.fields.get(4, "")))
    return r.body


def _connect():
    try:
        from jeepney.io.blocking import open_dbus_connection
    except ImportError:
        raise Stop("Install jeepney in the app environment") from None
    try:
        home = open_dbus_connection("SESSION")
        try:
            try:  # programs of Qt and Chromium show themselves only when this is said
                _call(home, "org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Set", "ssv", "org.a11y.Status", "IsEnabled", ("b", True))
            except (LookupError, TimeoutError):
                pass
            address = _call(home, "org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress")[0]
        finally:
            home.close()
        bus = open_dbus_connection(address)
        return bus, f"{address} {_call(bus, 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetId')[0]}"
    except (KeyError, OSError, LookupError, TimeoutError, ValueError) as e:
        raise Stop("The accessibility service of this desktop does not answer") from e


def _flat(pid: int) -> str:
    """The name of a program in a box (Flatpak, Snap): its process is only the box, or a helper that carries its messages."""
    try:
        text = Path(f"/proc/{pid}/cgroup").read_text(errors="replace")
    except OSError:
        return ""
    m = re.search(r"app-flatpak-(.+?)-\d+\.scope", text) or re.search(r"snap\.([\w-]+)\.", text) or re.search(r"/app-(?:[\w]+-)?(.+?)(?:-\d+)?(?:@[^/]*)?\.(?:scope|service)", text)
    return re.sub(r"\\x([0-9a-f]{2})", lambda x: chr(int(x[1], 16)), m[1]) if m else ""


class Wayland(ReadOnly):
    def __init__(self, draw=None):
        super().__init__(draw)
        self.lock, self.bus, self.known, self.line = threading.RLock(), None, {}, ""

    def _ask(self, name, path, face, what, sign="", *body):
        with self.lock:
            for last in (False, True):
                if self.bus is None:
                    self.bus, line = _connect()
                    if line != self.line:  # another service: the names of the programs there mean others
                        self.known.clear()
                        self.line = line
                        if name.startswith(":"):
                            raise LookupError(what, "the program was on the old one")
                try:
                    return _call(self.bus, name, path, face, what, sign, *body)
                except TimeoutError:  # one program does not answer; the line itself is well
                    raise
                except (OSError, EOFError) as e:  # the line broke: once more on a new one
                    old, self.bus = self.bus, None
                    try:
                        old.close()
                    except (OSError, EOFError):
                        pass
                    if last:
                        raise Stop("The accessibility service of this desktop does not answer") from e

    def _get(self, x, what):
        return self._ask(*x, "org.freedesktop.DBus.Properties", "Get", "ss", "org.a11y.atspi.Accessible", what)[0][1]

    def _kids(self, x):
        return [tuple(k) for k in self._ask(*x, "org.a11y.atspi.Accessible", "GetChildren")[0] if k[1] != "/org/a11y/atspi/null"]

    def _state(self, x):
        a = self._ask(*x, "org.a11y.atspi.Accessible", "GetState")[0]
        return a[0] | a[1] << 32

    def _rows(self):
        """[(number, app, window, state)] of every open window, the one in front first."""
        out = []
        for app in self._kids(("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root")):
            try:
                if str(self._get(app, "Name")).casefold() in DESKTOP:
                    continue
                for w in self._kids(app):
                    if w[0] != app[0]:  # it shows the window of another program as its own
                        continue
                    bits = self._state(w)
                    if self._ask(*w, "org.a11y.atspi.Accessible", "GetRoleName")[0] in TOPS and bits >> SHOWING & 1 and bits >> VISIBLE & 1 and not bits >> ICONIFIED & 1:
                        h = self._number(app, w)
                        if self.known.setdefault(h, (app, w)) != (app, w):  # a number never changes its window
                            continue
                        out.append((h, app, w, bits))
            except (LookupError, TimeoutError):  # a program that ends or hangs hides nobody else
                continue
        return sorted(out, key=lambda r: not r[3] >> ACTIVE & 1)

    def _number(self, app, w) -> int:
        """The same in every process of ours, and small enough for a page."""
        return int.from_bytes(hashlib.blake2b(repr((self.line, *app, *w)).encode(), digest_size=6).digest(), "big") | 1

    def exact(self, h):
        """The program and the window themselves, for the hands: never found again by a name or a place."""
        return self._at(h)

    def _at(self, h):
        if h not in self.known:
            self._rows()
        if h not in self.known:
            raise Stop("The window is gone")
        return self.known[h]

    def _of(self, h, do):
        try:
            return do(*self._at(h))
        except (LookupError, TimeoutError) as e:
            self.known.pop(h, None)
            raise Stop("The window is gone") from e

    def capabilities(self):
        try:
            self._kids(("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root"))
        except (Stop, LookupError, TimeoutError) as e:
            return Capabilities(missing=(str(e),))
        return Capabilities(window_list=True, screenshots=False, accessibility=True, guidance=self.draw is not None, missing=(NO_PICTURE,))

    def windows(self):
        try:
            rows = self._rows()
        except (LookupError, TimeoutError) as e:
            raise Stop("The accessibility service of this desktop does not answer") from e
        out = []
        for h, _, _, _ in rows:
            try:
                if self.title(h) not in OWN and not protected(self.exe(h), self.names(h)):
                    out.append(h)
            except Stop:
                continue
        return out

    def stack(self):
        """Only the window in front, also a protected one: what lies behind it is not known. Empty when none or more than one says so: then nobody may guess."""
        try:
            front = [r[0] for r in self._rows() if r[3] >> ACTIVE & 1]
            return front if len(front) == 1 else []
        except (LookupError, TimeoutError) as e:
            raise Stop("The accessibility service of this desktop does not answer") from e

    def title(self, h):
        return str(self._of(h, lambda app, w: self._get(w, "Name")))

    def pid_of(self, h):
        return int(self._of(h, lambda app, w: self._ask("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetConnectionUnixProcessID", "s", app[0])[0]))

    def exe(self, h):
        try:
            return Path(os.readlink(f"/proc/{self.pid_of(h)}/exe")).name.lower()
        except OSError:
            return "?"

    def names(self, h):
        """What the program calls itself, and the name of the box it lives in."""
        return [x for x in (str(self._of(h, lambda app, w: self._get(app, "Name"))), _flat(self.pid_of(h))) if x]

    def rect(self, h):
        """Only the size is true here: no program is told where it is on the screen."""
        return tuple(self._of(h, lambda app, w: self._ask(*w, "org.a11y.atspi.Component", "GetExtents", "u", 0)[0]))

    def scale(self, x, y):
        return 1.

    def focus(self, h):
        return h if self._of(h, lambda app, w: self._state(w)) >> ACTIVE & 1 else 0

    def popups(self, h):
        return []

    def picture(self, h, path=None):
        self.readable(h)
        raise Stop(NO_PICTURE)

    def controls(self, h):
        raise Stop("Use the hands: they read this window themselves")


desktop = Wayland()
