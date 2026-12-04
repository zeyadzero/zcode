"""smoke_3766: language-server UI against REAL servers: merged completion, format document,
honest per-server state dialog. Screens in /downloads/review/lsp_*.png (PNG)."""
import os, sys, tempfile, time, shutil, faulthandler
faulthandler.dump_traceback_later(70, exit=True)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.environ.get("HOME")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
def pump(sec=0.2):
    t = time.time()
    while time.time() - t < sec: app.processEvents(); time.sleep(0.01)
def wait(fn, sec=40):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        if fn(): return True
        time.sleep(0.05)
    return False
from zcode import lspregistry as R
from zcode.mainwindow import MainWindow
OUT = "/downloads/review"; os.makedirs(OUT, exist_ok=True)
proj = "/tmp/zeyad_proj"; shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); pump(0.5)
w.explorer.root_path = proj

# ---- 1. merged completion (python / pylsp)
pf = os.path.join(proj, "app.py"); open(pf, "w").write("import os\nos.pa")
ed = w.new_tab(pf); pump(0.3)
ed.setCursorPosition(1, 5)
chk(wait(lambda: w._lsp_state.get("python", ("",))[0] == "running"), "pylsp reaches state running")
local_only = len(ed._local_suggs)
ed._refresh_completion()
chk(wait(lambda: any(s.kind == "lsp" for s in ed._popup._suggestions), 20), "LSP items arrive into the SAME popup")
labs = [s.label for s in ed._popup._suggestions]
chk(any(l.startswith("path") for l in labs), "popup lists os.path from the server: %s" % labs[:5])
chk(len(labs) == len(set(labs)), "no duplicate rows (one list, not two)")
pump(0.05); ed._popup.grab().save(OUT + "/lsp_completion_popup.png"); ed.grab().save(OUT + "/lsp_completion.png")

# slow server: the local list must show immediately and the late answer is dropped
ed.setText("import os\nwords_here = 1\nwor"); ed._rebuild_words(); ed.setCursorPosition(2, 3)
real = w._lsp_complete
def slow(e, gen, l, c):
    import threading
    threading.Timer(0.6, lambda: w._lsp_bridge.completed.emit(e, gen, l, c,
        [{"label": "never_shown", "insert": "never_shown", "kind": "", "detail": ""}])).start()
ed.lsp_complete = slow
ed._refresh_completion()   # popup is checked before any event loop turn
chk(any("words_here" in s.label for s in ed._popup._suggestions), "slow server: local words show at once")
ed.setCursorPosition(2, 2); ed._lsp_gen += 1; pump(1.0)
chk(not any(s.label.startswith("never_shown") for s in ed._popup._suggestions), "stale server answer is ignored")
ed.lsp_complete = real

# ---- 2. format document (yaml-language-server; go via gopls)
yf = os.path.join(proj, "k.yaml"); open(yf, "w").write("a:   1\nb:\n      - x\n      -   y\n")
ey = w.new_tab(yf); pump(0.3); w.tabs.setCurrentWidget(ey) if hasattr(w, "tabs") else None
w._lsp_client_for(ey)
chk(wait(lambda: w._lsp_live_client(ey) is not None, 60), "yaml server running")
before = ey.text(); w.current_editor = lambda e=ey: e
w._lsp_format()
chk(wait(lambda: ey.text() != before, 20), "format document rewrote the text: %r" % ey.text()[:40])
ey.undo(); pump(0.1)
chk(ey.text() == before, "one undo restores the original text")
w._lsp_format(); wait(lambda: ey.text() != before, 20)

# ---- 3. honest state dialog
from zcode.lspmanager import LspManagerDialog
w.set_language("en")
dlg = LspManagerDialog(w); dlg.show(); pump(0.4)
rows = {k: dlg.table.item(i, 2).text() for i, k in enumerate(dlg.keys)}
chk(rows["python"].startswith("Running"), "python row says Running: %s" % rows["python"])
chk(rows["yaml"].startswith("Running"), "yaml row says Running")
chk(rows["rust"].startswith("Installed, not started"), "rust-analyzer installed but NOT shown as running: %s" % rows["rust"])
chk(rows["java"].startswith("Installed, not started"), "java row not shown running")
feat = dlg.table.item(dlg.keys.index("python"), 4).text()
chk("completion" in feat and "definition" in feat, "features come from the live server: %s" % feat)
chk(dlg.table.item(dlg.keys.index("rust"), 4).text() == "-", "no features claimed for a server that is not running")
dlg.table.selectRow(dlg.keys.index("rust")); pump(0.1)
chk(all("?" not in dlg.table.item(i, 3).text() for i in range(len(dlg.keys))), "no question mark in the Version column")
ji = dlg.keys.index("json")
if not R.installed("json"):
    chk(dlg.table.item(ji, 2).text() == "Not installed" and "npm install" in dlg.table.item(ji, 2).toolTip(), "missing server: state cell is only the state, command in tooltip")
chk(dlg.btn_start.isEnabled() and not dlg.btn_install.isEnabled(), "buttons follow the state")
dlg.grab().save(OUT + "/lsp_servers_en.png")
w.set_language("ar"); pump(0.3)
dlg2 = LspManagerDialog(w); dlg2.show(); pump(0.4)
chk("يعمل" in dlg2.table.item(0, 2).text() and "Running" not in dlg2.table.item(0, 2).text(), "AR mode shows only Arabic state")
chk("إكمال" in dlg2.table.item(0, 4).text() and "completion" not in dlg2.table.item(0, 4).text(), "AR features column is Arabic only")
dlg2.grab().save(OUT + "/lsp_servers_ar.png")
w._lsp_shutdown(); w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
