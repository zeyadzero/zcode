"""Row 360: the connection buttons must never be drawn narrower than their own text.

Measured, not assumed: every button's live width is compared with its sizeHint at
three panel widths, and at the narrow one the row must wrap onto a second line
instead of squeezing the labels ("connect" drew as "onnect" in the 21:14 frame).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QPushButton
from zcode.dbclient import DBPanel

app = QApplication(sys.argv)
checks, fails = [], []


def ck(name, ok, detail=""):
    checks.append(name)
    if not ok:
        fails.append("%s%s" % (name, (" — " + detail) if detail else ""))


for width in (330, 520, 900):
    p = DBPanel()
    p.resize(width, 800)
    p.show()
    app.processEvents()
    # found by label, not by a class the fix introduced: the same test has to run on the
    # code before the fix to prove it is red there (row 360 standard)
    want = ("add", "connect", "open .db", "new table", "✕")
    btns = [b for b in p.findChildren(QPushButton)
            if any(k in b.text() for k in want)]
    ck("all five buttons are there at %d px (%d)" % (width, len(btns)), len(btns) == 5)
    if btns:
        for b in btns:
            need = b.sizeHint().width()
            ck("%d px: %r is not clipped (%d of %d px)"
               % (width, b.text(), b.width(), need), b.width() >= need)
        if width == 330:
            lines = len({b.y() for b in btns})
            ck("the narrow panel wraps the row instead of clipping it (%d lines)" % lines,
               lines >= 2)
    p.close()

print("checks", len(checks), "fails", len(fails))
for f in fails:
    print("FAIL", f)
print("smoke_360", "OK" if not fails else "RED")
sys.exit(1 if fails else 0)
