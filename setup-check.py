"""What this computer has and what ClaudeDive still needs. Only reads: installs nothing, sends nothing, needs no packages.
python setup-check.py          for people        python setup-check.py --json          for Claude Code"""
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SYSTEM = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}.get(platform.system(), platform.system().lower() or "unknown")


def out(*order):
    """The words a program prints, or ''."""
    try:
        r = subprocess.run(order, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def package(name):
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return ""


def common():
    v, claude, ffmpeg = sys.version_info, shutil.which("claude"), shutil.which("ffmpeg")
    data = Path.home() / ".claude" / "skills-data" / "whisper"
    return [
        ("Python", platform.python_version() + " " + platform.machine(), (3, 12) <= v[:2] <= (3, 14) and sys.maxsize > 2 ** 32, "Python 3.12, 3.13 or 3.14, 64-bit"),
        ("Claude Code", out(claude, "--version").strip()[:60] if claude else "", bool(claude), "Claude Code, from Anthropic"),
        ("Signed in to Claude", "", bool(claude) and '"loggedIn": true' in out(claude, "auth", "status"), "the person runs: claude auth login"),
        ("FFmpeg with whisper (only for speech)", ffmpeg or "", bool(ffmpeg) and " whisper " in out(ffmpeg, "-hide_banner", "-filters"), "an FFmpeg 8 or newer that was built with whisper"),
        ("Speech files (only for speech)", "", all((data / n).is_file() for n in ("small.bin", "vad.bin")), "small.bin, turbo.bin and vad.bin; names, addresses and checksums are in install.ps1"),
    ]


def windows():
    build = sys.getwindowsversion().build
    # the program has a Python of its own; the packages count there, not in the Python that runs this file
    own = Path.home() / ".claude" / "skills-data" / "claudedive-python" / "Scripts" / "python.exe"
    return [("Windows", platform.version(), build >= 19041, "Windows 10 (2004) or newer"),
            ("winget", "", bool(shutil.which("winget")), 'the person installs "App Installer" from the Microsoft Store'),
            ("ClaudeDive's own Python", "", own.is_file(), "install.ps1 makes it")]


def macos():
    have = lambda m: bool(package(m))
    return [("macOS", platform.mac_ver()[0], True, ""),
            ("Command line tools", "", bool(out("xcode-select", "-p")), "xcode-select --install"),
            ("Homebrew", "", bool(shutil.which("brew")), "optional; an easy way to get FFmpeg"),
            ("pyobjc: Quartz", "", have("pyobjc-framework-Quartz"), "pip install pyobjc-framework-Quartz: windows, pictures, mouse, keys"),
            ("pyobjc: Accessibility", "", have("pyobjc-framework-ApplicationServices"), "pip install pyobjc-framework-ApplicationServices: controls of a window"),
            ("Permissions", "", False, "the person gives Accessibility and Screen Recording (later Microphone) in System Settings, Privacy & Security")]


def linux():
    kind = os.environ.get("XDG_SESSION_TYPE") or ("wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11" if os.environ.get("DISPLAY") else "none")
    tools = [("xdotool", "mouse and keys on X11"), ("wmctrl", "list and move windows on X11"), ("playerctl", "music players"), ("pactl", "sound"), ("gio", "trash and files"), ("xrandr", "monitors on X11")]
    try:
        name = dict(x.split("=", 1) for x in Path("/etc/os-release").read_text().splitlines() if "=" in x).get("PRETTY_NAME", "").strip('"')
    except OSError:
        name = ""
    return [("Linux", name or platform.release(), True, ""),
            ("Session", f"{kind}, {os.environ.get('XDG_CURRENT_DESKTOP', '?')}", kind in ("x11", "wayland"), "X11 or Wayland. Under Wayland ClaudeDive presses buttons and fills fields, and for a picture your Linux asks you which window it may see. Games, /live and work by the picture need an X11 session"),
            ("AT-SPI", "", bool(out(sys.executable, "-c", "import pyatspi")), "python3-pyatspi from the distribution: controls of a window"),
            ("Tk", "", bool(out(sys.executable, "-c", "import tkinter; print(1)")), "python3-tk from the distribution"),
            *[(t, "", bool(shutil.which(t)), why) for t, why in tools]]


def main():
    rows = {"windows": windows, "macos": macos, "linux": linux}.get(SYSTEM, list)() + common()
    if SYSTEM != "windows":
        rows += [(n, package(n), bool(package(n)), "pip install, in a virtual environment") for n in ("numpy", "pillow", "opencv-python-headless")]
    installed = (Path.home() / ".claude" / "skills" / "screen-copilot" / "scripts" / "voice.py").is_file()
    next_ = {"windows": "ClaudeDive runs here. The person double clicks: Install ClaudeDive.cmd. It gets what is missing and asks once."}.get(
        SYSTEM, "ClaudeDive is written for Windows and does not run here yet. Claude Code can adapt it: PORTING.md says what to change, file by file.")
    if "--json" in sys.argv:
        return print(json.dumps({"system": SYSTEM, "runs_here": SYSTEM == "windows", "installed": installed, "next": next_,
                                 "checks": [{"name": n, "found": f, "ok": bool(ok), "needed": need} for n, f, ok, need in rows]}, indent=1))
    for n, f, ok, need in rows:
        print(f"  {'ok     ' if ok else 'missing'}  {n}{': ' + f if f else ''}{'' if ok or not need else '  ->  ' + need}")
    print(f"  {'yes    ' if installed else 'no     '}  ClaudeDive is installed\n\n  {next_}")


if __name__ == "__main__":
    main()
