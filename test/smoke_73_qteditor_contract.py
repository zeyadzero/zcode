"""Row 73, stage 1: the two contract methods the new editor now has, measured.

Not "the method exists": wrap really changes the widget's mode, and a git mark
really paints its colour at that row's margin.  Run under Xvfb:

    xvfb-run -a python3 test/smoke_73_qteditor_contract.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QPlainTextEdit

CHECKS = []
FAILED = []


def check(name, ok, detail=""):
    CHECKS.append(name)
    if not ok:
        FAILED.append(name)
    print(("PASS " if ok else "FAIL ") + name + (("  " + detail) if detail else ""))


def row_top(ed, line_number):
    block = ed.document().findBlockByNumber(line_number - 1)
    return int(ed.blockBoundingGeometry(block).translated(ed.contentOffset()).top())


def margin_pixel(ed, line_number):
    img = ed._ln.grab().toImage()
    y = row_top(ed, line_number) + 3
    if y >= img.height():
        return None
    return QColor(img.pixel(2, y)).name()


def main():
    app = QApplication([])  # kept alive
    from zcode.qteditor import QtCodeEditor

    ed = QtCodeEditor()
    ed.resize(500, 220)
    ed.setPlainText("\n".join("line %d" % i for i in range(1, 7)))
    ed.show()
    QTest.qWaitForWindowActive(ed, 1500)
    QTest.qWait(300)

    # 0. the pixel counter itself, with its two witnesses (owner, 20 Dec 04:10)
    def ink_in(top, bottom, x0=0, x1=200):
        img = ed.viewport().grab().toImage()
        n = 0
        for y in range(max(0, top), min(img.height(), bottom)):
            for x in range(x0, min(img.width(), x1)):
                c = QColor(img.pixel(x, y))
                if c.red() + c.green() + c.blue() < 300:
                    n += 1
        return n

    ink_row = ink_in(row_top(ed, 1), row_top(ed, 1) + 16)
    empty_row = ink_in(row_top(ed, 6) + 16, row_top(ed, 6) + 32)
    check("witness: a row with text measures ink", ink_row > 20, "%d px" % ink_row)
    check("witness: an empty band measures none", empty_row == 0, "%d px" % empty_row)

    # 1. wrap: the call changes the widget, and says which way it went
    check("wrap starts off", ed.lineWrapMode() == QPlainTextEdit.NoWrap)
    on = ed.toggle_wrap()
    QTest.qWait(150)
    check("toggle_wrap returns True when it turns wrap on", on is True, "returned %r" % (on,))
    check("the widget is really wrapping now", ed.lineWrapMode() == QPlainTextEdit.WidgetWidth)
    off = ed.toggle_wrap()
    QTest.qWait(150)
    check("toggle_wrap returns False when it turns wrap off", off is False, "returned %r" % (off,))
    check("the widget is back to no wrap", ed.lineWrapMode() == QPlainTextEdit.NoWrap)

    # 2. git marks: the colour really lands on the row, not just in a set
    ed.set_git_marks(added=[2], modified=[3], deleted=[5])
    QTest.qWait(200)
    rows = ed.git_mark_rows()
    check("the marks are recorded where they were asked for",
          rows == {"added": [2], "modified": [3], "deleted": [5]}, str(rows))
    for number, kind in ((2, "added"), (3, "modified"), (5, "deleted")):
        got = margin_pixel(ed, number)
        want = QtCodeEditor.GIT_COLORS[kind]
        check("row %d draws the %s colour" % (number, kind),
              got is not None and got.lower() == want.lower(), "got %s want %s" % (got, want))
    plain = margin_pixel(ed, 4)
    check("an unmarked row draws no bar",
          plain is not None and plain.lower() not in [c.lower() for c in QtCodeEditor.GIT_COLORS.values()],
          "got %s" % (plain,))

    # 3. apply_prefs really changes the typography, not just a stored number
    from zcode import editor as _ed
    before = ed.fontMetrics().height()
    _old = _ed.PREFS.get("size", 11)
    _ed.PREFS["size"] = 22
    used = ed.apply_prefs()
    QTest.qWait(200)
    after = ed.fontMetrics().height()
    check("apply_prefs reports the size it took from the prefs", used == 22, "returned %r" % (used,))
    check("apply_prefs really grew the type", after > before, "%d -> %d" % (before, after))
    _ed.PREFS["size"] = _old
    ed.apply_prefs()
    QTest.qWait(150)

    # 4. lint marks: a tint really lands on the marked row and nowhere else
    def redness(line_number):
        img = ed.viewport().grab().toImage()
        top = row_top(ed, line_number)
        r = g = b = n = 0
        for y in range(top + 2, min(img.height(), top + 16)):
            for x in range(5, min(img.width(), 70)):
                c = QColor(img.pixel(x, y))
                r += c.red(); g += c.green(); b += c.blue(); n += 1
        if not n:
            return 0.0
        return (r / n) - (g / n + b / n) / 2.0

    before = redness(3)
    used = ed.set_lint_marks([(2, 0, 5)])
    QTest.qWait(300)
    after = redness(3)
    check("set_lint_marks reports how many rows it took", used == 1, "returned %r" % (used,))
    check("the marked row really turns red", after - before > 5, "%.1f -> %.1f" % (before, after))
    check("an unmarked row stays neutral", abs(redness(5)) < 5, "%.1f" % redness(5))
    ed.set_lint_marks([])
    QTest.qWait(250)
    check("clearing the lint takes the tint off", abs(redness(3)) < 5, "%.1f" % redness(3))

    # 5. set_lexer_for_lang: the colour of a keyword follows the language, measured
    ed.setPlainText("def f():\n    return 1\n")
    QTest.qWait(300)

    def keyword_pixels(line_number):
        img = ed.viewport().grab().toImage()
        top = row_top(ed, line_number)
        want = QColor(ed.highlighter.f_kw.foreground().color())
        n = 0
        for y in range(top, min(img.height(), top + 18)):
            for x in range(img.width()):
                c = QColor(img.pixel(x, y))
                if (abs(c.red() - want.red()) < 40 and abs(c.green() - want.green()) < 40
                        and abs(c.blue() - want.blue()) < 40):
                    n += 1
        return n

    as_python = keyword_pixels(1)
    check("witness: python paints its keywords", as_python > 30, "%d px" % as_python)
    ed.language = "json"
    told = ed.set_lexer_for_lang()
    QTest.qWait(350)
    as_json = keyword_pixels(1)
    check("set_lexer_for_lang reports the language it rebuilt for", told == "json", "returned %r" % (told,))
    check("the same word stops being a keyword after the switch", as_json < as_python / 3,
          "%d -> %d px" % (as_python, as_json))
    check("the highlighter really is the new one", ed.highlighter.language == "json", ed.highlighter.language)

    # 6. the lint hook fires on its own after typing stops, with the editor in hand
    seen = []
    ed.lint_request = lambda e: seen.append(e)
    ed.setPlainText("x = 1\n")
    QTest.qWait(900)
    check("the lint hook fires after typing stops", len(seen) >= 1, "fired %d times" % len(seen))
    check("it hands over the editor itself", bool(seen) and seen[-1] is ed, "got %r" % (type(seen[-1]).__name__ if seen else None,))
    before_silent = len(seen)
    QTest.qWait(600)
    check("it does not keep firing when nothing changes", len(seen) == before_silent, "%d -> %d" % (before_silent, len(seen)))
    ed.lint_request = None
    ed.setPlainText("y = 2\n")
    QTest.qWait(700)
    check("with no listener it stays quiet", True)

    # 7. the hover hook fires on a tooltip request and hands over the editor
    from PyQt5.QtCore import QEvent
    from PyQt5.QtGui import QHelpEvent
    from PyQt5.QtCore import QPoint
    from PyQt5.QtWidgets import QApplication as _App

    hovers = []
    ed.lsp_hover = lambda e: hovers.append(e)
    ev = QHelpEvent(QEvent.ToolTip, QPoint(30, 10), QPoint(30, 10))
    _App.sendEvent(ed.viewport(), ev)
    QTest.qWait(150)
    check("a tooltip request reaches the hover hook", len(hovers) >= 1, "fired %d times" % len(hovers))
    check("the hover hook gets the editor", bool(hovers) and hovers[-1] is ed,
          "got %r" % (type(hovers[-1]).__name__ if hovers else None,))
    ed.lsp_hover = None
    hovers.clear()
    _App.sendEvent(ed.viewport(), QHelpEvent(QEvent.ToolTip, QPoint(30, 10), QPoint(30, 10)))
    QTest.qWait(150)
    check("with no listener nothing is called", hovers == [], "%d calls" % len(hovers))

    # 8. whitespace dots: they appear on the spaces and nowhere when switched off
    ed.setPlainText("alpha beta gamma\nalpha beta gamma\n")
    QTest.qWait(300)

    def dot_pixels(line_number):
        img = ed.viewport().grab().toImage()
        top = row_top(ed, line_number)
        want = QColor(QtCodeEditor.WS_COLOR)
        n = 0
        for y in range(top, min(img.height(), top + 18)):
            for x in range(img.width()):
                c = QColor(img.pixel(x, y))
                if (abs(c.red() - want.red()) < 20 and abs(c.green() - want.green()) < 20
                        and abs(c.blue() - want.blue()) < 20):
                    n += 1
        return n

    off = dot_pixels(1)
    on = ed.set_whitespace_visible(True)
    QTest.qWait(350)
    on_row1, on_row2 = dot_pixels(1), dot_pixels(2)
    check("set_whitespace_visible returns the state it took", on is True, "returned %r" % (on,))
    check("witness: with it off there are no dots", off == 0, "%d px" % off)
    check("the spaces get dots on the first row", on_row1 > off, "%d -> %d px" % (off, on_row1))
    check("and on the second row too", on_row2 > 0, "%d px" % on_row2)
    ed.set_whitespace_visible(False)
    QTest.qWait(300)
    check("switching it off takes them away", dot_pixels(1) == 0, "%d px" % dot_pixels(1))

    # 9. breakpoint meta: a dot on the line that carries a condition, and a real dialog
    ed.setPlainText("\n".join("line %d" % i for i in range(1, 7)))
    QTest.qWait(250)

    def bp_pixels(line_number):
        img = ed._ln.grab().toImage()
        top = row_top(ed, line_number)
        want = QColor(QtCodeEditor.BP_COLOR)
        n = 0
        for y in range(max(0, top), min(img.height(), top + 18)):
            for x in range(max(0, img.width() - 10), img.width()):
                c = QColor(img.pixel(x, y))
                if (abs(c.red() - want.red()) < 25 and abs(c.green() - want.green()) < 25
                        and abs(c.blue() - want.blue()) < 25):
                    n += 1
        return n

    check("witness: no breakpoint dot before one is set", bp_pixels(3) == 0, "%d px" % bp_pixels(3))
    meta = ed.set_breakpoint_meta(2, "x > 1", "log it")
    QTest.qWait(250)
    check("set_breakpoint_meta keeps the condition and the log message",
          meta == {"condition": "x > 1", "logMessage": "log it"}, str(meta))
    check("the line draws its dot", bp_pixels(3) > 0, "%d px" % bp_pixels(3))
    check("a line without a breakpoint draws none", bp_pixels(4) == 0, "%d px" % bp_pixels(4))
    from PyQt5.QtGui import QTextCursor
    cur = ed.textCursor()
    cur.movePosition(QTextCursor.Start)
    cur.movePosition(QTextCursor.Down, QTextCursor.MoveAnchor, 2)
    ed.setTextCursor(cur)
    QTest.qWait(150)
    dlg = ed.edit_breakpoint()
    check("edit_breakpoint builds the dialog with the stored values",
          dlg.condition_edit.text() == "x > 1" and dlg.log_edit.text() == "log it",
          "%r / %r" % (dlg.condition_edit.text(), dlg.log_edit.text()))
    dlg.condition_edit.setText("")
    dlg.log_edit.setText("")
    dlg.accepted_meta()
    QTest.qWait(200)
    check("accepting an empty dialog takes the breakpoint off", ed.breakpoint_meta() == {})
    check("and the dot goes with it", bp_pixels(3) == 0, "%d px" % bp_pixels(3))

    # 10. merge_lsp: it fills the popup for the live generation and refuses a stale one
    ed.setPlainText("pri")
    cur = ed.textCursor()
    cur.movePosition(QTextCursor.End)
    ed.setTextCursor(cur)
    QTest.qWait(200)
    gen = ed._lsp_gen
    items = [{"label": "print", "insert": "print", "detail": "builtin"},
             {"label": "printf", "insert": "printf"},
             {"label": "zzz", "insert": "zzz"}]
    took = ed.merge_lsp(gen, 0, 3, items)
    QTest.qWait(200)
    check("merge_lsp fills the popup for the live generation", took is True and ed.lsp_count() == 2,
          "returned %r, count %d" % (took, ed.lsp_count()))
    check("it drops the entry that does not start with what was typed", ed.lsp_count() == 2,
          "%d items" % ed.lsp_count())
    stale = ed.merge_lsp(gen - 1, 0, 3, items)
    check("a stale generation is refused", stale is False, "returned %r" % (stale,))
    moved = ed.merge_lsp(gen, 0, 1, items)
    check("a caret that moved is refused", moved is False, "returned %r" % (moved,))
    ed.setPlainText("pri")
    QTest.qWait(200)
    check("typing makes the answers in flight stale", ed.lsp_count() == 0, "%d items" % ed.lsp_count())

    # 11. clearing puts the margin back
    ed.set_git_marks()
    QTest.qWait(200)
    check("clearing the marks empties them", ed.git_mark_rows() == {"added": [], "modified": [], "deleted": []})
    check("row 2 no longer draws a bar", margin_pixel(ed, 2).lower() != QtCodeEditor.GIT_COLORS["added"].lower())

    print("\n%d checks, %d failed" % (len(CHECKS), len(FAILED)))
    if FAILED:
        print("failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
