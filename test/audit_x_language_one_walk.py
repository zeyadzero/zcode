"""Row 311: the language pass walks the widget tree once, not once per class.

apply_language collected its widgets with one findChildren() per class - labels,
buttons, group boxes, docks, line edits, plain text edits, text edits, combos,
tab widgets, table widgets, tree widgets, list widgets, actions, all widgets -
fifteen walks over the whole window, and the window build calls it 171 times.
Measured on this machine, three runs each way: 9.78s to build the window before,
8.41s after.

The check counts the walks. On the old file one pass makes 28 findChildren calls
on the root; the fix makes 13, because fifteen of them were one per widget class
and the rest are the dialogs, actions and tab bars that were always separate. The count is the observable a
faster-but-same-shape rewrite cannot produce, and the language switch is
exercised too so a pass that walks once by doing less cannot pass quietly.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
                             QTabWidget, QComboBox, QGroupBox, QDockWidget)   # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from zcode.i18n import apply_language                          # noqa: E402


class Counting(QWidget):
    calls = 0

    def findChildren(self, *a, **k):
        type(self).calls += 1
        return super().findChildren(*a, **k)


n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s%s" % (what, (" - " + why) if why else ""))


root = Counting()
lay = QVBoxLayout(root)
for i in range(6):
    lay.addWidget(QLabel("Note | ملاحظة %d" % i))
    lay.addWidget(QPushButton("Run | شغّل %d" % i))
gb = QGroupBox("Group | مجموعة")
QVBoxLayout(gb).addWidget(QLabel("Inside | جوه"))
lay.addWidget(gb)
cb = QComboBox()
cb.addItem("One | واحد")
cb.addItem("Two | اثنان")
lay.addWidget(cb)
tw = QTabWidget()
tw.addTab(QWidget(), "First | الأول")
tw.addTab(QWidget(), "Second | الثاني")
lay.addWidget(tw)
dock = QDockWidget("Panel | لوحة")
lay.addWidget(dock)

Counting.calls = 0
apply_language(root, "ar", None, walk_tops=False)
calls = Counting.calls
ck(calls <= 18, "one pass no longer walks the tree once per widget class",
   "%d findChildren calls on the root (the old file makes 28)" % calls)

labels = [w.text() for w in root.findChildren(QLabel)]
notes = [t for t in labels if "ملاحظة" in t or "Note" in t]
ck(len(notes) == 6 and all("ملاحظة" in t for t in notes),
   "and every note label is in the language that was asked for", repr(notes[:2]))

buttons = [w.text() for w in root.findChildren(QPushButton)]
ck(all("شغّل" in t for t in buttons), "the buttons too", repr(buttons[:2]))
ck(tw.tabText(0).startswith("الأول"), "and the tab labels", repr(tw.tabText(0)))
ck(cb.itemText(1).startswith("اثنان"), "and the combo items", repr(cb.itemText(1)))

apply_language(root, "en", None, walk_tops=False)
ck([w.text() for w in root.findChildren(QLabel)][0].startswith("Note"),
   "switching back returns the first language",
   repr([w.text() for w in root.findChildren(QLabel)][0]))

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
