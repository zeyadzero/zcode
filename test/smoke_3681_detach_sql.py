"""3.68.1+ (bundled in 3.68.0): detached/pinned tool windows scroll and can
maximize (a tall tool used to push the window minimum past the screen), and
the Data tool's .sql open/save buttons are hardened (encoding fallback, size
guard, save errors, no silent exceptions)."""
import os, sys, tempfile, time
sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-3681-")
from PyQt5.QtWidgets import QApplication, QFileDialog, QPushButton, QMessageBox
app = QApplication([])
from zcode.mainwindow import MainWindow
fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)

w = MainWindow(); w.show(); app.processEvents()
titles = [t for t, _tb, _wd, _d in w.hub_collect()]
data_t = "Data" if "Data" in titles else titles[0]

# 1) detached window: content fills, minimum size is small (maximize possible)
w.detach_tool(data_t); app.processEvents()
win = w._detached[data_t]
from PyQt5.QtWidgets import QScrollArea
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

check("detached central is a resizable scroll area",
      isinstance(win.centralWidget(), QScrollArea) and win.centralWidget().widgetResizable())
check("detached min height is screen-friendly (<200)",
      win.minimumSizeHint().height() < 200)
win.resize(1200, 800); win.show(); app.processEvents(); time.sleep(0.3); app.processEvents()
sa = win.centralWidget()
check("scroll area fills the window", sa.size().height() > 700)
page = sa.widget()
check("page fills or scrolls (width fills)", page.size().width() >= sa.viewport().width() - 40)
# simulate a tall tool: give the page a big minimum height, window stays small
page.setMinimumHeight(3000)
win.resize(900, 500); app.processEvents(); time.sleep(0.2); app.processEvents()
check("tall tool: window can stay small and scrolls",
      sa.verticalScrollBar().maximum() > 0 and win.size().height() <= 540)
page.setMinimumHeight(0)
win.showMaximized(); app.processEvents(); time.sleep(0.2); app.processEvents()
check("maximize works", win.isMaximized())
win.showNormal(); app.processEvents()

# re-dock still returns the real page
win.redock(); app.processEvents()
check("re-dock returns the tool", data_t in [t for t, _tb, _wd, _d in w.hub_collect()] and not w._detached)

# 2) pinned window gets the same treatment
pm = w.pin_mgr
for i in range(w.tools_tabs.count()):
    if w.tools_tabs.tabText(i) == data_t:
        k = pm.key_of(w.tools_tabs.widget(i))
        break
twin = pm.open_window(k, data_t); app.processEvents()
check("pin window opens", twin is not None)
check("pin window central is a resizable scroll area",
      isinstance(twin.centralWidget(), QScrollArea) and twin.centralWidget().widgetResizable())
twin.close(); app.processEvents()
check("pin window close returns the tab", data_t in [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())])

# 3) .sql open/save hardening with a real query tab
panel = None
for t, _tb, wd, _d in w.hub_collect():
    if t == data_t:
        from zcode.dbclient import DBPanel
        panel = wd.findChildren(DBPanel)[0] if wd.findChildren(DBPanel) else wd
tab = panel.open_query("no-conn")
app.processEvents()
warnings = []
QMessageBox.warning = staticmethod(lambda *a, **k: warnings.append(str(a[2] if len(a) > 2 else a)) or 0)
# cp1256-encoded Arabic script must load (it used to raise UnicodeDecodeError)
p1 = "/tmp/ar_cp1256.sql"
open(p1, "wb").write("SELECT N'\\u0645\\u0631\\u062d\\u0628\\u0627' -- \xd1\xe6\xc7\r\n".encode("latin-1") if False else "SELECT 1; -- \xd1\xe6\xc7\r\n".encode("latin-1"))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (p1, ""))
tab.open_sql_file(); app.processEvents()
check("cp1256 .sql loads without exception", "loaded:" in tab.count.text())
check("cp1256 content readable", "SELECT 1;" in tab.sql.text())
# utf-8 still fine
p2 = "/tmp/utf8.sql"
open(p2, "w", encoding="utf-8").write("SELECT 'مرحبا';\n")
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (p2, ""))
tab.open_sql_file(); app.processEvents()
check("utf-8 .sql loads", "مرحبا" in tab.sql.text())
# oversized file is refused with a message, not an OOM/hang
p3 = "/tmp/huge.sql"
with open(p3, "w") as f:
    f.write("SELECT 1;\n" + "-- pad\n" * (21 * 1024 * 1024 // 7))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (p3, ""))
tab.open_sql_file(); app.processEvents()
check("oversized .sql refused with a warning", any("too large" in m for m in warnings))
check("editor content unchanged after refuse", "مرحبا" in tab.sql.text())
# unreadable file path -> warning, no exception
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("/nonexistent/x.sql", ""))
tab.open_sql_file(); app.processEvents()
check("missing file warns, no exception", any("cannot read" in m for m in warnings))
# save to an unwritable location -> warning, no exception
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("/nonexistent-dir/q.sql", ""))
tab.save_sql_file(); app.processEvents()
check("save failure warns, no exception", any("save failed" in m for m in warnings))
# normal save still works
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("/tmp/q_ok", ""))
tab.sql.setText("SELECT 2;")
tab.save_sql_file(); app.processEvents()
check("normal save appends .sql and writes", os.path.isfile("/tmp/q_ok.sql") and open("/tmp/q_ok.sql").read() == "SELECT 2;")

print("FAILS", len(fails)); sys.exit(1 if fails else 0)
