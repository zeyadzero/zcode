#!/usr/bin/env python3
"""ar_num() returns a string, so nothing may do arithmetic on it (row 86).

Row 86: the runbook step counter crashed with AttributeError after the numbers
were switched to ar_num() - the code added 1 to what ar_num() returned. The
same trap exists anywhere a count goes through ar_num(): it is a str in Arabic
mode, so `ar_num(...) + 1` fails only when someone runs the Arabic interface.

This test finds every ar_num() call in the source and fails if one of them sits
inside an arithmetic expression. It first proves the detector works by running
it on a snippet that has the bug.

exit 0 = no ar_num() result is used in arithmetic, 1 = one is.
"""
import ast
import sys

SRC = "/usr/lib/zterminal/zterminal.py"


def arith_on_ar_num(tree):
    """Line numbers where an ar_num(...) call is an operand of a BinOp."""
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.BinOp):
            continue
        # "text" + ar_num(...) and "%s" % ar_num(...) are formatting, not
        # arithmetic; + with a number, and -, *, /, ** always are.
        if isinstance(node.op, ast.Add):
            other = node.right if _is_ar_num(node.left) else node.left
            if not (isinstance(other, ast.Constant)
                    and isinstance(other.value, (int, float))):
                continue
        elif isinstance(node.op, ast.Mod):
            continue
        for side in (node.left, node.right):
            if _is_ar_num(side):
                bad.append(node.lineno)
    return bad


def _is_ar_num(node):
    for sub in ast.walk(node):
        if (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name)
                and sub.func.id == "ar_num"):
            return True
    return False


fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


bad_src = "x = ar_num(app, n) + 1\ny = 2 * ar_num(app, k)\n"
check(bool(arith_on_ar_num(ast.parse(bad_src))),
      "the detector catches ar_num() in arithmetic (self-check)")

good_src = 'x = ar_num(app, "%d / %d" % (i, total))\n'
check(not arith_on_ar_num(ast.parse(good_src)),
      "the detector leaves a formatted string alone (self-check)")

text = open(SRC, encoding="utf-8").read()
tree = ast.parse(text)
calls = [n for n in ast.walk(tree)
         if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
         and n.func.id == "ar_num"]
bad = arith_on_ar_num(tree)
for ln in bad[:8]:
    print("  line %d: %s" % (ln, text.splitlines()[ln - 1].strip()[:120]),
          flush=True)
check(not bad, "no ar_num() result is used in arithmetic (%d of %d calls)"
      % (len(bad), len(calls)))

# 3) row 86 itself: the replay status line counts through ar_num
check('ar_num(self.app, _shown)' in text and '"خطوة %s / %s' in text,
      "the replay step counter goes through ar_num (row 86)")

print("ar_num_safety: 4 check(s), %d failed, exit %d"
      % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
