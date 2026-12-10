"""The SQL console's own counter and its error frame speak Arabic.

"ok (3 rows affected)" and "Error: ..." are frames; the row count and the
database's error text are values and stay as they are.
"""
import os
import re
import sqlite3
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


src = open(os.path.join(ROOT, "src", "zcode", "sqladapter.py"), encoding="utf-8").read()
check("counter is a pair", 'T("ok (%d rows affected) | تمام (%d صف متأثر)" % (cur.rowcount, cur.rowcount))' in src, "missing")
check("error frame is a pair", 'T("Error: %s | خطأ: %s" % (e, e))' in src, "missing")
check("pair keeps the same % count", "ok (%d rows affected) | تمام (%d صف متأثر)".count("%d") == 2, "pair")

i18n._CURRENT = "ar"
ok_line = T("ok (%d rows affected) | تمام (%d صف متأثر)" % (3, 3))
err_line = T("Error: %s | خطأ: %s" % ("no such table: x", "no such table: x"))
check("counter is Arabic", bool(AR.search(ok_line)), ok_line)
check("counter keeps the number", "3" in ok_line, ok_line)
check("counter dropped the English words", "rows affected" not in ok_line, ok_line)
check("error is Arabic", bool(AR.search(err_line)), err_line)
check("error keeps the database's text", "no such table: x" in err_line, err_line)
check("error dropped the English word", "Error:" not in err_line, err_line)

i18n._CURRENT = "en"
check("counter en back", T("ok (%d rows affected) | تمام (%d صف متأثر)" % (3, 3)) == "ok (3 rows affected)", "")
check("error en back", T("Error: %s | خطأ: %s" % ("x", "x")) == "Error: x", "")

i18n._CURRENT = "ar"
box = QPlainTextEdit()
box.resize(760, 80)
box.setPlainText("\n".join(log_text(x) for x in [ok_line, err_line]))
box.show()
app.processEvents()
txt = box.toPlainText()
check("no raw %s in the frame", "%s" not in txt, repr(txt[:80]))
check("both rows carry Arabic", all(AR.search(l) for l in txt.split("\n") if l.strip()), repr(txt[:80]))
from PyQt5.QtGui import QTextCursor  # noqa: E402

doc = box.document()
ys = [round(box.cursorRect(QTextCursor(doc.findBlockByNumber(i))).y(), 1) for i in range(doc.blockCount())]
check("rows stack downward", ys == sorted(ys) and len(set(ys)) == 2, repr(ys))
shot = "/downloads/reports/r70-sqlcounter-ar.png"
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
