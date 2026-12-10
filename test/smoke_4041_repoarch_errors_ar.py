"""The repo-architecture window's two error frames speak Arabic.

"not a folder: <path>" and the fallback when git clone fails are frames. The
path, and whatever git itself printed, stay exactly as they came.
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
from zcode import repoarch  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


src = open(os.path.join(ROOT, "src", "zcode", "repoarch.py"), encoding="utf-8").read()
check("folder frame is a pair", 'T("not a folder: %s | مش مجلد: %s" % (target, target))' in src, "missing")
check("clone frame is a pair", 'T("git clone failed | git clone فشل")' in src, "missing")

i18n._CURRENT = "ar"
try:
    repoarch.scan_target("/definitely/not/here")
    msg = ""
except ValueError as e:
    msg = str(e)
check("folder frame raised", bool(msg), "no error")
check("folder frame is Arabic", bool(AR.search(msg)), msg)
check("folder frame keeps the path", "/definitely/not/here" in msg, msg)
check("folder frame dropped the English words", "not a folder" not in msg, msg)

clone = T("git clone failed | git clone فشل")
check("clone frame is Arabic", bool(AR.search(clone)), clone)
check("clone frame dropped English", "git clone failed" not in clone, clone)
check("clone frame still names git", "git" in clone, clone)
check("pair has the same %s count on both sides",
      "not a folder: %s | مش مجلد: %s".count("%s") == 2, "pair")

i18n._CURRENT = "en"
try:
    repoarch.scan_target("/definitely/not/here")
    msg_en = ""
except ValueError as e:
    msg_en = str(e)
check("en frame is back", msg_en.startswith("not a folder: /definitely/not/here"), msg_en)

i18n._CURRENT = "ar"
box = QPlainTextEdit()
box.resize(760, 80)
box.setPlainText("\n".join(log_text(x) for x in [msg, clone]))
box.show()
app.processEvents()
txt = box.toPlainText()
check("no raw %s in the frame", "%s" not in txt, repr(txt[:80]))
check("both rows carry Arabic", all(AR.search(l) for l in txt.split("\n") if l.strip()), repr(txt[:80]))
from PyQt5.QtGui import QTextCursor  # noqa: E402

doc = box.document()
ys = [round(box.cursorRect(QTextCursor(doc.findBlockByNumber(i))).y(), 1) for i in range(doc.blockCount())]
check("rows stack downward", ys == sorted(ys) and len(set(ys)) == 2, repr(ys))
shot = "/downloads/reports/r69-repoarch-errors-ar.png"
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
