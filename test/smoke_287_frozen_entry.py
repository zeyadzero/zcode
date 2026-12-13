"""Row 287: the file the Windows build freezes must run as a top-level script.

PyInstaller runs the entry file as `__main__`, not as part of a package, so a
relative import in it raises "attempted relative import with no known parent
package" and the window never opens. Linux never saw this: its launcher runs
`python3 -m zcode.main`, where relative imports are fine. That difference is why
the exe built, shipped, and crashed on the first launch on a Windows runner.

The red for this test is the file as it was: one line, `from .i18n import T`, on
line 2, before the sys.path insert and duplicated by the absolute import below.
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(ROOT, "src", "zcode", "main.py")
SPEC = os.path.join(ROOT, "packaging", "windows", "zcode.spec")
LAUNCH = os.path.join(ROOT, "build_deb.sh")

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


src = open(ENTRY, encoding="utf-8").read()
tree = ast.parse(src)

relative = [n.lineno for n in ast.walk(tree)
            if isinstance(n, ast.ImportFrom) and (n.level or 0) > 0]
check("the frozen entry file has no relative import", not relative,
      "line(s) %s" % relative)

first = tree.body[0]
check("the file starts with its docstring, not with an import",
      isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant)
      and isinstance(first.value.value, str), ast.dump(first)[:120])

spec = open(SPEC, encoding="utf-8").read()
check("the Windows spec freezes exactly this file",
      '"main.py"' in spec and "src" in spec, spec[:120])
check("and it is not frozen as a package module",
      "-m zcode.main" not in spec, "the spec must not rely on -m")

launch = open(LAUNCH, encoding="utf-8").read()
check("Linux still starts it as a package module, which is why it never crashed there",
      "python3 -m zcode.main" in launch, launch[-200:])

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
