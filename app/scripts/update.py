"""New versions of ClaudeDive. Once a day it asks GitHub for the number of the last release and says so on a card; nothing is downloaded before a yes.
The new files are checked before they replace the old ones, the old ones are kept, and files that are not part of ClaudeDive stay where they are."""
from __future__ import annotations

import io
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import commands
import lang
import screen as s
from system import PACKAGES, VERSION

say = lang.say
REPO = "mylo-2001/ClaudeDive"
APP = Path(__file__).resolve().parent.parent


def linked() -> bool:
    """The folder is reached through a link: writing would change another place, perhaps the source code."""
    here = Path(sys.modules[__name__].__file__).absolute()
    return any(p.is_symlink() or p.is_junction() for p in (here, *here.parents))


def number(v: str) -> tuple[int, ...]:
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", v.strip())
    return tuple(map(int, m.groups())) if m else ()


def newest() -> tuple[str, str]:
    """(tag, notes) of a release that is newer than this one, or ('', '')."""
    got = commands.facts(f"https://api.github.com/repos/{REPO}/releases/latest")
    if not got:
        raise s.Stop(say("Δεν απάντησε το GitHub, δοκίμασε αργότερα", "GitHub did not answer, try later"))
    tag = str(got.get("tag_name") or "")
    if not number(tag) or number(tag) <= number(VERSION):
        return "", ""
    notes = [commands.clean(re.sub(r"[*`#>]|!?\[([^\]]*)\]\([^)]*\)", r"\1", x), 150) for x in str(got.get("body") or "").splitlines()]
    return tag, "\n".join([x for x in notes if x][:9])


def look(live) -> None:
    """Quietly, once a day; a version is mentioned again every three days, until it is here."""
    if live.keep.get("no_updates"):
        return
    try:
        tag, _ = newest()
    except s.Stop:
        return
    when = live.keep.get("update_told_at")
    if tag and (live.keep.get("update_told") != tag or time.time() - (when if isinstance(when, (int, float)) else 0) > 3 * 86400):
        live.keep["update_told"], live.keep["update_told_at"] = tag, time.time()
        live.save()
        live.answer(say(f"Βγήκε νέα έκδοση του ClaudeDive, η {tag.lstrip('v')}. Έχεις την {VERSION}.\nΓράψε /ενημέρωση για να δεις τι έχει.", f"There is a new version of ClaudeDive, {tag.lstrip('v')}. You have {VERSION}.\nWrite /update to see what is in it."), hold=20)


def do(live, text: str, turn: int) -> None:
    t = s.plain(text).strip()
    if t in ("off", "οχι", "κλειστα", "stop", "on", "ναι", "ανοιχτα"):
        live.keep["no_updates"] = t in ("off", "οχι", "κλειστα", "stop")
        live.save()
        return live.answer(say("Δεν θα κοιτάω μόνο μου για νέες εκδόσεις", "I will not look for new versions by myself") if live.keep["no_updates"] else say("Θα κοιτάω μία φορά τη μέρα για νέα έκδοση", "I will look for a new version once a day"))
    live.show(say("Κοιτάω για νέα έκδοση", "Looking for a new version"), "work")
    tag, notes = newest()
    if not tag:
        return live.answer(say(f"Έχεις την πιο νέα έκδοση, την {VERSION}", f"You have the newest version, {VERSION}"))
    if linked() or (APP.parent / ".git").exists():
        raise s.Stop(say("Αυτός ο φάκελος είναι σύνδεσμος ή αντίγραφο του κώδικα, ενημέρωσέ τον με το χέρι", "This folder is a link or a copy of the code, update it by hand"))
    if not live.sure("update", say(f"ClaudeDive {VERSION} → {tag.lstrip('v')}\n", f"ClaudeDive {VERSION} → {tag.lstrip('v')}\n") + notes + say(f"\nΑπό github.com/{REPO}. Η τωρινή έκδοση κρατιέται.", f"\nFrom github.com/{REPO}. The version you have is kept."), str(APP)):
        raise s.Stop(say("Εντάξει, έμεινε όπως ήταν", "All right, it stays as it was"))
    live.show(say("Κατεβάζω τη νέα έκδοση", "Downloading the new version"), "work")
    try:
        z = zipfile.ZipFile(io.BytesIO(commands.fetch(f"https://codeload.github.com/{REPO}/zip/refs/tags/{tag}", 150_000_000, lambda: turn == live.turn)))
    except (OSError, zipfile.BadZipFile):
        raise s.Stop(say("Δεν κατέβηκε, δοκίμασε ξανά", "Not downloaded, try again"))
    kept = put(z, tag, APP)
    live.answer(say(f"Μπήκε η {tag.lstrip('v')}. Σε λίγο ξανανοίγω μόνο μου.\nΗ παλιά έμεινε στο {kept}", f"{tag.lstrip('v')} is in. In a moment I open again by myself.\nThe old one was kept in {kept}"), hold=16)


