#!/usr/bin/env python3
"""A test that asserts on UI text must take that text from the app, not keep a copy of it.

Six of the seven rows the audit called unrepeatable failed for one reason: the app's wording
moved and the test still compared against a copy of the old wording (smoke_352, smoke_3932,
smoke_3941, smoke_4035, smoke_4036, test_rows_59_tab_labels). A copied string turns every
wording fix into a red test, and it hides the real ones.

The rule: compare against T("..."), against the app's own constant, or against a value read
from the widget you just built. This lint finds the copies mechanically - a string literal in
a test that also exists in src/zcode is, by definition, a copy - and prints them so they can
be converted or declared.

usage: python3 test/lint_copied_ui_text.py [--list]
  exit 0 = no copies, 1 = copies found (each one printed with file:line)
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")
TESTS = os.path.join(ROOT, "test")
# declared copies: a test may keep a string only with a reason, and the reason lives here
ALLOW = {
    # ("test_file.py", "the literal"): "why the copy is right",
}


def literals(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            v = node.value.strip()
            if len(v) >= 8 and ("\u0600" <= v[0] <= "\u06ff" or " " in v):
                out.append((node.lineno, v))
    return out


def main():
    src_strings = {}
    for fn in sorted(os.listdir(SRC)):
        if fn.endswith(".py"):
            for _ln, v in literals(os.path.join(SRC, fn)):
                src_strings.setdefault(v, "src/zcode/" + fn)
    found = []
    scanned = 0
    for fn in sorted(os.listdir(TESTS)):
        if not fn.endswith(".py") or fn.startswith("lint_"):
            continue
        scanned += 1
        for ln, v in literals(os.path.join(TESTS, fn)):
            if v in src_strings and (fn, v) not in ALLOW:
                found.append((fn, ln, v, src_strings[v]))
    for fn, ln, v, where in found:
        print("COPY test/%s:%d  %r  (also in %s)" % (fn, ln, v[:70], where))
    print("scanned %d test files, %d copied UI strings" % (scanned, len(found)))
    print("OK: no copied UI text" if not found else "FAIL: %d copies - take the text from the app" % len(found))
    return 0 if not found else 1


if __name__ == "__main__":
    sys.exit(main())
