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


def _visible(w):
    from PyQt5.QtWidgets import QWidget
    return sum(1 for c in w.findChildren(QWidget) if c.isVisible())


def _wait_painted(w, minimum, seconds=8.0):
    """Wait until the window has its widgets on screen, then a moment longer for the paint.

    A capture taken too early is a white rectangle with a title bar, which reads as "the dialog
    renders empty" -- so the frame is only taken once the widgets are visible and the window has
    had time to paint, and a capture with too few visible widgets fails instead of shipping.
    """
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if _visible(w) >= minimum:
            # keep the event loop running while the window paints: a plain sleep leaves the
            # paint events queued, and the capture then shows an empty white box
            end2 = time.time() + 2.0
            while time.time() < end2:
                app.processEvents()
                time.sleep(0.03)
            w.repaint()
            app.processEvents()
            return True
        time.sleep(0.1)
    return False


def _not_blank(path, rect):
    """True when the capture actually shows something inside the dialog's own rectangle."""
    from PyQt5.QtGui import QImage
    img = QImage(path)
    if img.isNull():
        return False
    x, y, w, h = rect
    seen = set()
    for yy in range(max(0, y), min(img.height(), y + h), 3):
        for xx in range(max(0, x), min(img.width(), x + w), 3):
            seen.add(img.pixel(xx, yy))
            if len(seen) > 12:
                return True
    return False

# 1. the secrets prompt (vaultui._ask builds one of these)
dlg = QInputDialog()
dlg.setWindowTitle(i18n.T("new secret | سر جديد"))
dlg.setLabelText(i18n.T("name for the secret | اسم السر"))
dlg.setOkButtonText(i18n.T("OK | موافق"))
dlg.setCancelButtonText(i18n.T("Cancel | إلغاء"))
dlg.resize(520, 180)
i18n.apply_language(dlg, "ar")
dlg.show()
dlg.raise_()
dlg.activateWindow()
if not _wait_painted(dlg, 3):
    raise SystemExit("FRAME FAILED: the secrets dialog shows %d widgets, it never painted" % _visible(dlg))
print("   secrets dialog widgets on screen: %d" % _visible(dlg))
p1 = os.path.join(OUT, "r209-secret-dialog-wm-ar.png")
subprocess.run(["scrot", "-o", p1])
g = dlg.frameGeometry()
if not _not_blank(p1, (g.x(), g.y(), g.width(), g.height())):
    raise SystemExit("FRAME FAILED: %s is blank inside the dialog" % p1)
print("wrote", p1)

# 2. the VM confirm (a QMessageBox, the shape the vagrant panel asks with)
box = msgbox.build(None, QMessageBox.Warning, i18n.T("VMs | الأجهزة"),
                   i18n.T("destroy the machine? | تحذف الجهاز؟"),
                   QMessageBox.Yes | QMessageBox.No)
box.setInformativeText(i18n.T("this cannot be undone | لا يمكن التراجع"))
box.resize(560, 220)
i18n.apply_language(box, "ar")
box.show()
box.raise_()
box.activateWindow()
if not _wait_painted(box, 3):
    raise SystemExit("FRAME FAILED: the VM dialog shows %d widgets, it never painted" % _visible(box))
print("   VM dialog widgets on screen: %d" % _visible(box))
p2 = os.path.join(OUT, "r209-vm-dialog-wm-ar.png")
subprocess.run(["scrot", "-o", p2])
g2 = box.frameGeometry()
if not _not_blank(p2, (g2.x(), g2.y(), g2.width(), g2.height())):
    raise SystemExit("FRAME FAILED: %s is blank inside the dialog" % p2)
print("wrote", p2)

for p in (p1, p2):
    print(p, os.path.getsize(p), "bytes")
box.close()
dlg.close()
wm.terminate()
xvfb.terminate()
