#!/usr/bin/env python3
"""Row 428: the TODO panel's file:line column clipped the line number in an RTL window.

The frame (17 Dec 13:23, framebuffer) showed `...README.md` for a hit that the scan reports
at line 26: Qt elides the tail of the cell, and in an RTL layout the tail is the number -
the one value the column exists for. The fix puts the number first and widens the column to
its contents, so the painted text is the whole text.

Checks are on what the widget would PAINT (fontMetrics on the cell text against the column
width), not on the string length: the earlier measurement of 97px against a 104px column
passed while the render still elided, so the string alone is not evidence.
"""
import os, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.todopanel import TodoPanel, scan_todos

tmp = tempfile.mkdtemp(prefix="zc428_")
readme = os.path.join(tmp, "README.md")
main = os.path.join(tmp, "main.py")
with open(readme, "w", encoding="utf-8") as f:
    for i in range(1, 26):
        f.write("line %d\n" % i)
    f.write("# TODO: add pagination\n")          # line 26
with open(main, "w", encoding="utf-8") as f:
    f.write("def main():\n    pass\n\n\n\n")
    f.write("# TODO: wire the settings dialog\n")  # line 7

fails = []

def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

hits = scan_todos(tmp)
check("scan finds 2 notes", len(hits) == 2, "got %d" % len(hits))
hit = [h for h in hits if h[0].endswith("README.md")]
check("scan reports the README note at line 26", bool(hit) and hit[0][1] == 26,
      "got %r" % (hit[0][1] if hit else None))

panel = TodoPanel(lambda: tmp, lambda *a: None)
panel._fill(hits)
tree = panel.tree
item = None
for r in range(tree.topLevelItemCount()):
    it = tree.topLevelItem(r)
    if "README.md" in it.text(1):
        item = it
        break
check("the row for README.md is in the table", item is not None)

cell = item.text(1) if item is not None else ""
check("the line number comes first in the cell", cell.startswith("26"), "cell=%r" % cell)
check("the cell still names the file", "README.md" in cell, "cell=%r" % cell)

fm = tree.fontMetrics()
colw = tree.columnWidth(1)
painted = fm.horizontalAdvance(cell)
check("the painted cell fits the column", painted + 8 <= colw,
      "needs %dpx, column %dpx" % (painted, colw))

hdr = tree.headerItem().text(1)
hp = fm.horizontalAdvance(hdr)
check("the header fits its column", hp + 8 <= colw,
      "header %r needs %dpx, column %dpx" % (hdr, hp, colw))

check("the count label reports both notes", "2" in panel.count.text(), "label=%r" % panel.count.text())

print("RESULT:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(0 if not fails else 1)
