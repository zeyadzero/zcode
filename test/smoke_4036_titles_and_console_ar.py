"""Seven more frames: a save dialog title, a diff tab title, three adapter errors,
and the SQL console's own two lines.

The frame is the word a person reads; the value after it (the file type, the file
name, the compiler message, the statement, the line number) is never touched.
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


SITES = [
    ("erdcanvas.py", 'T("Export | تصدير ")', "Export | تصدير ", "Export"),
    ("mainwindow.py", 'T("diff: | فرق: ")', "diff: | فرق: ", "diff"),
    ("psadapter.py", 'T("Error: | خطأ: ")', "Error: | خطأ: ", "Error"),
    ("javaadapter.py", 'T("compile failed: | البناء فشل: ")', "compile failed: | البناء فشل: ", "compile failed"),
    ("jsadapter.py", 'T("error: | خطأ: ")', "error: | خطأ: ", "error"),
    ("sqladapter.py", 'T("ok: | موافق: ")', "ok: | موافق: ", "ok"),
    ("sqladapter.py", 'T("line %d: %s | سطر %d: %s" % (line, err, line, err))',
     "line %d: %s | سطر %d: %s", "line"),
]

SRC = {}
for rel in {s[0] for s in SITES}:
    SRC[rel] = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()

for rel, snippet, pair, word in SITES:
    check("source composes through T: %s %r" % (rel, word), snippet in SRC[rel], "missing")

i18n._CURRENT = "en"
for rel, snippet, pair, word in SITES:
    got = T(pair)
    check("en keeps the word: %r" % word, word in got and not AR.search(got), repr(got))

i18n._CURRENT = "ar"
for rel, snippet, pair, word in SITES:
    got = T(pair)
    check("ar is Arabic: %r" % word, bool(AR.search(got)), repr(got))
    check("ar dropped the English word: %r" % word, word not in got, repr(got))

i18n._CURRENT = "ar"
lines = [
    T("Export | تصدير ") + "SVG",
    T("diff: | فرق: ") + "mainwindow.py",
    T("Error: | خطأ: ") + "boom",
    T("compile failed: | البناء فشل: ") + "main.cpp:12: error",
    T("ok: | تمام: ") + "SELECT 1",
    T("line %d: %s | سطر %d: %s" % (7, "near FROM", 7, "near FROM")),
]
check("export title keeps the type", lines[0].startswith("تصدير") and "SVG" in lines[0], lines[0])
check("diff title keeps the file", "mainwindow.py" in lines[1] and "diff:" not in lines[1], lines[1])
check("error line Arabic + detail", AR.search(lines[2]) and "boom" in lines[2], lines[2])
check("compile line Arabic + compiler text", AR.search(lines[3]) and "main.cpp:12" in lines[3], lines[3])
check("ok line keeps the statement", AR.search(lines[4]) and "SELECT 1" in lines[4], lines[4])
check("line-number line keeps the number", AR.search(lines[5]) and "7" in lines[5], lines[5])

box = QPlainTextEdit()
box.resize(760, 150)
box.setPlainText("\n".join(log_text(l) for l in lines))
box.show()
app.processEvents()
txt = box.toPlainText()
rows = [l for l in txt.split("\n") if l.replace("\u200e", "").strip()]
check("every row has Arabic", all(AR.search(l) for l in rows), repr(txt[:70]))
check("no raw %s in any row", "%s" not in txt, repr(txt[:90]))
shot = "/downloads/reports/r65-frames-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
