#!/usr/bin/env python3
"""The note-canvas toolbar follows the interface language.

Measured 10 Dec 05:05 on the real page: the buttons were built with
QPushButton(T("رسم | draw")), and T() resolves the pair once at construction. With
the interface switched to Arabic the info line was Arabic and the whole toolbar
above it still read draw / open / fit / image / pdf / save canvas - a mixed screen,
which is what Zeyad would call unfinished.

The fix keeps the pair on the widget (set_textT), so apply_language can re-split it
in both directions. This test builds the real page, switches to Arabic, then back
to English, and checks the text every time.
"""
import os
import sys
import tempfile

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QMainWindow

app = QApplication([])
from zcode import i18n
from zcode.vaultcanvas import NotesCanvasPage

AR = [chr(c) for c in range(0x0600, 0x0700)]
fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


win = QMainWindow()
page = NotesCanvasPage()
win.setCentralWidget(page)
win.show()
app.processEvents()

buttons = [page.open_b, page.save_b, page.fit_b, page.img_b, page.pdf_b, page.draw_b]

i18n.apply_language(win, "ar", app)
app.processEvents()
for b in buttons:
    t = b.text()
    ck(any(ch in AR for ch in t), "arabic mode, no Arabic in %r" % t)
    ck(" | " not in t, "arabic mode, both sides shown: %r" % t)

i18n.apply_language(win, "en", app)
app.processEvents()
for b in buttons:
    t = b.text()
    ck(t.isascii(), "english mode, not ASCII: %r" % t)
    ck(" | " not in t, "english mode, both sides shown: %r" % t)

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
