#!/usr/bin/env python3
"""Row 430: the TODO panel's rescan control sat in a row with the count label and read as if it
covered the text. Owner, 17 Dec 13:34: it belongs in the tab's toolbar, not floating next to the
content. This checks the control lives in a toolbar and that no button sits in the panel's
header row next to the count label.
"""
import os, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QToolBar, QPushButton, QToolButton
app = QApplication.instance() or QApplication([])
from zcode.todopanel import TodoPanel

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

tmp = tempfile.mkdtemp(prefix="zc430_")
open(os.path.join(tmp, "a.py"), "w").write("# TODO: one\n")
p = TodoPanel(lambda: tmp, lambda *a: None)
bars = p.findChildren(QToolBar)
check("the panel has a toolbar", len(bars) >= 1, "found %d" % len(bars))
acts = []
for b in bars:
    acts += [a.text() for a in b.actions()]
    for tb in b.findChildren(QToolButton):
        if tb.defaultAction() is not None:
            acts.append(tb.defaultAction().text())
check("the rescan action is in the toolbar", any("مسح" in t or "rescan" in t.lower() for t in acts), "actions=%r" % acts)
check("no rescan button floats next to the count", not [b for b in p.findChildren(QPushButton) if "مسح" in b.text()],
      "buttons=%r" % [b.text() for b in p.findChildren(QPushButton)])

print("RESULT:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(0 if not fails else 1)
