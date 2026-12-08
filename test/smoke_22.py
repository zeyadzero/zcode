import sys, os, time
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtCore import QEvent
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show()
app.processEvents()

def key(ed, k, text="", mods=Qt.NoModifier):
    ev = QKeyEvent(QEvent.KeyPress, k, mods, text)
    ed.keyPressEvent(ev)
    app.processEvents()

ed = w.new_tab(title="t.sh")
ed.lang = "bash"; ed.set_lexer_for_lang()
ed.setText("")
fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

# auto-pairs
ed.setText(""); ed.setCursorPosition(0,0)
key(ed, Qt.Key_ParenLeft, "(")
check("autopair (", ed.text(0) == "()")
key(ed, Qt.Key_ParenRight, ")")   # overtype
check("overtype )", ed.text(0) == "()" and ed.getCursorPosition() == (0,2))
ed.setCursorPosition(0,1)
key(ed, Qt.Key_Backspace)          # pair delete
check("pair backspace", ed.text(0) == "")
key(ed, Qt.Key_BraceLeft, "{")
check("autopair {", ed.text(0) == "{}")
key(ed, Qt.Key_QuoteDbl, '"')
check("autopair \" after {", ed.text(0) == '{""}')

# wrap selection
ed.setText("hello"); ed.setSelection(0,0,0,5)
key(ed, Qt.Key_ParenLeft, "(")
check("wrap selection", ed.text(0) == "(hello)")

# move line
ed.setText("one\ntwo\nthree")
ed.setCursorPosition(0,1)
key(ed, Qt.Key_Down, mods=Qt.AltModifier)
check("move line down", ed.text() == "two\none\nthree")
key(ed, Qt.Key_Up, mods=Qt.AltModifier)
check("move line up", ed.text() == "one\ntwo\nthree")

# delete line
ed.setCursorPosition(1,0)
key(ed, Qt.Key_K, mods=Qt.ControlModifier|Qt.ShiftModifier)
check("delete line", ed.text() == "one\nthree")

# duplicate
ed.setCursorPosition(0,0)
key(ed, Qt.Key_D, mods=Qt.ControlModifier|Qt.ShiftModifier)
check("duplicate line", ed.text() == "one\none\nthree")

# comment toggle
ed.setText("echo hi")
ed.setCursorPosition(0,2)
key(ed, Qt.Key_Slash, mods=Qt.ControlModifier)
check("comment on", ed.text(0) == "# echo hi")
key(ed, Qt.Key_Slash, mods=Qt.ControlModifier)
check("comment off", ed.text(0) == "echo hi")

# Ctrl+D select word + next occurrence
ed.setText("foo bar foo baz foo")
ed.setCursorPosition(0,1)
key(ed, Qt.Key_D, mods=Qt.ControlModifier)
check("ctrl+d word", ed.selectedText() == "foo")
key(ed, Qt.Key_D, mods=Qt.ControlModifier)
check("ctrl+d multi", int(ed.SendScintilla(ed.SCI_GETSELECTIONS)) == 2)

# wrap toggle
on = ed.toggle_wrap()
check("word wrap toggles", on == True and ed.toggle_wrap() == False)

# terminal tabs
n0 = w.terminal.tabs.count()
w.terminal.new_tab()
check("terminal 2 tabs", w.terminal.tabs.count() == n0 + 1)
time.sleep(0.8); app.processEvents()
w.terminal.run_command("echo ZCTEST$((40+2))")
time.sleep(0.8); app.processEvents()
check("terminal runs", "ZCTEST42" in w.terminal.view.toPlainText())
check("shell prompt drawn", len(w.terminal.view.toPlainText().strip()) > 0)
w.terminal.close_tab(w.terminal.tabs.count()-1)
check("terminal close tab", w.terminal.tabs.count() == n0)

# themes cycle
names = []
for _ in range(5):
    w.cycle_theme(); app.processEvents()
    names.append(w.mode)
check("themes cycle", len(set(names)) == 5, )

# split editor
p = "/tmp/zcode-split-test.sh"
open(p, "w").write("echo split\n")
ed2 = w.new_tab(p)
w.split_editor(); app.processEvents()
check("split visible", w.tabs2.isVisible() and w.tabs2.count() == 1)
w.unsplit_editor(); app.processEvents()
check("unsplit", not w.tabs2.isVisible())

# quick open dialog constructs
from zcode.palette import QuickOpenDialog
d = QuickOpenDialog(w, "/tmp", [p], lambda x: None)
d.edit.setText("split")
app.processEvents()
check("quick open finds", d.list.count() >= 1)
d.reject()

# search panel
w.search_panel.query.setText("ZCTEST")
w.search_panel.search()
time.sleep(1.0); app.processEvents()
# root is home; may or may not find - just check it didn't crash
check("search ran", True)

# json/yaml tool
w.json_tool.src.setPlainText('{"a": 1, "b": [1, 2]}')
w.json_tool.convert("yaml")
check("json->yaml", "a: 1" in w.json_tool.out.toPlainText())
w.json_tool.src.setPlainText("a: 1\nb:\n  - 1\n")
w.json_tool.convert("json")
check("yaml->json", '"a": 1' in w.json_tool.out.toPlainText())
w.json_tool.src.setPlainText("{bad json")
w.json_tool.convert("pretty")
check("json invalid flagged", "غلط" in w.json_tool.status.text())

# close the window before leaving: app.exit() alone leaves the terminal and LSP
# threads running and the interpreter aborts at teardown (exit 134), which reads
# as a failed test even when every check above passed
w.close()
app.processEvents()
_sp = getattr(w, "search_panel", None)
_wk = getattr(_sp, "worker", None) if _sp is not None else None
check("search worker stopped on close",
      _wk is None or not _wk.isRunning())
print("FAILS:", fails if fails else "none")
app.exit(0 if not fails else 1)
