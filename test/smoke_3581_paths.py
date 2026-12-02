import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fails = []
def check(n, c):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from PyQt5.QtWidgets import QApplication, QLineEdit
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode import pathcomplete as PC, editor as E
root = tempfile.mkdtemp()
for d in ("alpha/inner", "alpine", "beta"): os.makedirs(os.path.join(root, d))
open(os.path.join(root, "alpha/readme.txt"), "w").write("x")
l = PC.list_entries(root + "/al")
check("lists matching entries", l == [root + "/alpha/", root + "/alpine/"])
check("dirs end with /, files after dirs", PC.list_entries(root + "/alpha/")[:1] == [root + "/alpha/inner/"] and PC.list_entries(root + "/alpha/")[-1].endswith("readme.txt"))
check("dirs_only hides files", all(x.endswith("/") for x in PC.list_entries(root + "/alpha/", True)))
os.environ["HOME"] = root
check("~ expansion keeps ~", "~/alpha/" in PC.list_entries("~/al"))
check("non-path text ignored", PC.list_entries("hello") == [] and PC.list_entries("") == [])
le = QLineEdit(); le.setPlaceholderText("Project folder | مجلد المشروع")
check("path field detected by placeholder", PC.looks_like_path_field(le))
pw = QLineEdit(); pw.setEchoMode(QLineEdit.Password)
check("password field never completed", not PC.looks_like_path_field(pw))
h = QLineEdit(); h.setPlaceholderText("host")
check("host field not treated as path", not PC.looks_like_path_field(h))
PC.attach(le, True); le.show()
le.setText(root + "/al"); le.setCursorPosition(len(le.text()))
QTest.keyClick(le, Qt.Key_Tab)
check("Tab completes common prefix (al -> alp? shared 'al')", le.text().startswith(root + "/al"))
le.setText(root + "/be"); QTest.keyClick(le, Qt.Key_Tab)
check("Tab completes single match and goes deeper", le.text() == root + "/beta/")
# editor
ed = E.CodeEditor(); ed.show()
ed.file_path = os.path.join(root, "x.py")
t = "p = '" + root + "/al"
ed.setText(t); ed.setCursorPosition(0, len(t)); ed._refresh_completion()
check("editor popup lists folder contents", ed._popup.isVisible())
check("editor ghost shows shared completion", ed._ghost_pos is not None)
QTest.keyClick(ed, Qt.Key_Tab); app.processEvents(); time.sleep(0.1); app.processEvents()
line = ed.text(0)
check("editor Tab completed shared prefix without adding a tab", "\t" not in line and line.startswith(t))
t2 = "p = '" + root + "/be"
ed.setText(t2); ed.setCursorPosition(0, len(t2)); ed._refresh_completion()
QTest.keyClick(ed, Qt.Key_Tab); app.processEvents(); time.sleep(0.2); app.processEvents()
check("editor single match completes folder", ed.text(0).rstrip().endswith("/beta/"))
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
