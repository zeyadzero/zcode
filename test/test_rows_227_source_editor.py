"""Row 227: the source view scrolls past one screen, and the panel can open it.

Two of the row's open items were written as "not measured yet": scrolling when the text is
longer than the pane, and a way to open the source window from the panel instead of from
code. This measures the first on a real QScrollArea and checks the second on the panel class,
so neither can quietly stop being true.

Not covered here: swapping the note page's own editor for this one (the row keeps that last).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QScrollArea  # noqa: E402

app = QApplication([])
from zcode import srcdir  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


N = 60
text = "\n".join("- line %d" % i for i in range(N))
view = srcdir.SourceDirView(text)
area = QScrollArea()
area.setWidgetResizable(True)
area.setWidget(view)
area.resize(400, 200)
area.show()
for _ in range(20):
    app.processEvents()

sb = area.verticalScrollBar()
check("%d lines ask for more height than the pane (%d > %d)"
      % (N, view.height(), area.viewport().height()), view.height() > area.viewport().height())
check("the scrollbar has a real range (%d..%d)" % (sb.minimum(), sb.maximum()), sb.maximum() > 0)

sb.setValue(sb.maximum())
for _ in range(5):
    app.processEvents()
check("it scrolls to the last line", sb.value() == sb.maximum() and sb.value() > 0, sb.value())
last_y = srcdir.MARGIN + (N - 1) * view.fontMetrics().height()
check("the last line sits inside the widget's own height", last_y < view.height(),
      "%d vs %d" % (last_y, view.height()))

# a short text must NOT scroll: otherwise the widget is always asking for room it does not need
short = srcdir.SourceDirView("- one line")
area2 = QScrollArea()
area2.setWidgetResizable(True)
area2.setWidget(short)
area2.resize(400, 200)
area2.show()
for _ in range(10):
    app.processEvents()
check("a one-line text does not scroll", area2.verticalScrollBar().maximum() == 0,
      area2.verticalScrollBar().maximum())

# the panel carries the button that opens this window
from zcode import vaultui  # noqa: E402

src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "vaultui.py"), encoding="utf-8").read()
check("the notes panel has a source button wired to open_source_view",
      "self.src_btn.clicked.connect(self.open_source_view)" in src)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
