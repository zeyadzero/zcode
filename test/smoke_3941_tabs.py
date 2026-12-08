"""No tab in the Z Draw side panels is laid out past its own bar (row 41 frame)."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QTabWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n, zdraw  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


for lang in ("ar", "en"):
    p = zdraw.DrawPanel(lambda: None)
    p.resize(1200, 720)
    i18n.apply_language(p, lang, app)
    p.show()
    # the layout has to be activated before the tab bar knows its width
    if p.layout() is not None:
        p.layout().activate()
    for _ in range(3):
        app.processEvents()
    for tw in p.findChildren(QTabWidget):
        bar = tw.tabBar()
        rects = [bar.tabRect(i) for i in range(tw.count())]
        bad = [(tw.tabText(i), r.x(), r.x() + r.width())
               for i, r in enumerate(rects) if r.x() < 0 or r.x() + r.width() > bar.width() + 1]
        check("%s: every tab of %s fits its bar (%d tabs, bar %d px)"
              % (lang, [tw.tabText(i) for i in range(tw.count())], tw.count(), bar.width()),
              not bad, str(bad))
        tl = tw.mapTo(p, tw.rect().topLeft())
        check("%s: the panel itself stays inside the window" % lang,
              tl.x() >= 0 and tl.x() + tw.width() <= p.width() + 1,
              "%d..%d of %d" % (tl.x(), tl.x() + tw.width(), p.width()))
    p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
