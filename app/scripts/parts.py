"""Which files belong to one system only. The installers, the updater and the downloads leave the others out.

    python parts.py             says what this computer does not need
    python parts.py trim        takes it out of this copy (for a copy that came with "npx skills add")
Nothing is guessed: a file that is not named here stays."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

# These speak to Windows while they load, so they cannot even open elsewhere. Linux and Mac have their own in place of them.
WINDOWS = ("box", "button", "desk", "duck", "files", "follow", "laptop", "monitors", "panel", "pet", "screen", "sheet", "spot", "uia", "voice", "windows")
# These are the program for Linux and Mac. On Windows nothing asks for them.
UNIX = ("deck", "ear", "field", "finger", "gamer", "gear", "guard", "hands", "intel", "mate", "nearby", "pane", "portal", "scenes", "shown", "shows", "suite", "suite_uno", "talks", "unix", "unix_setup", "waves", "works")
ONLY = {"windows": [*(f"scripts/{m}.py" for m in WINDOWS), "scripts/player.ps1", "button.ico", "claudedive.ico"],
        "linux": ["scripts/backends/linux", *(f"icons/linux-{n}.png" for n in (48, 128, 256, 512))],
        "mac": ["scripts/backends/mac", "icons/claudedive.icns"],
        "unix": [*(f"scripts/{m}.py" for m in UNIX), "scripts/backends"]}
NAMES = {"windows": "windows", "win": "windows", "linux": "linux", "mac": "mac", "macos": "mac", "mac-os": "mac", "osx": "mac", "darwin": "mac"}
HERE = "windows" if os.name == "nt" else "mac" if sys.platform == "darwin" else "linux"


def spare(system: str) -> list[str]:
    """What this system does not need, as paths inside the folder app."""
    if system not in ("windows", "linux", "mac"):
        raise ValueError(system)
    return sorted(x for k, v in ONLY.items() if k != system and not (k == "unix" and system != "windows") for x in v)


def trim(app: Path, system: str = HERE) -> int:
    n, home = 0, app.resolve()
    for x in spare(system):
        p = app / x
        if p.parent.resolve() != home / Path(x).parent:  # a linked folder leads somewhere else
            continue
        if p.is_symlink() or p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
        else:
            continue
        n += 1
    return n


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    if sys.argv[1:] == ["trim"]:
        if (here.parent / ".git").exists():
            raise SystemExit("This is the source folder of the project: nothing is taken out here.")
        print(f"{HERE}: {trim(here)} files of other systems taken out")
    else:
        print("\n".join(x for x in spare(HERE) if (here / x).exists()))
