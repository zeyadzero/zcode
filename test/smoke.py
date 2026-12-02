"""Visual smoke test for Z Code under Xvfb: drives the app, screenshots states."""
import os, sys, time, tempfile, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# sample project dir
root = tempfile.mkdtemp(prefix="zcode-test-")
os.makedirs(os.path.join(root, "subdir"), exist_ok=True)
open(os.path.join(root, "test.sh"), "w").write("#!/bin/bash\n")
open(os.path.join(root, "Dockerfile"), "w").write("FROM ubuntu\n")
open(os.path.join(root, "notes.md"), "w").write("# hi\n")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QTimer, QPoint
from PyQt5.QtTest import QTest
from PyQt5.QtGui import QKeySequence

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

w = MainWindow(root)
w.resize(1440, 900)
w.show()
w.activateWindow()
w.raise_()
out = os.path.join(os.path.dirname(__file__), "shots")
os.makedirs(out, exist_ok=True)

def shot(name):
    app.processEvents()
    time.sleep(0.15)
    app.processEvents()
    pix = w.grab()
    pix.save(os.path.join(out, name + ".png"))
    # also grab popup if visible
    ed = w.current_editor()
    if ed and ed._popup.isVisible():
        ed._popup.grab().save(os.path.join(out, name + "-popup.png"))
    print("shot:", name)

def type_keys(text):
    QTest.keyClicks(w.current_editor(), text)
    app.processEvents()
    time.sleep(0.2)
    app.processEvents()

def step(fn):
    QTimer.singleShot(0, fn)

steps = []

def s1():
    # open test.sh and type to trigger ghost + popup
    w.open_path(os.path.join(root, "test.sh"))
    ed = w.current_editor()
    ed.setFocus()
    QTest.keyClick(ed, Qt.Key_End)  # end of line 1
    QTest.keyClick(ed, Qt.Key_Return)
    type_keys("dock")
    shot("01-ghost-popup")

def s2():
    # Tab accepts ghost, no tab space
    ed = w.current_editor()
    QTest.keyClick(ed, Qt.Key_Tab)
    app.processEvents(); time.sleep(0.15); app.processEvents()
    print("TEXT AFTER TAB:", repr(ed.text()))
    shot("02-after-tab")

def s3():
    # new line, tab with no suggestions -> real indent
    ed = w.current_editor()
    QTest.keyClick(ed, Qt.Key_End)
    QTest.keyClick(ed, Qt.Key_Return)
    QTest.keyClick(ed, Qt.Key_Escape)
    QTest.keyClick(ed, Qt.Key_Tab)
    app.processEvents()
    type_keys("cat " + root + "/")
    shot("03-path-dropdown")

def s4():
    ed = w.current_editor()
    QTest.keyClick(ed, Qt.Key_Down)  # move in the list
    QTest.keyClick(ed, Qt.Key_Tab)  # accept selected dir entry
    app.processEvents(); time.sleep(0.2); app.processEvents()
    print("TEXT AFTER PATH TAB:", repr(ed.text().splitlines()[-1]))
    shot("04-path-accepted")

def s5():
    # terminal run + focus nav
    w._focus_terminal()
    w.terminal.run_command("echo z-code-works && pwd")
    time.sleep(0.6)
    app.processEvents()
    shot("05-terminal")

def s6():
    # tools panel visible
    w.tools_dock.show()
    w.tools_dock.raise_()
    shot("06-tools")

def s7():
    w.toggle_theme()
    app.processEvents(); time.sleep(0.2); app.processEvents()
    shot("07-light")
    w.toggle_theme()

def s8():
    ed = w.current_editor()
    ed.setFocus()
    app.processEvents()
    w._focus_step(-1)  # editor -> explorer
    shot("08-focus-explorer")
    print("focus on tree:", w.explorer.tree.hasFocus(), "fw:", QApplication.focusWidget())

def done():
    print("ROOT:", root)
    app.exit(0)

for i, fn in enumerate([s1, s2, s3, s4, s5, s6, s7, s8, done]):
    QTimer.singleShot(600 * (i + 1), fn)

sys.exit(app.exec_())
