"""Row 239: no text is hard-clipped -- table and tree headers, and menus.

A column whose header is wider than the column is not a cosmetic detail: the word
is cut mid-letter and the reader cannot tell what it said. The same disease clips a
menu entry that does not fit its popup. This walks the real main window in both
languages, measures the drawn width of every header text against the width its
column gives it, and does the same for every menu action against its menu.

Rendered width, not widget geometry: the number that matters is how wide the text
paints, so it is measured with the same font metrics the header paints with.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4082_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import os, sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import (QApplication, QTreeWidget, QTableWidget, QTreeView, QMenu, QAbstractButton)
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode import i18n, theme
theme.set_current("Z Light"); app.setStyleSheet(theme.qss("Z Light"))
from zcode.mainwindow import MainWindow

w = MainWindow(); w.resize(1400, 900)
w.show(); app.processEvents()

bad = []
checked = 0
for lang in ("en", "ar"):
    i18n.apply_language(w, lang)
    app.processEvents()
    for tw in w.findChildren(QTreeWidget):
        h = tw.header(); fm = h.fontMetrics()
        for c in range(h.count()):
            t = h.model().headerData(c, Qt.Horizontal) or ""
            if not t:
                continue
            checked += 1
            need = fm.boundingRect(t).width()
            have = h.sectionSize(c)
            if need > have:
                bad.append((lang, "header", t, need, have))
    for tv in w.findChildren(QTreeView):
        h = tv.header(); fm = h.fontMetrics()
        for c in range(h.count()):
            t = h.model().headerData(c, Qt.Horizontal) or ""
            if not t:
                continue
            if h.isSectionHidden(c) or h.sectionSize(c) == 0:
                continue          # a hidden column is not clipped, it is not there
            checked += 1
            need = fm.boundingRect(str(t)).width(); have = h.sectionSize(c)
            if need > have:
                bad.append((lang, "view-header", str(t), need, have))
    for tb in w.findChildren(QTableWidget):
        h = tb.horizontalHeader(); fm = h.fontMetrics()
        for c in range(h.count()):
            it = tb.horizontalHeaderItem(c)
            if it is None:
                continue
            t = it.text()
            checked += 1
            need = fm.boundingRect(t).width(); have = h.sectionSize(c)
            if need > have:
                bad.append((lang, "table-header", t, need, have))
    # pages the window builds the first time their tab is shown are not children yet:
    # build the ones that carry a table and measure them too, or a clip there is invisible
    from zcode.securityscan import SecurityScanPanel
    for extra in (SecurityScanPanel(),):
        extra.resize(1150, 640); extra.show()
        i18n.apply_language(extra, lang)   # a page built after the switch must be split too
        app.processEvents()
        h = extra.tree.header(); fm = h.fontMetrics()
        for c in range(h.count()):
            t = h.model().headerData(c, Qt.Horizontal) or ""
            if not t:
                continue
            checked += 1
            need = fm.boundingRect(t).width(); have = h.sectionSize(c)
            if need > have:
                bad.append((lang, "built-page-header", t, need, have))
        extra.hide()
    # buttons: a button whose own width is fine can still be cut by the window it sits
    # in -- "Create a sample" in the plugins panel was clipped by the right edge of the
    # window at the default size, which is the first thing a stranger sees
    for b in w.findChildren(QAbstractButton):
        if not b.isVisible() or not b.text():
            continue
        checked += 1
        tl = b.mapTo(w, b.rect().topLeft()); br = b.mapTo(w, b.rect().bottomRight())
        over = br.x() - w.width()
        if over > 2:
            bad.append((lang, "button-cut-by-window", b.text()[:40], br.x(), w.width()))
    for m in w.findChildren(QMenu):
        acts = [a.text() for a in m.actions() if a.text()]
        if not acts:
            continue
        fm = m.fontMetrics()
        widest = max(acts, key=lambda s: fm.boundingRect(s).width())
        checked += 1
        need = fm.boundingRect(widest).width()
        have = m.sizeHint().width()
        if need > have:
            bad.append((lang, "menu", widest, need, have))

print("CHECKED %%d" %% checked, flush=True)
print("BAD %%d" %% len(bad), flush=True)
for b in bad[:12]:
    print("CASE %%s %%s %%r need=%%d have=%%d" %% b, flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=110)
out = r.stdout or ""
print(out.strip()[:1200])
if r.returncode: print("STDERR", (r.stderr or "")[-500:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

ch = next((l for l in out.splitlines() if l.startswith("CHECKED")), "")
bd = next((l for l in out.splitlines() if l.startswith("BAD")), "")
cases = [l for l in out.splitlines() if l.startswith("CASE")]
ck(ch and int(ch.split()[1]) > 20, "the window was walked and the headers were measured", ch)
ck(bd == "BAD 0", "no header or menu entry is wider than the space it is given", "; ".join(cases[:4]))
print("%d checks, %d failed" % (2, bad))
sys.exit(1 if bad else 0)
