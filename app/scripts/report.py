"""/doctor report: a page that can be given to the makers of ClaudeDive when something does not work.
It holds only what is on a short list: versions, the kind of system, which checks passed, and where in ClaudeDive's own files an error happened.
No free text is copied from anywhere, so there is nothing of the person to clean out. It is written to a file and never sent."""
from __future__ import annotations

import builtins
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORDS = r"(?:report|αναφορα|anafora|bericht|rapport|informe|rapporto|relatorio)"
STATES = {"ok": "ok", "fixed": "repaired", "person": "needs the person", "bad": "wrong"}
ERRORS = {n for n, x in vars(builtins).items() if isinstance(x, type) and issubclass(x, BaseException)} | {"Stop", "TimeoutExpired", "CalledProcessError", "JSONDecodeError", "COMError", "TclError", "error"}


def asked(t: str) -> bool:
    from rules import plain
    return bool(re.fullmatch(WORDS, plain(t).strip()))


def version(order: list[str]) -> str:
    """Only digits and points of what a program answers."""
    try:
        r = subprocess.run(order, capture_output=True, text=True, errors="replace", timeout=20, stdin=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
    except (OSError, subprocess.SubprocessError):
        return "no answer"
    m = re.match(r"\s*(\d{1,4}\.\d{1,4}\.\d{1,6})(?![\d.])", r.stdout)
    return m[1] if m else "no answer"


def fell(lines: list[str]) -> list[str]:
    """Kind, own file and line of each sudden end. The message of the error may hold a name or a path, so it stays out."""
    own, out = {f.name for f in HERE.glob("*.py")}, {}
    for x in lines[-4000:]:
        m = re.search(r"\bFELL (\w{1,40}):", x)
        if not m:
            continue
        at = re.search(r" at (\w{1,40}\.py):(\d{1,5})\s*$", x)
        what = (m[1] if m[1] in ERRORS else "another error") + (f" at {at[1]}:{at[2]}" if at and at[1] in own else "")
        out[what] = out.get(what, 0) + 1
    return [f"{k}, {n} time{'s' if n > 1 else ''}" for k, n in sorted(out.items(), key=lambda z: -z[1])[:12]]


def system() -> str:
    if sys.platform == "win32":
        w = sys.getwindowsversion()
        return f"Windows {w.major}.{w.minor}.{w.build}"
    if sys.platform == "darwin":
        return "macOS " + (re.match(r"[\d.]{1,12}", platform.mac_ver()[0]) or [""])[0]
    try:
        names = dict(re.findall(r'^(ID|VERSION_ID)="?([a-z0-9._-]{1,24})"?$', Path("/etc/os-release").read_text(encoding="utf-8", errors="replace"), re.M))
    except OSError:
        names = {}
    kind = os.environ.get("XDG_SESSION_TYPE", "")
    return f"Linux {names.get('ID', '')} {names.get('VERSION_ID', '')}".strip() + (f", {kind}" if kind in ("x11", "wayland", "tty") else "")


def memory() -> str:
    try:
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong), *((n, ctypes.c_ulonglong) for n in "abcdefg")]
            m = M(ctypes.sizeof(M))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return f"{round(m.a / 2 ** 30)} GB"
        return f"{round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2 ** 30)} GB"
    except (OSError, ValueError, AttributeError):
        return "not known"


def page(claudedive: str, language: str, checks: list[tuple[str, str]], lines: list[str] | None) -> str:
    """checks: (state, name) and both come from ClaudeDive itself, never from the computer."""
    import shutil
    claude = shutil.which("claude")
    rows = [f"ClaudeDive: {claudedive}", f"System: {system()}", f"Processor: {platform.machine() if re.fullmatch(r'[A-Za-z0-9_]{1,12}', platform.machine()) else 'other'}, {os.cpu_count()} cores", f"Memory: {memory()}",
            f"Python: {platform.python_version()}", f"Claude Code: {version([claude, '--version']) if claude else 'not found'}", f"Language: {language if re.fullmatch('[a-z]{2}', language) else 'other'}"]
    bad = ["not kept on this system"] if lines is None else fell(lines)
    return "\n".join(["ClaudeDive report", time.strftime("%Y-%m-%d"), "", *rows, "", "Checks", *(f"- {n}: {STATES.get(s, 'not known')}" for s, n in checks),
                      "", "Sudden ends", *(f"- {x}" for x in bad or ["none"]), "", "This page holds no names, files, sentences or keys. Read it before you give it to anybody.", ""])


def write(text: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, 100):
        p = folder / f"claudedive-report-{time.strftime('%Y%m%d')}{f'-{i}' if i > 1 else ''}.txt"
        try:
            with p.open("x", encoding="utf-8") as f:
                f.write(text)
            return p
        except FileExistsError:
            continue
    raise OSError("too many reports of today")


def told(p: Path) -> str:
    from lang import say
    return say(f"Έγραψα την αναφορά: {p.name}, στον φάκελο {p.parent.name}. Δεν έχει ονόματα, αρχεία ή όσα είπες, και δεν στάλθηκε πουθενά. Διάβασέ την και δώσ' τη όπου θες, π.χ. στο GitHub.",
               f"I wrote the report: {p.name}, in the folder {p.parent.name}. It holds no names, files or anything you said, and it was not sent anywhere. Read it and give it to whom you like, for example on GitHub.")
