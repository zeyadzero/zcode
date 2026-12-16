#!/usr/bin/env python3
"""smoke_4099 (row 399): no inner tab strip leaves a label cut off.

The guide's frame showed the table panel's strip as 'Schema · History · Saved' with the last
tab cut at the edge ('Sa'), and the strip has no objectName of its own - the #subTabs rule
reaches it through its ancestors, so the strip is found by its labels, not by its name.

What is measured: for every #subTabs strip, at six strip widths, each tab is scrolled into
view and its VISIBLE width (its rect clipped to the bar) is compared with the width of its own
text. A strip that has more tabs than room must show Qt's scroll buttons, so the user can
reach the rest - a tab that is merely off screen with no arrows is the defect.

A tab is measured after setCurrentIndex(k), because a partially visible tab at the edge of a
scrolling strip is normal; a label that is drawn as a fragment is not.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication, QTabWidget, QWidget, QVBoxLayout, QToolButton
app = QApplication([])
import zcode.mainwindow as MW
mw = MW.MainWindow(); mw.apply_theme("Z Dark"); mw.resize(1348, 852); mw.show()
app.processEvents(); app.processEvents()

# every #subTabs strip the app builds
strips = []
frame_strip = None
frame_chain = None
for gi, e in enumerate(mw.tool_groups.entries):
    mw.tool_groups.bar.setCurrentIndex(gi); app.processEvents()
    print('GROUP', gi, e['id'], 'strips so far', len(strips), 'qtabwidgets', len(mw.findChildren(QTabWidget)))
    for i in range(mw.tools_tabs.count()):
        if not mw.tools_tabs.tabBar().isTabVisible(i):
            continue
        mw.tools_tabs.setCurrentIndex(i); app.processEvents()
        for tw in mw.findChildren(QTabWidget):
            if tw in strips or tw.count() < 2:
                continue
            chain, w = [], tw
            while w is not None:
                chain.append(w.objectName()); w = w.parentWidget()
            if "subTabs" in chain or tw.objectName() == "subTabs":
                strips.append(tw)
                # the frame's strip has no objectName: it is the table panel's own strip and
                # it only exists while the Data panel is the open page, so it is captured here
                _txts = [tw.tabText(k) for k in range(tw.count())]
                if frame_strip is None and any(("محفوظة" in x or "Saved" in x) for x in _txts) \
                        and any(("السجل" in x or "History" in x) for x in _txts):
                    frame_strip = tw
                    frame_chain = list(chain)   # taken while the panel is still alive
print("frame strip: objectName=%r, #subTabs ancestor: %s" % (frame_strip.objectName(), "subTabs" in chain))


print("strips measured: %d (the frame's strip is %s in the list)" % (len(strips), frame_strip in strips))

WIDTHS = (230, 264, 330, 396, 439, 528)
host = QWidget(); lay = QVBoxLayout(host); lay.setContentsMargins(0, 0, 0, 0)
host.setFont(mw.font()); host.setStyleSheet(app.styleSheet()); host.show()
bad = 0; checked = 0
for tw in strips:
    bar = tw.tabBar(); fm = bar.fontMetrics()
    tw.setParent(host); lay.addWidget(tw); host.show(); app.processEvents()
    row = []
    for w in WIDTHS:
        host.setFixedWidth(w); app.processEvents(); app.processEvents()
        cut = 0; overflow = False; worst = ""
        for k in range(tw.count()):
            tw.setCurrentIndex(k); app.processEvents()
            r = bar.tabRect(k); txt = tw.tabText(k); need = fm.width(txt) + 2
            vis = max(0, min(r.x() + r.width(), bar.width()) - max(r.x(), 0))
            if r.x() + r.width() > bar.width() or r.x() < 0:
                overflow = True
            checked += 1
            if vis < need:
                cut += 1
                if not worst:
                    worst = "%s %d/%d" % (txt[:10], vis, need)
        arrows = sum(1 for b in bar.findChildren(QToolButton) if b.isVisible())
        row.append("%d:cut%d%s%s" % (w, cut, " ovf" if overflow else "", " arr" if arrows else ""))
        if cut:
            bad += cut
            print("  %d tabs | %s | %s" % (tw.count(), " ".join(row), worst))
    print("  [%d tabs] %s" % (tw.count(), " ".join(row)))
    lay.removeWidget(tw); tw.setParent(mw)
print("checked %d tab measurements over %d strips x %d widths" % (checked, len(strips), len(WIDTHS)))
print("FAILS: none" if not bad else "FAILS: %d" % bad)
# QtWebEngine is pulled in by the window and its teardown aborts the interpreter after
# the numbers are already printed ("QThread: Destroyed while thread is still running"),
# which would report a green measurement as a red exit code. Leave with the code we
# measured, after flushing what we printed.
sys.stdout.flush()
os._exit(0 if not bad else 1)
