"""Cinnamon/X11 desktop. No root-window screenshot or XWayland fallback."""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

from ..base import Capabilities, ReadOnly, Stop, TAKEOVER, check_size, control, finish, protected


def wayland(env=None):
    env = os.environ if env is None else env
    return env.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(env.get("WAYLAND_DISPLAY"))


def _missing():
    if wayland():
        return "Wayland requires ScreenCast and RemoteDesktop portals. XWayland is not a desktop backend."
    if sys.platform != "linux" or not os.getenv("DISPLAY"):
        return "A Linux X11 session and DISPLAY are required"
    return ""


@contextmanager
def _display():
    if reason := _missing():
        raise Stop(reason)
    try:
        from Xlib.display import Display
        from Xlib.error import XError, DisplayError
    except ImportError:
        raise Stop("Install python-xlib in the app environment") from None
    try:
        d = Display()
        try:
            yield d
        finally:
            d.close()
    except (OSError, DisplayError, XError) as exc:
        raise Stop("X11 window or display unavailable") from exc


def _prop(d, win, key):
    atom = d.intern_atom(key, only_if_exists=True)
    p = win.get_full_property(atom, 0) if atom else None
    return p.value if p is not None else ()


def _window(d, h):
    if not h:
        raise Stop("Missing window")
    return d.create_resource_object("window", h)


def _pid(d, win):
    """What the window says of itself, else what the X server knows of the program that made it: old programs say nothing."""
    ids = _prop(d, win, "_NET_WM_PID")
    if len(ids):
        return int(ids[0])
    try:
        from Xlib.ext import res
        for x in d.res_query_client_ids([{"client": win.id, "mask": res.LocalClientPIDMask}]).ids:
            if len(x.value):
                return int(x.value[0])
    except Exception:  # an X server without this part, or the window is gone
        pass
    return 0


def _app(d, win):
    # Filter before reading a title. Do not reconnect to X for each window.
    pid = _pid(d, win)
    if not pid:
        return "?"
    try:
        return Path(os.readlink(f"/proc/{pid}/exe")).name.lower()
    except OSError:
        return "?"


def _class(d, win):
    raw = _prop(d, win, "WM_CLASS")
    raw = raw.encode() if isinstance(raw, str) else bytes(raw)
    return [x for x in raw.decode("latin-1").split("\0") if x]


def _title(d, win):
    raw = _prop(d, win, "_NET_WM_NAME")
    if len(raw):
        return bytes(raw).decode("utf-8", "replace").rstrip("\0")
    return win.get_wm_name() or ""


