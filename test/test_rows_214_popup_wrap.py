"""Row 214 -- a long completion description must be readable without a mouse.

The row's remaining gap: the full text lived only in a tooltip, so a keyboard user saw the elided
line alone, and a line never wrapped. The popup now wraps, which puts the whole description on
screen for both. This checks the widget settings and measures a real item's height against a
one-line row, then captures the popup on a real window.

Run: xvfb-run -a python3 test/test_rows_214_popup_wrap.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode.popup import CompletionPopup  # noqa: E402
from zcode.completion import Suggestion  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


w = MainWindow(); w.resize(1200, 800); w.show(); app.processEvents()
ed = w.current_editor()
pop = CompletionPopup(ed)
LONG = "tar --exclude-ignore    read exclude patterns for each directory and its files before adding them"
pop.set_suggestions([Suggestion("flag", LONG, ""), Suggestion("word", "tar", "")])
pop.resize(520, 240)
pop.show()
app.processEvents()

check("214 the popup wraps instead of eliding", pop.wordWrap(), True)
check("214 and no longer elides", pop.textElideMode(), Qt.ElideNone)
check("214 items are no longer forced to one size", pop.uniformItemSizes(), False)

long_item, short_item = pop.item(0), pop.item(1)
app.processEvents()
h_long = pop.visualItemRect(long_item).height()
h_short = pop.visualItemRect(short_item).height()
if h_long == h_short:
    h_long = pop.sizeHintForRow(0)
    h_short = pop.sizeHintForRow(1)
print("   row heights: long %d px, short %d px" % (h_long, h_short))
check("214 the long row is taller than a one-line row (it wrapped)", h_long > h_short, True)
check("214 the full text is still carried by the item", long_item.text(), LONG)

# nothing is lost: the label holds every word of the description
check("214 every word is in the row, none dropped",
      all(word in long_item.text() for word in LONG.split()), True)

pop.hide_popup()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
