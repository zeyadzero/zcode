"""3.56: editor typography + rainbow toggles + terminal zoom font fix."""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
from PyQt5.QtGui import QFont, QFontMetrics
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode import editor as E
from zcode.mainwindow import MainWindow
from zcode.settingspanel import SettingsDialog
proj = tempfile.mkdtemp(); open(proj + "/a.py", "w").write("def f(x):\n    if x:\n        return (x[0],\n                {1: 2})\n")
w = MainWindow(proj); w.open_path(proj + "/a.py")
ed = w.current_editor()
chk(E.PREFS["line_height"] == 1.5 and E.PREFS["rainbow_brackets"] and not E.PREFS["rainbow_indent"], "defaults: line height 1.5, brackets on, indent off")
asc = ed.SendScintilla(2526); desc = ed.SendScintilla(2528)   # GETEXTRAASCENT/DESCENT
fh = QFontMetrics(E._mono_font()).height()
chk(asc + desc == round(0.5 * fh), "extra leading = 0.5 x font height (%d+%d for h=%d)" % (asc, desc, fh))
w.set_editor_pref("line_height", 1.0)
chk(ed.SendScintilla(2526) + ed.SendScintilla(2528) == 0, "line height 1.0 removes the extra leading live")
w.set_editor_pref("line_height", 2.0)
chk(ed.SendScintilla(2526) + ed.SendScintilla(2528) == fh, "line height 2.0 doubles it")
w.set_editor_pref("size", 16)
chk(E._mono_font().pointSize() == 16 and ed.lexer().font(0).pointSize() == 16, "font size applies live")
chk(ed.SendScintilla(2526) + ed.SendScintilla(2528) == QFontMetrics(E._mono_font()).height(), "leading recomputed for new size")
w.set_editor_pref("family", "DejaVu Sans Mono")
chk(ed.lexer().font(0).family() == "DejaVu Sans Mono", "font family applies live")
# rainbow switches
def indic_count(ind):
    n = int(ed.SendScintilla(ed.SCI_GETLENGTH)); c = 0
    for p in range(n):
        if ed.SendScintilla(ed.SCI_INDICATORVALUEAT, ind, p): c += 1
    return c
ed._rainbow_refresh()
chk(sum(indic_count(i) for i in E.RAINBOW_INDICS) > 0, "rainbow brackets painted when on")
chk(sum(indic_count(i) for i in E.INDENT_INDICS) == 0, "indent guides absent when off")
w.set_editor_pref("rainbow_indent", True)
chk(sum(indic_count(i) for i in E.INDENT_INDICS) > 0, "rainbow indent guides painted when switched on")
w.set_editor_pref("rainbow_brackets", False)
chk(sum(indic_count(i) for i in E.RAINBOW_INDICS) == 0, "rainbow brackets cleared when switched off")
# persistence
from PyQt5.QtCore import QSettings
chk(str(QSettings("Zeyad", "Z Code").value("editor/size")) == "16", "prefs persisted")
dlg = SettingsDialog(w)
chk(dlg.ed_size.value() == 16 and not dlg.ed_rb.isChecked() and dlg.ed_ri.isChecked(), "settings dialog shows saved prefs")
dlg.ed_lh.setValue(1.7)
chk(abs(E.PREFS["line_height"] - 1.7) < 1e-6, "settings spin drives the editor")
dlg._reset_editor()
chk(E.PREFS == E.PREFS_DEFAULT and ed.lexer().font(0).pointSize() == 11 and ed.SendScintilla(2526) + ed.SendScintilla(2528) == round(0.5 * QFontMetrics(E._mono_font()).height()), "reset to defaults restores everything")
# new editors pick prefs up
w.set_editor_pref("size", 13)
w.open_path(proj + "/a.py"); w.new_tab(content="x", title="n")
chk(w.current_editor().lexer().font(0).pointSize() == 13, "new editors start with the saved size")
# terminal zoom: glyph font must change size, not only the cell metrics
tv = w.terminal.current().view
f0 = tv._font_for(True, False, False, False).pointSize()
w.terminal.zoom(4)
f1 = tv._font_for(True, False, False, False).pointSize()
chk(f1 == tv._font.pointSize() and f1 > f0, "terminal zoom resizes bold/italic glyph fonts too (%d -> %d)" % (f0, f1))
chk(tv._font_for(False, False, False, False).pointSize() == tv._font.pointSize(), "plain glyph font matches")

# ---- settings dialog: ONE language at a time, in both languages, live toggle
import re
from PyQt5.QtWidgets import QLabel, QAbstractButton, QCheckBox as _CB, QTabWidget, QTableWidget
AR = re.compile("[\u0600-\u06ff]")
def dlg_texts(d):
    out = [d.windowTitle()]
    out += [x.text() for x in d.findChildren(QLabel)] + [x.text() for x in d.findChildren(QAbstractButton)]
    for tw in d.findChildren(QTabWidget):
        out += [tw.tabText(i) for i in range(tw.count())]
    for tb in d.findChildren(QTableWidget):
        out += [tb.horizontalHeaderItem(i).text() for i in range(tb.columnCount())]
        out += [tb.item(r, 0).text() for r in range(tb.rowCount()) if tb.item(r, 0)]
    return [t for t in out if t]
def mixed(d, lang):
    bad = []
    for t in dlg_texts(d):
        if lang == "en" and AR.search(t) and " | " in t: bad.append(t)
        if lang == "ar" and re.search("[A-Za-z]{3,}", t) and AR.search(t) and " | " in t: bad.append(t)
    return bad
if w.lang != "en": w.set_language("en")
d1 = SettingsDialog(w)
chk(not mixed(d1, "en") and not any(AR.search(t) for t in dlg_texts(d1)), "settings dialog EN: no Arabic side shown")
w.set_language("ar")
d2 = SettingsDialog(w)
chk(not any(re.search("[A-Za-z]{2,}", t) and " | " in t for t in dlg_texts(d2)), "settings dialog AR: no pairs")
chk("الخط:" in " ".join(dlg_texts(d2)) and not any("font |" in t or "font size" in t for t in dlg_texts(d2)), "settings dialog AR: Arabic only")
d2.lang.setCurrentIndex(d2.lang.findData("en"))
chk(w.lang == "en" and not any(AR.search(t) for t in dlg_texts(d2)), "live switch from the dialog to EN leaves no Arabic")

# ---- 3.56.1 whitespace dots: default on, toggle in Editor tab, live on all editors
from PyQt5.QtWidgets import QCheckBox as _C
w.reset_editor_prefs()
chk(w._render_ws is True and ed._ws_on and ed.whitespaceVisibility() != 0, "whitespace visible by default (3.56.1)")
dws = SettingsDialog(w)
chk(dws.render_ws.parent() is dws.tabs.widget(1) and dws.render_ws.isChecked(), "whitespace toggle lives in the Editor tab, checked")
dws.render_ws.setChecked(False)
chk(ed.whitespaceVisibility() == 0 and str(QSettings("Zeyad", "Z Code").value("render_ws")) == "false", "toggle off applies live and persists")
w.new_tab(content="a b\tc", title="m")
chk(w.current_editor().whitespaceVisibility() == 0, "new editors follow the saved toggle")
dws.render_ws.setChecked(True)
chk(all(e.whitespaceVisibility() != 0 for e in w._all_editors()), "toggle on reaches every open editor")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
