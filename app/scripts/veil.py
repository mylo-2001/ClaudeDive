"""The see-through window for the effects on Linux (X11) and on the Mac: what fx.Layer is on Windows. Clicks and keys go through it, it is never active, and it looks at nothing but the place of the mouse.
All measures are pixels of the screen, from the upper left corner. One process has one drawing thread."""
from __future__ import annotations

import functools
import os
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from collections import namedtuple
from pathlib import Path

import numpy as np

MAC = sys.platform == "darwin"
Point = namedtuple("Point", "x y")


def files_of(text: str) -> list[str]:
    """The files in a list of addresses, as a program hands them over. Only of this computer."""
    out = []
    for x in text.replace("\r", "\n").split("\n"):
        u = urllib.parse.urlsplit(x.strip())
        if u.scheme == "file" and u.netloc in ("", "localhost") and "%00" not in u.path:
            out.append(urllib.parse.unquote(u.path))
    return out[:12]


def _font() -> str:
    """A half-bold font of this system that has Greek letters."""
    row = ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial Unicode.ttf") if MAC else tuple(
        f"/usr/share/fonts/{x}" for x in ("truetype/noto/NotoSans-SemiBold.ttf", "noto/NotoSans-SemiBold.ttf", "google-noto/NotoSans-SemiBold.ttf", "truetype/ubuntu/Ubuntu-M.ttf", "truetype/dejavu/DejaVuSans-Bold.ttf", "TTF/DejaVuSans-Bold.ttf", "dejavu/DejaVuSans-Bold.ttf", "dejavu-sans-fonts/DejaVuSans-Bold.ttf", "liberation/LiberationSans-Bold.ttf"))
    if f := next((x for x in row if Path(x).is_file()), ""):
        return f
    try:
        return subprocess.run(["fc-match", "-f", "%{file}", "sans:bold:lang=el"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


FONT = _font()

if MAC:
    import AppKit
    import Quartz

    @functools.lru_cache(1)
    def app():
        a = AppKit.NSApplication.sharedApplication()
        a.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)  # no icon in the dock for a drawing
        a.finishLaunching()
        return a

    def scale() -> float:
        return float(AppKit.NSScreen.screens()[0].backingScaleFactor())

    def top() -> float:
        return AppKit.NSScreen.screens()[0].frame().size.height  # the Mac counts from the lower edge of the first screen

    def _box(f) -> tuple[int, int, int, int]:
        k = scale()
        return round(f.origin.x * k), round((top() - f.origin.y - f.size.height) * k), round((f.origin.x + f.size.width) * k), round((top() - f.origin.y) * k)

    def ready() -> bool:
        return bool(AppKit.NSScreen.screens())

    def _whole() -> list:
        return [_box(s.frame()) for s in AppKit.NSScreen.screens()]

    def areas() -> list:
        return [_box(s.visibleFrame()) for s in AppKit.NSScreen.screens()]

    def cursor() -> Point:
        p, k = AppKit.NSEvent.mouseLocation(), scale()
        return Point(round(p.x * k), round((top() - p.y) * k))

    def calm() -> bool:
        return bool(AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())

    class Basket(AppKit.NSView):
        """Takes files that are dropped on it."""
        def draggingEntered_(self, info):  # noqa: N802 - the names of the Mac
            return AppKit.NSDragOperationCopy

        def draggingUpdated_(self, info):  # noqa: N802
            return AppKit.NSDragOperationCopy

        def prepareForDragOperation_(self, info):  # noqa: N802
            return True

        def performDragOperation_(self, info):  # noqa: N802
            urls = info.draggingPasteboard().readObjectsForClasses_options_([AppKit.NSURL], {AppKit.NSPasteboardURLReadingFileURLsOnlyKey: True}) or []
            on = Layer.all.get(self.window().windowNumber())
            if on and urls:
                on.events.append(("files", [str(x.path()) for x in urls][:12], 0))
            return bool(urls)


    class Layer:
        clicks, all, panel = False, {}, AppKit.NSPanel

        def __init__(self, width: int, height: int, touch: tuple | None = None):
            """touch: the part that takes the mouse, x y width height. The presses are in .events; it still never takes the keyboard."""
            app()
            self.events, self.touch = [], touch
            self.w, self.h, self.shown, self.k = width, height, False, scale()
            self.win = self.panel.alloc().initWithContentRect_styleMask_backing_defer_(AppKit.NSMakeRect(0, 0, width / self.k, height / self.k), AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel, AppKit.NSBackingStoreBuffered, False)
            for name, value in (("Opaque", False), ("BackgroundColor", AppKit.NSColor.clearColor()), ("IgnoresMouseEvents", True), ("HasShadow", False), ("HidesOnDeactivate", False), ("ReleasedWhenClosed", False), ("Level", AppKit.NSStatusWindowLevel), ("Title", "ClaudeDive"),
                                ("CollectionBehavior", AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorStationary | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary | AppKit.NSWindowCollectionBehaviorIgnoresCycle)):
                getattr(self.win, f"set{name}_")(value)
            self.win.contentView().setWantsLayer_(True)
            if touch:
                self.win.setIgnoresMouseEvents_(False)
                self.all[self.win.windowNumber()] = self
            self.space = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)

        def raw(self, out: bytes, x: int, y: int, opacity: float = 1.0) -> None:
            if not self.win:
                return
            data = Quartz.CGDataProviderCreateWithCFData(AppKit.NSData.dataWithBytes_length_(out, len(out)))
            im = Quartz.CGImageCreate(self.w, self.h, 8, 32, self.w * 4, self.space, Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little, data, None, False, Quartz.kCGRenderingIntentDefault)
            Quartz.CATransaction.begin()
            Quartz.CATransaction.setDisableActions_(True)
            on = self.win.contentView().layer()
            on.setContentsScale_(self.k)
            on.setContents_(im)
            self.win.setAlphaValue_(min(1, max(0, opacity)))
            self.win.setFrameOrigin_(AppKit.NSMakePoint(x / self.k, top() - (y + self.h) / self.k))
            if not self.shown:
                self.win.orderFrontRegardless()
                self.shown = True
            Quartz.CATransaction.commit()
            Quartz.CATransaction.flush()
            self.pump()

        @classmethod
        def pump(cls) -> None:
            while e := app().nextEventMatchingMask_untilDate_inMode_dequeue_(AppKit.NSEventMaskAny, None, AppKit.NSDefaultRunLoopMode, True):
                kind = {1: "down", 2: "up", 3: "menu"}.get(int(e.type()))
                if kind and (on := cls.all.get(e.windowNumber())):
                    p = e.locationInWindow()
                    x, y = p.x * on.k, on.h - p.y * on.k
                    a, b, w, h = on.touch
                    if kind == "up" or a <= x < a + w and b <= y < b + h:
                        on.events.append(("menu" if kind == "down" and e.modifierFlags() & AppKit.NSEventModifierFlagControl else kind, x, y))
                    continue
                app().sendEvent_(e)

        def takes(self) -> None:
            """Files may be dropped on it: ("files", [paths], 0) in .events."""
            v = Basket.alloc().initWithFrame_(self.win.contentView().frame())
            v.setWantsLayer_(True)
            v.registerForDraggedTypes_([AppKit.NSPasteboardTypeFileURL])
            self.win.setContentView_(v)

        def reach(self, touch: tuple) -> None:
            """Another part takes the mouse now."""
            self.touch = touch

        def hide(self) -> None:
            if self.win and self.shown:
                self.win.orderOut_(None)
                self.shown = False

        def close(self) -> None:
            if self.win:
                self.all.pop(self.win.windowNumber(), None)
                self.win.orderOut_(None)
                self.win.close()
                self.win = None

    class Panel(AppKit.NSPanel):
        def canBecomeKeyWindow(self):  # noqa: N802 - the name of the Mac
            return True

        def performKeyEquivalent_(self, e):  # noqa: N802 - there is no menu "Edit" that would do these
            do = {"v": "paste:", "c": "copy:", "x": "cut:", "a": "selectAll:", "z": "undo:"}.get(str(e.charactersIgnoringModifiers()).lower()) if e.modifierFlags() & AppKit.NSEventModifierFlagCommand else None
            return bool(do and app().sendAction_to_from_(do, None, self))

    class Ears(AppKit.NSObject):
        """What the field of the Mac reports."""
        def control_textView_doCommandBySelector_(self, field, view, what):  # noqa: N802
            name = {"insertNewline:": "enter", "moveUp:": "up", "moveDown:": "down", "insertTab:": "tab", "cancelOperation:": "escape"}.get(str(what).replace("b'", "").strip("'"))
            name and self.keys.append(name)
            return bool(name)

    class Typing(Layer):
        """A see-through window with one line for typing. The Mac draws the letters itself, so every keyboard and every accent works."""
        native, panel, shown_text = True, Panel, False

        def __init__(self, width: int, height: int, touch: tuple, box: tuple, size: float, ink: tuple, secret: bool = False):
            super().__init__(width, height, touch)
            k, (x, y, w, h) = self.k, box
            self.keys = []
            self.ears = Ears.alloc().init()
            self.ears.keys = self.keys
            f = self.field = (AppKit.NSSecureTextField if secret else AppKit.NSTextField).alloc().initWithFrame_(AppKit.NSMakeRect(x / k, (height - y - h) / k, w / k, h / k))
            for name, value in (("Bezeled", False), ("Bordered", False), ("DrawsBackground", False), ("Editable", True), ("Selectable", True), ("FocusRingType", AppKit.NSFocusRingTypeNone),
                                ("Font", AppKit.NSFont.systemFontOfSize_(size / k)), ("TextColor", AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(*(c / 255 for c in ink), 1)), ("Delegate", self.ears)):
                getattr(f, f"set{name}_")(value)
            f.cell().setScrollable_(True)
            f.cell().setUsesSingleLineMode_(True)
            self.win.contentView().addSubview_(f)

        def words(self) -> str:
            return str(self.field.stringValue())

        def fill(self, t: str) -> None:
            self.field.setStringValue_(t)
            if e := self.field.currentEditor():
                e.setSelectedRange_((len(t), 0))

        text = property(words, fill)

        def focus(self) -> None:
            self.win.makeKeyAndOrderFront_(None)
            self.win.makeFirstResponder_(self.field)
            self.shown = True

        def has(self) -> bool:
            return bool(self.win and self.win.isKeyWindow())

        def show_text(self, on: bool) -> None:
            self.field.setHidden_(not on)
