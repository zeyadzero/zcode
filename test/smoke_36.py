"""3.6.0 smoke: TODO tree, outline, bookmarks, line ops, indent convert."""
import os, sys, tempfile, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import todopanel, outlinepanel
from zcode.editor import CodeEditor

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

# TODO scan
d = tempfile.mkdtemp()
open(os.path.join(d, "a.py"), "w").write("# TODO: fix this\nx = 1  # FIXME later\n")
os.makedirs(os.path.join(d, "node_modules"))
open(os.path.join(d, "node_modules", "b.js"), "w").write("// TODO: skip me\n")
hits = todopanel.scan_todos(d)
check("todo scan finds tags", len(hits) == 2 and {h[2] for h in hits} == {"TODO", "FIXME"})
check("todo skips node_modules", all("node_modules" not in h[0] for h in hits))
tp = todopanel.TodoPanel(lambda: d, lambda p, l: None)
tp.scan()
# Row 308 moved the scan onto a QThread: scan() returns while the walk is still
# running, and the tree fills when the worker emits `done`. The check used to read
# the tree on the next line, so it measured the empty panel the thread was about to
# fill. Wait for the panel to fill (or for the worker to end), then measure.
_t0 = time.time()
while time.time() - _t0 < 10:
    app.processEvents()
    if tp.tree.topLevelItemCount() >= 2 or tp._worker is None:
        break
    time.sleep(0.02)
check("todo panel fills", tp.tree.topLevelItemCount() == 2)

# outline
rows = outlinepanel.outline("python", "class A:\n    def m(self):\n        pass\n\ndef f():\n    pass\n")
check("outline python nesting", [r[2] for r in rows] == ["A", "m", "f"] and rows[1][0] == 1)
rows = outlinepanel.outline("js", "const add = (a,b) => a+b;\nclass C {}\n")
check("outline js", {r[2] for r in rows} == {"add", "C"})
op = outlinepanel.OutlinePanel()
op.set_symbols("/t/a.py", rows)
check("outline panel tree", op.tree.topLevelItemCount() >= 1)

# bookmarks
ed = CodeEditor()
ed.setText("l1\nl2\nl3\nl4\n")
ed.toggle_bookmark(1)
ed.toggle_bookmark(3)
check("bookmark lines", ed.bookmark_lines() == [1, 3])
ed.toggle_bookmark(1)
check("bookmark toggle off", ed.bookmark_lines() == [3])
ed.SendScintilla(ed.SCI_GOTOLINE, 3)
ed.next_bookmark(backwards=False)
check("next bookmark wraps", ed.getCursorPosition()[0] == 3)

# line ops
ed.setText("a\nb\nc\n")
ed.SendScintilla(ed.SCI_GOTOLINE, 1)
ed.duplicate_line()
check("duplicate line", ed.text().splitlines() == ["a", "b", "b", "c"])
ed.setText("a\nb\nc\n")
ed.setSelection(1, 0, 1, 1)
ed.move_lines(down=True)
check("move line down", ed.text().splitlines() == ["a", "c", "b"])
ed.setSelection(1, 0, 1, 1)
ed.move_lines(down=False)
check("move line up", ed.text().splitlines() == ["c", "a", "b"])

# indent convert
ed.setText("\tx = 1\n\t\ty = 2\n")
ed.convert_indentation(True, 4)
check("tabs to spaces", ed.text() == "    x = 1\n        y = 2\n")
ed.convert_indentation(False, 4)
check("spaces to tabs", ed.text() == "\tx = 1\n\t\ty = 2\n")

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
