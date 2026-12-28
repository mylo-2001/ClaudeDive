"""Quick check after any change to these scripts, before a longer test.

python -X utf8 ~/.claude/skills/screen-copilot/scripts/selfcheck.py

- every module parses;
- no class defines the same method twice (the second silently replaces the first);
- no module-level function is defined twice;
- no dictionary has the same word twice (the second silently wins).
It does not start the program: after it passes, start the real program once, use one
feature, close it, and check that its process stayed alive until you closed it.
"""
import ast
import sys
from pathlib import Path


def dupes(body):
    seen, out = {}, []
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in seen:
                out.append((node.name, seen[node.name], node.lineno))
            else:
                seen[node.name] = node.lineno
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    here = Path(__file__).resolve().parent
    files = sorted(here.glob("*.py"))
    bad = 0
    for f in files:
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        except SyntaxError as e:
            print(f"{f.name}:{e.lineno}: does not parse: {e.msg}")
            bad += 1
            continue
        for name, first, again in dupes(tree.body):
            print(f"{f.name}:{again}: function {name} defined again (first at line {first})")
            bad += 1
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
                for k in {k for k in keys if keys.count(k) > 1}:
                    print(f"{f.name}:{node.lineno}: {k!r} is twice in one dictionary")
                    bad += 1
            if isinstance(node, ast.ClassDef):
                for name, first, again in dupes(node.body):
                    print(f"{f.name}:{again}: {node.name}.{name} defined again (first at line {first})")
                    bad += 1
    print(f"{len(files)} modules checked, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
