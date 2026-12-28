"""Quick check after any change to these scripts, before a longer test.

python -X utf8 ~/.claude/skills/screen-copilot/scripts/selfcheck.py

- every module parses;
- no class defines the same method twice (the second silently replaces the first);
- no module-level function is defined twice;
- no dictionary has the same word twice (the second silently wins);
- no name is used that exists nowhere (it would fail only when that line runs).
It does not start the program: after it passes, start the real program once, use one
feature, close it, and check that its process stayed alive until you closed it.
"""
import ast
import builtins
import symtable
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


def missing(text, name):
    """Names that a module uses and nobody gives a value: they fail only when that line runs."""
    top = symtable.symtable(text, name, "exec")
    have = set(dir(builtins)) | {"__file__", "__name__", "__conditional_annotations__"}
    have |= {x.get_name() for x in top.get_symbols() if x.is_assigned() or x.is_imported() or x.is_namespace()}
    tables = [top]
    for t in tables:
        tables += t.get_children()
        have |= {x.get_name() for x in t.get_symbols() if x.is_declared_global() and x.is_assigned()}
    return sorted({(t.get_lineno(), t.get_name(), x.get_name()) for t in tables for x in t.get_symbols()
                   if x.is_referenced() and (x.is_global() or t is top) and x.get_name() not in have})


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    here = Path(__file__).resolve().parent
    files = sorted(here.glob("*.py"))
    bad = 0
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
            tree = ast.parse(text, filename=str(f))
        except SyntaxError as e:
            print(f"{f.name}:{e.lineno}: does not parse: {e.msg}")
            bad += 1
            continue
        for line, where, name in missing(text, str(f)):
            print(f"{f.name}:{line}: {where} uses {name}, which does not exist")
            bad += 1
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
