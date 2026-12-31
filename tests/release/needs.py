"""Does a file of the download ask for a file which the download of that system leaves out? Reads every import, also those inside functions.
python tests/release/needs.py      (0 when nothing new is missing)"""
import ast
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
sys.path.insert(0, str(APP / "scripts"))
sys.dont_write_bytecode = True
import parts  # noqa: E402

ALL = {f.stem for f in (APP / "scripts").glob("*.py")}


OWN = {("stage.py", "scenes")}  # asked for only outside Windows, on the line itself

# Linux and Mac: parts that run on Windows only, or get "button" from waves.py. Look at a new one in the program before it is added here.
LOOKED = {(f"{a}.py", m) for x in """booth:desk,uia brain:desk,monitors,windows capture:desk center:button,panel chain:desk,voice commands:pet,voice cuts:voice direct:uia dive:monitors fx:follow keys:sheet
limits:button maker:monitors meeting:voice petmenu:monitors phone:sheet picked:uia player:button playlist:desk,spot,uia point:uia pointer:uia porthole:button post:uia
recipes:desk screen:desk,uia stage:monitors system:monitors tabs:uia teach:uia tvcode:button,sheet watch:spot""".split() for a, b in [x.split(":")] for m in b.split(",")}


def stand_ins() -> set[str]:
    """Linux and Mac put modules of their own in place of these (deck.install and unix.ready)."""
    return {n for f in parts.UNIX for n in re.findall(r'\bmodule\(\s*"(\w+)"', (APP / "scripts" / f"{f}.py").read_text(encoding="utf-8"))}


def wanted(f: Path):
    for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            yield from ((a.name.split(".")[0], n.lineno) for a in n.names)
        elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
            yield n.module.split(".")[0], n.lineno
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "__import__" and n.args and isinstance(n.args[0], ast.Constant):
            yield str(n.args[0].value).split(".")[0], n.lineno


def missing(system: str) -> list[str]:
    out = {Path(x).stem for x in parts.spare(system) if x.endswith(".py")} - (set() if system == "windows" else stand_ins())
    return sorted(f"{f.name}:{line} {m}" for f in (APP / "scripts").glob("*.py") if f.stem not in out for m, line in wanted(f) if m in ALL and m in out and (f.name, m) not in OWN and (system == "windows" or (f.name, m) not in LOOKED))


if __name__ == "__main__":
    bad = 0
    for system in [x for x in sys.argv[1:] if x in ("windows", "linux", "mac")] or ("windows", "linux", "mac"):
        found = missing(system)
        bad += len(found)
        print(f"{system}:", ", ".join(found) or "nothing is missing")
    print("wrong:", bad)
    sys.exit(bool(bad))
