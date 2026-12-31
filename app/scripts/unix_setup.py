"""Puts ClaudeDive on a Linux computer or a Mac, for this person only: no administrator, nothing outside the home folder.

    unix_setup.py            install or update: shows what it found and what it would fetch, and asks once
    unix_setup.py check      only looks
    unix_setup.py remove     takes it out again and leaves the jobs of the person where they are"""
from __future__ import annotations

import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE, MAC = Path(__file__).resolve().parent, sys.platform == "darwin"
sys.path.insert(0, str(HERE))
import chrome  # noqa: E402
import ear  # noqa: E402
import lang  # noqa: E402
import parts  # noqa: E402

say, HOME = lang.say, Path.home()
VERSION = "1.9.0"
PLACE = HOME / ".local" / "share" / "claudedive"
WORD = HOME / ".local" / "bin" / "claudedive"
ENTRY = HOME / ".local" / "share" / "applications" / "claudedive.desktop"
ICONS = HOME / ".local" / "share" / "icons" / "hicolor"
MACAPP = HOME / "Applications" / "ClaudeDive.app"
DATA = HOME / ("Library/Application Support/ClaudeDive" if MAC else ".local/share/claudedive-data")
MARK = "# made by the installer of ClaudeDive"
NEEDS = ["pillow==12.3.0", "numpy==2.4.3", "opencv-python-headless==5.0.0.93"] + (["pyobjc-framework-Quartz==13.1", "pyobjc-framework-ScreenCaptureKit==13.1", "pyobjc-framework-ApplicationServices==13.1"] if MAC else ["python-xlib==0.33", "jeepney==0.9.0"])
if (DATA / "speech" / "small.bin").is_file():  # they speak to it: an update brings these parts too
    NEEDS += ear.PARTS