def back(kept: Path, app: Path, new: Path) -> None:
    """File by file, so that one that is locked does not keep the others from coming back."""
    for f in (x for x in new.rglob("*") if x.is_file()):
        old, now = kept / f.relative_to(new), app / f.relative_to(new)
        try:
            if old.exists():
                if not now.exists() or now.read_bytes() != old.read_bytes():
                    now.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(old, now)
            else:
                now.unlink(missing_ok=True)
        except OSError:
            pass


def put(z: zipfile.ZipFile, tag: str, app: Path) -> Path:
    """Unpacks, checks and only then copies. Returns the folder with the version before."""
    new = s.STATE / f"new-{time.time_ns()}"
    try:
        for i in z.infolist():
            path = i.filename.partition("/")[2]
            if path.startswith("app/") and not i.is_dir() and commands.good(path) and (i.external_attr >> 16) & 0o170000 != 0o120000:
                f = new / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(z.read(i))
        it = (new / "app/scripts/system.py").read_text(encoding="utf-8") if (new / "app/scripts/system.py").exists() else ""
        value = lambda name: (re.search(rf'^{name} = "([^"]*)"', it, re.M) or ["", ""])[1]
        if number(value("VERSION")) != number(tag):
            raise s.Stop(say("Τα αρχεία δεν είναι της έκδοσης που λένε, δεν άλλαξα τίποτα", "The files are not of the version they claim, I changed nothing"))
        if value("PACKAGES") != PACKAGES:
            raise s.Stop(say(f"Αυτή η έκδοση θέλει και νέες βιβλιοθήκες. Κατέβασε το ZIP από github.com/{REPO}/releases και τρέξε το Install", f"This version needs new packages too. Download the ZIP from github.com/{REPO}/releases and run Install"))
        at = str(new / "app/scripts")
        run = lambda *x: subprocess.run([sys.executable, "-X", "utf8", *x], cwd=at, capture_output=True, encoding="utf-8", errors="replace", timeout=90, creationflags=0x08000000)
        try:  # it parses, and every part of it can be loaded here; loading starts nothing
            r = run(at + "/selfcheck.py")
            fine = not r.returncode and " 0 problems" in r.stdout
            fine = fine and "all loaded" in run("-c", "import sys, pathlib, importlib\nsys.path.insert(0, sys.argv[1])\nfor f in sorted(pathlib.Path(sys.argv[1]).glob('*.py')): importlib.import_module(f.stem)\nprint('all loaded')", at).stdout
        except (OSError, subprocess.TimeoutExpired):
            fine = False
        if not fine:
            raise s.Stop(say("Η νέα έκδοση δεν πέρασε τον έλεγχό της, δεν άλλαξα τίποτα", "The new version did not pass its check, I changed nothing"))
        kept = Path.home() / ".claude/skills-data" / f"claudedive-before-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copytree(app, kept, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            shutil.copytree(new / "app", app, dirs_exist_ok=True)
            __import__("parts").trim(app)  # only what Windows needs
        except Exception:  # noqa: BLE001 - whatever it was, the old version comes back
            back(kept, app, new / "app")
            raise s.Stop(say(f"Δεν μπόρεσα να γράψω τα αρχεία, γύρισα την παλιά έκδοση. Αντίγραφό της: {kept}", f"I could not write the files, the old version is back. A copy of it: {kept}"))
        return kept
    finally:
        shutil.rmtree(new, ignore_errors=True)
