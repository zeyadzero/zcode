"""Row 73: the Arabic text view draws what the code editor does not.

Two measurements and one round trip:
  - QsciScintilla with the same Arabic line: ink 0 (the defect this view exists for)
  - ArabicTextEdit with the same line: ink > 100, on its own background
  - open a pure Arabic file, edit it, save it, read it back from disk unchanged
  - a Python file with one Arabic string is still code, not text

Run: xvfb-run -a python3 test/smoke_73_arabic_view.py
"""
import os
import sys
import tempfile
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest
from PyQt5.Qsci import QsciScintilla

from zcode.arabicview import ArabicTextEdit, looks_arabic

TEXT = "سطر عربي كامل"
fails = 0


def chk(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails += 1


def ink(widget, path=None):
    """Ink counted against the frame's own background, caret and margin excluded."""
    if hasattr(widget, "setCaretLineVisible"):
        widget.setCaretLineVisible(False)
        widget.setCaretWidth(0)
        widget.setCursorPosition(0, 0)
    target = widget.viewport() if hasattr(widget, "viewport") else widget
    img = target.grab().toImage()
    if path:
        img.save(path)
    counts = Counter()
    for y in range(img.height()):
        for x in range(img.width()):
            counts[img.pixel(x, y) & 0xFFFFFF] += 1
    bg = counts.most_common(1)[0][0]
    b = ((bg >> 16) & 255, (bg >> 8) & 255, bg & 255)
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixel(x, y)
            p = ((px >> 16) & 255, (px >> 8) & 255, px & 255)
            if max(abs(p[0] - b[0]), abs(p[1] - b[1]), abs(p[2] - b[2])) > 60:
                n += 1
    return n


app = QApplication(sys.argv)

sci = QsciScintilla()
sci.resize(700, 140)
sci.setUtf8(True)
sci.show()
QTest.qWaitForWindowActive(sci, 1500)
QTest.qWait(200)
sci.setText(TEXT)
QTest.qWait(300)
sci_ink = ink(sci, "/downloads/row73-view-codeeditor.png")

view = ArabicTextEdit()
view.resize(700, 140)
view.show()
QTest.qWaitForWindowActive(view, 1500)
QTest.qWait(300)
view.setPlainText(TEXT)
QTest.qWait(300)
view_ink = ink(view, "/downloads/row73-view-arabicview.png")

print("code editor ink:", sci_ink, "| arabic view ink:", view_ink)
chk("the code editor draws nothing for a pure Arabic line", sci_ink < 20)
chk("the Arabic view draws it", view_ink > 100)

# open, edit, save, read back from disk
d = tempfile.mkdtemp()
path = os.path.join(d, "نص.txt")
with open(path, "w", encoding="utf-8") as f:
    f.write("سطر عربي كامل\nسطر تاني\n")
view2 = ArabicTextEdit()
text = view2.load(path)
chk("the file opens with its text", text == "سطر عربي كامل\nسطر تاني\n")
view2.setPlainText("سطر عربي اتعدل\nسطر تاني\n")
view2.save()
with open(path, encoding="utf-8") as f:
    disk = f.read()
chk("the edit is on disk after save", disk == "سطر عربي اتعدل\nسطر تاني\n")
chk("the document is not left modified", not view2.document().isModified())
chk("the saved file has no BOM the original did not have", not disk.startswith("\ufeff"))

# detection
chk("a pure Arabic file opens here", looks_arabic("سطر عربي كامل\nسطر تاني"))
chk("one Arabic comment line is enough - the editor would lose that line",
    looks_arabic("x = 1\n# تعليق عربي\nprint(x)\n"))
chk("a line starting with an Arabic letter after punctuation counts",
    looks_arabic("- سطر عربي\n"))
chk("code with an Arabic string but Latin line starts stays code",
    not looks_arabic("msg = 'مرحبا'\nprint(msg)\n"))
chk("code with no Arabic stays code", not looks_arabic("x = 1\nprint(x)\n"))

# find: forward, backward, count, and no-match
f = ArabicTextEdit()
f.resize(700, 140)
f.show()
QTest.qWaitForWindowActive(f, 1000)
f.setPlainText("سطر عربي\nسطر تاني\nسطر عربي تاني\n")
QTest.qWait(200)
f.show_find()
f.find_edit.setText("سطر")
QTest.qWait(100)
chk("find opens with a count", "3" in f.find_count.text())
chk("find selects a match", f.textCursor().selectedText() == "سطر")
first = f.textCursor().position()
f.find_next(True)
chk("find forward moves to the next match", f.textCursor().position() != first)
f.find_next(False)
chk("find backward comes back", f.textCursor().position() == first)
f.find_edit.setText("مش موجود")
QTest.qWait(100)
chk("no match says so", "مفيش" in f.find_count.text() or "none" in f.find_count.text())
f.hide_find()
chk("escape closes the find bar", not f.find_bar.isVisible())

# wrapping: a line longer than the view is one line, wrapped visually only
LONG = ("سطر عربي طويل جدا " * 12).strip()
wl = ArabicTextEdit()
wl.resize(400, 300)
wl.show()
QTest.qWaitForWindowActive(wl, 1200)
wl.setPlainText(LONG)
QTest.qWait(300)
chk("a long Arabic line is still one line", wl.blockCount() == 1)
chk("its height is more than one row, so it wrapped visually",
    wl.blockBoundingRect(wl.document().firstBlock()).height() > wl.fontMetrics().height() * 2)
cur = wl.textCursor()
cur.movePosition(QTextCursor.End)
wl.setTextCursor(cur)
chk("the cursor stays on line 1 at the end of the text",
    wl.textCursor().blockNumber() == 0 and wl.textCursor().positionInBlock() == len(LONG))

# selection and copy: the text comes back in the same order, not mirrored
wl.selectAll()
wl.copy()
QTest.qWait(100)
wp = ArabicTextEdit()
wp.resize(400, 200)
wp.show()
QTest.qWaitForWindowActive(wp, 800)
QTest.qWait(200)
wp.paste()
QTest.qWait(200)
chk("copy and paste return the Arabic text identical", wp.toPlainText() == LONG)
chk("and in the same order, not reversed",
    wp.toPlainText()[:6] == LONG[:6] and wp.toPlainText()[-6:] == LONG[-6:])

print("FAILS", fails)
sys.exit(1 if fails else 0)
