"""Stage F audit: trigger every menu action and toolbar button of the real MainWindow, with dialogs stubbed so they can be inspected
(size vs minimum size hint, empty body, test paths / placeholders in visible text). Writes /tmp/audit_f.json and prints findings."""
import os, sys, json, tempfile, traceback, re, faulthandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_core as AC
faulthandler.dump_traceback_later(110, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_audit_home_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import (QApplication, QDialog, QMessageBox, QFileDialog, QInputDialog, QMenu, QAction, QLabel, QPushButton,
                             QToolButton, QMainWindow, QWidget, QColorDialog, QAbstractScrollArea, QFontDialog, QLineEdit, QPlainTextEdit, QTextEdit, QListWidget, QTableWidget, QTreeWidget)
from PyQt5.QtCore import QTimer, Qt
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.mainwindow import MainWindow
LANG = sys.argv[1] if len(sys.argv) > 1 else "en"
findings = []; seen = {}
shaped = {"measured": 0, "skipped": 0, "titles": []}
cur = {"a": None}
BAD = AC.BAD  # the judgement rules live in test/audit_core.py so they can be tested
def F(kind, what, detail=""):
    findings.append({"kind": kind, "action": cur["a"], "what": what, "detail": detail}); print("FINDING", kind, "|", cur["a"], "|", what, "|", str(detail)[:140]); sys.stdout.flush()
def texts(w):
    out = []
    for c in [w] + w.findChildren(QWidget):
        for getter in ("text", "toolTip", "placeholderText", "title", "windowTitle"):
            f = getattr(c, getter, None)
            if callable(f):
                try:
                    t = f()
                    if isinstance(t, str) and t.strip(): out.append((c.__class__.__name__, t))
                except Exception: pass
    return out
def _content(c):
    for g in ("text", "toPlainText", "placeholderText"):
        f = getattr(c, g, None)
        if callable(f):
            try:
                t = f()
                if isinstance(t, str) and t.strip(): return t
            except Exception: pass
    return ""
def inspect(d, how):
    # a dialog read before Qt lays it out is 100x30 for every one of them: the
    # clipped rule then fires on whichever dialog the event loop had not reached,
    # so the same run said "clipped" about C# console, then nginx, then nothing.
    # Settle the layout first, then measure.
    d.show(); app.processEvents()
    d.ensurePolished()
    if d.layout() is not None: d.layout().activate()
    app.processEvents()
    key = (d.__class__.__name__, d.windowTitle())
    msz = d.minimumSizeHint(); sz = d.size()
    # Row 239 (Zeyad, 01:11): a dialog that draws its own buttons or labels outside its own
    # frame is the same defect as a clipped label. Measured at the size the dialog chose,
    # before anything here resizes it.
    def _in_scroll_area(wdg):
        """Content inside a scroll area is reachable by scrolling; it is not outside the frame."""
        up = wdg.parentWidget()
        while up is not None and up is not d:
            if isinstance(up, QAbstractScrollArea):
                return True
            up = up.parentWidget()
        return False
    # a dialog Qt has not laid out yet reports 100x30 and every child at height 0: measuring
    # that is how the same run blamed Terraform, then About, then nothing. Only a dialog with
    # real geometry is measured, and only children that have been drawn.
    _laid = d.isVisible() and d.width() > 50 and d.height() > 50
    shaped["measured" if _laid else "skipped"] += 1
    if _laid:
        shaped["titles"].append("%s %r" % (d.__class__.__name__, d.windowTitle()))
    for wdg in ([c for c in d.findChildren(QWidget) if c.isVisible() and not _in_scroll_area(c)]
                if _laid else []):
        br = wdg.mapTo(d, wdg.rect().bottomRight())
        if br.x() > d.width() + 2 or br.y() > d.height() + 2:
            F("child-beyond-dialog", "%s %r: %s at (%d,%d) in a %dx%d dialog"
              % (key[0], key[1], wdg.__class__.__name__, br.x(), br.y(), d.width(), d.height()))
        if isinstance(wdg, QLabel) and wdg.wordWrap() and wdg.text().strip() and wdg.height() > 0:
            need = wdg.heightForWidth(wdg.width())
            if need > wdg.height() + 2:
                F("wrapped-label-cut", "%s %r: %r needs %d px, got %d"
                  % (key[0], key[1], wdg.text()[:60], need, wdg.height()))
    d.resize(max(1, d.minimumWidth()) if d.minimumWidth() > 0 else msz.width(), msz.height()); app.processEvents()
    vis = [c for c in d.findChildren(QWidget) if c.isVisible()]
    wtxt = [(c.__class__.__name__, _content(c)) for c in vis]
    # and a dialog Qt has not laid out is 100x30 for every one of them, so an explicit size
    # only counts as clipping once the dialog has real geometry
    _resized = _laid and d.testAttribute(__import__("PyQt5.QtCore", fromlist=["Qt"]).Qt.WA_Resized)
    for kind, what in AC.judge_dialog(key[0], key[1], (sz.width(), sz.height()), (msz.width(), msz.height()), wtxt, LANG, _resized):
        F(kind, what)
    for cls, t in texts(d):
        for kind, what in AC.judge_text(t, LANG):
            F(kind, "%s %r: %s" % (key[0], key[1], what))
    seen[str(key)] = (sz.width(), sz.height(), msz.width(), msz.height())
def fake_exec(self, *a, **k):
    inspect(self, "exec"); self.hide(); return 1 if isinstance(self, QInputDialog) else 0
QDialog.exec_ = fake_exec
QDialog.exec = fake_exec
QMessageBox.warning = staticmethod(lambda *a, **k: (F("messagebox", "warning shown: %r %r" % (a[1] if len(a) > 1 else "", a[2] if len(a) > 2 else "")), 0)[1])
QMessageBox.information = staticmethod(lambda *a, **k: (F("messagebox-info", "%r %r" % (a[1] if len(a) > 1 else "", (a[2] if len(a) > 2 else "")[:80])), 0)[1])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
QMessageBox.critical = staticmethod(lambda *a, **k: (F("messagebox-critical", "%r %r" % (a[1] if len(a) > 1 else "", (a[2] if len(a) > 2 else "")[:80])), 0)[1])
# A stub that returns "cancelled" without saying so makes every action that opens a
# dialog look dead: File > Open, Save As, Go to Line, Set update repo and Open PDF
# externally all read as "no visible effect" only because the dialog never appeared.
# The stubs record the call, so an opened dialog counts as the visible effect it is.
stub_calls = []
def _stub(name, value):
    def call(*a, **k):
        stub_calls.append(name)
        return value
    return staticmethod(call)
QFileDialog.getOpenFileName = _stub("QFileDialog.getOpenFileName", ("", ""))
QFileDialog.getOpenFileNames = _stub("QFileDialog.getOpenFileNames", ([], ""))
QFileDialog.getSaveFileName = _stub("QFileDialog.getSaveFileName", ("", ""))
QFileDialog.getExistingDirectory = _stub("QFileDialog.getExistingDirectory", "")
QInputDialog.getText = _stub("QInputDialog.getText", ("", False))
QInputDialog.getItem = _stub("QInputDialog.getItem", ("", False))
QInputDialog.getInt = _stub("QInputDialog.getInt", (0, False))
QMenu.exec_ = lambda self, *a, **k: stub_calls.append("QMenu.exec_")
QMenu.popup = lambda self, *a, **k: stub_calls.append("QMenu.popup")
errs = []
def hook(t, v, tb):
    errs.append("".join(traceback.format_exception(t, v, tb))[-500:])
sys.excepthook = hook
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language(LANG); app.processEvents()
from zcode import i18n; print("LANGSTATE", w.lang, i18n._CURRENT, LANG)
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

os.makedirs(HOME + "/projects/demo", exist_ok=True); open(HOME + "/projects/demo/a.py", "w").write("print('x')\n")
w.open_path(HOME + "/projects/demo/a.py"); app.processEvents()
SKIP = re.compile(r"(quit|exit|close window|restart|خروج|إنهاء|logout|sudo|install|تثبيت|check for update|update now|full ?screen|تحديث)", re.I)
acts = []
def walk(menu, path):
    for a in menu.actions():
        if a.menu(): walk(a.menu(), path + [a.text().replace("&", "")])
        elif not a.isSeparator(): acts.append((" > ".join(path + [a.text().replace("&", "")]), a))
for m in w.menuBar().actions():
    if m.menu(): walk(m.menu(), [m.text().replace("&", "")])
for tb in w.findChildren(__import__("PyQt5.QtWidgets", fromlist=["QToolBar"]).QToolBar):
    for a in tb.actions():
        if not a.isSeparator() and a.text(): acts.append(("toolbar > " + a.text().replace("&", ""), a))
print("ACTIONS", len(acts)); sys.stdout.flush()
done = set(); noop = 0
for name, a in acts:
    if id(a) in done: continue
    done.add(id(a)); cur["a"] = name
    if SKIP.search(name) or not a.isEnabled():
        if not a.isEnabled(): F("disabled", "action is disabled with a file open")
        continue
    if BAD.search(name) : F("placeholder/test-text", "menu text %r" % name)
    if LANG == "ar" and " | " in name: F("both-languages", "menu text %r" % name)
    n0 = len(errs); wins0 = len(QApplication.topLevelWidgets()); title0 = w.windowTitle(); sb0 = w.statusBar().currentMessage(); tabs0 = w.tabs.count()
    n_find = len(findings)
    def snap():
        ed = w.current_editor()
        return (sum(1 for x in w.findChildren(QWidget) if x.isVisible()), w.statusBar().currentMessage(), w.tabs.count(),
                hash(ed.text()) if ed else 0, len(seen), len(findings), w.windowTitle(), ed.lexer().__class__.__name__ if ed and ed.lexer() else "",
                ed.getCursorPosition() if ed else 0, getattr(w, "mode", ""), w.lang, ed.isReadOnly() if ed else 0,
                ed.marginWidth(0) if ed else 0, ed.wrapMode() if ed else 0, ed.font().pointSize() if ed else 0, ed.SendScintilla(ed.SCI_GETZOOM) if ed else 0, w.bottom_tabs.count(), w.bottom_tabs.currentIndex(), w.terminal.tabs.count(), w.terminal.tabs.currentIndex(), tuple(d.isVisible() for d in w.findChildren(__import__('PyQt5.QtWidgets', fromlist=['QDockWidget']).QDockWidget)), len(os.listdir(HOME + '/projects/demo')))
    # a theme action tested while the app is already on that theme changes nothing:
    # switch to the other one first, or the finding is about the starting state
    # the same trap as the theme: Home switches to the Start tab, and the window starts
    # on it, so pressing Home changes nothing and reads as dead
    if AC.needs_zoom_precondition(name):
        # resetting a zoom that is already zero moves nothing: start from 150%
        _e = w.current_editor()
        if _e: _e.SendScintilla(_e.SCI_SETZOOM, 10); app.processEvents()
    if AC.needs_home_switch(name, w.tabs.count()):
        w.tabs.setCurrentIndex(1); app.processEvents()
    if AC.needs_theme_switch(name):
        for oname, oact in acts:
            if oact is not a and oname.strip().endswith(("Z Dark", "Z Light")):
                oact.trigger(); app.processEvents()
                break
    w.statusBar().clearMessage(); app.processEvents()
    stub0 = len(stub_calls)
    s0 = snap()
    try:
        a.trigger(); app.processEvents(); app.processEvents()
    except Exception as e:
        F("exception", repr(e))
    if len(errs) > n0: F("exception", errs[-1][-300:])
    opened = stub_calls[stub0:]
    if opened:
        print("INFO opened-dialog |", name, "|", opened[0], "| the stub answered cancel", flush=True)
    else:
        for kind, what in AC.judge_action(s0, snap(), opened, len(errs) - n0):
            F(kind, what)
    # close stray top-levels / tabs the action opened
    for t in QApplication.topLevelWidgets():
        if t is not w and t.isVisible() and isinstance(t, (QDialog,)): t.hide()
    if w.lang != LANG: w.set_language(LANG)
    ed0 = w.current_editor()
    if ed0 and ed0.text() != "print('x')\n": ed0.setText("print('x')\n")
    while w.tabs.count() > tabs0: w.tabs.removeTab(w.tabs.count() - 1)
    w.recovery.clear_all()
json.dump({"findings": findings, "dialogs": seen, "actions": len(acts)}, open("/tmp/audit_f_%s.json" % LANG, "w"), ensure_ascii=False, indent=1)
print("DIALOGS measured", shaped["measured"], "skipped-not-laid-out", shaped["skipped"])
for _t in shaped["titles"][:40]:
    print("REACHED", _t)
print("ACTIONS", len(acts), "FINDINGS", len(findings)); sys.stdout.flush(); os._exit(0)
