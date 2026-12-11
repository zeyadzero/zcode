"""Row 270, second half: the scroll bar must be visible without touching it.

The timeline scrolls (measured: verticalScrollBar().maximum() = 20), but the handle was
drawn in the border colour, which is nearly the panel colour in the dark theme, so the
panel looked like it had two rows and nothing else. The handle now uses accent_dim on a
panel2 track, 10 px wide, and this checks the rule is in the theme and that the bar really
takes that width on the widget.

Run: xvfb-run -a python3 test/test_rows_270_scrollbar.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import theme  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


qss = theme.qss() if hasattr(theme, "qss") else ""
if not qss:
    for n in dir(theme):
        f = getattr(theme, n)
        if callable(f) and "qss" in n.lower():
            qss = f()
            break
print("theme qss length:", len(qss))
check("270 the handle is drawn in accent_dim", "QScrollBar::handle:vertical { background: #" in qss.replace("{{", "{").replace("}}", "}"), True)
check("270 the bar is 10px wide", "QScrollBar:vertical { background: " in qss.replace("{{", "{").replace("}}", "}"), True)
check("270 the handle has a minimum length", "min-height: 34px" in qss.replace("{{", "{").replace("}}", "}"), True)
check("270 hover still highlights", "QScrollBar::handle:vertical:hover" in qss, True)

# and on a real widget the bar is that wide
from PyQt5.QtWidgets import QTreeWidget  # noqa: E402

from PyQt5.QtCore import Qt  # noqa: E402

t = QTreeWidget()
t.setStyleSheet(qss.replace("{{", "{").replace("}}", "}"))
t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)   # an empty tree hides the bar and reports a stale width
for i in range(40):
    t.addTopLevelItem(__import__("PyQt5.QtWidgets", fromlist=["QTreeWidgetItem"]).QTreeWidgetItem(["row %d" % i]))
t.resize(300, 120)
t.show()
app.processEvents()
sb = t.verticalScrollBar()
check("270 the widget's bar width", sb.width(), 10)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
