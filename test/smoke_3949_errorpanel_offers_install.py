"""Row 71: a missing package offers its install at the moment the import fails.

The panels got buttons, but a runtime failure still left the user to read the
sentence and hunt for it. The error panel already knows which module is missing
(errors.py py_module rule), so it must offer that install right there: the same
dialog, the same plan_for/run/verify, one click after the failure.
"""
import os, sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "test"))

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode import errorpanel, installdialog
import installcheck

opened = []
installdialog.InstallDialog = lambda hint, parent=None: opened.append((hint, parent))

MISSING = {
    "line": 3, "file": "/tmp/app.py", "lang": "python",
    "msg": "ModuleNotFoundError: No module named 'requests'",
}
TYPO = {"line": 9, "file": "/tmp/app.py", "lang": "python",
        "msg": "NameError: name 'reponse' is not defined"}

fails = 0


def check(cond, msg):
    global fails
    if not cond:
        print("FAIL " + msg)
        fails += 1


p = errorpanel.ErrorPanel()
p.resize(760, 420)
p.show()
p.set_errors([MISSING, TYPO])
app.processEvents()

btn = getattr(p, "install_btn", None)
check(btn is not None, "the error panel has no install button at all")
if btn is not None:
    check(btn.isVisible(), "a missing package is selected but the install offer is hidden")
    check(installcheck.on_screen(p, btn),
          "install offer is not on screen inside the panel: %s" % (installcheck.where(p, btn),))
    btn.click()
    app.processEvents()
    check(len(opened) == 1, "clicking the offer opened %d dialogs, expected 1" % len(opened))
    if opened:
        check(opened[0][0] == "pip install requests",
              "the dialog was handed %r, expected 'pip install requests'" % (opened[0][0],))

# the message says the command is "below", so the command has to be below it and copyable
line = getattr(p, "cmd_line", None)
check(line is not None, "the panel has no copyable command line under the message")
if line is not None:
    check(line.isVisible(), "the missing-package message says 'below' but no command line is shown")
    check(line.text() == "pip install requests",
          "the copyable line reads %r, expected 'pip install requests'" % (line.text(),))
    check(line.isReadOnly(), "the command line is editable; it is meant to be copied")

p.tree.setCurrentItem(p.tree.topLevelItem(1))   # the NameError row
app.processEvents()
btn2 = getattr(p, "install_btn", None)
check(btn2 is None or not btn2.isVisible(), "a name typo still offers an install")
line2 = getattr(p, "cmd_line", None)
check(line2 is None or not line2.isVisible(), "a name typo still shows a command line")

print("%d checks, %d failed" % (11, fails))
sys.exit(1 if fails else 0)
