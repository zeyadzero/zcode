"""R50: theme, language, zoom survive a restart (clean quit and hard kill). usage: persist_restart.py set|check [outdir]"""
import os, sys, time, signal
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.mainwindow import MainWindow
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1400, 900); w.show(); app.processEvents()
w._lazy_extras(); w._offer_recovery = lambda: None
for _ in range(30): app.processEvents(); time.sleep(0.02)
mode = sys.argv[1] if len(sys.argv) > 1 else "clean"
if mode == "set":
    w.apply_theme("Dracula"); w.set_language("ar")
    w.current_editor() or w.new_tab(); w.current_editor().setFocus(); [w.zoom(1) for _ in range(3)]
    for _ in range(20): app.processEvents(); time.sleep(0.02)
    print("SET theme=%s lang=%s zoom=%s" % (w.mode, w.lang, getattr(w, "editor_zoom", None)), flush=True)
    kill = sys.argv[2] if len(sys.argv) > 2 else "clean"
    if kill == "hard":
        os.kill(os.getpid(), signal.SIGKILL)
    w.close(); app.processEvents(); os._exit(0)
else:
    print("CHECK theme=%s lang=%s zoom=%s" % (w.mode, w.lang, getattr(w, "editor_zoom", None)), flush=True)
    import tempfile
    outdir = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="persist-restart-")
    name = sys.argv[3] if len(sys.argv) > 3 else "check"
    os.makedirs(outdir, exist_ok=True)
    w.grab().save(os.path.join(outdir, "restart_" + name + ".png"))
    os._exit(0)
