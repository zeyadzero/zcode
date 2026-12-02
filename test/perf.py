import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
root = tempfile.mkdtemp(prefix="zcode-perf-")
for i in range(200):
    open(os.path.join(root, f"f{i}.txt"), "w").write("x")
open(os.path.join(root, "t.sh"), "w").write("#!/bin/bash\n")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)

t0 = time.perf_counter()
from zcode.mainwindow import MainWindow
t1 = time.perf_counter()
w = MainWindow(root)
t2 = time.perf_counter()
w.show(); app.processEvents()
t3 = time.perf_counter()
print(f"import: {(t1-t0)*1000:.0f}ms  construct: {(t2-t1)*1000:.0f}ms  show: {(t3-t2)*1000:.0f}ms  total: {(t3-t0)*1000:.0f}ms")

w.open_path(os.path.join(root, "t.sh"))
ed = w.current_editor()
ed.setFocus()
QTest.keyClick(ed, Qt.Key_End)
QTest.keyClick(ed, Qt.Key_Return)
app.processEvents()

# keystroke latency with completion active, 60 chars
lat = []
for ch in "docker run -d --name myapp --restart unless-stopped -p 8080:80 nginx":
    a = time.perf_counter()
    QTest.keyClick(ed, ch)
    app.processEvents()
    lat.append((time.perf_counter() - a) * 1000)
lat.sort()
print(f"keystroke ms: median {lat[len(lat)//2]:.1f}  p90 {lat[int(len(lat)*0.9)]:.1f}  max {lat[-1]:.1f}")

# path completion in a 200-file dir (cold vs cached)
QTest.keyClick(ed, Qt.Key_Return)
for ch in "cat " + root + "/":
    QTest.keyClick(ed, ch)
app.processEvents()
import zcode.completion as C
C._DIR_CACHE.clear()
a = time.perf_counter(); s1 = C.path_suggestions(root + "/", "", ""); b = time.perf_counter()
s2 = C.path_suggestions(root + "/", "", ""); c2 = time.perf_counter()
print(f"path suggest 200 files: cold {(b-a)*1000:.1f}ms  cached {(c2-b)*1000:.2f}ms  ({len(s1)} items)")
app.exit(0)
