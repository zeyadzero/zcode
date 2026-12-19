#!/usr/bin/env python3
"""Row 190: the Mongo page speaks one language, not two.

The leak was found by eye in the Arabic frame: the Data studio pages kept English buttons and
labels inside an Arabic window. This builds the Mongo page, switches it to Arabic and reads
every label, button and group title back; then it switches back.

    xvfb-run -a python3 test/audit_190_mongo_language.py
    ZC_MUTATE_190=1 xvfb-run -a python3 test/audit_190_mongo_language.py    # must go red
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_190")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QGroupBox,   # noqa: E402
                             QCheckBox, QComboBox, QLineEdit, QTabWidget)

app = QApplication([])

from zcode import i18n, datapanel                               # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_190", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


page = datapanel.MongoPage(get_backends=lambda: {})
page.show()
app.processEvents()

if MUT:
    # before the fix: the walk never reached this page's own labels
    def switch(lang):
        i18n._CURRENT = lang
else:
    def switch(lang):
        i18n._CURRENT = lang
        i18n.apply_language(page, lang, app, walk_tops=True)


# a value from the server (a collection name, a stage keyword) is not a label
TECH = {"$match", "$group", "$sort", "$project", "$limit", "$skip", "$unwind", "$lookup",
        "$addFields", "$count", "$set", "$unset", "$replaceRoot", "asc", "desc", "1", "-1",
        '{"field": 1}'}      # an example document, not a label


def texts():
    out = []
    for cls in (QLabel, QPushButton, QGroupBox, QCheckBox):
        for w in page.findChildren(cls):
            t = w.text()
            if t and t.strip():
                out.append(t.strip())
    for w in page.findChildren(QComboBox):
        for i in range(w.count()):
            if w.itemText(i).strip():
                out.append(w.itemText(i).strip())
    for w in page.findChildren(QLineEdit):
        if w.placeholderText().strip():
            out.append(w.placeholderText().strip())
    return out


switch("ar")
app.processEvents()
ar = texts()
leaks = [t for t in ar if re.search(r"[A-Za-z]", t) and not AR.search(t) and t not in TECH]
ck(bool(ar), "1 the page has labels to read", "%d texts" % len(ar))
ck(not leaks, "2 no English-only label is left in the Arabic page", "; ".join(sorted(set(leaks))[:6]))

switch("en")
app.processEvents()
en = texts()
ar_left = [t for t in en if AR.search(t)]
ck(not ar_left, "3 and nothing Arabic is left when it goes back to English",
   "; ".join(sorted(set(ar_left))[:6]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
