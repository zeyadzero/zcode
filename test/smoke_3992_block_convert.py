"""Row 223: the block under the caret changes kind without being retyped.

Ctrl+1/2/3 make it a heading, Ctrl+Shift+0 a paragraph, Ctrl+Shift+Q a quote,
Ctrl+Shift+T a to-do, Ctrl+Shift+B a bullet. The words are kept, the old prefix
comes off, and a blank block converts to nothing."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3992_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultui import VaultPage
from zcode import pages

def conv(text, pos, kind):
    """convert_block, but a None answer becomes ("", 0) so a red run reports failures."""
    got = pages.convert_block(text, pos, kind)
    return got if got else ("", 0)

def firstline(t):
    return (t or "").split("\n")[0]

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

# --- the helper on its own
t = "مقدمة\n\nفقرة تانية\nسطر تاني\n"
new, pos = conv(t, 0, "heading1")
chk("a paragraph becomes a heading with its words", new.startswith("# مقدمة"), new.split("\n")[0])
chk("the caret stays on the same line", new[:pos].count("\n") == 0, pos)
new2, _ = conv(new, 2, "paragraph")
chk("and back to a paragraph", new2.startswith("مقدمة"), new2.split("\n")[0])
new3, _ = conv(t, t.index("فقرة"), "todo")
chk("a two-line block becomes two to-dos", new3.count("- [ ] ") == 2, new3.replace("\n", "\\n"))
chk("the blank line between blocks is untouched", "\n\n" in new3, "ok")
chk("a to-do becomes a quote", conv("- [ ] مهمة\n", 3, "quote")[0] == "> مهمة\n",
    conv("- [ ] مهمة\n", 3, "quote")[0])
chk("a heading becomes a bullet", conv("## عنوان\n", 4, "bullet")[0] == "- عنوان\n",
    conv("## عنوان\n", 4, "bullet")[0])
chk("a blank block converts to nothing", pages.convert_block("\n\n", 0, "heading1") is None)
chk("an unknown kind is refused", pages.convert_block("نص\n", 1, "table") is None)
chk("the kinds are read off the prefixes",
    (pages.block_kind("- [ ] x"), pages.block_kind("1. y"), pages.block_kind("### z"), pages.block_kind("نص"))
    == ("todo", "number", "heading3", "paragraph"),
    (pages.block_kind("- [ ] x"), pages.block_kind("1. y"), pages.block_kind("### z")))

# --- and through the real editor, with real keys
root = tempfile.mkdtemp(prefix="vault3992_")
open(os.path.join(root, "note.md"), "w", encoding="utf-8").write("مقدمة\n\nفقرة تانية\n")
p = VaultPage(root=root); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.25)
p.open_note("note.md"); app.processEvents(); time.sleep(0.2)
cur = p.editor.textCursor(); cur.setPosition(0); p.editor.setTextCursor(cur)
QTest.keyClick(p.editor, Qt.Key_1, Qt.ControlModifier); app.processEvents(); time.sleep(0.1)
chk("Ctrl+1 makes the first block a heading", p.editor.toPlainText().startswith("# مقدمة"), p.editor.toPlainText().split("\n")[0])
chk("the strip says what it became", ("heading 1" in p.status.text()) or ("عنوان ١" in p.status.text()), p.status.text())
QTest.keyClick(p.editor, Qt.Key_2, Qt.ControlModifier); app.processEvents(); time.sleep(0.1)
chk("Ctrl+2 replaces the heading, not stacks it", p.editor.toPlainText().startswith("## مقدمة"), p.editor.toPlainText().split("\n")[0])
QTest.keyClick(p.editor, Qt.Key_0, Qt.ControlModifier | Qt.ShiftModifier); app.processEvents(); time.sleep(0.1)
chk("Ctrl+Shift+0 goes back to a paragraph", p.editor.toPlainText().startswith("مقدمة"), p.editor.toPlainText().split("\n")[0])
t2 = p.editor.toPlainText()
cur = p.editor.textCursor(); cur.setPosition(t2.index("فقرة") + 3); p.editor.setTextCursor(cur)
QTest.keyClick(p.editor, Qt.Key_T, Qt.ControlModifier | Qt.ShiftModifier); app.processEvents(); time.sleep(0.1)
chk("Ctrl+Shift+T makes the second block a to-do", "- [ ] فقرة تانية" in p.editor.toPlainText(), p.editor.toPlainText().replace("\n", "\\n"))
chk("the first block is untouched", p.editor.toPlainText().startswith("مقدمة"), p.editor.toPlainText().split("\n")[0])
QTest.keyClick(p.editor, Qt.Key_Q, Qt.ControlModifier | Qt.ShiftModifier); app.processEvents(); time.sleep(0.1)
chk("Ctrl+Shift+Q turns it into a quote", "> فقرة تانية" in p.editor.toPlainText(), p.editor.toPlainText().replace("\n", "\\n"))
chk("the words survived every change", p.editor.toPlainText().count("فقرة تانية") == 1, p.editor.toPlainText().replace("\n", "\\n"))

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
