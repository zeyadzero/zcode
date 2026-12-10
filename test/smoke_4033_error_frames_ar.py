"""Five error frames that reach a window, now in Arabic.

A rejected vsix reason, an XML file the diagram editor cannot read, a folder the
project wizard will not take, a SQL file with nothing in it, and a key-generation
failure. In each one the sentence is the frame and what follows it is the value
(the path, the tag, the file name) and stays exactly as it is.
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
    ("vsix.py", "path escapes the package: | المسار بيخرج بره الحزمة: ", "path escapes the package"),
    ("drawiofmt.py", "unsupported xml root: | جذر XML مش مدعوم: ", "unsupported xml root"),
    ("projectwizard.py", "not a folder: | مش فولدر: ", "not a folder"),
    ("sqladapter.py", "no SQL statements found in | مفيش جمل SQL في ", "no SQL statements found in"),
    ("cryptopanel.py", "ERROR: | خطأ: ", "ERROR"),
]
VALUES = ["../../etc/passwd", "mxfile", "/home/zeyad/templates", "empty.sql", "openssl: bad curve"]

for rel, pair, en_frame in SITES:
    src = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()
    check("source composes through T: %s" % rel, pair in src, "missing")

i18n._CURRENT = "en"
for (rel, pair, en_frame), val in zip(SITES, VALUES):
    got = T(pair) + val
    check("en keeps the frame: %s" % rel, en_frame in got, repr(got))
    check("en has no Arabic: %s" % rel, not AR.search(got), repr(got))

i18n._CURRENT = "ar"
lines = []
for (rel, pair, en_frame), val in zip(SITES, VALUES):
    got = T(pair) + val
    check("ar is Arabic: %s" % rel, bool(AR.search(got)), repr(got))
    check("ar dropped the English frame: %s" % rel, en_frame not in got, repr(got))
    check("ar kept the value: %s" % rel, val in got, repr(got))
    lines.append(log_text(got))

box = QPlainTextEdit()
box.resize(700, 130)
box.setPlainText("\n".join(lines))
box.show()
app.processEvents()
txt = box.toPlainText()
check("every line has Arabic", all(AR.search(l) for l in txt.split("\n")), repr(txt[:60]))
flat = txt.replace("\u200e", "")
check("values survived the widget (LRM stripped)", all(v in flat for v in VALUES), txt[:90])
shot = "/downloads/reports/r62-errors-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
