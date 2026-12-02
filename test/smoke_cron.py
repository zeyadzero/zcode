import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

root = tempfile.mkdtemp(prefix="zcode-cron-")
w = MainWindow(root)
w.resize(1440, 900)
w.show()
out = os.path.join(os.path.dirname(__file__), "shots")

def s1():
    cp = w.cron_panel
    if not hasattr(cp, "expr_label"):
        print("SKIP - crontab binary not available in this environment")
        app.quit()
        return
    # open Cron tab
    for i in range(w.tools_tabs.count()):
        if "Cron" in w.tools_tabs.tabText(i):
            w.tools_tabs.setCurrentIndex(i)
            break
    w.tools_dock.show(); w.tools_dock.raise_()
    cp = w.cron_panel
    print("expr label:", cp.expr_label.text(), "| meaning:", cp.meaning_label.text())
    # pick the daily 3:30 preset
    cp.preset.setCurrentIndex(5)
    cp._apply_preset(5)
    print("preset expr:", cp.expr_label.text(), "| meaning:", cp.meaning_label.text())
    # fill command and add
    cp.cmd.setText("/home/zeyad/backup.sh")
    cp.add_entry()
    print("stored crontab:", open("/tmp/fake-crontab.txt").read().strip())
    # toggle it off
    cp.table.selectRow(0)
    cp.toggle()
    print("after toggle:", open("/tmp/fake-crontab.txt").read().strip())
    cp.toggle()
    print("after toggle2:", open("/tmp/fake-crontab.txt").read().strip())
    # invalid field rejected
    cp.f_min.setText("99")
    print("invalid shows:", cp.expr_label.text(), "|", cp.meaning_label.text())
    cp.f_min.setText("30")
    app.processEvents(); time.sleep(0.3); app.processEvents()
    w.grab().save(os.path.join(out, "14-cron-tab.png"))
    print("shot: 14-cron-tab")
    app.exit(0)

QTimer.singleShot(1200, s1)
QTimer.singleShot(60000, app.quit)  # safety: never hang
app.exec_()
