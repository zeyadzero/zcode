#!/usr/bin/env python3
"""Rows 165, 166, 168, 170, 171: five dialogs read Arabic, title included.

Each of those rows says the same thing in a different dialog: the title was a T()
pair collapsed to English, or a label kept English inside an Arabic screen. The
rows were closed by reading a frame; this builds each dialog in Arabic mode and
reads the title and the texts back from the widgets.

    xvfb-run -a python3 test/audit_165_171_dialog_language.py
    DLG_MUTATION=english xvfb-run -a python3 test/audit_165_171_dialog_language.py  # must go red
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_165")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QCheckBox, QGroupBox,
                             QComboBox, QLineEdit)
app = QApplication([])

from zcode import i18n                                  # noqa: E402
import zcode.mainwindow as MW                           # noqa: E402
from zcode.thememanager import ThemeManagerDialog       # noqa: E402
from zcode.lspmanager import LspManagerDialog           # noqa: E402
from zcode.panels import SSHKeyGenDialog                # noqa: E402
from zcode.hub import HubDialog                         # noqa: E402
from zcode.projectwizard import ProjectWizardDialog     # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    # every row carries the language it was judged in: a row without it does not count
    # (owner, 20 Dec 12:17)
    what = "[lang=%s] %s" % (i18n.current_lang(), what)
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("DLG_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

# MainWindow reads the saved language out of QSettings ("Zeyad", "Z Code") while it builds,
# and _restore_settings() reads it again on a later event-loop turn (mainwindow.py:522). A
# fresh Windows runner has nothing saved, so it defaults to "en" and overwrote the "ar" this
# test set on the module (measured 20 Dec 13:04, run 50612440771: "lang now: en"). The saved
# setting is the language the app will really run in, so the test writes it before building.
from PyQt5.QtCore import QSettings     # noqa: E402
QSettings("Zeyad", "Z Code").setValue("lang", "ar")
QSettings("Zeyad", "Z Code").sync()
print("saved setting:", QSettings("Zeyad", "Z Code").value("lang", "en"))
win = MW.MainWindow()
app.processEvents()
i18n._CURRENT = "ar"
i18n.apply_language(win, "ar")
app.processEvents()
# the runner read the language back as "en" (20 Dec 12:15, run 50600867853), so the test
# forces it again after the walk and refuses to judge titles in a language it did not set
if i18n.current_lang() != "ar":
    QSettings("Zeyad", "Z Code").setValue("lang", "ar")
    QSettings("Zeyad", "Z Code").sync()
    i18n._CURRENT = "ar"
    i18n.apply_language(win, "ar", force=True)
    app.processEvents()
# the dialogs below are judged on their Arabic, so the test proves the language it is judging
# in, and prints the sample it will compare against (windows read it back as English once)
print("lang now:", i18n.current_lang(), "| sample:", i18n.T("Hub | المركز"))
ck(i18n.current_lang() == "ar", "the test is running in Arabic before any dialog is built",
   i18n.current_lang())


def read(dlg, name, row):
    dlg.show()
    app.processEvents()
    title = dlg.windowTitle()
    if MUT == "english":
        dlg.setWindowTitle("Theme Manager")
        title = dlg.windowTitle()
    ck(bool(AR.search(title)), "row %s · %s: the title is Arabic" % (row, name), repr(title[:60]))
    texts = [w.text() for w in dlg.findChildren(QLabel)] + \
            [w.text() for w in dlg.findChildren(QPushButton)] + \
            [w.title() for w in dlg.findChildren(QGroupBox)]
    items = [t for t in texts if t and t.strip()]
    ck(len(items) >= 2, "row %s · %s: the sweep found text to judge" % (row, name), "%d item(s)" % len(items))
    english = []
    for t in items:
        words = re.findall(r"[A-Za-z]{2,}", t)
        if len(words) >= 3 and not AR.search(t):
            english.append(t[:50])
    ck(not english, "row %s · %s: no English sentence left inside the Arabic dialog" % (row, name),
       str(english[:3]))
    dlg.close()
    app.processEvents()


for cls, name, row in ((ThemeManagerDialog, "ThemeManagerDialog", "165"),
                       (LspManagerDialog, "LspManagerDialog", "166"),
                       (SSHKeyGenDialog, "SSHKeyGenDialog", "168"),
                       (HubDialog, "HubDialog", "171"),
                       (ProjectWizardDialog, "ProjectWizardDialog", "170")):
    try:
        read(cls(win), name, row)
    except Exception as e:
        ck(False, "row %s · %s: it builds in Arabic mode" % (row, name), "%s: %s" % (type(e).__name__, e))

print()
print("%d checks, %d failed" % (n, bad))
sys.exit(0 if bad == 0 else 1)
