"""Row 234: a separate tool window mirrors for Arabic, and what is inside it that must stay
left-to-right (an editor, a terminal) keeps its direction.

The guard for this was already proven on a harness; the row stayed open because nothing in the
app opened a top-level window of that kind to drive. `ToolWindow` is that window: it is what
"open in a separate window" builds, and it holds a tool page inside a scroll area. This builds
a real one, runs the language flip the app runs (`i18n.apply_direction`), and checks both
directions in the same window: the window mirrors, the editor does not.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-234-")

from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPlainTextEdit, QTextEdit
from PyQt5.QtCore import Qt

app = QApplication([])
from zcode import i18n
from zcode.pinning import ToolWindow

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class _Page(QWidget):
    """A tool page: a label that should mirror, and an editor that must not."""
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.head = QLabel("a tool | أداة")
        self.editor = QPlainTextEdit("print('hello')\nfor i in range(3):\n    pass\n")
        lay.addWidget(self.head)
        lay.addWidget(self.editor, 1)


class _Mgr(object):
    def _return_page(self, win):
        pass


page = _Page()
win = ToolWindow(_Mgr(), "Page", "Page", page, 0, None)
win.show()
for _ in range(20):
    app.processEvents()

check("234 the window starts left-to-right", win.layoutDirection(), Qt.LeftToRight)
check("234 and its editor too", page.editor.layoutDirection(), Qt.LeftToRight)

i18n.apply_direction(win, "ar")
for _ in range(20):
    app.processEvents()

check("234 the window mirrors for Arabic", win.layoutDirection(), Qt.RightToLeft)
check("234 the editor inside it does not", page.editor.layoutDirection(), Qt.LeftToRight)
check("234 and a plain text box stays left-to-right as well",
      QTextEdit("x").layoutDirection() in (Qt.LeftToRight, Qt.LayoutDirectionAuto), True)

# back again: the flip has to work both ways, not only once
i18n.apply_direction(win, "en")
for _ in range(20):
    app.processEvents()
check("234 flipping back restores the window", win.layoutDirection(), Qt.LeftToRight)
check("234 and the editor never moved", page.editor.layoutDirection(), Qt.LeftToRight)

# the page is what the window shows, not a copy of it
check("234 the window holds the page it was given", win.centralWidget().widget() is page, True)

# ---- the same thing on a real tool: the notes page, popped out into its own window ---------
from zcode.mainwindow import MainWindow

mw = MainWindow(None)
mw.show()
for _ in range(40):
    app.processEvents()
pm = mw.pin_mgr
# The key belongs to the page the strip holds, not to the inner widget: the tab wraps the page
# in a QScrollArea, and key_of(mw.notes_vault) reads the page's own class (measured 15 Dec
# 09:23: 'VaultPage'). Resolve it through the strip, which is what the pin manager does.
_ni = next((i for i in range(pm.tabs.count())
            if pm.key_of(pm.tabs.widget(i)) == "notes_vault"), -1)
key = pm.key_of(pm.tabs.widget(_ni)) if _ni >= 0 else pm.key_of(mw.notes_vault)
print("   notes key: %r" % key)
pm.pin(key, "Notes")
nwin = pm.open_window(key)
for _ in range(40):
    app.processEvents()
check("234 the notes tool really opens in its own window", type(nwin).__name__ if nwin else None, "ToolWindow")
if nwin is not None:
    # the notes editor is a QTextEdit (vaultui._NoteEditor: "A QTextEdit, not a
    # QPlainTextEdit, because a plain editor lays the line out without the shaping Arabic
    # needs"). Asking for QPlainTextEdit found nothing in a window that was not empty
    # (measured 15 Dec 09:24).
    from PyQt5.QtWidgets import QTextEdit as _QTE
    eds = nwin.findChildren(QPlainTextEdit) or nwin.findChildren(_QTE)
    check("234 the popped-out notes window has an editor in it", len(eds) >= 1, True)
    i18n.apply_direction(nwin, "ar")
    for _ in range(30):
        app.processEvents()
    check("234 the notes window mirrors for Arabic", nwin.layoutDirection(), Qt.RightToLeft)
    # Decision 15 Dec (parent, 09:26 and 11:49): the window's chrome follows Arabic, and the
    # direction of each paragraph comes from its own content, never from the widget. So the
    # test no longer demands that the editor's layoutDirection stays left-to-right (it was
    # red against the 09:26 decision before the row was closed); it asks what the user sees.
    from zcode.vaultui import _NoteEditor
    note_eds = [e for e in nwin.findChildren(_NoteEditor)]
    check("234 a real note editor is present after the pop-out", len(note_eds) >= 1, True)
    if note_eds:
        ed = note_eds[0]
        page = "\n".join(["سطر عربي", "plain english line", "1234", "خط تاني"])
        ed.setPlainText(page)
        for _ in range(20):
            app.processEvents()
        doc = ed.document()
        dirs = []
        for i in range(doc.blockCount()):
            d = doc.findBlockByNumber(i).blockFormat().layoutDirection()
            dirs.append("rtl" if d == Qt.RightToLeft else ("ltr" if d == Qt.LeftToRight else "unset"))
        check("234 each paragraph takes its direction from its own text (window is Arabic)",
              dirs, ["rtl", "ltr", "ltr", "rtl"])
        check("234 the saved text is exactly what was typed", ed.toPlainText(), page)
        # flipping the window back changes the chrome, not a single paragraph or character
        i18n.apply_direction(nwin, "en")
        for _ in range(20):
            app.processEvents()
        check("234 the text is untouched after the window flips back", ed.toPlainText(), page)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
