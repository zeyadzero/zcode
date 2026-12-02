import sys, time, os, tempfile
sys.path.insert(0, "src")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-shots313-"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

tmp = tempfile.mkdtemp()
proj = os.path.join(tmp, "shop"); os.makedirs(proj)
compose = '''version: "3"
services:
  web:
    ports:
      - "8080"
  db:
    image: postgres:16
'''
p = os.path.join(proj, "docker-compose.yml")
open(p, "w").write(compose)

w = MainWindow(proj)
w.resize(1420, 900)
w.show()
pump(1.2)
w.open_path(p)
pump(0.5)
from zcode.editor import CodeEditor
ed = w.tabs.currentWidget()
assert isinstance(ed, CodeEditor), type(ed)
w._active_editor = ed  # offscreen has no real focus; simulate the user click
w._lint_editor(ed)
pump(2.5)  # let the lint worker finish
# show Problems bottom tab
for i in range(w.bottom_tabs.count()):
    if "Problems" in w.bottom_tabs.tabText(i) or "مشاكل" in w.bottom_tabs.tabText(i):
        w.bottom_tabs.setCurrentIndex(i); break
w.terminal_dock.setVisible(True)
pump(0.6)
w.grab().save("/downloads/64-config-formats.png")
print("shot: 64-config-formats")
