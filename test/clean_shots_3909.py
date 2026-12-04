"""clean_shots: themes + override frames with an ordinary project, no test-box prompt/paths."""
import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import theme as th
w = MainWindow(); w.resize(1280, 780); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
w.open_folder("/tmp/clean/my-project"); pump(.5)
try: w.open_file("/tmp/clean/my-project/src/app.py")
except Exception: pass
w.terminal_dock.hide(); pump(.3)
out = "/downloads/review/clean/"; os.makedirs(out, exist_ok=True)
for n in ("Rider Darcula", "Rider Light", "VS Dark", "VS Light", "VS Blue"):
    w.apply_theme(n); pump(.5); w.grab().save(out + "theme_%s.png" % n.replace(" ", "_"))
from zcode.settingspanel import SettingsDialog
w.apply_theme("Rider Darcula"); pump(.3)
d = SettingsDialog(w); d.resize(700, 460); d.show(); d.theme.setCurrentText("Rider Darcula"); pump(.3)
d.ov_token.setCurrentIndex(d.ov_token.findData("accent")); pump(.2)
d.grab().save(out + "override_dialog.png")
th.set_override("Rider Darcula", "accent", "#FF8800"); d._ov_apply("Rider Darcula"); pump(.5)
d.grab().save(out + "override_dialog_set.png"); w.grab().save(out + "override_applied.png")
d._ov_reset(True); d.close()
os._exit(0)
