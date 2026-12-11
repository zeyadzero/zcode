"""Row 251: the «connections» label has to be readable at the panel's own size.

A careful reader at full resolution read «الاتصالات» as a different word in the DB tree
frame (r137). The string is right; the type was too tight for the Arabic teeth. This
measures the ink instead of arguing about it.

    python3 test/audit_l_connlabel_legibility.py
    CONNLABEL_MUTATION=old python3 test/audit_l_connlabel_legibility.py   # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_lbl_k_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402
from PyQt5.QtGui import QFontMetrics          # noqa: E402

app = QApplication([])
from zcode import i18n                         # noqa: E402
from zcode.dbclient import DBPanel             # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


p = DBPanel()
p.resize(780, 720)
p.show()
i18n.apply_language(p, "ar")
for _ in range(20):
    app.processEvents()
    time.sleep(0.01)

lab = p.conn_label
word = "الاتصالات"
f = lab.font()
fm = QFontMetrics(f)
width = fm.horizontalAdvance(word)
height = fm.boundingRect(word).height()
tracking = f.letterSpacing()
print("mutation: %r" % (os.environ.get("CONNLABEL_MUTATION", "none"),))
print("label: %r  font %s %.1fpt tracking %.2f  ink %dpx wide %dpx high  sizeHint %dx%d"
      % (lab.text(), f.family(), f.pointSizeF(), tracking, width, height,
         lab.sizeHint().width(), lab.sizeHint().height()))

ck(lab.text().strip() == word, "the label carries the word it should", repr(lab.text()))
ck(f.pointSizeF() >= 13.0, "the type is at least one point above the panel's own size",
   "%.1f pt" % f.pointSizeF())
ck(tracking > 0.0, "the letters get a little air between them", "tracking=%.2f" % tracking)
ck(width >= 72, "the word's ink is wide enough for the Arabic teeth to separate",
   "%d px (was 65 at the panel's own size)" % width)
ck(height >= 22, "the ink is tall enough to read at full resolution", "%d px" % height)
p.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