def out(*order: str) -> str:
    try:
        r = subprocess.run(order, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def look() -> list[tuple[str, str, bool, str]]:
    """What is there: name, what was found, is it enough, how to get it. It changes nothing."""
    claude, film = shutil.which("claude"), shutil.which("ffmpeg")
    rows = [("Python", sys.version.split()[0], sys.version_info >= (3, 11), "Python 3.11+"),
            ("Claude Code", out(claude, "--version").strip()[:40] if claude else "", bool(claude), "https://claude.com/claude-code"),
            (say("Σύνδεση στο Claude", "Signed in to Claude"), "", bool(claude) and bool(out(claude, "auth", "status")), say("άνοιξε ένα τερματικό και γράψε claude", "open a terminal and type claude")),
            ("Chrome / Edge / Chromium", chrome.where(), bool(chrome.where()), say("εγκατάστησε το Chrome από το google.com/chrome (όχι τη μορφή snap)", "install Chrome from google.com/chrome (not the snap)") if not MAC else say("εγκατάστησε το Chrome από το google.com/chrome", "install Chrome from google.com/chrome")),
            (say("FFmpeg, μόνο για βίντεο", "FFmpeg, only for videos"), film or "", bool(film), "brew install ffmpeg" if MAC else order("ffmpeg"))]
    if not MAC:
        kind = os.environ.get("XDG_SESSION_TYPE") or ("wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11" if os.environ.get("DISPLAY") else "")
        rows.append((say("Να βλέπει ένα παράθυρο που διαλέγεις", "Looking at a window you choose"), kind, kind in ("x11", "wayland"), say("γίνεται σε συνεδρία X11 ή Wayland", "works in an X11 or Wayland session")))
    return rows


def order(name: str) -> str:
    """The command for this Linux. The person runs it: it needs their password."""
    for tool, words in (("apt", "sudo apt install"), ("dnf", "sudo dnf install"), ("pacman", "sudo pacman -S"), ("zypper", "sudo zypper install"), ("apk", "sudo apk add")):
        if shutil.which(tool):
            return f"{words} {name}"
    return name


def report() -> list[tuple[str, str, bool, str]]:
    rows = look()
    print(f"\n  ClaudeDive {VERSION}\n")
    for name, found, ok, get in rows:
        print(f"  {'✓' if ok else '·'} {name}{'  ' + found if found else ''}{'' if ok else '  →  ' + get}")
    print(f"\n  {say('Εγκατεστημένο: ', 'Installed: ')}{PLACE if (PLACE / 'app').is_dir() else say('όχι', 'no')}")
    return rows


def yes(question: str) -> bool:
    if "--yes" in sys.argv:
        return True
    try:
        a = input(f"\n  {question} [{say('ν/Ο', 'y/N')}] ").strip().casefold()
    except EOFError:
        return False
    return a in {"y", "yes", "ν", "ναι", "nai", "o", "oui", "j", "ja", "s", "si", "sí", "sì", "sim"}


def ours(f: Path) -> bool:
    """Only what this installer made is replaced or taken away."""
    try:
        return MARK in f.read_text(encoding="utf-8", errors="replace")[:400]
    except OSError:
        return False


def put(f: Path, text: str, mode: int = 0o644) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    f.chmod(mode)


# What each part of the program loads. Only a missing file counts here: a computer without a screen may refuse the rest.
LOADS = """import importlib, sys
sys.path.insert(0, sys.argv[1])
import unix, deck
unix.private(); unix.ready()
for m in ("mate", "waves", "shows", "shown", "field", "pane", "talks", "works", "guard", "nearby", "hands", "ear", "porthole", "limits", "player", "center", "report", "retry", "petmenu", "menu", "card", "swarm", "crew", "tidy", "recall", "modes", "arrivals", "links", "team"):
    try: importlib.import_module(m)
    except ModuleNotFoundError as e: print("MISSING", m, e.name)
    except Exception: pass
print("LOADED")"""


def written() -> None:
    # a program started from an icon does not get the folders of the terminal: where claude, node and ffmpeg are is written down now
    ways = list(dict.fromkeys(str(Path(x).parent) for n in ("claude", "node", "ffmpeg") if (x := shutil.which(n))))
    put(WORD, f"""#!/bin/sh
{MARK}
PATH="$PATH":{shlex.quote(':'.join(ways) or '/usr/bin')}
export PATH
case "${{1:-}}" in check|remove) exec {shlex.quote(sys.executable)} {shlex.quote(str(PLACE / 'app/scripts/unix_setup.py'))} "$@";; esac
exec {shlex.quote(str(PLACE / 'venv/bin/python'))} {shlex.quote(str(PLACE / 'app/scripts/unix.py'))} "$@"
""", 0o755)
    icon()


def install() -> int:
    rows = report()
    if not rows[0][2]:
        return 1
    if (WORD.exists() or WORD.is_symlink()) and not ours(WORD):
        print("\n  " + say("Υπάρχει ήδη άλλο πρόγραμμα εδώ, και δεν το αγγίζω: ", "Another program is already here, and I leave it alone: ") + str(WORD))
        return 1
    print("\n  " + say("Θα κατεβάσω από το PyPI, σε δικό μου φάκελο: ", "I will download from PyPI, into a folder of my own: ") + ", ".join(NEEDS))
    print("  " + say("Θα γράψω εδώ: ", "I will write here: ") + ", ".join(str(x) for x in ([PLACE, WORD, MACAPP] if MAC else [PLACE, WORD, ENTRY])))
    if not yes(say("Να συνεχίσω;", "Go on?")):
        return 0
    PLACE.parent.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(prefix=".claudedive-new-", dir=PLACE.parent))
    try:
        dirt = shutil.ignore_patterns("__pycache__", "*.pyc")
        shutil.copytree(HERE.parent, new / "app", ignore=dirt)
        parts.trim(new / "app")  # only what this system needs
        (new / "server").mkdir()
        shutil.copyfile(HERE.parent.parent / "server" / "server.py", new / "server" / "server.py")
        print("  " + say("Στήνω την Python του…", "Setting up its own Python…"), flush=True)
        if subprocess.run([sys.executable, "-m", "venv", str(new / "venv")], cwd=new, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            print("\n  " + say("Λείπει ένα κομμάτι της Python. Τρέξε πρώτα: ", "A part of Python is missing. First run: ") + order(f"python{sys.version_info[0]}.{sys.version_info[1]}-venv" if shutil.which("apt") else "python3"))
            return 1
        py = str(new / "venv" / "bin" / "python")
        if subprocess.run([py, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-input", "--only-binary", ":all:", *NEEDS], cwd=new).returncode:
            print("\n  " + say("Δεν κατέβηκαν τα κομμάτια. Δεν άλλαξα τίποτα.", "The parts could not be downloaded. I changed nothing."))
            return 1
        load = subprocess.run([py, "-B", "-c", LOADS, str(new / "app" / "scripts")], cwd=new, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=120)
        if "MISSING" in load.stdout or "LOADED" not in load.stdout:
            print("\n  " + say("Η νέα έκδοση δεν είναι ολόκληρη. Δεν άλλαξα τίποτα.", "The new version is not complete. I changed nothing.") + " " + (load.stdout + load.stderr).strip()[-300:])
            return 1
        old = PLACE.with_name(".claudedive-old")
        shutil.rmtree(old, ignore_errors=True)
        if PLACE.exists():
            shutil.move(PLACE, old)  # copies where a rename is not possible
        try:
            new.rename(PLACE)
            written()
        except BaseException:  # the old version comes back, whatever it was
            if old.exists():
                shutil.rmtree(PLACE, ignore_errors=True)
                shutil.move(old, PLACE)
            raise
        shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(new, ignore_errors=True)
    print("\n  ✓ " + say("Έτοιμο. Άνοιξέ το από το εικονίδιο ClaudeDive, ή γράψε: claudedive", "Done. Open it from the ClaudeDive icon, or type: claudedive"))
    if str(WORD.parent) not in os.environ.get("PATH", "").split(":"):
        print("    " + say("Αν το τερματικό δεν το βρίσκει, γράψε: ", "If the terminal does not find it, type: ") + str(WORD))
    return 0


def icon() -> None:
    art = PLACE / "app" / "icons"
    if MAC:
        c = MACAPP / "Contents"
        (c / "MacOS").mkdir(parents=True, exist_ok=True)
        (c / "Resources").mkdir(exist_ok=True)
        shutil.copyfile(art / "claudedive.icns", c / "Resources" / "claudedive.icns")
        (c / "Info.plist").write_bytes(plistlib.dumps({"CFBundleName": "ClaudeDive", "CFBundleIdentifier": "io.github.mylo-2001.claudedive", "CFBundleExecutable": "ClaudeDive", "CFBundleIconFile": "claudedive", "CFBundlePackageType": "APPL",
                                                       "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION, "LSMinimumSystemVersion": "14.0", "NSHighResolutionCapable": True,
                                                       "NSMicrophoneUsageDescription": say("Ακούω μία πρόταση όταν πατάς το κουμπί. Η φωνή σου δεν φεύγει από τον υπολογιστή.", "I listen to one sentence when you press the button. Your voice does not leave the computer.")}))
        put(c / "MacOS" / "ClaudeDive", f"#!/bin/sh\n{MARK}\nexec {shlex.quote(str(WORD))}\n", 0o755)
        return
    for n in (48, 128, 256, 512):
        to = ICONS / f"{n}x{n}" / "apps" / "claudedive.png"
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(art / f"linux-{n}.png", to)
    path = str(WORD).replace("\\", "\\\\\\\\").replace('"', '\\\\"').replace("`", "\\\\`").replace("$", "\\\\$").replace("%", "%%")
    put(ENTRY, f"""[Desktop Entry]
{MARK}
Type=Application
Name=ClaudeDive
Comment={say("Πες τι θέλεις να γίνει", "Say what you want done")}
Exec="{path}"
Icon=claudedive
Terminal=false
Categories=Utility;
StartupWMClass=claudedive
""")
    if x := shutil.which("update-desktop-database"):
        subprocess.run([x, str(ENTRY.parent)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def remove() -> int:
    there = [x for x in (PLACE, WORD, MACAPP if MAC else ENTRY) if x.exists()]
    if not there:
        print("  " + say("Δεν είναι εγκατεστημένο.", "It is not installed."))
        return 0
    print("\n  " + say("Θα σβήσω: ", "I will delete: ") + ", ".join(map(str, there)))
    if DATA.exists():
        print("  " + say("Οι δουλειές σου μένουν εδώ: ", "Your jobs stay here: ") + str(DATA))
    if not yes(say("Να το αφαιρέσω;", "Take it out?")):
        return 0
    if ours(WORD):
        WORD.unlink()
    if MAC and ours(MACAPP / "Contents" / "MacOS" / "ClaudeDive"):
        shutil.rmtree(MACAPP)
    if not MAC and ours(ENTRY):
        ENTRY.unlink()
        for n in (48, 128, 256, 512):
            (ICONS / f"{n}x{n}" / "apps" / "claudedive.png").unlink(missing_ok=True)
    shutil.rmtree(DATA / "speech", ignore_errors=True)  # the model can be fetched again; the jobs stay
    if (PLACE / "app" / "scripts" / "unix_setup.py").is_file():
        shutil.rmtree(PLACE)
    print("  ✓ " + say("Αφαιρέθηκε.", "It is gone."))
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        raise SystemExit('This part is for Linux and Mac. On Windows: "Install ClaudeDive.cmd".')
    if os.geteuid() == 0:
        raise SystemExit(say("Τρέξε το χωρίς sudo: μπαίνει μόνο στον δικό σου φάκελο.", "Run it without sudo: it goes only into your own folder."))
    for x in sys.argv[1:]:
        if (n := x.lower().lstrip("-")) in parts.NAMES and parts.NAMES[n] != parts.HERE:
            raise SystemExit(say(f"Αυτός ο υπολογιστής έχει {parts.HERE}, όχι {n}. Γράψε το χωρίς επιλογή και το βρίσκω μόνος μου.", f"This computer runs {parts.HERE}, not {n}. Leave the choice out and I find it myself."))
        if x.startswith("-") and n not in parts.NAMES and x != "--yes":
            raise SystemExit("install.sh [-linux | -mac] [check | remove]")
    what = next((x for x in sys.argv[1:] if not x.startswith("-") and x.lower() not in parts.NAMES), "install")
    raise SystemExit({"check": lambda: report() and 0, "remove": remove, "uninstall": remove}.get(what, install)())
