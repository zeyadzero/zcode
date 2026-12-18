#!/usr/bin/env python3
"""Row 205, second half: a value that lives in one half only disappears in the other language.

The trap row 205 counts is T() at build time. This is the same trap one step later: the code
formats BEFORE T() picks, so the Arabic half has nowhere to put the value.

    T("خطأ | error: %s" % ex)          Arabic -> "خطأ"          (the reason is gone)
    T("خطأ | error: %s" % ex)          English -> "error: <reason>"
    fill("خطأ: %s | error: %s", ex)    Arabic -> "خطأ: <reason>"  and English keeps it too

fill() picks the language first and puts the value in after, through q() (an LRE/PDF island),
so the value survives in both languages and keeps its own order inside the Arabic sentence.

    xvfb-run -a python3 test/audit_205_value_after_pick.py
    ZC_MUTATE_205=1 xvfb-run -a python3 test/audit_205_value_after_pick.py   # must go red

The mutation evaluates the pre-fix form (format, then pick) as if the source still used it.
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                      # noqa: E402
from PyQt5.QtGui import QTextLayout, QFont                     # noqa: E402

app = QApplication([])

from zcode import i18n                                         # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_205", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


_alive = []


def x_of(text, idx):
    l = QTextLayout(text, QFont("DejaVu Sans", 11))
    l.beginLayout()
    line = l.createLine()
    line.setLineWidth(3000)
    l.endLayout()
    _alive.append(l)
    return line.cursorToX(idx)[0]


EX = FileNotFoundError(2, "No such file or directory", "/home/zeyad/envtest/.env")
REASON = str(EX)

# 1. the defect, reproduced: format first, then pick - the Arabic half loses the reason
i18n._CURRENT = "ar"
old_ar = i18n.T("خطأ | error: %s" % EX) if not MUT else i18n.pick("خطأ | error: %s" % EX, "ar")
i18n._CURRENT = "en"
old_en = i18n.T("خطأ | error: %s" % EX) if not MUT else i18n.pick("خطأ | error: %s" % EX, "en")
ck(REASON not in old_ar and REASON in old_en,
   "1 the old form drops the reason in Arabic and keeps it in English",
   "ar=%r en=%r" % (old_ar[:40], old_en[:40]))

# 2. the fixed form keeps it in both languages
def _site_text(ex):
    """What the .env manager builds for this exception - the old form under the mutation."""
    return i18n.T("خطأ | error: %s" % ex) if MUT else i18n.fill("خطأ: %s | error: %s", ex)


i18n._CURRENT = "ar"
new_ar = _site_text(EX)
i18n._CURRENT = "en"
new_en = _site_text(EX)
ck(REASON in new_ar and REASON in new_en,
   "2 fill() keeps the reason in both languages",
   "ar has it=%s en has it=%s" % (REASON in new_ar, REASON in new_en))

# 3. the Arabic sentence still reads Arabic, and the path inside it keeps its own order
ck(bool(AR.search(new_ar)), "3a the Arabic message is still Arabic", new_ar[:30].encode("unicode_escape").decode())
p = "/home/zeyad/envtest/.env"
if p not in new_ar:
    ck(False, "3b the path inside the Arabic message runs left to right",
       "the Arabic message has no path at all: %r" % new_ar[:40])
else:
    k = new_ar.index(p)
    s_x, h_x = x_of(new_ar, k), x_of(new_ar, k + 1)
    ck(s_x < h_x, "3b the path inside the Arabic message runs left to right",
       "slash=%d h=%d" % (s_x, h_x))
w = new_ar.index("خطأ")
ck(x_of(new_ar, w) > x_of(new_ar, w + 2),
   "3c the Arabic word itself is drawn right to left",
   "first=%d third=%d" % (x_of(new_ar, w), x_of(new_ar, w + 2)))

# 4. the source: no site left that formats before it picks
def halves(lit):
    if " | " not in lit:
        return None
    parts = lit.split(" | ")
    ar = [x for x in parts if AR.search(x)]
    en = [x for x in parts if not AR.search(x)]
    if not ar or not en:
        return None
    return " ".join(ar), " ".join(en)


def bad_sites(path):
    out = []
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod)
                and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)):
            continue
        h = halves(node.left.value)
        if not h:
            continue
        ar, en = h
        if "%s" in en and "%s" not in ar:
            out.append(node.lineno)
    return out


env_path = os.path.join(ROOT, "src", "zcode", "envmanager.py")
left = bad_sites(env_path)
ck(not left, "4 the .env manager has no format-before-pick site left",
   "lines %s" % (left,) if left else "")

# 5. the whole tree, counted: this is the candidate list, not a defect list. The ceiling is
#    the number today; it may go down, never up, or the test goes red.
CEILING = 70
total = []
SRC = os.path.join(ROOT, "src", "zcode")
for name in sorted(os.listdir(SRC)):
    if name.endswith(".py"):
        for ln in bad_sites(os.path.join(SRC, name)):
            total.append("%s:%d" % (name, ln))
print("candidate sites where the value lives in the English half only: %d" % len(total))
ck(len(total) <= CEILING, "5 the candidate count does not grow", "%d <= %d" % (len(total), CEILING))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
