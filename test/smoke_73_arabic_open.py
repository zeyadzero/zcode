"""Row 73: a pure Arabic file opens in the text view, and code stays in the editor.

Opens through the real window, not the widget: open_path decides, the tab carries
the file, Ctrl+S (save_current) writes it, and a Python file with one Arabic string
still opens in the code editor.

Run: xvfb-run -a python3 test/smoke_73_arabic_open.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication

from zcode.arabicview import ArabicTextEdit
from zcode.editor import CodeEditor
from zcode.mainwindow import MainWindow

fails = 0


def chk(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails += 1


app = QApplication(sys.argv)
w = MainWindow()
w.resize(1200, 800)
w.show()
app.processEvents()

d = tempfile.mkdtemp()
arabic = os.path.join(d, "ملاحظات.txt")
with open(arabic, "w", encoding="utf-8") as f:
    f.write("سطر عربي كامل\nسطر تاني\n")

w.open_path(arabic)
app.processEvents()
view = w._current_arabic_view()
chk("a pure Arabic file opens in the text view", isinstance(view, ArabicTextEdit))
chk("the tab carries the text", isinstance(view, ArabicTextEdit) and view.toPlainText() == "سطر عربي كامل\nسطر تاني\n")
chk("the tab title is the file name", w._group_of(view).tabText(w._group_of(view).indexOf(view)) == "ملاحظات.txt")

from PyQt5.QtGui import QTextCursor
# a real edit: setPlainText replaces the document and leaves it unmodified, so typing is
# what a user does and what the tab has to notice
view.moveCursor(QTextCursor.End)
view.insertPlainText("سطر عربي اتعدل\n")
app.processEvents()
chk("the tab marks the edit", w._group_of(view).tabText(w._group_of(view).indexOf(view)).startswith("*"))
w.save_current()
app.processEvents()
with open(arabic, encoding="utf-8") as f:
    disk = f.read()
chk("save_current writes the edit to disk", disk == "سطر عربي كامل\nسطر تاني\nسطر عربي اتعدل\n")
chk("the tab is clean after save", not w._group_of(view).tabText(w._group_of(view).indexOf(view)).startswith("*"))

code = os.path.join(d, "app.py")
with open(code, "w", encoding="utf-8") as f:
    f.write("msg = 'مرحبا'\nprint(msg)\n")
w.open_path(code)
app.processEvents()
chk("code with an Arabic string but Latin line starts stays in the code editor",
    isinstance(w.current_editor(), CodeEditor))
chk("and no text view was opened for it", w._current_arabic_view() is None)

commented = os.path.join(d, "app2.py")
with open(commented, "w", encoding="utf-8") as f:
    f.write("x = 1\n# تعليق عربي\nprint(x)\n")
w.open_path(commented)
app.processEvents()
chk("a code file with one Arabic comment line opens in the text view",
    isinstance(w._current_arabic_view(), ArabicTextEdit))
chk("and that file keeps its text", w._current_arabic_view().toPlainText() == "x = 1\n# تعليق عربي\nprint(x)\n")

# the explicit switch: text, cursor and the unsaved state come across
w.open_path(arabic)
app.processEvents()
view = w._current_arabic_view()
view.moveCursor(QTextCursor.End)
view.insertPlainText("سطر جديد\n")
app.processEvents()
before = view.toPlainText()
modified_before = view.document().isModified()
view.switch_requested.emit()
app.processEvents()
ed = w.current_editor()
chk("the switch lands in the code editor", isinstance(ed, CodeEditor))
chk("the text came across", isinstance(ed, CodeEditor) and ed.text() == before)
chk("the unsaved edit is still unsaved", isinstance(ed, CodeEditor) and ed.isModified() == modified_before)
with open(arabic, encoding="utf-8") as f:
    chk("switching views saved nothing to disk", f.read() != before)
chk("the text view tab is gone", w._current_arabic_view() is None)

print("FAILS", fails)
sys.exit(1 if fails else 0)
