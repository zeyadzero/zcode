import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QImage, QPainter
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import hub as H
w = MainWindow(); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
os.makedirs("/downloads/review/s2", exist_ok=True)
for name, group in (("light", ["Z Light", "Solarized Light", "GitHub Light", "Rider Light", "VS Light", "VS Blue"]),
                    ("dark", ["Z Dark", "Dracula", "Monokai", "High Contrast", "One Dark", "Nord"]),
                    ("dark2", ["Solarized Dark", "GitHub Dark", "Rider Darcula", "VS Dark"])):
    shots = []
    for t in group:
        w.apply_theme(t); pump(.3)
        d = H.HubDialog(w); d.resize(640, 640); d.show(); pump(.3)
        shots.append(d.grab().toImage()); d.close()
    cols = 3; rows = (len(shots) + cols - 1) // cols
    g = QImage(640 * cols, 640 * rows, QImage.Format_ARGB32); g.fill(0xFF000000)
    p = QPainter(g)
    for i, im in enumerate(shots): p.drawImage((i % cols) * 640, (i // cols) * 640, im)
    p.end(); g.save("/downloads/review/s2/logo_grid_%s.png" % name)
os._exit(0)
