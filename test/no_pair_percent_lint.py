"""A translated pair must be filled in BEFORE it is picked, never after.

`T()` picks one side of an "EN | AR" pair. If each side carries its own `%s`, the
picked side still has that one `%s`, so `T(pair) % (a, b)` raises "not all
arguments converted" — and worse, `T(pair) % a` silently formats the wrong half.

The rule: the count of `%s` on the side that will be picked has to equal the number
of values handed to `%`. Since either side may be picked, the safe form is the one
the code uses everywhere else: substitute inside T, `T(pair % (a, b))`.

This lint reads the AST of every file under src/ and reports the broken shape.
It was written after the same defect was fixed by hand three times in one day
(debugpanel, busy, toolinstaller) — main 10 Dec 13:06: a rule that keeps coming
back by hand needs a guard, not another fix.
"""
import ast
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "src")


def pair_sides(text):
    if " | " not in text:
        return None
    return text.split(" | ")


def count_fmt(s):
    return s.count("%s") + s.count("%d") + s.count("%r") + s.count("%x")


def arg_count(node):
    if isinstance(node, ast.Tuple):
        return len(node.elts)
    return 1


def scan(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, UnicodeDecodeError, OSError):
        return []
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.Mod):
            continue
        call = node.left
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == "T" and call.args):
            continue
        arg0 = call.args[0]
        if not isinstance(arg0, ast.Constant) or not isinstance(arg0.value, str):
            continue
        sides = pair_sides(arg0.value)
        if not sides:
            continue
        n_args = arg_count(node.right)
        for side in sides:
            n = count_fmt(side)
            if n != n_args:
                out.append((node.lineno, arg0.value.strip()[:70], n, n_args))
                break
    return out


def main():
    bad = []
    for dirpath, _dirs, files in os.walk(SRC):
        for f in files:
            if f.endswith(".py"):
                p = os.path.join(dirpath, f)
                for ln, text, n, n_args in scan(p):
                    bad.append("%s:%d  %r has %d placeholder(s) per side but %d value(s)"
                               % (os.path.relpath(p, ROOT), ln, text, n, n_args))
    if bad:
        print("pair_percent_lint: FAIL %d" % len(bad))
        for b in bad:
            print("  " + b)
        print("  fix: substitute inside the pair -- T(pair % (a, b)) -- never T(pair) % (a, b)")
        return 1
    print("pair_percent_lint: OK (0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
