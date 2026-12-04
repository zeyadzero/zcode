"""3.90.12: language box shows names, stored code unchanged; colour row separates swatch and hex."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.settingspanel import SettingsDialog
w = MainWindow(); app.processEvents()
d = SettingsDialog(w)
bad = 0
def check(n, c):
    global bad
    print(("PASS " if c else "FAIL ") + n); bad += (not c)
texts = [d.lang.itemText(i) for i in range(d.lang.count())]
check("names shown", set(texts) == {"العربية", "English"})
check("codes stored", {d.lang.itemData(i) for i in range(d.lang.count())} == {"ar", "en"})
d.lang.setCurrentIndex(d.lang.findData("ar")); app.processEvents()
check("select AR stores ar", w.lang == "ar")
d.lang.setCurrentIndex(d.lang.findData("en")); app.processEvents()
check("select EN stores en", w.lang == "en")
check("hex is its own LTR label", d.ov_hex.text().startswith("#") and d.ov_hex.layoutDirection() == 0)
check("no leftover Latin 'التيرمنال'", "التيرمنال" not in " ".join(d._ov_labels.values()))
sys.exit(1 if bad else 0)
