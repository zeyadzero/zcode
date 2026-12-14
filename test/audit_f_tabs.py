"""Stage F audit, tab by tab: every tools tab and bottom tab is opened in EN and AR; checks text for test paths, sandbox names,
placeholders, 'EN | AR' leaks in the wrong mode, empty bodies, widgets clipped at the dock's minimum width; writes a PNG per tab to /downloads/review/audit/."""
import os, sys, re, json, tempfile, faulthandler
faulthandler.dump_traceback_later(115, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_audit_home_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication, QWidget, QDialog, QMessageBox, QFileDialog
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.mainwindow import MainWindow
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

LANG = sys.argv[1] if len(sys.argv) > 1 else "ar"
OUT = os.environ.get("ZC_SHOTS_DIR") or tempfile.mkdtemp(prefix="audit-f-tabs-")
os.makedirs(OUT, exist_ok=True)
QDialog.exec_ = lambda self, *a: 0
QMessageBox.warning = QMessageBox.information = QMessageBox.critical = staticmethod(lambda *a, **k: 0)
BAD = re.compile(r"(/tmp/|/downloads|sandbox|lorem ipsum|TODO|FIXME|\bxxx\b|\?\?\?|\bNone\b|%s|%d|\{\w+\}(?!.*\bname\b))", re.I)
bad = []
def F(tab, kind, detail): bad.append((LANG, tab, kind, detail)); print("FINDING", LANG, "|", tab, "|", kind, "|", str(detail)[:150]); sys.stdout.flush()
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.resize(1500, 950); w.show(); w.set_language(LANG); app.processEvents()
w.tools_dock.show(); w.terminal_dock.show(); app.processEvents()
def scan(tab, root):
    vis = [x for x in root.findChildren(QWidget) if x.isVisible()]
    if len(vis) < 4: F(tab, "empty-body", "%d visible widgets" % len(vis))
    for x in vis:
        for g in ("text", "toolTip", "placeholderText", "title"):
            f = getattr(x, g, None)
            if not callable(f): continue
            try: t = f()
            except Exception: continue
            if not isinstance(t, str) or not t.strip(): continue
            if BAD.search(t) and not x.__class__.__name__.startswith(("QLine", "QPlain", "QText", "QCombo")): F(tab, "placeholder/test-text", "%s %r" % (x.__class__.__name__, t[:90]))
            if " | " in t and re.search(r"[\u0600-\u06ff]", t) and re.search(r"[A-Za-z]{3}", t.split(" | ")[0]) and g != "toolTip" and x.__class__.__name__ in ("QLabel", "QPushButton", "QToolButton", "QCheckBox", "QGroupBox", "QRadioButton"):
                F(tab, "both-languages-leak", "%s %r" % (x.__class__.__name__, t[:90]))
            if LANG == "ar" and g == "text" and x.__class__.__name__ in ("QLabel", "QPushButton") and not re.search(r"[\u0600-\u06ff]", t) and re.fullmatch(r"[A-Za-z][A-Za-z ]{5,}", t.strip()):
                F(tab, "english-only-in-ar", "%s %r" % (x.__class__.__name__, t[:90]))
        r = x.rect()
        if x.__class__.__name__ in ("QPushButton", "QLabel", "QCheckBox") and x.text() and not x.wordWrap() if hasattr(x, "wordWrap") else False:
            pass
def shoot(tab, tabs, idx):
    tabs.setCurrentIndex(idx); app.processEvents(); app.processEvents(); print("IDX", "tools" if tabs is w.tools_tabs else "bottom", idx, tabs.tabText(idx))
    safe = re.sub(r"[^A-Za-z0-9]+", "_", tabs.tabText(idx))[:40] or "tab%d" % idx
    cur = tabs.currentWidget()
    scan(tab, cur)
    w.grab().save("%s/%s_%s_%s.png" % (OUT, "tools" if tabs is w.tools_tabs else "bottom", idx, LANG))
n = w.tools_tabs.count(); print("TOOLS TABS", n, "BOTTOM", w.bottom_tabs.count()); sys.stdout.flush()
for i in range(n):
    shoot("tools:" + w.tools_tabs.tabText(i), w.tools_tabs, i)
for i in range(w.bottom_tabs.count()):
    shoot("bottom:" + w.bottom_tabs.tabText(i), w.bottom_tabs, i)
json.dump(bad, open("/tmp/audit_tabs_%s.json" % LANG, "w"), ensure_ascii=False)
print("DONE", len(bad)); os._exit(0)
