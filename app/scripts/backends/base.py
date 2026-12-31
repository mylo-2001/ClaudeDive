"""Portable screen contract. Coordinates use the same units as picture(h)."""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, TypedDict

if TYPE_CHECKING:
    from pathlib import Path
    from PIL import Image

Rect = tuple[int, int, int, int]  # left, top, width, height


class Control(TypedDict):
    name: str
    type: str
    id: str
    rect: list[int]  # relative to the main window, even for popup controls
    password: bool
    enabled: bool
    focus: bool


@dataclass(frozen=True)
class Capabilities:
    window_list: bool = False
    screenshots: bool = False
    accessibility: bool = False
    guidance: bool = False
    mouse: bool = False
    keyboard: bool = False
    user_takeover: bool = False
    missing: tuple[str, ...] = ()

    def __post_init__(self):
        if (self.mouse or self.keyboard) and not self.user_takeover:
            raise ValueError("Input requires reliable user takeover detection")


class Stop(Exception):
    def __init__(self, msg: str, code: int = 2):
        super().__init__(msg)
        self.code = code


class HandsAPI(Protocol):
    def __init__(self, h: int, speed: float, plain: bool): ...
    def front(self) -> None: ...
    def check(self) -> None: ...
    def move(self, x: int, y: int) -> None: ...
    def click(self, x: int, y: int, times: int = 1, right: bool = False) -> None: ...
    def drag(self, x1: int, y1: int, x2: int, y2: int) -> None: ...
    def type(self, text: str) -> None: ...
    def keys(self, combo: str) -> None: ...
    def whole(self, text: str) -> bool: ...
    def draw(self, strokes: list[list[tuple[int, int]]]) -> None: ...
    def mouse(self, flags: int, data: int = 0) -> None: ...
    def pause(self, s: float) -> None: ...
    def mark(self) -> None: ...
    def mark_fast(self) -> None: ...
    def own(self, x: int, y: int) -> None: ...
    def wait_idle(self) -> None: ...
    def bye(self, code: int) -> None: ...
    @staticmethod
    def cursor() -> tuple[int, int]: ...
    @staticmethod
    def last_input() -> int: ...


class Desktop(Protocol):
    Hands: type[HandsAPI]

    def capabilities(self) -> Capabilities: ...
    def windows(self) -> list[int]: ...
    def title(self, h: int) -> str: ...
    def pid_of(self, h: int) -> int: ...
    def pid_of_us(self) -> int: ...
    def exe(self, h: int) -> str: ...
    def rect(self, h: int) -> Rect: ...
    def find(self, name: str) -> int: ...
    def picture(self, h: int, path: Path | None = None) -> Image.Image: ...
    def controls(self, h: int) -> list[Control]: ...
    def popups(self, h: int) -> list[int]: ...
    def stretch(self, h: int) -> float: ...
    def scale(self, x: int, y: int) -> float: ...
    def focus(self, h: int) -> int: ...
    def run(self, h: int, steps: list[dict], speed: float, dry: bool, plain: bool) -> None: ...


TAKEOVER = "Cannot reliably distinguish physical input. Mouse and keyboard are disabled."
PRIVATE = frozenset({
    "1password", "bitwarden", "keepass", "keepassxc", "keepassxc-browser", "lastpass",
    "dashlane", "protonpass", "proton pass", "enpass", "roboform", "keeper",
    "keeperpasswordmanager", "authy", "authy desktop", "passwords", "keychain access",
    "seahorse", "kwalletmanager", "kwalletmanager5", "keepassx", "keepass2",
})


# parts of a name that are enough: "bitwarden-desktop", "org.keepassxc.KeePassXC", "Enpass.bin"
SECRET = ("1password", "onepassword", "bitwarden", "keepass", "lastpass", "dashlane", "protonpass", "enpass", "roboform", "keepersecurity",
          "keeperpassword", "authy", "keychain", "seahorse", "kwallet", "nordpass", "passwordsafe", "pwsafe", "buttercup", "passwordmanager",
          "gopass", "qtpass", "vaultwarden", "authenticator", "secrets", "keyring", "pinentry", "polkit", "askpass", "ledgerlive", "trezor", "electrum", "metamask")
# one of these says nothing about the program that runs in it
RUNTIME = re.compile(r"(?:electron\d*|mono(?:-sgen)?|python[\d.]*|java|javaw|node|ruby|perl|gjs(?:-console)?|qemu.*|wine.*|bwrap|flatpak.*|snap.*|xdg-dbus-proxy|\.?ld-.*|sh|bash|dash)(?:\.bin)?")


