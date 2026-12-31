"""What this computer is and which parts of ClaudeDive can work on it. Reads only; nothing is changed, opened or sent.
  python system.py          the report, also at the end of the installation
On a Mac or on Linux it says that ClaudeDive needs Windows."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import threading

ASK = r"""
$ErrorActionPreference='SilentlyContinue'; [Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
$c=Get-CimInstance Win32_ComputerSystem
$d=@(Get-PnpDevice -PresentOnly -Class Camera,Image,AudioEndpoint | Where-Object Status -eq 'OK')
$o=@('Word','Excel','PowerPoint' | Where-Object { Test-Path "Registry::HKEY_CLASSES_ROOT\$_.Application\CLSID" })
@{ maker=[string]$c.Manufacturer; model=[string]$c.Model; laptop=($c.PCSystemType -eq 2); build=[Environment]::OSVersion.Version.Build
   arm=((Get-CimInstance Win32_Processor | Select-Object -First 1).Architecture -eq 12)
   camera=[bool]@($d | Where-Object { $_.Class -ne 'AudioEndpoint' }).Count
   mic=[bool]@($d | Where-Object { $_.InstanceId -like '*{0.0.1.*' }).Count; office=$o } | ConvertTo-Json -Compress
"""
found: dict = {}
lock = threading.Lock()

VERSION = "1.9.0"  # the same as the release on GitHub
PACKAGES = "numpy==2.4.3 pillow==12.3.0 opencv-python-headless==5.0.0.93 pywin32==312"  # the same as in install.ps1


def other() -> str:
    """The name of a system that is not Windows, or ''."""
    return "" if sys.platform == "win32" else {"darwin": "macOS", "linux": "Linux"}.get(sys.platform, platform.system() or sys.platform)


def sorry(name: str) -> str:
    return (f"Αυτός ο υπολογιστής έχει {name}, και αυτό το αρχείο είναι για Windows. Δεν εγκαταστάθηκε τίποτα. Εδώ τρέξε: sh install.sh\n"
            f"This computer runs {name}, and this file is for Windows. Nothing was installed. Here run: sh install.sh")


def works(try_it) -> bool:
    try:
        try_it()
        return True
    except Exception:  # whatever the reason, this computer does not have it
        return False


def facts(again: bool = False) -> dict:
    """Read once, about two seconds. {} when Windows did not answer."""
    with lock:
        if found and not again:
            return found
        import devices
        import laptop
        import monitors
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ASK], capture_output=True, encoding="utf-8", timeout=25, creationflags=0x08000000)
            got = json.loads(r.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return {}
        got["office"] = got["office"] if isinstance(got["office"], list) else [got["office"]] if got["office"] else []
        got.update(light=works(laptop.light), brightness=works(laptop.brightness), screens=len(monitors.areas()), claude=bool(shutil.which("claude")),
                   speech=bool(shutil.which("ffmpeg")) and all(os.path.isfile(os.path.expanduser(f"~/.claude/skills-data/whisper/{n}.bin")) for n in ("small", "turbo", "vad")))
        ear, eye = (devices.microphone(), devices.cameras()) if shutil.which("ffmpeg") else (None, [])
        got.update(ear=ear[0] if ear else "", eye=eye[0][1] if eye else "")
        found.clear()
        found.update(got)
        return found


def missing(f: dict) -> list[str]:
    """For Claude, in English: what it must not try here."""
    if not f:
        return []
    return [n for n in ("Word", "Excel", "PowerPoint") if n not in f["office"]] + [
        name for key, name in (("camera", "a camera"), ("mic", "a microphone"), ("light", "a keyboard light that can be changed"), ("brightness", "a screen brightness that can be changed")) if not f[key]]


def tell() -> str:
    """One line for Claude, '' while it was not read yet: a request never waits for it."""
    no = missing(found)
    return f"This computer does not have: {', '.join(no)}. Do not use these; say so when they are needed.\n" if no else ""


def report(f: dict) -> str:
    import lang
    say = lang.say
    if not f:
        return say("Δεν μπόρεσα να διαβάσω τον υπολογιστή", "I could not read this computer")
    win = "Windows 11" if f["build"] >= 22000 else "Windows 10"
    yes, no = [say("παράθυρα, κλικ, γράψιμο", "windows, clicks, typing")], []
    here = lambda word, name: f"{word} ({name})" if name else word
    for ok, a, why in (
            (f["claude"], "Claude Code", say("δεν είναι εγκατεστημένο, και χωρίς αυτό δεν σκέφτεται", "is not installed, and it cannot think without it")),
            (f["mic"] and f["speech"], here(say("ομιλία", "speech"), f["ear"]), say("δεν βρήκα μικρόφωνο", "no microphone found") if not f["mic"] else say("λείπουν τα αρχεία ομιλίας", "the speech files are missing")),
            (f["camera"], here(say("κάμερα", "camera"), f["eye"]), say("δεν βρήκα κάμερα", "none found")),
            *((n in f["office"], n, say("δεν είναι εγκατεστημένο", "is not installed")) for n in ("Word", "Excel", "PowerPoint")),
            (f["brightness"], say("φωτεινότητα οθόνης", "screen brightness"), say("αυτή η οθόνη δεν το δίνει", "this screen does not offer it")),
            (f["light"], say("φως πληκτρολογίου", "keyboard light"), say("μόνο σε μερικά laptop Lenovo", "only on some Lenovo laptops"))):
        (yes if ok else no).append(a if ok else f"{a}: {why}")
    name = " ".join(x for x in (f["maker"].title(), f["model"]) if x and "to be filled" not in x.lower() and x.lower() != "system manufacturer")
    out = [f"{name or say('Υπολογιστής', 'Computer')}, {'laptop' if f['laptop'] else say('σταθερός', 'desktop')}, {win}, " + (say("1 οθόνη", "1 screen") if f["screens"] == 1 else f"{f['screens']} " + say("οθόνες", "screens")),
           say("Δουλεύουν: ", "Works: ") + ", ".join(yes)]
    if no:
        out.append(say("Δεν υπάρχουν εδώ:", "Not here:") + "".join(f"\n- {x}" for x in no))
    out.append(say("Γλώσσα: ", "Language: ") + lang.own() + say(". Αλλάζει με «speak English».", ". Change it with “speak French”."))
    if win == "Windows 10" or f["arm"]:
        out.append(say("Σε " + ("επεξεργαστή ARM" if f["arm"] else "Windows 10") + " δεν έχει δοκιμαστεί.", "It was not tested on " + ("ARM processors." if f["arm"] else "Windows 10.")))
    return "\n".join(out)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if other():
        sys.exit(sorry(other()))
    print(report(facts()))
