"""Row 254 frame: the save-ended dialog - open folder, open file, and a way out."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_saved_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
app = QApplication([])
from zcode import i18n, savefeedback

win = QWidget(); win.setWindowTitle("Z Code")
lay = QVBoxLayout(win); lay.addWidget(QLabel("…"))
i18n.apply_language(win, "ar", app)
win.resize(900, 420); win.show()
for _ in range(20):
    app.processEvents(); time.sleep(0.02)

out = os.path.join(tempfile.mkdtemp(prefix="zc_out_"), "report.pdf")
open(out, "w").write("x")
box = savefeedback.saved(win, out, note="6 صفحات | 6 pages")
for _ in range(40):
    app.processEvents(); time.sleep(0.02)
subprocess.run(["scrot", "-o", "/downloads/reports/r150-saved-dialog-ar.png"])
print("frame /downloads/reports/r150-saved-dialog-ar.png")
print("title:", box.windowTitle())
print("body:", box.body_text_raw[:80].replace("\n", " | "))
print("actions:", [b.text() for b in box.action_buttons])
print("close:", box.close_btn.text(), "| default:", box.close_btn.isDefault())
print("modal?", box.isModal())
os._exit(0)
