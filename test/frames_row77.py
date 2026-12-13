import os, sys, tempfile, time
# 2x pixels: a frame that has to be zoomed to be read is not a frame (owner, 01:45)
os.environ["QT_SCALE_FACTOR"] = "2"
os.environ["HOME"] = tempfile.mkdtemp(prefix="rf77_")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import QSettings
st = QSettings("Zeyad", "Z Code"); st.setValue("theme_name", "Z Dark"); st.sync()
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(); w.resize(1500, 950); w.show(); w.set_language("ar")
t0 = time.time()
while time.time() - t0 < 3: app.processEvents(); time.sleep(0.05)
w.tools_dock.show()
tt = w.tools_tabs
for want, out in (("رسم JSON", "/downloads/reports/r77-fixed-jsongraph.png"),
                  ("معمل الشبكات", "/downloads/reports/r77-fixed-netlab.png"),
                  ("الأوامر", "/downloads/reports/r77-fixed-command.png"),
                  ("Link", "/downloads/reports/r77-fixed-link.png")):
    for i in range(tt.count()):
        if tt.tabText(i) == want:
            tt.setCurrentIndex(i)
            t0 = time.time()
            while time.time() - t0 < 1.2: app.processEvents(); time.sleep(0.05)
            w.grab().save(out)
            print("saved", out)
            break
sys.stdout.flush(); os._exit(0)
