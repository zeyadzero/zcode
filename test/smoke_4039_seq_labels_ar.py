"""The sequences dialog's own two words speak Arabic; the SQL names stay.

"sequences:" over the list and "restart…" on the button are frames. nextval is
the SQL function's own name and stays exactly as it is.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QWidget, QVBoxLayout  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


src = open(os.path.join(ROOT, "src", "zcode", "dbadminui.py"), encoding="utf-8").read()
check("sequences label is a pair", 'QLabel("sequences: | التسلسلات:")' in src, "missing")
check("restart button is a pair", '("restart… | إعادة البداية…", self._restart)' in src, "missing")
check("nextval stays the SQL name", '("nextval", self._nextval)' in src, "missing")

w = QWidget()
lay = QVBoxLayout(w)
lab = QLabel("sequences: | التسلسلات:", w)
btn = QPushButton("restart… | إعادة البداية…", w)
nx = QPushButton("nextval", w)
for x in (lab, btn, nx):
    lay.addWidget(x)
w.show()
app.processEvents()

i18n.apply_language(w, "ar", app)
app.processEvents()
check("ar label is Arabic", bool(AR.search(lab.text())) and "sequences:" not in lab.text(), lab.text())
check("ar button is Arabic", bool(AR.search(btn.text())) and "restart" not in btn.text(), btn.text())
check("nextval untouched in ar", nx.text() == "nextval", nx.text())

i18n.apply_language(w, "en", app)
app.processEvents()
check("en label is back", lab.text() == "sequences:", lab.text())
check("en button is back", btn.text().startswith("restart"), btn.text())
check("nextval untouched in en", nx.text() == "nextval", nx.text())

i18n.apply_language(w, "ar", app)
app.processEvents()
shot = "/downloads/reports/r68-seqlabels-ar.png"
w.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 2000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
from PyQt5.QtGui import QTextCursor  # noqa: E402

ys = [x.mapTo(w, x.rect().topLeft()).y() for x in (lab, btn, nx)]
check("widgets stack downward", ys == sorted(ys) and len(set(ys)) == 3, repr(ys))
print("measured y: %s" % ys)
print("frame: %s" % shot)

i18n.apply_language(w, "en", app)
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
