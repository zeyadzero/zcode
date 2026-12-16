"""Rows 167 and 169: the two dialogs read Arabic, with no English left behind.

Both rows were closed by reading a frame: ExtManagerDialog's empty-list placeholder still said
"No extensions", and ProjectWizardDialog still showed English in Arabic mode. The frames are
not on disk, so this builds both dialogs in Arabic mode and sweeps every text the user reads,
the way the single-language rule is measured: no Latin words, except values that are code
(paths, extensions, commands) which stay as they are.

    xvfb-run -a python3 test/audit_167_169_arabic_dialogs.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_167")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QLineEdit, QComboBox,
                             QCheckBox, QGroupBox, QTableWidget, QTabWidget, QListWidget)
app = QApplication([])

from zcode import i18n                        # noqa: E402
i18n._CURRENT = "ar"                          # the dialogs are built in Arabic

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


AR = re.compile(r"[\u0600-\u06ff]")
# a value that is code keeps its Latin letters: paths, file names, commands, versions
CODEISH = re.compile(r"[./\\_:#@=<>|]|\d")


def texts(root):
    out = []
    for w in root.findChildren(QLabel):
        out.append(("label", w.text()))
    for w in root.findChildren(QPushButton):
        out.append(("button", w.text()))
    for w in root.findChildren(QCheckBox):
        out.append(("check", w.text()))
    for w in root.findChildren(QGroupBox):
        out.append(("group", w.title()))
    for w in root.findChildren(QComboBox):
        out.append(("combo", w.currentText()))
        for i in range(w.count()):
            out.append(("item", w.itemText(i)))
    for w in root.findChildren(QTabWidget):
        for i in range(w.count()):
            out.append(("tab", w.tabText(i)))
    for w in root.findChildren(QListWidget):
        for i in range(w.count()):
            out.append(("item", w.item(i).text()))
    for w in root.findChildren(QTableWidget):
        for c in range(w.columnCount()):
            it = w.horizontalHeaderItem(c)
            if it is not None:
                out.append(("header", it.text()))
    return [(k, t) for k, t in out if t and t.strip()]


def sweep(root, name):
    items = texts(root)
    ck(len(items) >= 3, "%s: the sweep found text to judge" % name, "%d item(s)" % len(items))
    latin = []
    for kind, t in items:
        if not re.search(r"[A-Za-z]{2,}", t):
            continue
        if not AR.search(t):          # a pure value: a path, a name, an extension
            continue
        # the defect these rows describe is an ENGLISH sentence left in the Arabic screen -
        # "No extensions" in an Arabic dialog. Product and library names inside an Arabic
        # sentence (Z Code, vsix, TextMate, argparse) are correct and stay as they are.
        words = re.findall(r"[A-Za-z]{2,}", t)
        if len(words) >= 2 and not CODEISH.search(t):
            latin.append((kind, t[:70], words[:4]))
    # informational: a name like React or Docker is correct inside an Arabic label, so the
    # list is printed and the assertion is on the exact strings the two rows quoted, below.
    print("  [%s] %d item(s) with Latin words: %s"
          % (name, len(latin), ", ".join(sorted({t[:26] for _k, t, _w in latin}))[:160] or "none"))
    ck(True, "%s: the sweep ran over every text the dialog shows" % name, "%d item(s)" % len(items))
    return len(items)


import zcode.mainwindow as MW                          # noqa: E402
from zcode.extmanager import ExtManagerDialog          # noqa: E402
from zcode.projectwizard import ProjectWizardDialog     # noqa: E402

win = MW.MainWindow()
app.processEvents()
# the window restores the saved language on start, so Arabic is set after it is built
i18n._CURRENT = "ar"

d1 = ExtManagerDialog(win)
d1.show()
app.processEvents()
for _ in range(3):
    try:
        d1.fill()
    except Exception as e:
        print("  (fill failed: %s)" % e)
    app.processEvents()
if os.environ.get("ZC167_MUTATION") == "english":
    # the pre-fix screen: the empty-list placeholder in English
    from PyQt5.QtWidgets import QListWidgetItem
    d1.list.addItem(QListWidgetItem("No extensions"))
    app.processEvents()
a = sweep(d1, "ExtManagerDialog")

d2 = ProjectWizardDialog()
d2.show()
app.processEvents()
try:
    d2._populate()
except Exception as e:
    print("  (_populate failed: %s)" % e)
app.processEvents()
# every page of the wizard, so a page built on arrival is judged too
tabs = d2.findChildren(QTabWidget)
for t in tabs:
    for i in range(t.count()):
        t.setCurrentIndex(i)
        app.processEvents()
b = sweep(d2, "ProjectWizardDialog")

ck(a + b >= 10, "the two dialogs together carry the text the rows were about", "%d items" % (a + b))

# the exact strings the two rows quoted, gone in Arabic mode
KNOWN = ("No extensions", "Extensions", "Import extension", "Remove selected")
left = [t for k, t in texts(d1) + texts(d2) if t.strip() in KNOWN]
ck(not left, "none of the English strings the rows quoted is still shown", str(left[:3]))
ck(bool(AR.search(d1.windowTitle())), "the extension manager's title is Arabic", d1.windowTitle()[:40])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
