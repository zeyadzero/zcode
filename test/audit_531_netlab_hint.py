"""Row 531: the net lab hint has to show all of its text, not most of it.

Seen first in a 3.92.59 frame: the second line of the hint was cut off by the bottom edge of its
own strip. This measures the label against the height its wrapped text needs, including the
label's own margin - a label that fits the text but not its margin clips the last line.
"""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ["HOME"] = tempfile.mkdtemp(prefix="nl531_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n
from zcode.netlab import NetLabPanel   # noqa

p = NetLabPanel()
p.resize(900, 500)
p.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.01)
try:
    p._place_guide()
except Exception:
    pass
for _ in range(20):
    app.processEvents(); time.sleep(0.01)

g = p.guide
need = g.heightForWidth(g.width()) + 2 * g.margin()
have = g.height()
print("label width      :", g.width())
print("text needs (px)  :", need, "(includes margin %d on each side)" % g.margin())
print("label has   (px) :", have)
ok = have >= need - 1
print("RESULT:", "PASS" if ok else "FAIL", "- the last line is clipped" if not ok else "")
raise SystemExit(0 if ok else 1)
