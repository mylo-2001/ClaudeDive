"""Every place that asks for a yes must stop at a no. Reads the program and looks at what follows each question.
python tests/release/asks.py"""
import ast
import sys
from pathlib import Path

AT = Path(__file__).resolve().parents[2] / "app" / "scripts"
ASK = {"sure", "may", "regret"}
ENDS = (ast.Return, ast.Raise, ast.Continue, ast.Break)


def asks(n) -> bool:
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ASK


def signs(test, plus=True):
    """Each question in a condition, and whether the condition holds only with a yes (True), or also with a no (False)."""
    if asks(test):
        yield test, plus
    elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        yield from signs(test.operand, not plus)
    elif isinstance(test, ast.BoolOp):
        for v in test.values:
            yield from signs(v, plus)


def look(f: Path) -> tuple[int, list[str]]:
    tree, seen, bad = ast.parse(f.read_text(encoding="utf-8")), {}, []
    up = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    for n in ast.walk(tree):
        if isinstance(n, (ast.If, ast.While, ast.IfExp)):
            for q, plus in signs(n.test):
                seen[q] = True
                if plus or isinstance(n, ast.IfExp):
                    continue  # the work stands inside "if yes"
                if not isinstance(n.body[-1], ENDS):
                    bad.append(f"{f.name}:{q.lineno} goes on after a no")
                if isinstance(n.test, ast.BoolOp) and isinstance(n.test.op, ast.And) and not isinstance(n.test.values[-1], ast.UnaryOp):
                    bad.append(f"{f.name}:{q.lineno} asks first and then looks whether it matters")
    count = 0
    for n in ast.walk(tree):
        if asks(n):
            count += 1
            p = up[n]
            if n not in seen and isinstance(p, ast.Expr) and n.func.attr != "regret":  # regret() raises by itself on Windows
                bad.append(f"{f.name}:{n.lineno} the answer is thrown away")
    return count, bad


if __name__ == "__main__":
    total, wrong = 0, []
    for file in sorted(AT.rglob("*.py")):
        c, b = look(file)
        total, wrong = total + c, wrong + b
    print(f"{total} questions looked at")
    print("\n".join("WRONG " + x for x in wrong))
    if total < 50:
        wrong.append("too few")
        print("WRONG the check finds no questions any more")
    print("wrong:", len(wrong))
    sys.exit(bool(wrong))
