import os, sys, tempfile, json, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QDialog
from PyQt5.QtCore import QSettings
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import theme as th
w = MainWindow(); w.resize(1300, 800); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1.5)
out = "/downloads/review/s45/"
res = {}
for n in ("Rider Darcula", "Rider Light", "VS Dark", "VS Light", "VS Blue", "Z Dark"):
    w.apply_theme(n); pump(.6)
    w.grab().save(out + "theme_%s.png" % n.replace(" ", "_"))
# settings override flow on Rider Darcula
from zcode.settingspanel import SettingsDialog
w.apply_theme("Rider Darcula"); pump(.3)
d = SettingsDialog(w); d.resize(700, 560); d.show(); pump(.3)
d.theme.setCurrentText("Rider Darcula"); d.ov_token.setCurrentIndex(d.ov_token.findData("text")); pump(.2)
d.grab().save(out + "override_before.png")
before = th.THEMES["Rider Darcula"]["text"]
th.set_override("Rider Darcula", "text", "#FF8800"); d._ov_apply("Rider Darcula"); pump(.5)
d.grab().save(out + "override_set.png"); w.grab().save(out + "override_window.png")
res["override"] = {"before": before, "after": th.THEMES["Rider Darcula"]["text"], "persisted_in_settings": str(QSettings("Zeyad", "Z Code").value("theme_override/Rider Darcula/text"))}
d._ov_reset(True); pump(.5)
res["override"]["after_reset"] = th.THEMES["Rider Darcula"]["text"]; res["override"]["reset_btn_enabled"] = d.ov_reset.isEnabled()
d.grab().save(out + "override_reset.png")
json.dump(res, open(out + "s45.json", "w"), indent=1)
print(json.dumps(res), flush=True)
os._exit(0)
