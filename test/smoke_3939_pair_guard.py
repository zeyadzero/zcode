# -*- coding: utf-8 -*-
"""The pair guard: no «A | B» pair may reach the screen unresolved.

Three defects in one hour (row 217) were the same thing: a raw pair handed straight to a
widget, so both languages showed at once - netlab's packet list, its duplicated hops, the
canvas menu's zoom reset. A lint over the source counted 1137 sites and most were pairs
carried in dicts and resolved later by set_textT, so it measured where the text is written,
not the door it leaves by.

This measures the door: it builds the real window, walks every tab and inner tab in Arabic
and in English, reads the text the widgets actually hold, and fails by name on any visible
text that still contains " | ". Menus that are built on demand are built here too.

Run: xvfb-run -a python3 test/smoke_3939_pair_guard.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings, Qt  # noqa: E402
from PyQt5.QtWidgets import (QApplication, QTabWidget, QTreeWidget, QListWidget,  # noqa: E402
                             QTableWidget, QWidget, QLabel, QAbstractButton, QComboBox,
                             QLineEdit, QPlainTextEdit, QTextEdit, QGroupBox, QMenu,
                             QTreeWidgetItem, QListWidgetItem, QTableWidgetItem)

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

BIDI = "\u200e\u200f\u202a\u202b\u202c\u2066\u2069"


def has_ar(t):
    return any("\u0600" <= ch <= "\u06ff" for ch in t)


def is_pair(t):
    """A translation pair has Arabic on one side and the other language on the other.
    A shell command or a role list may contain " | " and is content, not a pair."""
    if " | " not in t:
        return False
    left, right = t.split(" | ", 1)
    return has_ar(left) != has_ar(right)


def clean(t):
    for m in BIDI:
        t = t.replace(m, "")
    return t


def walk(widget, out):
    """Every string a person can read off this widget."""
    if widget is None:
        return
    for getter in ("text", "windowTitle", "toolTip", "placeholderText", "title"):
        try:
            v = getattr(widget, getter)()
        except Exception:
            continue
        if isinstance(v, str) and v.strip():
            out.append(v)
    if isinstance(widget, QComboBox):
        for i in range(widget.count()):
            out.append(widget.itemText(i))
    if isinstance(widget, QTabWidget):
        for i in range(widget.count()):
            out.append(widget.tabText(i))
    if isinstance(widget, QTreeWidget):
        out.append(widget.headerItem().text(0))
        stack = [widget.topLevelItem(i) for i in range(widget.topLevelItemCount())]
        while stack:
            it = stack.pop()
            out.append(it.text(0))
            out.append(it.toolTip(0))
            stack.extend(it.child(j) for j in range(it.childCount()))
    if isinstance(widget, QListWidget):
        for i in range(widget.count()):
            out.append(widget.item(i).text())
    if isinstance(widget, QTableWidget):
        for r in range(widget.rowCount()):
            for c in range(widget.columnCount()):
                it = widget.item(r, c)
                if it is not None:
                    out.append(it.text())
                    out.append(it.toolTip())
    for child in widget.findChildren(QWidget):
        pass          # findChildren is walked below by the caller's recursion


def deep(widget, out, seen=None):
    """Walk the widget tree once, collecting text and descending into children."""
    if seen is None:
        seen = set()
    if id(widget) in seen:
        return
    seen.add(id(widget))
    walk(widget, out)
    for child in widget.children():
        if isinstance(child, QWidget):
            deep(child, out, seen)


def snapshot(mw, lang):
    mw.set_language(lang)
    app.processEvents()
    texts = []
    for i in range(mw.tools_tabs.count()):
        mw.tools_tabs.setCurrentIndex(i)
        app.processEvents()
        page = mw.tools_tabs.widget(i)
        deep(page, texts)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                deep(tw.widget(j) or page, texts)
    texts.append(mw.windowTitle())
    return texts


def menu_texts(menu):
    out = []
    for a in menu.actions():
        out.append(a.text())
        if a.menu():
            out.extend(menu_texts(a.menu()))
    return out


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
mw = MainWindow()
mw.resize(1400, 900)
mw.show()
app.processEvents()

# menus built on demand: the drawing canvas (row 217's third defect lived here)
from zcode.zdraw import DrawPanel  # noqa: E402
from zcode.netlab import NetLabPanel  # noqa: E402
from zcode.netsim import Topology  # noqa: E402

# a real packet flow: one router with no route, and two routers pointing at each other,
# so the packet list renders every kind of line it has
_dt = Topology(); _dt.add("R1", "router")
_dt.devices["R1"].ports["Gi0/0"].ip = "10.0.0.1"
_dt.devices["R1"].ports["Gi0/0"].mask = "255.255.255.0"
_ev_drop = _dt.ping("R1", "10.99.99.99")[1]
_lt = Topology(); _lt.add("R1", "router"); _lt.add("R2", "router")
_lk = _lt.connect("R1", "R2")
_lt.devices["R1"].ports[_lk[1]].ip = "10.1.0.1"; _lt.devices["R1"].ports[_lk[1]].mask = "255.255.255.252"
_lt.devices["R2"].ports[_lk[3]].ip = "10.1.0.2"; _lt.devices["R2"].ports[_lk[3]].mask = "255.255.255.252"
_lt.devices["R1"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.2", "S"))
_lt.devices["R2"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.1", "S"))
_ev_loop = _lt.ping("R1", "10.9.0.1")[1]

class _StubBackend(object):
    kind = "PostgreSQL"
    def execute(self, *a, **k):
        return [], []


from zcode.dbtabledesign import EditTableDialog  # noqa: E402

dp = DrawPanel()
dp.resize(900, 600)
dp.show()
app.processEvents()

offenders = []
from zcode.i18n import apply_language  # noqa: E402

for lang in ("ar", "en"):
    texts = snapshot(mw, lang)
    dp_canvas = dp.canvas
    apply_language(dp, lang, app)
    app.processEvents()
    texts += menu_texts(dp_canvas._build_context_menu(None))
    # the table designer is a dialog, so the window walk never reaches it: build it here
    _td = EditTableDialog(_StubBackend(), "shop_orders")
    apply_language(_td, lang, app)
    _td.show()
    app.processEvents()
    deep(_td, texts)
    _td.close()
    np = NetLabPanel()
    apply_language(np, lang, app)
    np.resize(1200, 800)
    np.show()
    for _ev in (_ev_drop, _ev_loop):
        np.show_pdu(_ev)
        app.processEvents()
        texts += [np.pdu.item(i).text() for i in range(np.pdu.count())]
    np.close()
    seen = set()
    for t in texts:
        t = clean(t)
        if is_pair(t) and t not in seen:
            seen.add(t)
            offenders.append((lang, t))

print("texts read: ar+en over every tab and inner tab, plus the canvas menu")
print("unresolved pairs on screen: %d" % len(offenders))
for lang, t in offenders[:40]:
    print("  %s  %r" % (lang, t[:90]))
mw.close()
dp.close()
if offenders:
    print("FAIL: %d text(s) still show both halves" % len(offenders))
    sys.exit(1)
print("ALL GREEN")
