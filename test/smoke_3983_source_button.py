"""Row 227: the source view is one press away in the panel, not only from code.

The button is pressed for real and the dialog it opens is read while it is on
screen: its text has to be the editor's text letter for letter, its find bar has
to find inside that text, and Esc has to close it.
"""
import os, shutil, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest

app = QApplication.instance() or QApplication([])
from zcode import vaultui
from zcode.vaultui import VaultPage
from zcode.srcdir import SourceViewDialog

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


NOTE = """---
title: Source
---
# ملاحظات
- نقطة أولى first
def f():  # تعليق
"""

root = tempfile.mkdtemp(prefix="vault-srcbtn-")
try:
    open(os.path.join(root, "note.md"), "w", encoding="utf-8").write(NOTE)
    page = VaultPage(root=root)
    page.resize(1100, 700)
    page.show()
    QTest.qWait(200)
    page.open_note("note.md")
    QTest.qWait(100)

    btn = getattr(page, "src_btn", None)
    check("the panel has a button for the source view", btn is not None)
    if btn is None:
        raise SystemExit("no src_btn on the panel")
    label = btn.text()
    check("the button's label says it is the source", ("مصدر" in label) or ("source" in label.lower()), label)
    check("the button is on the panel, not floating", btn.isVisibleTo(page))
    check("and it has a tooltip that says what it does", bool(btn.toolTip()), btn.toolTip()[:40])

    seen = {}


    def catch():
        w = QApplication.activeModalWidget()
        seen["dlg"] = w
        if w is not None:
            seen["text"] = w.view.text()
            seen["matches"] = w.view.find_all("first")
            seen["boxes"] = len(w.view.match_boxes())
            w.reject()

    QTimer.singleShot(500, catch)
    btn.click()
    QTest.qWait(150)

    dlg = seen.get("dlg")
    check("pressing the button opens the source window", isinstance(dlg, SourceViewDialog),
          type(dlg).__name__)
    check("the window carries the editor's text letter for letter",
          seen.get("text") == page.editor.toPlainText(),
          "%r vs %r" % ((seen.get("text") or "")[:40], page.editor.toPlainText()[:40]))
    check("the find bar finds inside that text", seen.get("matches") == 1, str(seen.get("matches")))
    check("and the match is drawn", seen.get("boxes") == 1, str(seen.get("boxes")))

    # Esc closes the window it opened
    closed = {}


    def esc():
        w = QApplication.activeModalWidget()
        closed["had"] = w is not None
        if w is not None:
            QTest.keyClick(w, Qt.Key_Escape)
        closed["after"] = QApplication.activeModalWidget()

    QTimer.singleShot(500, esc)
    btn.click()
    QTest.qWait(150)
    check("esc closes the window", closed.get("had") is True and closed.get("after") is None,
          "%s -> %s" % (closed.get("had"), closed.get("after")))

    # a second press opens a fresh one with the text as it is now
    page.editor.setPlainText(NOTE + "- سطر جديد\n")
    QTest.qWait(100)
    again = {}


    def catch2():
        w = QApplication.activeModalWidget()
        again["text"] = w.view.text() if w is not None else None
        if w is not None:
            w.reject()

    QTimer.singleShot(500, catch2)
    btn.click()
    QTest.qWait(150)
    check("a second press opens the note as it is now, not a stale copy",
          again.get("text") == page.editor.toPlainText(),
          repr((again.get("text") or "")[-20:]))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\nsmoke_3983_source_button: %d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
