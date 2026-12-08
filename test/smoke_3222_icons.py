"""Done-checklist guard: every tool tab (EN and AR titles) must resolve to an
official logo or an original glyph - never a letter badge - and so must the
Hub entries and the Packages / Sec Tools inner tabs."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import hub
w = MainWindow(None); w.show(); app.processEvents()
bad = []
def chk(title, where):
    # judge the same order the app resolves an icon in (hub._tool_icon_raw): official
    # logo, then the per-tab glyph from toolicons, then the two shorthand maps, and a
    # letter badge only when all four miss. Checking only the shorthand maps flagged
    # every tab that has a toolicons glyph, which is most of them.
    from zcode import toolicons, logos
    if (hub._match(logos.TOOL, title) or toolicons.glyph_for(title)
            or hub._match(hub._OFFICIAL, title) or hub._match(hub._GLYPHS, title)):
        return
    bad.append((where, title))
for lang in ("en", "ar"):
    try:
        w.apply_language(lang)
    except Exception:
        pass
    app.processEvents()
    for nm in ("tools_tabs", "bottom_tabs"):
        t = getattr(w, nm)
        for i in range(t.count()):
            if w.plugins_info is not None and t.widget(i) in [x[1] for x in getattr(w, "_plugin_api", type("o",(),{"tabs":[]})).tabs]:
                continue
            chk(t.tabText(i), nm + ":" + lang)
    for title, _t, _w, _d in w.hub_collect():
        chk(title, "hub:" + lang)
for tabs in (w.sectools_panel.tabs, w.vagrant_panel.tabs):
    for i in range(tabs.count()):
        chk(tabs.tabText(i), "sub")
for e in ("pip", "npm", "cargo", "go"):
    chk(e, "pkg")
    if hub._match(hub._OFFICIAL, e) is None:
        bad.append(("pkg-nolog", e))
print("FAILS:", bad or "none")
# a guard that prints its failures and exits 0 is not a guard: this list sat in the
# sweep as a pass while tabs were wearing letter badges instead of logos or glyphs
sys.exit(1 if bad else 0)
