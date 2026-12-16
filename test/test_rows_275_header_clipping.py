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


# the same measurement at three window widths: a header that fits at 1600 can be cut at 900,
# and the panel a user actually drags narrow is the one nobody measured
WIDTHS = (900, 1280, 1600)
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

MUT = os.environ.get("ZC275_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
cells = 0
muts = 0

# a header is only measured once its column has a real width; a panel that has not been laid
# out yet reports 0 and would be a false alarm, so the widget is shown first
problems = []
for width in WIDTHS:
  win.resize(width, 900)
  pump(10)
  for lang in ("ar", "en"):
    win.set_language(lang)
    pump(20)
    for page in pages + [win]:
          where = type(page).__name__
          for h in page.findChildren(QHeaderView):
              if h.orientation() != Qt.Horizontal or h.isHidden():
                  continue
              model = h.model()
              if model is None:
                  continue
              if MUT == "narrow" and h.count() and h.sectionSize(0) > 40:
                  # the behaviour this row was filed against: a column narrower than its name
                  h.setSectionResizeMode(0, QHeaderView.Fixed)
                  h.resizeSection(0, 24)
                  muts += 1
              fm = h.fontMetrics()
              for i in range(h.count()):
                  text = str(model.headerData(i, Qt.Horizontal) or "")
                  if not text.strip():
                      continue
                  cells += 1
                  need = fm.horizontalAdvance(text) + 12        # the cell's own padding
                  have = h.sectionSize(i)
                  if have and need > have:
                      problems.append((lang, where, text, need, have))

# the narrow surface: a side panel the user can drag, where three columns never fit
from zcode import dbstudio, dbclient  # noqa: E402
for panel_w in (700, 1100):
    dbstudio.UNDO_LOG.clear()
    dbstudio._journal({"what": "row in t16g | صف في t16g",
                       "inverse": ["INSERT INTO t16g VALUES (2,'gone')"]})
    dbstudio._journal({"what": "session 999999 | الجلسة 999999", "inverse": [],
                       "irreversible": "gone | رايح"})
    panel = dbclient.DBPanel()
    panel.resize(panel_w, 600)
    panel.show()
    pump(15)
    panel.refresh_undo()
    win.set_language("ar")
    pump(10)
    panel.refresh_undo()
    pump(10)
    hv = panel.undo_list.header()
    fm = hv.fontMetrics()
    for i in range(hv.count()):
        text = str(hv.model().headerData(i, Qt.Horizontal) or "")
        need, have = fm.horizontalAdvance(text) + 12, hv.sectionSize(i)
        if need > have:
            problems.append(("ar", "DBPanel/%d" % panel_w, text, need, have))
    bar = panel.undo_list.horizontalScrollBar()
    if bar.isVisible() and bar.maximum() > 0:
        problems.append(("ar", "DBPanel/%d" % panel_w, "horizontal scrollbar", bar.maximum(), 0))
    panel.close()
    dbstudio.UNDO_LOG.clear()

print("mutation applied to %d headers" % muts)
print("headers measured: %d panels + the side panel at 700 and 1100" % len(pages))
# a sweep that measured nothing passes on a broken tree, so the count itself is a check
if len(pages) < 40 or cells < 50:
    problems.append(("all", "sweep", "measured too little to prove anything", cells, 0))
for lang, where, text, need, have in problems:
    print("  CUT  [%s] %s: %r needs %dpx, column is %dpx" % (lang, where, text, need, have))
print("CUT HEADERS: %d" % len(problems))
sys.exit(1 if problems else 0)
