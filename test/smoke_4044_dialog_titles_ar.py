"""A dialog that is open when the language changes re-picks its window title.

The title is not a widget, so the generic walk never reached it: SessionsDialog
kept "sessions - SQLite" in Arabic mode. Every dialog that keeps its pair on
_i18n_title now gets it re-picked by apply_language, in both directions.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QVBoxLayout, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n  # noqa: E402
from zcode.i18n import pick  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


# What the guard locks: a dialog that keeps its pair on _i18n_title follows the language in
# both directions. Measured 10 Dec 16:19: the gap recorded in row 155 no longer reproduces on
# this tree, and this test is what keeps it that way.

root = QWidget()
lab = QLabel("hello | مرحبا", root)
QVBoxLayout(root).addWidget(lab)
root.show()

dlg = QDialog()
dlg._i18n_title = "sessions - %s | الجلسات - %s" % ("SQLite", "SQLite")
dlg.setWindowTitle(pick(dlg._i18n_title, i18n._CURRENT))
dlg.show()
app.processEvents()

i18n.apply_language(root, "ar", app)
app.processEvents()
check("dialog title is Arabic", bool(AR.search(dlg.windowTitle())), dlg.windowTitle())
check("dialog title keeps the engine name", "SQLite" in dlg.windowTitle(), dlg.windowTitle())
check("dialog title dropped the English word", "sessions" not in dlg.windowTitle(), dlg.windowTitle())

i18n.apply_language(root, "en", app)
app.processEvents()
check("dialog title back in English", dlg.windowTitle() == "sessions - SQLite", dlg.windowTitle())

i18n.apply_language(root, "ar", app)
app.processEvents()
check("back to Arabic again", bool(AR.search(dlg.windowTitle())), dlg.windowTitle())
shot = "/downloads/reports/r72-dialog-title-ar.png"
dlg.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 1000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("titles: ar=%r en=%r" % (dlg.windowTitle(), "sessions - SQLite"))
print("frame: %s" % shot)

i18n.apply_language(root, "en", app)
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
