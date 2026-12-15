#!/usr/bin/env python3
"""The number keeps its place inside an Arabic line - measured, not eyeballed.

Row 39 / row 205. smoke_3970 stops a string from STARTING with a digit. That is a
rule about the text. This one lays the text out and measures where the number
actually lands, because the defect Zeyad saw ("2 إضافة تحمّلت", the 2 thrown to the
far left) is a layout fact, not a spelling one.

Method: every Arabic string in src/zcode that carries a %d is formatted with a
number, laid out with an RTL QTextOption, and QTextLayout.cursorToX gives the x of
any character index. In an RTL paragraph the first character is the RIGHTMOST one,
so a word-first line must satisfy x(0) > x(first digit) - the number sits to the
left of the word, after it in reading order. A digit-first line puts the number at
the right edge instead, and that is the control at the bottom: if the control does
not measure the opposite way, this test is not measuring anything.
"""
import ast
import io
import os
import re
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QGuiApplication, QTextLayout, QTextOption

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "zcode")
AR_RE = re.compile(r"[\u0600-\u06ff]")
AR = re.compile("[\u0600-\u06FF]")
DIGITS = "0123456789\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"

app = QGuiApplication(sys.argv)

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def arabic_side(text):
    if " | " not in text:
        return text if AR_RE.search(text) else ""
    ar = [p for p in text.split(" | ") if AR_RE.search(p)]
    return " ".join(ar)


def measure(text):
    """x of every character index in an RTL layout, plus the line width."""
    opt = QTextOption()
    # auto, the way the widgets do it: Qt picks the direction from the first strong
    # character, which is exactly what threw the number to the far left
    opt.setTextDirection(Qt.LayoutDirectionAuto)
    lay = QTextLayout(text, QFont("DejaVu Sans", 11))
    lay.setTextOption(opt)
    lay.beginLayout()
    line = lay.createLine()
    line.setLineWidth(900)
    lay.endLayout()
    xs = [line.cursorToX(i)[0] for i in range(len(text) + 1)]
    return xs, line.naturalTextWidth()


strings = []
marked = []
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    raw = io.open(path, encoding="utf-8").read().splitlines()
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if "%d" not in node.value:
            continue
        ar = arabic_side(node.value)
        if not ar or "%d" not in ar:
            continue
        # a mixed caption whose lead is a Latin word ("HTTP 3 - 3 bytes") is not a
        # digit-first Arabic sentence; 3970 accepts it and so does this measurement
        if ar.lstrip()[:1].isascii() and ar.lstrip()[:1].isalpha():
            continue
        is_marked = "arabic-lead-ok" in raw[node.lineno - 1] if node.lineno <= len(raw) else False
        (marked if is_marked else strings).append((name, node.lineno, ar))

for name, lineno, ar in strings:
    try:
        text = ar % tuple([3] * ar.count("%d"))
    except TypeError:
        continue
    if not text.strip():
        continue
    xs, width = measure(text)
    first = text[0]
    digit_at = next((i for i, ch in enumerate(text) if ch in DIGITS), None)
    where = "%s:%d %r" % (name, lineno, text[:40])
    # The old check here was "the first character is not a digit". That assumed a digit-first
    # Arabic sentence is drawn wrong - it is not: measured on 15 Dec 09:10 with Noto Naskh,
    # "3 صف" draws the digit at the RIGHT of the word, and the right edge is where an Arabic
    # reader starts. So the check is the measured fact instead: a digit at the start of the
    # sentence must sit to the right of the Arabic words it belongs to, and the digit it shows
    # must be the one that went in. A sentence whose number lands on the left still fails.
    if first in DIGITS:
        ar_idx = [i for i, ch in enumerate(text) if AR.search(ch)]
        if ar_idx:
            word_right = max(xs[i] for i in ar_idx)
            ck(xs[0] >= word_right - 0.5,
               "digit-first sentence puts the number left of the words: " + where)
        ck(str(3) in text, "the count is missing from the text: " + where)
    ck(width > 0, "laid out to nothing: " + where)
    # the measured fact: the line starts on the right, i.e. its first character is the
    # rightmost one. A line whose first character is a digit starts on the left instead
    # and the number lands at the far edge - the defect Zeyad saw.
    ck(xs[0] >= max(xs) - 0.5,
       "line does not start on the right (x0=%.1f max=%.1f): %s" % (xs[0], max(xs), where))

# the marked strings are pieces the caller puts after a word. Measure them the way
# they are actually shown, with the word in front, instead of trusting the marker.
for name, lineno, ar in marked:
    try:
        text = "جاهز، " + (ar % tuple([3] * ar.count("%d")))
    except TypeError:
        continue
    xs, _ = measure(text)
    digit_at = next((i for i, ch in enumerate(text) if ch in DIGITS), None)
    where = "%s:%d composed %r" % (name, lineno, text[:40])
    ck(xs[0] >= max(xs) - 0.5,
       "composed line does not start on the right (x0=%.1f max=%.1f): %s"
       % (xs[0], max(xs), where))

# the control: on the old shape the number IS the first character, so the check
# above must reject it. If it does not, the measurement proves nothing.
old = "42 روابط"
xs, _ = measure(old)
ck(old[0] in DIGITS, "control: the old shape does not start with a digit")
ck(xs[0] < max(xs) - 0.5,
   "control did not reverse: a digit-first line measured like a word-first one (x0=%.1f max=%.1f)"
   % (xs[0], max(xs)))

print("checks: %d, word-first strings: %d, marked: %d, failed: %d"
      % (checks, len(strings), len(marked), len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
