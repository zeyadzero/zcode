"""Every label in the database layer is either a pair or a value.

Two things are guarded here:
1. No UI call in the database panels carries a bare English prose literal. The
   allowlist below is only SQL keywords, SQL function names and privilege names
   - things a database person reads as syntax, not as words to translate.
2. pick() splits a pair by which side is Arabic, not by position, so the 368
   "AR | EN" strings in this layer come out in one language. That is measured
   on a button and a label in both orders; if pick() regresses, all of them
   break at once and this test says so.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


FILES = ["dbadminui.py", "dbtabledesign.py", "dbstudio.py", "dbtree.py", "dbclient.py"]
CALL = re.compile(r'(QLabel|QPushButton|QCheckBox|QGroupBox|QRadioButton|setText|setWindowTitle|'
                  r'addTab|setPlaceholderText|addItem|QToolButton)\s*\(\s*"([^"]{2,80})"')
# (literal, why it is a value and not a word to translate)
ALLOWED = {
    "NOT NULL", "NULL", "UNIQUE", "VALIDATE (PG)", "read",   # SQL syntax and privilege names
    "read, readWrite, dbAdmin ...", "~* +@read", "~pattern +@category ...",  # privilege / pattern hints
    "CHECK: age >= 18", "- FK", r"\u2014",                                # an example, a code hint, a dash
}

found, bad = set(), []
for f in FILES:
    src = open(os.path.join(ROOT, "src", "zcode", f), encoding="utf-8").read().split("\n")
    for i, line in enumerate(src, 1):
        for m in CALL.finditer(line):
            text = m.group(2)
            if AR.search(text) or " | " in text:
                continue            # a pair, or already Arabic
            if "%s" in text or text.startswith("+"):
                continue            # a template, or a label carrying a value
            found.add(text)
            if text not in ALLOWED:
                bad.append((f, i, text))
check("no bare English prose label in the database layer", not bad, repr(bad[:6]))
check("allowlist has no stale entry", not (ALLOWED - found), repr(sorted(ALLOWED - found)[:6]))

# pick() must split by language, not by position
w = QWidget()
lab = QLabel("sequences: | التسلسلات:", w)
btn = QPushButton("تحديث | refresh", w)
btn2 = QPushButton("refresh | تحديث", w)
w.show()
app.processEvents()
i18n.apply_language(w, "ar", app)
app.processEvents()
check("AR-first pair, Arabic side", btn.text() == "تحديث", btn.text())
check("EN-first pair, Arabic side", btn2.text() == "تحديث", btn2.text())
check("label Arabic side", lab.text() == "التسلسلات:", lab.text())
check("no pipe left on screen in Arabic",
      not any("|" in x.text() for x in (lab, btn, btn2)), "")
i18n.apply_language(w, "en", app)
app.processEvents()
check("AR-first pair, English side", btn.text() == "refresh", btn.text())
check("EN-first pair, English side", btn2.text() == "refresh", btn2.text())
check("label English side", lab.text() == "sequences:", lab.text())
check("no pipe left on screen in English",
      not any("|" in x.text() for x in (lab, btn, btn2)), "")

# the counts this row is judged by, printed in the same line as the set
pairs = 0
for f in FILES:
    src = open(os.path.join(ROOT, "src", "zcode", f), encoding="utf-8").read()
    pairs += len([m for m in re.finditer(r'"[^"]*\|[^"]*"', src) if AR.search(m.group(0))])
print("bilingual strings in the layer: %d (across %d files: %s)" % (pairs, len(FILES), ", ".join(FILES)))
print("bare literals found: %d, allowlisted: %d, unlisted: %d" % (len(found), len(ALLOWED & found), len(bad)))
check("the layer still has its pairs (not silently emptied)", pairs >= 350, str(pairs))

i18n.apply_language(w, "en", app)
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
