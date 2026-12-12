"""Row 275: no header in any panel is cut off, in either language.

A header column can be narrower than the text it holds, and then the name the user reads is a
fragment ("يترجع ب" for "يترجع بـ", "What was drop" for "What was dropped"). The panel looks
finished and the word is wrong. So this measures every header: the text's own width against the
width of its column, in Arabic and in English.
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-275-")

from PyQt5.QtWidgets import QApplication, QHeaderView  # noqa: E402
from PyQt5.QtCore import Qt  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402


def pump(n=25):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


win = MainWindow(None)
win.resize(1600, 1000)
win.show()
pump(40)
tg = getattr(win, "tool_groups", None)
pages = list(getattr(tg, "pages", {}).values())
for page in pages:
    try:
        tg._select(page)
        page.show()
        tg.setCurrentWidget(page)
    except Exception:
        pass
    app.processEvents()

# a header is only measured once its column has a real width; a panel that has not been laid
# out yet reports 0 and would be a false alarm, so the widget is shown first
problems = []
for lang in ("ar", "en"):
    win.set_language(lang)
    pump(30)
    for page in pages + [win]:
        where = type(page).__name__
        for h in page.findChildren(QHeaderView):
            if h.orientation() != Qt.Horizontal or h.isHidden():
                continue
            model = h.model()
            if model is None:
                continue
            fm = h.fontMetrics()
            for i in range(h.count()):
                text = str(model.headerData(i, Qt.Horizontal) or "")
                if not text.strip():
                    continue
                need = fm.horizontalAdvance(text) + 12        # the cell's own padding
                have = h.sectionSize(i)
                if have and need > have:
                    problems.append((lang, where, text, need, have))

print("headers measured: %d panels" % len(pages))
for lang, where, text, need, have in problems:
    print("  CUT  [%s] %s: %r needs %dpx, column is %dpx" % (lang, where, text, need, have))
print("CUT HEADERS: %d" % len(problems))
sys.exit(1 if problems else 0)
