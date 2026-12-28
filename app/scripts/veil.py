"""The see-through window for the effects on Linux (X11) and on the Mac: what fx.Layer is on Windows. Clicks and keys go through it, it is never active, and it looks at nothing but the place of the mouse.
All measures are pixels of the screen, from the upper left corner. One process has one drawing thread."""
from __future__ import annotations

import functools
import os
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

import numpy as np

MAC = sys.platform == "darwin"
Point = namedtuple("Point", "x y")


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

    class Layer:
        clicks = False

        def __init__(self, width: int, height: int):
            app()
            self.w, self.h, self.shown, self.k = width, height, False, scale()
            self.win = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(AppKit.NSMakeRect(0, 0, width / self.k, height / self.k), AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel, AppKit.NSBackingStoreBuffered, False)
            for name, value in (("Opaque", False), ("BackgroundColor", AppKit.NSColor.clearColor()), ("IgnoresMouseEvents", True), ("HasShadow", False), ("HidesOnDeactivate", False), ("ReleasedWhenClosed", False), ("Level", AppKit.NSStatusWindowLevel), ("Title", "ClaudeDive"),
                                ("CollectionBehavior", AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorStationary | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary | AppKit.NSWindowCollectionBehaviorIgnoresCycle)):
                getattr(self.win, f"set{name}_")(value)
            self.win.contentView().setWantsLayer_(True)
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
            while e := app().nextEventMatchingMask_untilDate_inMode_dequeue_(AppKit.NSEventMaskAny, None, AppKit.NSDefaultRunLoopMode, True):
                app().sendEvent_(e)

        def close(self) -> None:
            if self.win:
                self.win.orderOut_(None)
                self.win.close()
                self.win = None
elif os.name != "nt":  # Windows draws its own; there this file only has to load
    from Xlib import X, Xatom, display
    from Xlib.ext import randr, shape

    @functools.lru_cache(1)
    def wire():
        return display.Display()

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
            return d.get_selection_owner(d.intern_atom(f"_NET_WM_CM_S{d.get_default_screen()}")) != X.NONE and _depth() is not None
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
        clicks = False

        def __init__(self, width: int, height: int):
            d = wire()
            self.w, self.h, self.shown, self.at = width, height, False, None
            look = _depth()
            self.win = root().create_window(0, 0, width, height, 0, 32, X.InputOutput, look, background_pixel=0, border_pixel=0, override_redirect=1, colormap=root().create_colormap(look, X.AllocNone))
            self.win.set_wm_name("ClaudeDive")
            self.win.change_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [d.intern_atom("_NET_WM_WINDOW_TYPE_NOTIFICATION")])
            self.win.change_property(d.intern_atom("_COMPTON_SHADOW"), Xatom.CARDINAL, 32, [0])
            self.win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])  # nothing of it takes a click
            self.map = self.win.create_pixmap(width, height, 32)
            self.pen = self.map.create_gc()
            self.rows = max(1, (d.display.info.max_request_length * 4 - 128) // (width * 4))
            self.last = None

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
            if not self.shown:
                self.win.map()
                self.shown = True
            if new.any():
                self.win.clear_area(0, a, self.w, b - a)
            wire().sync()
            while wire().pending_events():
                wire().next_event()

        def close(self) -> None:
            if self.win:
                self.win.destroy()
                self.map.free()
                wire().sync()
                self.win = None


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
