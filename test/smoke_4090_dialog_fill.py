#!/usr/bin/env python3
"""smoke_4090 (row 390): a dialog paints its own surface.

The theme is applied per window, so a dialog opened as its own window got no sheet and painted
nothing: the page behind read straight through its rows. The compare dialog was the control case
that proved the theme can paint a dialog properly; these two are the ones that could not.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5.QtCore import Qt
app = QApplication([])
import zcode.theme as theme, zcode.dbstudio as dbstudio, zcode.dbadminui as admin

# the real app applies the sheet per window (mainwindow.apply_theme), not to the app, so a
# parentless dialog gets no sheet at all. That is the state this test has to reproduce.
theme.set_current("Z Dark")
host = QWidget(); theme.set_root_qss(host, theme.qss("Z Dark")); host.show(); app.processEvents()
dbstudio.list_sessions = lambda b: (["pid", "username"], [[1, "your"]])
dbstudio.list_views = lambda b: (["name"], [["big_orders"]])
class FB(object):
    kind = "postgres"

fails = 0
for name, cls in (("sessions", admin.SessionsDialog), ("views", admin.ViewsDialog)):
    d = cls(FB())
    d.show(); app.processEvents(); app.processEvents()
    img = d.grab().toImage()
    px = tuple(img.pixelColor(img.width() // 2, img.height() - 4).getRgb()[:3])
    fill = d.testAttribute(Qt.WA_StyledBackground) or d.autoFillBackground()
    print("%-9s autoFill=%s objectName=%-18s bottom-centre pixel=%s"
          % (name, d.autoFillBackground(), d.objectName() or "(none)", px))
    if px in ((255, 255, 255), (239, 239, 239)):
        print("FAIL %s: the body is the platform grey (%s), so nothing painted" % (name, px)); fails += 1
    d.hide()
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.exit(0 if not fails else 1)
