"""macOS window reader. Capture uses the macOS 14+ single-window screenshot API."""
from __future__ import annotations

import io
import queue
import sys
import time

from ..base import Capabilities, ReadOnly, Stop, TAKEOVER, check_size, control, finish


def _quartz():
    if sys.platform != "darwin":
        raise Stop("A macOS desktop is required")
    try:
        import Quartz
        return Quartz
    except ImportError:
        raise Stop("PyObjC Quartz unavailable") from None


def _rows():
    q = _quartz()
    options = q.kCGWindowListOptionOnScreenOnly | q.kCGWindowListExcludeDesktopElements
    return q.CGWindowListCopyWindowInfo(options, q.kCGNullWindowID) or []


def _row(h):
    for row in _rows():
        if row["kCGWindowNumber"] == h:
            return row
    raise Stop("Window is no longer visible")


def _bounds(row):
    rect = row["kCGWindowBounds"]
    return tuple(round(rect[k]) for k in ("X", "Y", "Width", "Height"))


def _await(request, timeout=8):
    # ScreenCaptureKit completion handlers can arrive on a dispatch queue.
    replies = queue.SimpleQueue()
    def done(value, error):
        replies.put((value, error))
    request(done)
    try:
        value, error = replies.get(timeout=timeout)
    except queue.Empty:
        raise Stop("ScreenCaptureKit timed out") from None
    if error is not None or value is None:
        raise Stop("ScreenCaptureKit could not capture this window")
    return value


def _capture(h, pid, width, height):
    q = _quartz()
    if not q.CGPreflightScreenCaptureAccess():
        raise Stop("Screen Recording permission required")
    import ScreenCaptureKit as sc
    from AppKit import NSBitmapImageRep, NSBitmapImageFileTypePNG
    from PIL import Image
    if not hasattr(sc, "SCScreenshotManager"):
        raise Stop("Single-window capture requires macOS 14 or newer")
    content = _await(lambda cb: sc.SCShareableContent.
                     getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                         True, True, cb))
    win = next((w for w in content.windows() if w.windowID() == h and w.owningApplication()
                and w.owningApplication().processID() == pid), None)
    if win is None:
        raise Stop("Window is no longer shareable")
    filt = sc.SCContentFilter.alloc().initWithDesktopIndependentWindow_(win)
    config = sc.SCStreamConfiguration.alloc().init()
    config.setWidth_(width)
    config.setHeight_(height)
    config.setShowsCursor_(False)
    config.setIgnoreShadowsSingleWindow_(True)
    cg = _await(lambda cb: sc.SCScreenshotManager.
                captureImageWithFilter_configuration_completionHandler_(filt, config, cb))
    bitmap = NSBitmapImageRep.alloc().initWithCGImage_(cg)
    png = bitmap.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})
    with Image.open(io.BytesIO(bytes(png))) as img:
        if img.size != (width, height):
            raise Stop("Unexpected screenshot dimensions")
        return img.convert("RGB")


_ROLES = {"AXButton": "Button", "AXTextField": "Edit", "AXTextArea": "Edit",
          "AXStaticText": "Text", "AXLink": "Hyperlink", "AXCheckBox": "CheckBox",
          "AXRadioButton": "RadioButton", "AXComboBox": "ComboBox", "AXPopUpButton": "ComboBox",
          "AXMenu": "Menu", "AXMenuItem": "MenuItem", "AXSlider": "Slider", "AXWindow": "Window",
          "AXGroup": "Group", "AXTable": "Table", "AXImage": "Image", "AXToolbar": "ToolBar"}


def _accessible(ax, pid, title, origin):
    if not ax.AXIsProcessTrusted():
        raise Stop("Accessibility permission required")
    app = ax.AXUIElementCreateApplication(pid)
    ax.AXUIElementSetMessagingTimeout(app, .4)

    def attr(element, key, default=None):
        status, value = ax.AXUIElementCopyAttributeValue(element, key, None)
        return value if status == 0 and value is not None else default

    def bounds(element):
        pos, size = attr(element, "AXPosition"), attr(element, "AXSize")
        if pos is None or size is None:
            return None
        ok, p = ax.AXValueGetValue(pos, ax.kAXValueCGPointType, None)
        valid, s = ax.AXValueGetValue(size, ax.kAXValueCGSizeType, None)
        if ok and valid:
            return (round(p.x), round(p.y), round(s.width), round(s.height))

    matches = [w for w in attr(app, "AXWindows", []) if bounds(w) == origin]
    if len(matches) > 1 and title:
        matches = [w for w in matches if attr(w, "AXTitle") == title]
    if len(matches) != 1:
        raise Stop("Cannot uniquely match the accessibility window")
    out, pending = [], matches
    deadline = time.monotonic() + 6
    for _ in range(3000):
        if not pending or len(out) >= 1000:
            break
        if time.monotonic() >= deadline:
            raise Stop("Accessibility query timed out")
        item = pending.pop()
        if attr(item, "AXHidden", False):
            continue
        role = attr(item, "AXRole")
        password = attr(item, "AXSubrole") == "AXSecureTextField"
        if not password:
            children = attr(item, "AXChildren", [])
            pending.extend(reversed(children[:3000 - len(pending)]))
        r = bounds(item)
        if not r or min(r[2:]) < 2:
            continue
        name = "" if password else attr(item, "AXTitle") or attr(item, "AXDescription")
        if not name and role == "AXStaticText" and not password:
            name = attr(item, "AXValue")
        out.append(control(name, _ROLES.get(role, "Other"), attr(item, "AXIdentifier"),
                           r, origin, password, attr(item, "AXEnabled", False),
                           attr(item, "AXFocused", False)))
    return out


