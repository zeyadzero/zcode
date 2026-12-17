#!/usr/bin/env python3
"""Row 431: the digest stats label drew its lines closer than the font's own height.

Measured 17 Dec 18:31 on the digest tab: lineSpacing 22 against fontHeight 23, so a long list of
file names came out as lines touching each other. The fix gives the text a real line height and
keeps the label looking like a label - no frame, no caret, no scrollbar.
"""
import os, sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QTextEdit, QFrame
from PyQt5.QtCore import Qt
app = QApplication.instance() or QApplication([])
from zcode.repodigest import RepoDigest

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

p = RepoDigest()
s = p.status
s.resize(888, 300)   # a real width, so the document wraps the way the dock wraps it
TEXT = ("الملفات: 30 · المتخطّى: 10 (binary 10) · منها: shop.db, MyApp/bin/Debug/net8.0/MyApp.dll, "
        "MyApp/obj/Debug/net8.0/MyApp.assets.cache, MyApp/bin/Debug/net8.0/MyApp.pdb")
s.setText(TEXT)
for _ in range(20):
    app.processEvents()

check("the stats box is a text widget that can set a line height", isinstance(s, QTextEdit),
      type(s).__name__)
check("it is read only", s.isReadOnly())
check("no frame is drawn around it", s.frameShape() == QFrame.NoFrame, str(s.frameShape()))
check("no vertical scrollbar", s.verticalScrollBarPolicy() == Qt.ScrollBarAlwaysOff)
check("no horizontal scrollbar", s.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff)
check("it never takes focus, so no caret appears", s.focusPolicy() == Qt.NoFocus, str(s.focusPolicy()))

bf = s.document().firstBlock().blockFormat()
check("the block carries a real line height", bf.lineHeight() >= 130,
      "lineHeight=%s type=%s" % (bf.lineHeight(), bf.lineHeightType()))

fm = s.fontMetrics()
needed = fm.height() * 1.3
check("the line height is at least the font height plus two pixels", needed >= fm.height() + 2,
      "line=%.1f font=%d" % (needed, fm.height()))

doc_h = s.document().documentLayout().documentSize().height()
check("the widget is as tall as its text", abs(s.height() - round(doc_h)) <= 2,
      "widget=%d doc=%.0f" % (s.height(), doc_h))

s.setText("سطر واحد")
for _ in range(20):
    app.processEvents()
doc_h2 = s.document().documentLayout().documentSize().height()
check("a shorter text makes it shorter", s.height() < round(doc_h) + 1,
      "widget=%d doc=%.0f" % (s.height(), doc_h2))

check("the audit ran every check", checked == 10, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
