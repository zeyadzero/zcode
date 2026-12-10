"""Row 73 / row 223: the note editor shows source left to right, always.

Zeyad's decision (10 Dec 03:29): the editor is LTR always, with no per-line
direction detection, because it shows Markdown, code and commands. The order is
measured on the laid-out line, not read off the text: a line with an Arabic word
and a path has to put the brackets and the path where they were written."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3996_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
from zcode.i18n import install_guards, apply_language; install_guards()
from zcode.vaultui import VaultPage

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

LINE = "![شكل](assets/شكل.png)"
root = tempfile.mkdtemp(prefix="vault3996_")
open(os.path.join(root, "note.md"), "w", encoding="utf-8").write(LINE + "\n\nنص عربي عادي\n")

def visual_x(editor, idx, line_no=0):
    """Where character `idx` of line `line_no` lands, laid out the way the editor does."""
    doc = editor.document()
    blk = doc.findBlockByNumber(line_no)
    lay = blk.layout()
    ln = lay.lineForTextPosition(idx) if hasattr(lay, "lineForTextPosition") else lay.createLine()
    x = ln.cursorToX(idx)
    return x[0] if isinstance(x, tuple) else x

p = VaultPage(root=root); p.resize(1000, 640); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.3)
p.refresh(); p.open_note("note.md"); app.processEvents(); time.sleep(0.2)

ed = p.editor
opt = ed.document().defaultTextOption()
chk("the document's own base direction is left to right",
    opt.textDirection() == Qt.LeftToRight, opt.textDirection())
chk("and the widget is laid out left to right", ed.layoutDirection() == Qt.LeftToRight, ed.layoutDirection())
chk("the line is there as written", LINE in ed.toPlainText(), ed.toPlainText()[:40])

x_bang = visual_x(ed, 0)          # the "!" at the start of the line
x_close = visual_x(ed, len(LINE) - 1)   # the ")" at the end
chk("the line starts at the left edge of the text", abs(x_bang - ed.document().documentMargin()) < 2.0,
    "x=%.1f margin=%.1f" % (x_bang, ed.document().documentMargin()))
chk("and the closing bracket really sits to the right of the opening one",
    x_close > x_bang, "x(!)=%.1f x())=%.1f" % (x_bang, x_close))

# the same measurement with the window in Arabic: the editor must not follow it
apply_language(p, "ar"); app.processEvents(); time.sleep(0.2)
chk("in an Arabic window the editor is still left to right",
    ed.document().defaultTextOption().textDirection() == Qt.LeftToRight,
    ed.document().defaultTextOption().textDirection())
x_bang2 = visual_x(ed, 0); x_close2 = visual_x(ed, len(LINE) - 1)
chk("and the bracket order still holds", x_close2 > x_bang2, "x(!)=%.1f x())=%.1f" % (x_bang2, x_close2))
p.grab().save("/downloads/reports/r73-editor-ltr.png")

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