class MacDesktop(ReadOnly):
    def capabilities(self):
        missing = [TAKEOVER]
        try:
            q = _quartz()
        except Stop as exc:
            return Capabilities(missing=(str(exc),))
        try:
            import ApplicationServices as ax
            accessible = bool(ax.AXIsProcessTrusted())
        except (ImportError, AttributeError):
            accessible = False
        if not accessible:
            missing.append("PyObjC ApplicationServices and Accessibility permission required")
        try:
            import ScreenCaptureKit as sc
            import AppKit
            import PIL
            capture = hasattr(sc, "SCScreenshotManager") and q.CGPreflightScreenCaptureAccess()
        except (ImportError, AttributeError):
            capture = False
        if not capture:
            missing.append("macOS 14+, ScreenCaptureKit, AppKit, Pillow and Screen Recording required")
        return Capabilities(window_list=True, screenshots=bool(capture), accessibility=accessible,
                            guidance=self.draw is not None, missing=tuple(missing))

    def windows(self):
        return [int(r["kCGWindowNumber"]) for r in _rows()
                if r["kCGWindowLayer"] == 0 and r.get("kCGWindowAlpha", 1) > 0
                and r.get("kCGWindowName") not in ("screen-copilot", "ClaudeDive Visualizer")
                and min(_bounds(r)[2:]) > 1]

    def title(self, h):
        row = _row(h)
        return str(row.get("kCGWindowName") or row.get("kCGWindowOwnerName") or "")

    def pid_of(self, h):
        return int(_row(h)["kCGWindowOwnerPID"])

    def exe(self, h):
        _quartz()
        from AppKit import NSRunningApplication
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(self.pid_of(h))
        if app and app.executableURL():
            return str(app.executableURL().lastPathComponent()).lower()
        return "?"

    def names(self, h):
        _quartz()
        from AppKit import NSRunningApplication
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(self.pid_of(h))
        return [str(x) for x in (app.bundleIdentifier(), app.localizedName()) if x] if app else []

    def rect(self, h):
        return _bounds(_row(h))

    def scale(self, x, y):
        q = _quartz()
        from AppKit import NSScreen
        for screen in NSScreen.screens():
            ident = screen.deviceDescription()["NSScreenNumber"]
            if q.CGRectContainsPoint(q.CGDisplayBounds(ident), (x, y)):
                return float(screen.backingScaleFactor())
        return 1.

    def popups(self, h):
        pid = self.pid_of(h)
        return [int(r["kCGWindowNumber"]) for r in _rows()
                if r["kCGWindowOwnerPID"] == pid and r["kCGWindowNumber"] != h
                and r["kCGWindowLayer"] in (3, 101) and min(_bounds(r)[2:]) > 14][:6][::-1]

    def picture(self, h, path=None):
        self.readable(h)
        pid, bounds = self.pid_of(h), self.rect(h)
        check_size(*bounds[2:])
        try:
            import objc
            with objc.autorelease_pool():
                image = _capture(h, pid, *bounds[2:])
        except ImportError:
            raise Stop("Missing macOS capture dependencies") from None
        if self.pid_of(h) != pid or self.rect(h) != bounds:
            raise Stop("Window changed during capture")
        return finish(image, path)

    def controls(self, h):
        self.readable(h)
        try:
            import objc
            import ApplicationServices as ax
            with objc.autorelease_pool():
                return _accessible(ax, self.pid_of(h), self.title(h), self.rect(h))
        except Stop:
            raise
        except Exception as exc:
            raise Stop("Cannot read macOS accessibility tree") from exc


desktop = MacDesktop()
