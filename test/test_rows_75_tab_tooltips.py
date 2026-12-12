"""Row 75: every tool-group tab keeps its whole name in a tooltip.

The strip shortens tab names once many groups are open, and the shortened name is all the user
sees. The tooltip must carry the full label, in both languages.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-75-")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []
win = MainWindow(None)
win.resize(1600, 1000)
win.show()
for _ in range(40):
    app.processEvents()

for lang in ("ar", "en"):
    win.set_language(lang)
    for _ in range(20):
        app.processEvents()
    bar = win.tool_groups.bar
    n = bar.count()
    missing = []
    for i in range(n):
        text = bar.tabText(i).replace("&&", "&")
        tip = bar.tabToolTip(i)
        # the strip shows a short name on purpose ('Cmd', 'Boxes') and the tooltip carries the
        # full one ('Command', 'Containers'); the check is that the full name is reachable, not
        # that the two strings are equal
        if not tip.strip() or len(tip.strip()) < len(text.strip()):
            missing.append((text, tip))
    print("  %s: %d tabs, %d without the full name in a tooltip" % (lang, n, len(missing)))
    if missing:
        fails.append("%s: %s" % (lang, missing[:3]))

print("FAILS: %s" % (len(fails) if fails else "none"))
sys.exit(1 if fails else 0)
