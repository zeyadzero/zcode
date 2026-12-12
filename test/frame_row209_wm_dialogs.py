"""Row 209 frames: the dialogs under a real window manager, on a light theme.

The row's open item was that the session it was framed in had no window manager, so the dialog
had a frame and a background but no title bar (the title bar is the WM's work), and that the
raised surface was only looked at on a dark theme.

    python3 test/frame_row209_wm_dialogs.py
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

DISP = ":98"
xvfb = subprocess.Popen(["Xvfb", DISP, "-screen", "0", "1400x900x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
os.environ["DISPLAY"] = DISP
wm = subprocess.Popen(["xfwm4", "--compositor=on", "--replace"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2.0)

from PyQt5.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

app = QApplication([])
from zcode import msgbox  # noqa: E402
msgbox.install()          # the app installs this at start-up; a raw QMessageBox would show Qt's English buttons
from zcode import i18n, theme  # noqa: E402

theme.set_current("Z Light")
app.setStyleSheet(theme.qss("Z Light"))


OUT = "/downloads/reports"

# 1. the secrets prompt (vaultui._ask builds one of these)
dlg = QInputDialog()
dlg.setWindowTitle(i18n.T("new secret | سر جديد"))
dlg.setLabelText(i18n.T("name for the secret | اسم السر"))
dlg.setOkButtonText(i18n.T("OK | موافق"))
dlg.setCancelButtonText(i18n.T("Cancel | إلغاء"))
dlg.resize(520, 180)
i18n.apply_language(dlg, "ar")
dlg.show()
app.processEvents()
time.sleep(1.2)
p1 = os.path.join(OUT, "r209-secret-dialog-wm-ar.png")
subprocess.run(["scrot", "-o", p1])
print("wrote", p1)

# 2. the VM confirm (a QMessageBox, the shape the vagrant panel asks with)
box = msgbox.build(None, QMessageBox.Warning, i18n.T("VMs | الأجهزة"),
                   i18n.T("destroy the machine? | تحذف الجهاز؟"),
                   QMessageBox.Yes | QMessageBox.No)
box.setInformativeText(i18n.T("this cannot be undone | لا يمكن التراجع"))
box.resize(560, 220)
i18n.apply_language(box, "ar")
box.show()
app.processEvents()
time.sleep(1.2)
p2 = os.path.join(OUT, "r209-vm-dialog-wm-ar.png")
subprocess.run(["scrot", "-o", p2])
print("wrote", p2)

for p in (p1, p2):
    print(p, os.path.getsize(p), "bytes")
box.close()
dlg.close()
wm.terminate()
xvfb.terminate()
