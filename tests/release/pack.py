"""The downloads of a release: one ZIP for each system, with only what that system needs.
python tests/release/pack.py <folder>"""
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "app" / "scripts"))
sys.dont_write_bytecode = True
import parts  # noqa: E402
import system as about  # noqa: E402

ROOT = {"windows": ["Install ClaudeDive.cmd", "Remove ClaudeDive.cmd", "Doctor ClaudeDive.cmd", "install.ps1"], "linux": ["install.sh"], "mac": ["install.sh"]}
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
known = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
for s in ("windows", "linux", "mac"):
    away = [f"app/{x}" for x in parts.spare(s)]
    keep = [f for f in known if f.startswith("app/") and not any(f == a or f.startswith(a + "/") for a in away)]
    keep += [f for f in known if f.startswith("guide/") or f in ("LICENSE", "README.md", "README.el.md", "CLAUDE.md", "PORTING.md", "setup-check.py", "server/server.py", *ROOT[s])]
    to = out / f"ClaudeDive-{about.VERSION}-{s}.zip"
    with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(keep):
            i = zipfile.ZipInfo(f"ClaudeDive-{about.VERSION}/{f}", (2026, 1, 1, 0, 0, 0))
            i.create_system, i.compress_type = 3, zipfile.ZIP_DEFLATED
            i.external_attr = (0o100755 if f.endswith(".sh") else 0o100644) << 16
            z.writestr(i, (root / f).read_bytes())
    print(to.name, len(keep), "files", round(to.stat().st_size / 1e6, 2), "MB")
