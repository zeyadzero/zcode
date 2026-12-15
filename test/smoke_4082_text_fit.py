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
FONTDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "src", "zcode", "assets", "fonts")
# The child measures drawn text, so it must see the same fonts on every machine: this test
# was red on the CI runner and green here in the same minute (15 Dec 08:26). QT_QPA_FONTDIR
# limits Qt to the fonts that ship in the repo (DejaVu Sans, Noto Naskh Arabic, Noto Kufi).
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen",
           QT_QPA_FONTDIR=FONTDIR)

CHILD = r'''
import os, sys, time
# the first thing the child says: on the runner it exited 1 with empty stdout and stderr, and an
# empty log cannot tell "never started" from "died before its first check" (run 49416157001)
print("CHILD START", sys.version.split()[0], os.environ.get("QT_QPA_PLATFORM"), flush=True)
# a C-level crash (Qt, VTE) prints nothing on stderr and leaves only the exit code: faulthandler
# writes the stack of whatever kills it, signal or segfault
import faulthandler as _fh
_fh.enable()
sys.path.insert(0, %r)
from PyQt5.QtWidgets import (QWidget, QComboBox, QStyle, QApplication, QTreeWidget, QTableWidget, QTreeView, QMenu, QAbstractButton, QAbstractScrollArea, QLabel, QTabBar)
from PyQt5.QtCore import Qt
# Row 245: an exception raised inside a Qt event handler does not crash the app and does not
# turn a test red -- PyQt prints the traceback and carries on, so the feature it guarded is
# silently dead. This catches every one of those and makes the run fail on it.
import traceback as _tb
_QT_ERRORS = []
def _handler(mode, ctx, msg):
    if "Traceback" in msg or "Error" in msg or "error" in msg:
        _QT_ERRORS.append(msg.strip().splitlines()[-1][:160])
from PyQt5.QtCore import qInstallMessageHandler
qInstallMessageHandler(_handler)
def _hook(t, v, tb):
    where = ""
    try:
        fr = _tb.extract_tb(tb)[-1]
        where = " at " + fr.filename.split("/zcode/")[-1] + ":" + str(fr.lineno)
    except Exception:
        pass
    _QT_ERRORS.append("".join(_tb.format_exception_only(t, v)).strip()[:120] + where)
sys.excepthook = _hook
def _mark(m):
    print("MARK " + m, flush=True)
_mark("qt imported")
app = QApplication([])
_mark("qapplication")
from zcode import i18n, theme
theme.set_current("Z Light"); app.setStyleSheet(theme.qss("Z Light"))
_mark("theme")
from zcode.mainwindow import MainWindow
_mark("mainwindow imported")

w = MainWindow(); w.resize(1400, 900)
_mark("window built")
w.show(); app.processEvents()
_mark("window shown")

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
    # Row 239 (decision by Zeyad, 01:11): elision counts as a cut. "..." on a tab reads as a
    # half-done tab, and a truncated Arabic label reads as a typo. So a tab bar that elides at
    # all is a finding, and a tab whose text is wider than its rect is a finding.
    for tb in w.findChildren(QTabBar):
        if not tb.isVisible() or tb.count() == 0:
            continue
        if tb.elideMode() != Qt.ElideNone:
            bad.append((lang, "tabbar-elides", tb.objectName() or tb.__class__.__name__, int(tb.elideMode()), 0))
        for i in range(tb.count()):
            t = tb.tabText(i)
            if not t:
                continue
            checked += 1
            need = tb.fontMetrics().boundingRect(t).width()
            have = tb.tabRect(i).width()
            if have == 0:
                continue          # a tab the bar has not laid out yet is not a cut
            if need > have:
                bad.append((lang, "tab-label-cut", t[:40], need, have))

    # Row 239: a word-wrapped label can be cut by the height its parent gives it, which no
    # width comparison catches. Measured with the label's own font metrics: the height the
    # text needs at the width it was given, against the height it got.
    for lab in w.findChildren(QLabel):
        if not lab.isVisible() or not lab.text().strip():
            continue
        checked += 1
        if lab.wordWrap():
            need = lab.heightForWidth(lab.width())
            if need > lab.height() + 2:
                bad.append((lang, "wrapped-label-cut", lab.text()[:40], need, lab.height()))
        else:
            # a single-line label wider than its widget is cut just as surely, and it does not
            # elide: the legend line under the graph was the one that made this case exist
            need = lab.fontMetrics().boundingRect(lab.text()).width()
            if need > lab.width() + 2:
                bad.append((lang, "label-cut", lab.text()[:40], need, lab.width()))

    # Row 242: the tool-card grid was four fixed columns and the hero pills were one row,
    # so in a narrow pane the page itself scrolled sideways and cards were drawn outside
    # the area that shows them. Measured against that area's viewport, at two widths.
    from zcode.devcmd import CommandPanel as _CP, ToolCard as _TC
    for _W in (620, 900):
        pn = _CP(lambda cmd, **k: None, term=lambda *a, **k: None)
        pn.resize(_W, 700); pn.show()
        i18n.apply_language(pn, lang); app.processEvents()
        time.sleep(0.25); app.processEvents()
        vp = pn.scroll.viewport()
        for c in pn.findChildren(_TC):
            if not c.isVisible():
                continue
            checked += 1
            br = c.mapTo(vp, c.rect().bottomRight()).x()
            if br > vp.width() + 2:
                bad.append((lang, "tool-card-beyond-viewport@w%%d" %% _W, "card", br, vp.width()))
        for lab in pn.findChildren(QLabel):
            if not lab.isVisible() or not lab.wordWrap() or not lab.text().strip():
                continue
            checked += 1
            need = lab.heightForWidth(lab.width())
            if need > lab.height() + 2:
                bad.append((lang, "card-label-cut@w%%d" %% _W, lab.text()[:40], need, lab.height()))
        if pn.scroll.horizontalScrollBar().isVisible():
            bad.append((lang, "page-scrolls-sideways@w%%d" %% _W, "hscrollbar",
                        pn.scroll.horizontalScrollBar().maximum(), 0))
        pn.hide()

    # Row 241: the plugins page is built the first time its tab is shown, so it was
    # never in the sweep at all -- the button it clips stayed invisible for an hour.
    # Build it here and measure it against its own pane, at its real width.
    from zcode.plugins import PluginManagerWidget
    pm = PluginManagerWidget(w._plugin_api, w._plugin_errors)
    pm.resize(533, 600); pm.show()
    i18n.apply_language(pm, lang); app.processEvents()
    for b in pm.findChildren(QAbstractButton):
        if not b.isVisible() or not b.text():
            continue
        checked += 1
        br = b.mapTo(pm, b.rect().bottomRight()).x()
        if br > pm.width() + 2:
            bad.append((lang, "plugins-button-beyond-panel", b.text()[:40], br, pm.width()))
    pm.hide()

    # Row 239: the DevOps link panel lives in a dock that is hidden at start-up, so the
    # sweep never saw its legend line. It is a single-line label: it does not wrap and it
    # does not elide, it just ends at the edge of the widget. Built here at a narrow dock
    # width and measured, the same way the plugins page is.
    from zcode.linkpanel import LinkPanel
    lp = LinkPanel()
    i18n.apply_language(lp, lang); app.processEvents()
    for _LW in (380, 300):
      lp.resize(_LW, 420); lp.show()
      app.processEvents(); time.sleep(0.2); app.processEvents()
      for lab in lp.findChildren(QLabel):
          if not lab.isVisible() or not lab.text().strip():
              continue
          checked += 1
          if lab.wordWrap():
              need = lab.heightForWidth(lab.width())
              if need > lab.height() + 2:
                  bad.append((lang, "linkpanel-label-cut", lab.text()[:40], need, lab.height()))
          else:
              need = lab.fontMetrics().boundingRect(lab.text()).width()
              if need > lab.width() + 2:
                  bad.append((lang, "linkpanel-label-cut", lab.text()[:40], need, lab.width()))
    lp.hide()

    # Row 243: the Link canvas packs its nodes by physics with a 110px minimum distance,
    # but a container box is 92 wide and a network label 140, so in a narrow dock the boxes
    # are drawn on top of each other and the text under them disappears. Measured from the
    # canvas's own node_rects(), not from the picture.
    from zcode.linkpanel import LinkPanel as _LP2
    _lq = _LP2()
    _lq.resize(300, 420); _lq.show()
    i18n.apply_language(_lq, lang); app.processEvents()
    time.sleep(0.3); app.processEvents()
    _cv = _lq.canvas
    _rects = _cv.node_rects()
    checked += 1
    _keys = sorted(_rects)
    for _i in range(len(_keys)):
        for _j in range(_i+1, len(_keys)):
            if _rects[_keys[_i]].intersects(_rects[_keys[_j]]):
                bad.append((lang, "link-nodes-overlap@300", _keys[_i] + "/" + _keys[_j],
                            int(_rects[_keys[_i]].intersected(_rects[_keys[_j]]).width()), 0))
    for _k, _r in _rects.items():
        if _r.left() < -1 or _r.right() > _cv.width() + 1:
            bad.append((lang, "link-node-outside-canvas@300", _k, int(_r.right()), _cv.width()))
    # the canvas moved into a scroll area, so a click has to still land on the node it is over:
    # a scroll area re-parents the widget, and a hit test in the wrong coordinate space would
    # silently open the details pane for the wrong node -- or for none
    from PyQt5.QtCore import QPoint as _QP
    from PyQt5.QtTest import QTest as _QT
    _key = sorted(_rects)[0]
    _rc = _rects[_key]
    _QT.mouseClick(_cv, Qt.LeftButton, Qt.NoModifier, _QP(int(_rc.center().x()), int(_rc.center().y())))
    app.processEvents(); time.sleep(0.15); app.processEvents()
    checked += 1
    if _cv.selected != _key:
        bad.append((lang, "link-click-wrong-node", _key, 0 if _cv.selected is None else 1, 0))
    # selecting is not the same as showing: show_details raised inside the click handler and
    # PyQt printed it and carried on, so the pane stayed empty and the selection looked fine
    checked += 1
    _name = _cv.nodes[_key]["name"]
    if not _lq.details.isVisible() or _name not in _lq.details_text.text():
        bad.append((lang, "link-details-empty", _name, 0 if _lq.details.isVisible() else 1, 0))
    _lq.hide()

    # Row 244 (3): a tree or list cell cuts with an ellipsis on purpose -- that is the widget
    # working, not a defect. The defect is a view set to ElideNone whose cell text is wider
    # than the cell: nothing tells the user there is more.
    from PyQt5.QtWidgets import QTreeWidget as _TW, QListWidget as _LW, QTableWidget as _TB
    _emut = bool(os.environ.get("CELL_MUTATION"))
    for _v in w.findChildren((_TW, _LW, _TB)) if False else list(w.findChildren(_TW)) + list(w.findChildren(_LW)) + list(w.findChildren(_TB)):
        if not _v.isVisible():
            continue
        if _emut:
            # inject the text, not just the mode: the case measures cell text against its
            # column, so the mutation has to change the text. And say what was injected --
            # a mutation that prints nothing is how a check stays green and useless.
            _v.setTextElideMode(Qt.ElideNone)
            _long = "zzzz-very-long-package-name-that-cannot-fit"
            if isinstance(_v, _TW):
                if _v.topLevelItemCount() == 0:
                    _v.addTopLevelItem(QTreeWidgetItem(["seed"]))
                _v.topLevelItem(0).setText(0, _long)
                print("MUT tree rows=%%d col0=%%d text=%%d" %% (_v.topLevelItemCount(), _v.columnWidth(0), len(_long)), flush=True)
            elif isinstance(_v, _LW):
                _v.addItem(_long)
                print("MUT list rows=%%d viewport=%%d text=%%d" %% (_v.count(), _v.viewport().width(), len(_long)), flush=True)
            _emut = False
        _none = _v.textElideMode() == Qt.ElideNone
        fm = _v.fontMetrics()
        if isinstance(_v, _TW):
            for i in range(_v.topLevelItemCount()):
                it = _v.topLevelItem(i)
                for c in range(_v.columnCount()):
                    t = it.text(c)
                    if not t:
                        continue
                    checked += 1
                    need = fm.boundingRect(t).width()
                    have = _v.columnWidth(c) - 6
                    if _none and have > 0 and need > have:
                        bad.append((lang, "cell-cut-no-ellipsis", t[:40], need, have))
        elif isinstance(_v, _LW):
            for i in range(_v.count()):
                t = _v.item(i).text()
                if not t:
                    continue
                checked += 1
                need = fm.boundingRect(t).width()
                if _none and need > _v.viewport().width() - 6:
                    bad.append((lang, "cell-cut-no-ellipsis", t[:40], need, _v.viewport().width() - 6))

    # Row 244 (2): a tooltip grows to its text, so it does not clip the way a label does. The
    # only thing it cannot outgrow is the screen: a tooltip wider than the display is cut by
    # the display, and that is the case worth measuring.
    from PyQt5.QtWidgets import QToolTip as _QTT
    _tfm = _QTT.font()
    from PyQt5.QtGui import QFontMetrics as _QFM
    _m = _QFM(_tfm)
    # the offscreen platform reports an 800px screen, so measuring against it would invent
    # failures that a real 1366 laptop never shows. The narrowest screen we support is a
    # constant, and the run prints it in the same line as the count.
    SCREEN_MIN = 1366
    _scr = SCREEN_MIN - 40
    _tmut = bool(os.environ.get("TOOLTIP_MUTATION"))
    for _wd in w.findChildren(QWidget):
        if not _wd.isVisible():
            continue
        _tt = _wd.toolTip()
        if _tmut:
            _tt = "tooltip " * 120
            _tmut = False
        if not _tt.strip():
            continue
        checked += 1
        _need = _m.boundingRect(_tt.replace("\n", " ")).width()
        if _need > _scr:
            bad.append((lang, "tooltip-wider-than-screen", _tt[:40], _need, _scr))

    # Row 239: a combo box is a text widget too. It does not elide and it does not wrap: the
    # current value is drawn from the left and simply stops at the arrow, and the drop-down
    # list is as wide as the box. Measured at the arrow's real width, not a guess.
    _mutc = bool(os.environ.get("COMBO_MUTATION"))
    for cb in w.findChildren(QComboBox):
        if not cb.isVisible():
            continue
        if _mutc and cb.currentText():
            cb.setFixedWidth(40); _mutc = False   # prove the combo rule can fail
        checked += 1
        fm = cb.fontMetrics()
        arrow = cb.style().pixelMetric(QStyle.PM_ScrollBarExtent) + 12
        need = fm.boundingRect(cb.currentText()).width()
        if need > cb.width() - arrow:
            bad.append((lang, "combo-cut", cb.currentText()[:40], need, cb.width() - arrow))
        for i in range(cb.count()):
            t = cb.itemText(i)
            if not t:
                continue
            checked += 1
            n2 = fm.boundingRect(t).width()
            if n2 > cb.view().width() and cb.view().width() > 0:
                bad.append((lang, "combo-item-cut", t[:40], n2, cb.view().width()))

    # buttons: a button whose own width is fine can still be cut by the window it sits
    # in -- "Create a sample" in the plugins panel was clipped by the right edge of the
    # window at the default size, which is the first thing a stranger sees.
    # A page is built the first time its tab is shown, so the sweep shows every tab
    # before measuring: measuring only what happens to be built is how that button
    # stayed invisible for a whole hour.
    seen_cut = set()

    def check_buttons(tag):
        for b in w.findChildren(QAbstractButton):
            if not b.isVisible() or not b.text():
                continue
            global checked
            checked += 1
            # a scroll viewport cuts too: a button can sit inside the window and still
            # be outside the pane that shows it, which is how the plugins row looked
            pane = None
            up = b.parentWidget()
            while up is not None and up is not w:
                if isinstance(up, QAbstractScrollArea):
                    pane = up.viewport(); break
                up = up.parentWidget()
            if pane is not None:
                pv = b.mapTo(pane, b.rect().bottomRight()).x()
                if pv > pane.width() + 2:
                    key = ("pane", b.text())
                    if key not in seen_cut:
                        seen_cut.add(key)
                        bad.append((lang, "button-beyond-pane" + ("" if tag is None else "@" + tag),
                                    b.text()[:40], pv, pane.width()))
            br = b.mapTo(w, b.rect().bottomRight())
            over = br.x() - w.width()
            if over > 2:
                key = ("window", b.text())
                if key not in seen_cut:
                    seen_cut.add(key)
                    bad.append((lang, "button-cut-by-window" + ("" if tag is None else "@" + tag),
                                b.text()[:40], br.x(), w.width()))
    # a row that computes its width from its children never asks whether it fits, so a
    # default-size window is not enough: the same page is measured narrow as well
    for width in (1400, 1100):
        w.resize(width, 900); app.processEvents()
        check_buttons("w" + str(width))
    w.resize(1400, 900); app.processEvents()
    tabs = getattr(w, "tabs", None)
    if tabs is not None:
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i); app.processEvents()
            check_buttons(tabs.tabText(i).split("|")[0].strip()[:18] or ("tab" + str(i)))
        tabs.setCurrentIndex(0); app.processEvents()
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

print("EXCEPTIONS %%d" %% len(_QT_ERRORS), flush=True)
for _e in _QT_ERRORS[:10]:
    print("QT-EXC %%s" %% _e, flush=True)
print("CHECKED %%d  (screen assumed %%d px, printed so the number carries its set)" %% (checked, 1366), flush=True)
print("BAD %%d" %% len(bad), flush=True)
for b in bad[:12]:
    print("CASE %%s %%s %%r need=%%d have=%%d" %% b, flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
# -u: the child died with rc=1 and printed only the one line that used flush=True, so its
# buffered output was lost. Unbuffered, the last line it reached survives whatever kills it.
r = subprocess.run([sys.executable, "-u", p], env=env, capture_output=True, text=True, timeout=110)
out = r.stdout or ""
print(out.strip()[:1200])
if r.returncode:
    # the code, not only the text: a child killed by a signal prints nothing on stderr and
    # an empty STDERR line cannot tell "died" from "said nothing" (runner 49416157001)
    print("STDERR rc=%r" % r.returncode, (r.stderr or "")[-500:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

ch = next((l for l in out.splitlines() if l.startswith("CHECKED")), "")
bd = next((l for l in out.splitlines() if l.startswith("BAD")), "")
cases = [l for l in out.splitlines() if l.startswith("CASE")]
ck(ch and int(ch.split()[1]) > 20, "the window was walked and the headers were measured", ch)
# the count comes from the child's own EXCEPTIONS line: _QT_ERRORS lives in the child script,
# and reading it here raised NameError on the last check, so this test never reached its verdict
ex = next((l for l in out.splitlines() if l.startswith("EXCEPTIONS")), "")
n_ex = int(ex.split()[1]) if ex else -1
ck(n_ex == 0, "no exception was raised and swallowed inside an event handler",
   "%d swallowed" % n_ex if n_ex >= 0 else "the child printed no EXCEPTIONS line")
ck(bd == "BAD 0", "no header or menu entry is wider than the space it is given", "; ".join(cases[:4]))
print("%d checks, %d failed" % (3, bad))
sys.exit(1 if bad else 0)
