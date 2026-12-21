"""Row 23: the key column follows the window, and the narrow columns stay readable.

Run: xvfb-run -a python3 test/smoke_4057_redis_key_stretch.py

Measured: the key column's width at two window widths. Before the fix it kept
whatever resizeColumnsToContents gave it and left a gap on the right.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_4057_"); os.environ["HOME"] = home
# the widths below are the window's, so measure on a real display when there is one:
# the offscreen plugin forces its own size hint and the table gets a narrower viewport
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen" if not os.environ.get("DISPLAY") else "xcb")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QTableWidgetItem
app = QApplication(sys.argv[:1])
from zcode import i18n
from zcode.datapanel import RedisPage
i18n._CURRENT = "ar"

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

p = RedisPage()
rows = [("user:session:0f3c9d2a4b6e8f10", 297, 63),
        ("hash:profile:zeyad", "-", 5176),
        ("list:queue:builds", "-", 95),
        ("str:flag:beta", "-", 148),
        ("a", "-", 71)]
p.keys.setRowCount(len(rows))
for i, r in enumerate(rows):
    for j, v in enumerate(r):
        p.keys.setItem(i, j, QTableWidgetItem(str(v)))
# 1100 px, then 1400: the table shares the page with the detail pane, so a 900 px page left the
# table 507 px and the key column could not pass 200 there while the other three kept their floors.
# The check is that the key column takes what is left and grows with the table, not that it is
# wide on any particular page.
p.resize(1100, 500); p.show(); app.processEvents()
p._fit_columns(); app.processEvents()
w1 = p.keys.columnWidth(0); total1 = p.keys.viewport().width()
print("WIDE key=%d viewport=%d" % (w1, total1))
ck(w1 > 200, "the key column is wider than its floor", str(w1))
ck(abs((w1 + sum(p.keys.columnWidth(c) for c in (1, 2, 3))) - total1) <= 4,
   "the columns fill the window with no dead space",
   "%d vs viewport %d" % (w1 + sum(p.keys.columnWidth(c) for c in (1, 2, 3)), total1))

p.resize(1400, 500); app.processEvents(); app.processEvents()
w2 = p.keys.columnWidth(0); total2 = p.keys.viewport().width()
print("WIDER key=%d viewport=%d" % (w2, total2))
ck(w2 > w1, "the key column grows with the window", "%d -> %d" % (w1, w2))
ck(abs((w2 + sum(p.keys.columnWidth(c) for c in (1, 2, 3))) - total2) <= 4,
   "still no dead space when the window grows", str(total2))
for c, least in ((1, 90), (2, 80), (3, 80)):
    ck(p.keys.columnWidth(c) >= least - 6, "column %d keeps its readable floor" % c, str(p.keys.columnWidth(c)))

print("%d checks, %d failed" % (6, bad))
sys.exit(1 if bad else 0)
