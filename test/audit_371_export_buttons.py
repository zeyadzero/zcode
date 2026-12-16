"""Row 371: every export button names the grid it writes.

add_export_buttons gives each grid in an admin dialog its own export button. The users & roles
dialog has two grids - the users and their grants - and both buttons said "export this table",
so two buttons with one label wrote two different files. A dialog with one grid keeps the plain
label; a dialog with several names each one.
"""
import os, sys, tempfile, csv
sys.path.insert(0, "src")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem
app = QApplication.instance() or QApplication([])
from zcode import dbadminui as A

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

def grid(rows, name=None):
    t = QTableWidget(0, 2)
    t.setHorizontalHeaderLabels(["a", "b"])
    for r in rows:
        t.insertRow(t.rowCount())
        for j, v in enumerate(r):
            t.setItem(t.rowCount() - 1, j, QTableWidgetItem(v))
    if name:
        t.setAccessibleName(name)
    return t

# one grid: the plain label, as before
d1 = QDialog(); l1 = QVBoxLayout(d1); d1._t = grid([["1", "2"]]); l1.addWidget(d1._t)
b1 = A.add_export_buttons(d1)
ck(len(b1) == 1, "a dialog with one grid gets one button", len(b1))
ck("this table" in b1[0].text() or "هذا الجدول" in b1[0].text(), "and the plain label", b1[0].text())

# two named grids: two labels, no duplicates, each naming its own
d2 = QDialog(); l2 = QVBoxLayout(d2)
d2._u = grid([["zeyad", "admin"]], "المستخدمون | users")
d2._g = grid([["SELECT", "t"]], "الصلاحيات | grants")
l2.addWidget(d2._u); l2.addWidget(d2._g)
b2 = A.add_export_buttons(d2)
ck(len(b2) == 2, "a dialog with two grids gets two buttons", len(b2))
texts = [b.text() for b in b2]
ck(len(set(texts)) == 2, "and the two buttons do not read the same", texts)
ck("users" in texts[0] or "المستخدمون" in texts[0], "the first names the users grid", texts[0])
ck("grants" in texts[1] or "الصلاحيات" in texts[1], "the second names the grants grid", texts[1])
ck([b.property("exports_table") for b in b2] == [0, 1], "each button is bound to its own index", [b.property("exports_table") for b in b2])

# the second button really writes the second grid, not the first
p = os.path.join(tempfile.mkdtemp(), "out.csv")
got = A.export_grid_csv(d2, d2._g, p)
rows = list(csv.reader(open(p, encoding="utf-8")))
ck(got == 1 and rows[1][0] == "SELECT", "the grants button writes the grants", rows)

# two unnamed grids still get distinguishable labels
d3 = QDialog(); l3 = QVBoxLayout(d3); d3._a = grid([["1", "1"]]); d3._b = grid([["2", "2"]])
l3.addWidget(d3._a); l3.addWidget(d3._b)
t3 = [b.text() for b in A.add_export_buttons(d3)]
ck(len(set(t3)) == 2, "unnamed grids fall back to their position, not the same label", t3)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