def _decode(d, win, g, raw):
    from PIL import Image
    info = d.display.info
    fmt = next((f for f in info.pixmap_formats if f.depth == g.depth), None)
    visual_id = win.get_attributes().visual
    visual = next((v for depth in d.screen().allowed_depths for v in depth.visuals
                   if v.visual_id == visual_id), None)
    if (not fmt or fmt.bits_per_pixel not in (24, 32) or not visual or
            (visual.red_mask, visual.green_mask, visual.blue_mask) != (0xff0000, 0xff00, 0xff)):
        raise Stop("Unsupported X11 pixel format")
    pad = fmt.scanline_pad
    stride = ((g.width * fmt.bits_per_pixel + pad - 1) // pad) * (pad // 8)
    mode = ("BGRX" if fmt.bits_per_pixel == 32 else "BGR") if info.image_byte_order == 0 else (
        "XRGB" if fmt.bits_per_pixel == 32 else "RGB")
    return Image.frombytes("RGB", (g.width, g.height), raw, "raw", mode, stride, 1)


_ROLES = {"push button": "Button", "button": "Button", "toggle button": "Button",
          "check box": "CheckBox", "radio button": "RadioButton", "combo box": "ComboBox",
          "text": "Edit", "entry": "Edit", "password text": "Edit", "link": "Hyperlink",
          "menu item": "MenuItem", "menu": "Menu", "page tab": "TabItem", "label": "Text",
          "list item": "ListItem", "table cell": "DataItem", "slider": "Slider", "frame": "Window"}


def _accessible(at, pid, title, origin):
    desktop = at.Registry.getDesktop(0)
    candidates = []
    for app in desktop:
        if app is None or app.get_process_id() != pid:
            continue
        for frame in app:
            if frame is None:
                continue
            bounds = frame.queryComponent().getExtents(at.DESKTOP_COORDS)
            if frame.name == title or tuple(bounds) == origin:
                candidates.append((tuple(bounds) == origin, frame))
    matches = [f for exact, f in candidates if exact] or [f for _, f in candidates]
    if len(matches) != 1:
        raise Stop("Cannot uniquely match the AT-SPI window")
    out, pending = [], matches
    for _ in range(3000):
        if not pending or len(out) >= 1000:
            break
        item = pending.pop()
        if item is None:
            continue
        state = item.getState()
        role = item.getRoleName()
        password = role == "password text" or bool(
            getattr(at, "STATE_PROTECTED", None) and state.contains(at.STATE_PROTECTED))
        if not password:
            count = min(item.childCount, 3000 - len(pending))
            pending.extend(item.getChildAtIndex(i) for i in reversed(range(count)))
        if not state.contains(at.STATE_SHOWING):
            continue
        try:
            bounds = tuple(item.queryComponent().getExtents(at.DESKTOP_COORDS))
        except NotImplementedError:
            continue
        if min(bounds[2:]) < 2:
            continue
        out.append(control("" if password else item.name, _ROLES.get(role, "Other"),
                           "" if password else getattr(item, "accessibleId", ""), bounds, origin,
                           password, state.contains(at.STATE_ENABLED), state.contains(at.STATE_FOCUSED)))
    return out


class X11(ReadOnly):
    def capabilities(self):
        if reason := _missing():
            return Capabilities(missing=(reason,))
        missing = [TAKEOVER]
        try:
            with _display() as d:
                composite = d.has_extension("Composite")
                if not d.has_extension("XTEST"):
                    missing.append("XTest extension unavailable")
                if not composite:
                    missing.append("XComposite unavailable")
        except Stop as exc:
            return Capabilities(missing=(str(exc),))
        try:
            import pyatspi
            accessible = pyatspi.Registry.getDesktop(0) is not None
        except Exception:
            accessible = False
        if not accessible:
            missing.append("AT-SPI unavailable")
        try:
            from PIL import Image
        except ImportError:
            composite = False
            missing.append("Pillow unavailable")
        return Capabilities(window_list=True, screenshots=composite, accessibility=accessible,
                            guidance=self.draw is not None, missing=tuple(missing))

    def windows(self):
        with _display() as d:
            from Xlib import X, error
            root = d.screen().root
            ids = _prop(d, root, "_NET_CLIENT_LIST_STACKING")
            if not len(ids):
                ids = _prop(d, root, "_NET_CLIENT_LIST")
            result = []
            for h in reversed(ids):
                try:
                    win = _window(d, h)
                    if protected(_app(d, win), _class(d, win)):
                        continue
                    if win.get_attributes().map_state == X.IsViewable and _title(d, win) not in (
                            "", "screen-copilot", "ClaudeDive Visualizer"):
                        result.append(int(h))
                except error.BadWindow:
                    continue
            return result

    def stack(self):
        """What the person sees, the front one first, with the protected ones: so nobody takes the window behind one of them for the front one."""
        with _display() as d:
            from Xlib import X, error
            root = d.screen().root
            ids = _prop(d, root, "_NET_CLIENT_LIST_STACKING")
            other = {d.intern_atom("_NET_WM_WINDOW_TYPE_" + n) for n in ("DOCK", "DESKTOP", "NOTIFICATION", "TOOLTIP", "SPLASH")}
            result = []
            for h in reversed(ids):
                try:
                    win = _window(d, h)
                    if win.get_attributes().map_state == X.IsViewable and not other & set(_prop(d, win, "_NET_WM_WINDOW_TYPE")):
                        result.append(int(h))
                except error.BadWindow:
                    continue
            return result or self.windows()

    def title(self, h):
        with _display() as d:
            return _title(d, _window(d, h))

    def pid_of(self, h):
        with _display() as d:
            return _pid(d, _window(d, h))

    def exe(self, h):
        with _display() as d:
            return _app(d, _window(d, h))

    def names(self, h):
        with _display() as d:
            return _class(d, _window(d, h))

    def rect(self, h):
        with _display() as d:
            win = _window(d, h)
            g = win.get_geometry()
            pos = d.screen().root.translate_coords(win, 0, 0)
            return pos.x, pos.y, g.width, g.height

    def scale(self, x, y):
        # Cinnamon's Xft setting is desktop-wide. X11 capture already uses device pixels.
        with _display() as d:
            raw = bytes(_prop(d, d.screen().root, "RESOURCE_MANAGER"))
            for line in raw.splitlines():
                key, _, value = line.partition(b":")
                if key.strip() == b"Xft.dpi":
                    try:
                        return max(.5, min(5., float(value) / 96))
                    except ValueError:
                        break
            return 1.

    def focus(self, h):
        """Return the focused XID only when it belongs to this window."""
        with _display() as d:
            from Xlib import error
            node = d.get_input_focus().focus
            focused = getattr(node, "id", 0)  # None and PointerRoot are integers
            try:
                while getattr(node, "id", 0) and node.id != d.screen().root.id:
                    if node.id == h:
                        return focused
                    node = node.query_tree().parent
            except error.BadWindow:
                pass  # focus target vanished during the walk
            return 0

    def popups(self, h):
        pid = self.pid_of(h)
        with _display() as d:
            from Xlib import X, error
            roles = {d.intern_atom("_NET_WM_WINDOW_TYPE_" + key)
                     for key in ("POPUP_MENU", "DROPDOWN_MENU", "COMBO", "MENU")}
            out = []
            for win in reversed(d.screen().root.query_tree().children):
                try:
                    if win.id == h or win.get_attributes().map_state != X.IsViewable:
                        continue
                    if not roles.intersection(_prop(d, win, "_NET_WM_WINDOW_TYPE")):
                        continue
                    owner = win.get_wm_transient_for()
                    ids = _prop(d, win, "_NET_WM_PID")
                    if (owner and owner.id == h) or (pid and len(ids) and ids[0] == pid):
                        out.append(win.id)
                        if len(out) == 6:
                            break
                except error.BadWindow:
                    continue
            return out[::-1]

    def picture(self, h, path=None):
        self.readable(h)
        with _display() as d:
            from Xlib import X, error
            from Xlib.ext import composite
            if not d.has_extension("Composite"):
                raise Stop("XComposite required for isolated capture")
            win = _window(d, h)
            g = win.get_geometry()
            check_size(g.width, g.height)
            if win.get_attributes().map_state != X.IsViewable:
                raise Stop("Window is hidden")
            # Automatic redirection belongs to this connection and ends on close.
            failed = error.CatchError()
            win.composite_redirect_window(composite.RedirectAutomatic, onerror=failed)
            d.sync()
            if failed.get_error():
                raise Stop("Cannot redirect window")
            pix = win.composite_name_window_pixmap()
            try:
                raw = pix.get_image(g.border_width, g.border_width, g.width, g.height,
                                    X.ZPixmap, 0xffffffff)
                image = _decode(d, win, g, raw.data)
            finally:
                pix.free()
            return finish(image, path)

    def controls(self, h):
        self.readable(h)
        try:
            import pyatspi
            return _accessible(pyatspi, self.pid_of(h), self.title(h), self.rect(h))
        except Stop:
            raise
        except Exception as exc:
            raise Stop("AT-SPI cannot read this window") from exc


desktop = X11()
