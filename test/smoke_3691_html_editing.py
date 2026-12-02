"""3.69.0: HTML editing experience, tested with REAL key events through the
widget (not just the completion function):
- typing < shows the tag list; typing h keeps filtering (html, head, h1...)
- typing <div> auto-inserts </div> with the cursor between
- void elements (br, img, input...) get NO closing tag
- self-closed <foo/> gets NO closing tag
- typing </ auto-completes the nearest unclosed tag
- Emmet: div.wrap>ul>li*3 + Tab expands
- XML: every tag closes (no void list); PHP code (a > b) is untouched
"""
import os, sys
sys.path.insert(0, "src")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.editor import CodeEditor

fails = []
def check(name, cond, extra=""):
    print("ok" if cond else "FAIL", name, extra)
    if not cond:
        fails.append(name)

def make(lang):
    ed = CodeEditor()
    ed.set_lang(lang)
    ed.set_lexer_for_lang()
    ed.resize(800, 600)
    ed.show()
    app.processEvents()
    return ed

def type_text(ed, s):
    for ch in s:
        QTest.keyClick(ed, ch)
        app.processEvents()

# 1) tag list on < and filtering on <h
ed = make("html")
QTest.keyClick(ed, "<")
app.processEvents()
check("< shows tag popup", ed._popup.isVisible() and ed._popup.count() > 10)
QTest.keyClick(ed, "h")
app.processEvents()
items = [ed._popup.item(i).text() for i in range(ed._popup.count())]
check("<h filters to h* tags", ed._popup.isVisible() and any("html" in i for i in items) and any("h1" in i for i in items), str(items[:6]))
ed._popup.hide_popup()
ed.clear()
ed.deleteLater()

# 2) auto-close on >
ed = make("html")
type_text(ed, "<div>")
check("<div> auto-closes", ed.text() == "<div></div>", repr(ed.text()))
line, idx = ed.getCursorPosition()
check("cursor between tags", ed.text(line)[:idx].endswith("<div>"))
type_text(ed, "hello")
check("typed content lands inside", ed.text() == "<div>hello</div>", repr(ed.text()))
ed.deleteLater()

# 3) void elements: no close
for v in ("br", "img", "input", "hr"):
    ed = make("html")
    type_text(ed, "<%s>" % v)
    check("<%s> stays unclosed (void)" % v, ed.text() == "<%s>" % v, repr(ed.text()))
    ed.deleteLater()

# 4) self-closed: no close
ed = make("html")
type_text(ed, "<custom/>")
check("<custom/> stays (self-closed)", ed.text() == "<custom/>", repr(ed.text()))
ed.deleteLater()

# 5) nested + nearest-unclosed on </
ed = make("html")
type_text(ed, "<div><p>text")
check("nested opens", ed.text() == "<div><p>text</p></div>", repr(ed.text()))
# now close the p manually via </
line, idx = ed.getCursorPosition()
ed.setCursorPosition(line, idx - len("text") + 4)  # right after <p>
app.processEvents()
ed2 = make("html")
type_text(ed2, "<ul><li>x")
ed2.clear()
type_text(ed2, "<div><span>x</")
check("</ completes nearest unclosed (span)", ed2.text() == "<div><span>x</span></div>", repr(ed2.text()))
ed2.deleteLater()
ed.deleteLater()

# 6) Emmet
ed = make("html")
type_text(ed, "div.wrap>ul>li*3")
QTest.keyClick(ed, Qt.Key_Tab)
app.processEvents()
check("emmet expands", ed.text() == '<div class="wrap"><ul><li></li><li></li><li></li></ul></div>', repr(ed.text()))
ed.deleteLater()
ed = make("html")
type_text(ed, "table>tr*2>td")
QTest.keyClick(ed, Qt.Key_Tab)
app.processEvents()
check("emmet nested counts", ed.text() == "<table><tr><td></td></tr><tr><td></td></tr></table>", repr(ed.text()))
ed.deleteLater()

# 7) XML: no void list, everything closes
ed = make("xml")
type_text(ed, "<br>")
check("xml closes even br", ed.text() == "<br></br>", repr(ed.text()))
ed.deleteLater()
ed = make("xml")
type_text(ed, "<foo/>")
check("xml self-closed stays", ed.text() == "<foo/>", repr(ed.text()))
ed.deleteLater()

# 8) PHP code untouched: a > b must not close
ed = make("php")
type_text(ed, "if ($a > $b)")
check("php comparison untouched", ed.text() == "if ($a > $b)", repr(ed.text()))
ed.deleteLater()

# 9) no double-close when closing tag already present
ed = make("html")
ed.setText("<div></div>")
ed.setCursorPosition(0, len("<div"))
ed.setCursorPosition(0, len("<div>"))
app.processEvents()
# simulate retyping > at the end of <div>
line, idx = ed.getCursorPosition()
ed.SendScintilla(ed.SCI_SETCURRENTPOS, len("<div"))
type_text(ed, ">")
check("no double close before existing </div>", ed.text() == "<div></div>", repr(ed.text()))
ed.deleteLater()

# 10) non-markup language untouched
ed = make("python")
type_text(ed, "if a > b:")
check("python > untouched", ed.text() == "if a > b:", repr(ed.text()))
ed.deleteLater()

# 11) vue behaves like html
ed = make("vue")
type_text(ed, "<template>")
check("vue auto-closes", ed.text() == "<template></template>", repr(ed.text()))
ed.deleteLater()

print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
