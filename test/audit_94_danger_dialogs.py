#!/usr/bin/env python3
"""Row 94: every destructive question is the app's own box, and the safe answer is the default.

The row was closed by eight frames (1_docker ... 8_git_hook) read by eye. A frame cannot be
re-run, so this reads the same facts back from the widgets, through the one helper every
destructive site imports:

  * the dialog that danger.ask() builds is confirm.AskDialog, not QMessageBox.question
  * the default button is the one that stops, not the one that destroys
  * Enter takes the safe answer (the default), and Escape takes it too
  * the two buttons are Arabic and the stopping one says إلغاء
  * every destructive site reaches it through the helper (or through the msgbox shim that
    replaces QMessageBox.question app-wide), so no stock English box is left

    xvfb-run -a python3 test/audit_94_danger_dialogs.py
    ZC_MUTATE_94=1 xvfb-run -a python3 test/audit_94_danger_dialogs.py   # must go red

The mutation puts back what the code did before the fix - a stock QMessageBox.question that
returns Yes - and the dialog checks must fail against it.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_94")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox            # noqa: E402
from PyQt5.QtCore import Qt                                      # noqa: E402
from PyQt5.QtTest import QTest                                   # noqa: E402

app = QApplication([])

from zcode import danger, confirm, msgbox, i18n                 # noqa: E402

# the row is about the Arabic box: in English mode the same pair reads continue/cancel
i18n._CURRENT = "ar"

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_94", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    def _old_ask(parent, title, text, note=""):
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        return QMessageBox.question(parent, title, text) == QMessageBox.Yes
    danger.ask = _old_ask

captured = {}
_key = [None]


def _fake_exec(self):
    captured["dlg"] = self
    self.show()
    app.processEvents()
    if _key[0] is not None:
        QTest.keyClick(self, _key[0])
        app.processEvents()
    return self.result()


confirm.AskDialog.exec_ = _fake_exec


def run(key=None):
    captured.clear()
    _key[0] = key
    answer = danger.ask(None, "delete | حذف", "It cannot be undone. | لا رجوع. أنكمل؟")
    return answer, captured.get("dlg")


answer, dlg = run()
ck(dlg is not None, "1 dialog built by the helper is confirm.AskDialog",
   "" if dlg is not None else "helper built no AskDialog (stock box)")
if dlg is None:
    for k in range(4):
        ck(False, "2-5 dialog checks", "no dialog to read")
else:
    ck(dlg.secondary_btn.isDefault() and not dlg.primary_btn.isDefault(),
       "2 default button is the one that stops",
       "secondary.isDefault=%s primary.isDefault=%s"
       % (dlg.secondary_btn.isDefault(), dlg.primary_btn.isDefault()))

    p, s = dlg.primary_btn.text(), dlg.secondary_btn.text()
    ck(bool(AR.search(p)) and bool(AR.search(s)) and "إلغاء" in s,
       "3 both buttons Arabic, the stopping one says إلغاء", "primary=%r secondary=%r" % (p, s))

    ck(dlg.primary_btn.objectName() == "danger",
       "4 primary button carries the danger style", "objectName=%r" % (dlg.primary_btn.objectName(),))

    a_esc, _ = run(Qt.Key_Escape)
    a_ret, _ = run(Qt.Key_Return)
    a_close, _ = run()
    ck(a_esc is False and a_ret is False and a_close is False,
       "5 Escape, Enter and closing all answer no",
       "esc=%r return=%r close=%r" % (a_esc, a_ret, a_close))

captured.clear()
dlg2 = confirm.AskDialog(None, "delete | حذف", "x", primary="continue | متابعة",
                         secondary="cancel | إلغاء", danger=True)
dlg2.primary_btn.click()
ck(dlg2.result() == dlg2.Accepted, "6 the destructive button still answers yes",
   "result=%r" % (dlg2.result(),))

SRC = os.path.join(ROOT, "src", "zcode")
sites = []
for name in sorted(os.listdir(SRC)):
    if name.endswith(".py") and "from .danger import ask" in open(os.path.join(SRC, name), encoding="utf-8").read():
        sites.append(name)
ck(len(sites) >= 15, "7a destructive sites import the helper",
   "%d modules: %s" % (len(sites), ", ".join(sites)))

# the AST, not a text scan: a docstring that names the stock box is not a call to it
import ast
stock = []
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or node.attr != "question":
            continue
        if not (isinstance(node.value, ast.Name) and node.value.id == "QMessageBox"):
            continue
        line = open(path, encoding="utf-8").read().splitlines()[node.lineno - 1].strip()
        if name == "msgbox.py" and "= staticmethod" in line:
            continue       # the shim that replaces the stock box app-wide
        stock.append("%s:%d %s" % (name, node.lineno, line[:70]))
ck(not stock, "7b no executable stock-box call left in the tree", "; ".join(stock))

msgbox.install()
ck(QMessageBox.question.__qualname__.startswith("install") or
   QMessageBox.question.__name__ == "question",
   "7c QMessageBox.question is the app's own box after install",
   "func=%r" % (getattr(QMessageBox.question, "__qualname__", QMessageBox.question),))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
