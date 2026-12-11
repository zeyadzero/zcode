"""Row 254 frame: a message from the app, in the app's own dialog."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_notice_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
app = QApplication([])
from zcode import i18n, confirm, savefeedback

win = QWidget()
win.setWindowTitle("Z Code")
lay = QVBoxLayout(win)
lay.addWidget(QLabel("…"))
i18n.apply_language(win, "ar", app)
win.resize(900, 400)
win.show()
for _ in range(20):
    app.processEvents(); time.sleep(0.02)

def shoot(parent, title, body, ok=None):
    from zcode.confirm import NoticeDialog, OK_WORD
    dlg = NoticeDialog(win, title, body, ok or OK_WORD)
    dlg.show()
    for _ in range(30):
        app.processEvents(); time.sleep(0.02)
    subprocess.run(["scrot", "-o", "/downloads/reports/r149-notice-dialog-ar.png"])
    print("frame /downloads/reports/r149-notice-dialog-ar.png")
    print("title:", dlg.windowTitle(), "| body:", dlg.body.text()[:90])
    print("button:", dlg.ok_btn.text(), "| x=%d of %d" % (dlg.ok_btn.x(), dlg.width()))
    os._exit(0)

confirm.notice = shoot
savefeedback._no_fm(win, "/home/zeyad/out/report.pdf")
print("no dialog appeared")
