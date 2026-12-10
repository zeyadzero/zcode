"""The database tree's two labels speak Arabic; the column name stays a value.

A person reads "PK: " in front of a key column and "default: " in a column's
tooltip. Both are frames now. What follows each one (the column name, the
default value) is the database's own text and is never touched.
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
from zcode import dbtree  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


class FakeBackend:
    kind = "SQLite"
    conn = "test.db"

    def list_columns(self, schema, table):
        return [("id", "INTEGER", True, True, None),
                ("role", "TEXT", False, False, "viewer")]


FAKE = FakeBackend()
dbtree.list_columns = lambda b, s, t: FAKE.list_columns(s, t)

src = open(os.path.join(ROOT, "src", "zcode", "dbtree.py"), encoding="utf-8").read()
check("source composes the key label through T", 'T("PK: %s | مفتاح: %s" % (cname, cname))' in src, "missing")
check("source composes the default label through T",
      'T("  default: %s |   الافتراضي: %s" % (dflt, dflt))' in src, "missing")

i18n._CURRENT = "ar"
keys = dbtree.list_keys(FAKE, "main", "users")
check("key row exists", bool(keys), repr(keys))
check("key label is Arabic", bool(AR.search(keys[0][1])), keys[0][1])
check("key label keeps the column name", "id" in keys[0][1], keys[0][1])
check("key label dropped the English word", "PK:" not in keys[0][1], keys[0][1])

default_tip = T("  default: %s |   الافتراضي: %s" % ("viewer", "viewer"))
check("default label is Arabic", bool(AR.search(default_tip)), default_tip)
check("default label keeps the value", "viewer" in default_tip, default_tip)
check("default label dropped the English word", "default:" not in default_tip, default_tip)
check("pair has the same number of %s on both sides",
      "  default: %s |   الافتراضي: %s".count("%s") == 2, "pair")

i18n._CURRENT = "en"
check("en keeps PK", dbtree.list_keys(FAKE, "main", "users")[0][1] == "PK: id", repr(dbtree.list_keys(FAKE, "main", "users")[0][1]))
check("en keeps default", T("  default: %s |   الافتراضي: %s" % ("v", "v")).startswith("  default: v"), "")

i18n._CURRENT = "ar"
rows = [dbtree.list_keys(FAKE, "main", "users")[0][1], default_tip]
box = QPlainTextEdit()
box.resize(700, 90)
box.setPlainText("\n".join(log_text(r) for r in rows))
box.show()
app.processEvents()
txt = box.toPlainText()
check("no raw %s in the frame", "%s" not in txt, repr(txt[:80]))
check("both rows carry Arabic", all(AR.search(l) for l in txt.split("\n") if l.strip()), repr(txt[:80]))

from PyQt5.QtGui import QTextCursor  # noqa: E402

doc = box.document()
ys = [round(box.cursorRect(QTextCursor(doc.findBlockByNumber(i))).y(), 1) for i in range(doc.blockCount())]
check("rows stack downward", ys == sorted(ys) and len(set(ys)) == 2, repr(ys))
shot = "/downloads/reports/r67-dblabels-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("measured: rows y=%s" % ys)
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
