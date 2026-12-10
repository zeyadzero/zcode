"""The row-compare note and the no-key frame speak Arabic.

"%d row(s) on the left, %d on the right, %d difference(s)" and "no primary key
on <table> - a row compare needs a key" are frames. The three counts and the
table name stay as they are.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n  # noqa: E402
from zcode.i18n import T, log_text  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


src = open(os.path.join(ROOT, "src", "zcode", "dbstudio.py"), encoding="utf-8").read()
check("compare note is a pair",
      'T("%d row(s) on the left, %d on the right, %d difference(s) | ' in src, "missing")
check("no-key frame is a pair",
      'T("no primary key on %s - a row compare needs a key | ' in src, "missing")
pair = "%d row(s) on the left, %d on the right, %d difference(s) | %d صف على الشمال، %d على اليمين، %d اختلاف"
check("pair carries the same number of % on both sides",
      pair.split(" | ")[0].count("%") == pair.split(" | ")[1].count("%") == 3, "pair")

i18n._CURRENT = "ar"
note = T(pair % (12, 15, 3, 12, 15, 3))
frame = T("no primary key on %s - a row compare needs a key | "
          "مفيش مفتاح أساسي على %s — المقارنة محتاجة مفتاح" % ("people", "people"))
check("note is Arabic", bool(AR.search(note)), note)
check("note keeps the three numbers", all(x in note for x in ("12", "15", "3")), note)
check("note dropped the English words", "row(s)" not in note, note)
check("frame is Arabic", bool(AR.search(frame)), frame)
check("frame keeps the table name", "people" in frame, frame)
check("frame dropped the English sentence", "primary key" not in frame, frame)

i18n._CURRENT = "en"
check("note en back", T(pair % (12, 15, 3, 12, 15, 3)) == "12 row(s) on the left, 15 on the right, 3 difference(s)", "")
check("frame en back", T("no primary key on %s - a row compare needs a key | "
                         "مفيش مفتاح أساسي على %s — المقارنة محتاجة مفتاح" % ("people", "people"))
      == "no primary key on people - a row compare needs a key", "")

i18n._CURRENT = "ar"
box = QPlainTextEdit()
box.resize(780, 80)
box.setPlainText("\n".join(log_text(x) for x in [note, frame]))
box.show()
app.processEvents()
txt = box.toPlainText()
check("no raw % in the frame", "%d" not in txt and "%s" not in txt, repr(txt[:80]))
check("both rows carry Arabic", all(AR.search(l) for l in txt.split("\n") if l.strip()), repr(txt[:80]))
from PyQt5.QtGui import QTextCursor  # noqa: E402

doc = box.document()
ys = [round(box.cursorRect(QTextCursor(doc.findBlockByNumber(i))).y(), 1) for i in range(doc.blockCount())]
check("rows stack downward", ys == sorted(ys) and len(set(ys)) == 2, repr(ys))
shot = "/downloads/reports/r71-compare-note-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 2000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("measured y: %s" % ys)
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