elif os.name != "nt":  # Windows draws its own; there this file only has to load
    from Xlib import X, Xatom, display
    from Xlib.ext import randr, shape
    from Xlib.protocol import rq

    class Groups(rq.ReplyRequest):
        """Says that this program knows about keyboards with several languages. Only then a key comes with the language it was pressed in."""
        _request = rq.Struct(rq.Card8("opcode"), rq.Opcode(0), rq.RequestLength(), rq.Card16("major"), rq.Card16("minor"))
        _reply = rq.Struct(rq.ReplyCode(), rq.Bool("supported"), rq.Card16("sequence_number"), rq.ReplyLength(), rq.Card16("major"), rq.Card16("minor"), rq.Pad(20))

    @functools.lru_cache(1)
    def wire():
        d = display.Display()
        try:
            if (x := d.query_extension("XKEYBOARD")) and x.present:
                Groups(display=d.display, opcode=x.major_opcode, major=1, minor=0)
        except Exception:  # noqa: BLE001 - then only the first language can be typed
            pass
        return d

    def root():
        return wire().screen().root

    @functools.lru_cache(1)
    def scale() -> float:
        """The size of letters the person set: Xft.dpi, 96 when nothing is set."""
        got = root().get_full_property(Xatom.RESOURCE_MANAGER, Xatom.STRING)
        for line in (got.value.decode("latin-1") if got else "").splitlines():
            if line.startswith("Xft.dpi:"):
                try:
                    return max(1.0, min(4.0, float(line.split(":")[1]) / 96))
                except ValueError:
                    pass
        return 1.0

    def ready() -> bool:
        """See-through needs a compositor; without one the windows would be black boxes."""
        try:
            d = wire()
            return (bool(os.environ.get("WAYLAND_DISPLAY")) or d.get_selection_owner(d.intern_atom(f"_NET_WM_CM_S{d.get_default_screen()}")) != X.NONE) and _depth() is not None
        except Exception:  # noqa: BLE001 - Xlib has many errors for one fact: there is no screen here
            return False

    def _depth():
        return next((v.visual_id for d in wire().screen().allowed_depths if d.depth == 32 for v in d.visuals if v.visual_class == X.TrueColor and v.red_mask == 0xFF0000), None)

    def _whole() -> list:
        try:
            row = [(not m.primary, m.x, m.y, m.x + m.width_in_pixels, m.y + m.height_in_pixels) for m in root().xrandr_get_monitors().monitors]
        except Exception:  # noqa: BLE001 - an old server without this
            row = []
        g = root().get_geometry()
        return [x[1:] for x in sorted(row)] or [(0, 0, g.width, g.height)]

    def areas() -> list:
        """Every monitor without the panels, as far as the window manager says."""
        got = root().get_full_property(wire().intern_atom("_NET_WORKAREA"), Xatom.CARDINAL)
        if not got or len(got.value) < 4:
            return _whole()
        a, b, w, h = got.value[:4]
        cut = [(max(l, a), max(t, b), min(r, a + w), min(d, b + h)) for l, t, r, d in _whole()]
        return [c if c[2] - c[0] > 200 and c[3] - c[1] > 200 else o for c, o in zip(cut, _whole())]

    def cursor() -> Point:
        p = root().query_pointer()
        return Point(p.root_x, p.root_y)

    @functools.lru_cache(1)
    def calm() -> bool:
        try:
            return subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"], capture_output=True, text=True, timeout=5).stdout.strip() == "false"
        except (OSError, subprocess.SubprocessError):
            return False

    class Layer:
        clicks, all, moved = False, {}, {}

        def __init__(self, width: int, height: int, touch: tuple | None = None):
            """touch: the part that takes the mouse, x y width height. The presses are in .events; it still never takes the keyboard."""
            d = wire()
            self.events = []
            self.w, self.h, self.shown, self.at = width, height, False, None
            look = _depth()
            self.win = root().create_window(0, 0, width, height, 0, 32, X.InputOutput, look, background_pixel=0, border_pixel=0, override_redirect=1, colormap=root().create_colormap(look, X.AllocNone))
            self.win.set_wm_name("ClaudeDive")
            self.win.change_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [d.intern_atom("_NET_WM_WINDOW_TYPE_NOTIFICATION")])
            self.win.change_property(d.intern_atom("_COMPTON_SHADOW"), Xatom.CARDINAL, 32, [0])
            self.win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [tuple(map(int, touch))] if touch else [])  # without touch nothing of it takes a click
            if touch:
                self.win.change_attributes(event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
                self.all[self.win.id] = self
            self.map = self.win.create_pixmap(width, height, 32)
            self.pen = self.map.create_gc()
            self.rows = max(1, (d.display.info.max_request_length * 4 - 128) // (width * 4))
            self.last, self.fresh = None, 0.0

        def raw(self, out: bytes, x: int, y: int, opacity: float = 1.0) -> None:
            if not self.win:
                return
            px = np.frombuffer(out, np.uint8).reshape(self.h, self.w * 4)
            if opacity < 1:
                px = (px * max(0.0, opacity)).astype(np.uint8)
            new = np.ones(self.h, bool) if self.last is None else (px != self.last).any(1)  # only the rows that changed travel
            if new.any():
                a, b = int(new.argmax()), self.h - int(new[::-1].argmax())
                for r in range(a, b, self.rows):
                    n = min(self.rows, b - r)
                    self.map.put_image(self.pen, 0, r, self.w, n, X.ZPixmap, 32, 0, px[r:r + n].tobytes())
                self.last = px.copy()
                self.win.change_attributes(background_pixmap=self.map)
            if self.at != (x, y):
                self.at = x, y
                self.win.configure(x=x, y=y, stack_mode=X.Above)
                self.fresh = time.monotonic() + .5
                self.moved[self.win.id] = self
            if not self.shown:
                self.win.map()
                self.shown = True
            if self.fresh or new.any() and self.w * self.h < 900_000:  # picom may lose the rest of a window when only some rows of it are new; a large one stays with its rows, for speed
                self.win.clear_area(0, 0, self.w, self.h)
            elif new.any():
                self.win.clear_area(0, a, self.w, b - a)
            wire().sync()
            self.pump()

        @classmethod
        def pump(cls) -> None:
            for i, on in list(cls.moved.items()):
                if time.monotonic() >= on.fresh:  # it stands still: once more, whole
                    on.fresh = 0.0
                    del cls.moved[i]
                    on.win.clear_area(0, 0, on.w, on.h)
                    wire().flush()
            while wire().pending_events():
                e = wire().next_event()
                if e.type == X.MappingNotify:  # another language of the keyboard
                    wire().refresh_keyboard_mapping(e)
                    continue
                if e.type in (X.ButtonPress, X.ButtonRelease) and (on := cls.all.get(e.window.id)) and e.detail in (1, 3):
                    kind = "up" if e.type == X.ButtonRelease else "menu" if e.detail == 3 else "down"
                    if kind != "up" or e.detail == 1:
                        on.events.append((kind, e.event_x, e.event_y))
                elif e.type == X.KeyPress and (on := cls.all.get(e.window.id)) and hasattr(on, "key"):
                    on.key(e)
                elif e.type == X.ClientMessage and (on := cls.all.get(e.window.id)) and getattr(on, "basket", False):
                    on.handed(e)
                elif e.type == X.SelectionNotify and (on := cls.all.get(e.requestor.id)) and getattr(on, "basket", False):
                    on.got(e)
                elif e.type == X.SelectionNotify and (on := cls.all.get(e.requestor.id)) and hasattr(on, "pasted"):
                    on.pasted(e)

        def takes(self) -> None:
            """Files may be dropped on it: ("files", [paths], 0) in .events. This is how the file managers of X11 hand them over (XDND)."""
            self.win.change_property(wire().intern_atom("XdndAware"), Xatom.ATOM, 32, [5])
            self.basket = True

        def handed(self, e) -> None:
            d = wire()
            a, name, x = d.intern_atom, d.get_atom_name(e.client_type), e.data[1]
            if name == "XdndPosition":  # yes, here
                self.reply(x[0], "XdndStatus", (self.win.id, 1, 0, 0, a("XdndActionCopy")))
            elif name == "XdndDrop":
                self.giver = x[0]
                self.win.convert_selection(a("XdndSelection"), a("text/uri-list"), a("CLAUDEDIVE_FILES"), x[2])
                d.flush()

        def got(self, e) -> None:
            d, some = wire(), []
            if e.property:
                p = self.win.get_full_property(e.property, X.AnyPropertyType)
                self.win.delete_property(e.property)
                some = files_of(bytes(p.value).decode("utf-8", "replace")) if p and p.format == 8 else []
            self.reply(self.giver, "XdndFinished", (self.win.id, int(bool(some)), d.intern_atom("XdndActionCopy") if some else 0, 0, 0))
            self.events.append(("files", some, 0))

        def reply(self, to: int, name: str, data: tuple) -> None:
            from Xlib import error, protocol
            d = wire()
            other = d.create_resource_object("window", to)
            other.send_event(protocol.event.ClientMessage(window=other, client_type=d.intern_atom(name), data=(32, data)), onerror=error.CatchError())
            d.flush()

        def reach(self, touch: tuple) -> None:
            """Another part takes the mouse now."""
            self.win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [tuple(map(int, touch))])

        def hide(self) -> None:
            if self.win and self.shown:
                self.win.unmap()
                wire().sync()
                self.shown = False

        def close(self) -> None:
            if self.win:
                self.all.pop(self.win.id, None)
                self.moved.pop(self.win.id, None)
                self.win.destroy()
                self.map.free()
                wire().sync()
                self.win = None

    GREEK = dict(zip((0x7a1, 0x7a2, 0x7a3, 0x7a4, 0x7a5, 0x7a7, 0x7a8, 0x7a9, 0x7ab, 0x7ae, 0x7af, 0x7b1, 0x7b2, 0x7b3, 0x7b4, 0x7b5, 0x7b6, 0x7b7, 0x7b8, 0x7b9, 0x7ba, 0x7bb, 0x7d2, 0x7f2, 0x7f3), "ΆΈΉΊΪΌΎΫΏ΅―άέήίϊΐόύϋΰώΣσς"))
    MARKS = {0xfe50: "\u0300", 0xfe51: "\u0301", 0xfe52: "\u0302", 0xfe53: "\u0303", 0xfe57: "\u0308", 0xfe5b: "\u0327"}  # dead keys: the accent comes before its letter

    def letter(sym: int) -> str:
        """The sign of a key, or ''."""
        if 0x20 <= sym < 0x7f or 0xa0 <= sym < 0x100:
            return chr(sym)
        if sym >= 0x1000000:
            return chr(sym - 0x1000000) if sym < 0x1110000 else ""
        if sym in GREEK:
            return GREEK[sym]
        if 0x7c1 <= sym <= 0x7f9:
            return bytes([sym - 0x700]).decode("iso8859-7", "ignore")
        return {0x20ac: "€", 0x13bc: "Œ", 0x13bd: "œ", 0xffaa: "*", 0xffab: "+", 0xffad: "-", 0xffae: ".", 0xffaf: "/"}.get(sym) or (chr(sym - 0xff80) if 0xffb0 <= sym <= 0xffb9 else "")

    class Typing(Layer):
        """A see-through window with one line for typing. It takes the keyboard only while it is open, and gives it back. The letters are drawn by the one who uses it: .text and .at."""
        native = shown_text = False

        def __init__(self, width: int, height: int, touch: tuple, box: tuple, size: float, ink: tuple, secret: bool = False):
            super().__init__(width, height, touch)
            self.keys, self.text_, self.mark, self.dead, self.before, self.group = [], "", 0, "", None, -1  # mark: where the next letter goes
            self.win.change_attributes(event_mask=X.ButtonPressMask | X.ButtonReleaseMask | X.KeyPressMask | X.FocusChangeMask)

        def words(self) -> str:
            return self.text_

        def fill(self, t: str) -> None:
            self.text_, self.mark = t, len(t)

        text = property(words, fill)

        def focus(self) -> None:
            if not self.shown:
                return
            now = wire().get_input_focus().focus
            if not self.has():
                self.before = now
            self.win.set_input_focus(X.RevertToPointerRoot, X.CurrentTime)
            wire().sync()

        def has(self) -> bool:
            try:
                return bool(self.win) and getattr(wire().get_input_focus().focus, "id", 0) == self.win.id
            except Exception:  # noqa: BLE001 - a window that is just closing
                return False

        def put_in(self, t: str) -> None:
            t = "".join(c for c in " ".join(t.split("\n")) if c.isprintable())[:2000]
            self.text_ = self.text_[:self.mark] + t + self.text_[self.mark:]
            self.mark += len(t)

        def key(self, e) -> None:
            d, group = wire(), e.state >> 13 & 3
            if group != self.group:  # a program that knows about languages is not told when the person adds one
                self.group = group
                d._update_keymap(d.display.info.min_keycode, d.display.info.max_keycode - d.display.info.min_keycode + 1)
            level = (4 if e.state & X.Mod5Mask else 0) + 2 * min(group, 1)
            base = d.keycode_to_keysym(e.detail, level) or d.keycode_to_keysym(e.detail, 0)
            sym = d.keycode_to_keysym(e.detail, level + 1) or base if e.state & X.ShiftMask else base
            if e.state & X.Mod2Mask and 0xff95 <= base <= 0xff9f:  # the block of numbers
                sym = d.keycode_to_keysym(e.detail, 1)
            t, m = self.text_, self.mark
            if e.state & X.ControlMask:
                what = {0x76: "v", 0x7f6: "v", 0x61: "a", 0x7e1: "a", 0x75: "u", 0x7e8: "u"}.get(d.keycode_to_keysym(e.detail, 0))
                if what == "v":
                    self.win.convert_selection(d.intern_atom("CLIPBOARD"), d.intern_atom("UTF8_STRING"), d.intern_atom("CLAUDEDIVE"), e.time)
                elif what == "u":
                    self.text = ""
                return
            name = {0xff0d: "enter", 0xff8d: "enter", 0xff52: "up", 0xff54: "down", 0xff09: "tab", 0xff1b: "escape"}.get(sym)
            if name:
                self.keys.append(name)
            elif sym == 0xff08 and m:
                self.text_, self.mark = t[:m - 1] + t[m:], m - 1
            elif sym == 0xffff:
                self.text_ = t[:m] + t[m + 1:]
            elif sym in (0xff51, 0xff53, 0xff50, 0xff57):
                self.mark = {0xff51: max(0, m - 1), 0xff53: min(len(t), m + 1), 0xff50: 0, 0xff57: len(t)}[sym]
            elif sym in MARKS:
                self.dead += MARKS[sym]
            elif c := letter(sym):
                c = c.upper() if e.state & X.LockMask and not e.state & X.ShiftMask else c.lower() if e.state & X.LockMask else c
                one, self.dead = unicodedata.normalize("NFC", c + self.dead), ""
                self.put_in(one if len(one) == 1 else c)

        def pasted(self, e) -> None:
            if e.property == X.NONE:
                return
            got = self.win.get_full_property(e.property, X.AnyPropertyType)
            self.win.delete_property(e.property)
            if got and got.format == 8:
                self.put_in(got.value.decode("utf-8", "ignore") if isinstance(got.value, bytes) else str(got.value))

        def show_text(self, on: bool) -> None:
            pass

        def close(self) -> None:
            mine = self.has()
            if mine and self.before not in (None, X.NONE, X.PointerRoot):  # the person goes on typing where they were
                try:
                    self.before.set_input_focus(X.RevertToPointerRoot, X.CurrentTime, onerror=lambda *a: None)
                except Exception:  # noqa: BLE001 - it is gone meanwhile
                    pass
            super().close()


def put(self, rgb: np.ndarray, alpha: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
    """rgb already multiplied by alpha, both 0-1."""
    out = np.empty((self.h, self.w, 4), np.uint8)
    out[..., :3] = np.clip(rgb[..., ::-1] * 255, 0, 255)
    out[..., 3] = np.clip(alpha * 255, 0, 255)
    self.raw(out.tobytes(), int(x), int(y), opacity)


if os.name != "nt":
    Layer.put = put


def screen() -> tuple[int, int, int, int]:
    a = _whole()
    x, y = min(b[0] for b in a), min(b[1] for b in a)
    return x, y, max(b[2] for b in a) - x, max(b[3] for b in a) - y


def _of(row: list, x: float, y: float) -> tuple[int, int, int, int]:
    return min(row, key=lambda a: max(a[0] - x, 0, x - a[2] + 1) + max(a[1] - y, 0, y - a[3] + 1))


def monitor(x: float, y: float) -> tuple[int, int, int, int]:
    return _of(_whole(), x, y)


def work_area(x: float, y: float) -> tuple[int, int, int, int]:
    return _of(areas(), x, y)