def protected(app: str, others=()) -> bool:
    """A program that keeps passwords or codes, by any name it gives. True also when nobody can tell what it is."""
    app = str(app or "").casefold().strip()
    names = [str(x or "").casefold().strip() for x in others]
    if app in ("", "?") or app in PRIVATE or any(x in PRIVATE for x in names):
        return True
    if any(k in re.sub(r"[^a-z0-9]", "", x) for x in (app, *names) for k in SECRET):
        return True
    return bool(RUNTIME.fullmatch(app)) and not any(x and not RUNTIME.fullmatch(x) for x in names)


class Hands:
    """Fail closed even for callers invoking Hands.front on a SimpleNamespace."""
    def __init__(self, h: int, speed: float, plain: bool):
        raise Stop(TAKEOVER, 3)

    @staticmethod
    def _deny(*args, **kwargs):
        raise Stop(TAKEOVER, 3)

    def click(self, x: int, y: int, times: int = 1, right: bool = False) -> None:
        raise Stop(TAKEOVER, 3)

    def type(self, text: str) -> None:
        raise Stop(TAKEOVER, 3)

    def keys(self, combo: str) -> None:
        raise Stop(TAKEOVER, 3)

    front = check = move = drag = whole = draw = mouse = _deny
    pause = mark = mark_fast = own = send = cursor = last_input = wait_idle = bye = _deny


def control(name, role, ident, bounds, origin, password, enabled, focus) -> Control:
    x, y, width, height = bounds
    return Control(name="" if password else str(name or "")[:512], type=role,
                   id="" if password else str(ident or "")[:256],
                   rect=[round(x - origin[0]), round(y - origin[1]), round(width), round(height)],
                   password=bool(password), enabled=bool(enabled), focus=bool(focus))


def finish(image, path):
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
    return image


def check_size(width, height):
    if min(width, height) < 1 or width * height > 40_000_000:
        raise Stop("Invalid capture size")


class ReadOnly:
    """Supply draw(marks, seconds) from the host UI. Never silently discard a guide."""
    Hands = Hands
    pid_of_us = staticmethod(os.getpid)

    def __init__(self, draw=None):
        self.draw = draw

    def focus(self, h):
        return 0  # no portable child HWND

    def stretch(self, h):
        return 1.0  # captures already normalized to rect(h)

    def readable(self, h):
        if protected(self.exe(h), self.names(h)):
            raise Stop("Unknown or protected application")

    def names(self, h):
        """What else the program calls itself, besides the name of its file."""
        return ()

    def find(self, name):
        query = name.casefold()
        rows = [(h, self.title(h).casefold()) for h in self.windows()]
        hits = ([h for h, t in rows if t == query] or [h for h, t in rows if query in t]
                or [h for h, _ in rows if self.exe(h).casefold() == query])
        if len(hits) != 1:
            raise Stop("Several matching windows" if hits else "No matching window")
        self.readable(hits[0])
        return hits[0]

    def run(self, h, steps, speed, dry, plain):
        actions = ("click", "double", "right", "type", "keys", "scroll", "drag")
        lengths = {"box": 4, "circle": 4, "arrow": 4, "note": 2, "image": 3}
        plan = []
        for step in steps:
            if not isinstance(step, dict):
                raise Stop("Expected a step")
            names = [a for a in (*actions, *lengths, "wait", "until") if a in step]
            if len(names) != 1:
                raise Stop("Step needs exactly one action")
            if names[0] in actions and not dry:
                raise Stop(TAKEOVER, 3)
            plan.append((names[0], step))
        for kind, step in plan:
            value = step[kind]
            if kind in actions:
                continue  # dry is syntax-only, never an authorization
            if kind == "wait":
                if not dry:
                    time.sleep(float(value))
                continue
            if kind == "until":
                end = time.monotonic() + min(60, float(step.get("max", 20)))
                while not dry:
                    if any(value.lower() in c["name"].lower() or value == c["id"] for c in self.controls(h)):
                        break
                    if time.monotonic() >= end:
                        raise Stop("Control did not appear")
                    time.sleep(.2)
                continue
            at = step.get("at") if kind == "image" else value
            if kind in ("box", "circle") and isinstance(at, str):
                hits = {tuple(c["rect"]) for c in self.controls(h)
                        if not c["password"] and at.casefold() in (c["name"].casefold(), c["id"].casefold())}
                if len(hits) != 1:
                    raise Stop("Guide needs one matching control")
                at = hits.pop()
            if not isinstance(at, (list, tuple)) or len(at) != lengths[kind]:
                raise Stop("Invalid guide coordinates")
            if dry:
                continue
            if not self.draw:
                raise Stop("Connect a guide renderer first")
            x, y, _, _ = self.rect(h)
            coords = list(at)
            for i in range(4 if kind == "arrow" else 2):
                coords[i] += (x, y)[i % 2]
            self.draw([dict(kind=kind, at=coords, text=step.get("text", ""),
                            file=value if kind == "image" else "", opacity=float(step.get("opacity", 1)))],
                      float(step.get("for", 5)))
