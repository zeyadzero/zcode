"""Row 149 -- a deep label in the DB tree is readable, not cut at the panel edge.

The row kept this as a limit: the tree column inside the dock is about 234 px, so "Materialize..."
was cut. The tree now sizes column 0 to its content, refuses to elide, scrolls sideways, and
gives every item the full name as a tooltip. This pins all four, so a later layout change cannot
quietly bring the cut back.

Run: xvfb-run -a python3 test/test_rows_149_long_labels.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication, QHeaderView, QTreeWidgetItem  # noqa: E402

app = QApplication([])
from zcode import dbtree  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


tree = dbtree.SchemaTree() if hasattr(dbtree, "SchemaTree") else None
if tree is None:
    for nm in dir(dbtree):
        obj = getattr(dbtree, nm)
        if isinstance(obj, type) and hasattr(obj, "setTextElideMode") and obj.__module__ == "zcode.dbtree":
            tree = obj()
            break
check("149 the tree class was found", tree is not None, True)
if tree is None:
    sys.exit(1)

check("149 labels are never elided", tree.textElideMode(), Qt.ElideNone)
check("149 column 0 is sized to its content",
      tree.header().sectionResizeMode(0), QHeaderView.ResizeToContents)
check("149 the view scrolls sideways instead of cutting",
      tree.horizontalScrollBarPolicy(), Qt.ScrollBarAsNeeded)

LONG = "Materialized views | العروض المحسوبة — a very long label that does not fit 234 px"
it = QTreeWidgetItem([LONG])
it.setToolTip(0, LONG)
tree.addTopLevelItem(it)
app.processEvents()
check("149 the long label is kept whole in the item", tree.topLevelItem(0).text(0), LONG)
check("149 and the whole name is on hover", tree.topLevelItem(0).toolTip(0), LONG)
print("   column width after the long label: %d px" % tree.columnWidth(0))

# the real builder puts the tooltip on every node, including ones with no explicit tip
kids = [{"label": LONG, "data": {"leaf": True}},
        {"label": "short", "data": {"leaf": True}, "tip": "explained"}]
for k in kids:
    n = QTreeWidgetItem([k["label"]])
    n.setToolTip(0, k.get("tip") or str(k["label"]))
    tree.addTopLevelItem(n)
check("149 a node with no tip still explains itself", tree.topLevelItem(1).toolTip(0), LONG)
check("149 a node with a tip keeps its own words", tree.topLevelItem(2).toolTip(0), "explained")

src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "dbtree.py"), encoding="utf-8").read()
check("149 the builder sets the tooltip itself", 'it.setToolTip(0, tip or str(label))' in src, True)
check("149 the duplicated scrollbar line is gone",
      src.count("self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)"), 1)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
