"""Quick check after any change to these scripts, before a longer test.

python -X utf8 ~/.claude/skills/screen-copilot/scripts/selfcheck.py

- every module parses;
- no class defines the same method twice (the second silently replaces the first);
- no module-level function is defined twice;
- no dictionary has the same word twice (the second silently wins);
- no name is used that exists nowhere (it would fail only when that line runs);
- no method is hidden by a value of the same name;
- nothing is asked of another module that this module does not have (its file may have been replaced by one with the same name).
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


def hidden(c):
    """A method and a value with one name: whoever calls the method gets the value."""
    does = {x.name: x.lineno for x in c.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and not x.decorator_list}
    out = [(a.id, x.lineno) for x in c.body if isinstance(x, (ast.Assign, ast.AnnAssign)) for t in (x.targets if isinstance(x, ast.Assign) else [x.target]) for a in ast.walk(t)
           if isinstance(a, ast.Name) and a.id in does]
    return out + [(a.attr, a.lineno) for a in ast.walk(c) if isinstance(a, ast.Attribute) and isinstance(a.ctx, ast.Store) and getattr(a.value, "id", "") == "self" and a.attr in does]


def given(tree):
    """All names that a module can be asked for; generous, so that it never complains about a good one."""
    out = {"__file__", "__name__", "__dict__", "__doc__"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store):
            out.add(n.attr)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return out


def asked(tree, have):
    """(line, module, name) for each name that is asked of one of our own modules and is not there. A name in quotes after hasattr or getattr is asked with care."""
    short, own, careful = {}, set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            short.update({a.asname or a.name: a.name for a in n.names if a.name in have})
        elif isinstance(n, ast.arg):
            own.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            own.add(n.id)
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("hasattr", "getattr") and len(n.args) > 1 and isinstance(n.args[1], ast.Constant):
            careful.add(n.args[1].value)
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module in have:
            yield from ((n.lineno, n.module, a.name) for a in n.names if a.name != "*" and a.name not in have[n.module])
        if not isinstance(n, ast.Attribute) or n.attr in careful:
            continue
        v, m = n.value, None
        if isinstance(v, ast.Name) and v.id not in own:
            m = short.get(v.id)
        elif isinstance(v, ast.Call) and getattr(v.func, "id", "") == "__import__" and v.args and isinstance(v.args[0], ast.Constant):
            m = v.args[0].value
        if m in have and n.attr not in have[m] and (m, n.attr) not in ELSEWHERE:
            yield n.lineno, m, n.attr


ELSEWHERE = {("monitors", "scale")}  # deck.py gives Linux and Mac a monitors module with more in it


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    here = Path(__file__).resolve().parent
    files = sorted(here.glob("*.py"))
    bad, trees = 0, {}
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
            tree = ast.parse(text, filename=str(f))
        except SyntaxError as e:
            print(f"{f.name}:{e.lineno}: does not parse: {e.msg}")
            bad += 1
            continue
        trees[f] = tree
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
                for name, line in hidden(node):
                    print(f"{f.name}:{line}: {node.name}.{name} is a method, and here it gets a value")
                    bad += 1
                for name, first, again in dupes(node.body):
                    print(f"{f.name}:{again}: {node.name}.{name} defined again (first at line {first})")
                    bad += 1
    have = {f.stem: given(t) for f, t in trees.items()}
    for f, t in trees.items():
        for line, module, name in asked(t, have):
            print(f"{f.name}:{line}: asks {module}.{name}, which is not in {module}.py")
            bad += 1
    print(f"{len(files)} modules checked, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
