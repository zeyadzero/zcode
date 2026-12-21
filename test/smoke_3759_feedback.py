#!/usr/bin/env python3
"""smoke_3759: subprocess.run and QProcess feedback reaches the status bar: running / done / failed."""
import os
import sys, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
F = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n); (F.append(n) if not c else None)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QProcess, QCoreApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
import subprocess
w = MainWindow(); w.show(); app.processEvents()
msgs = []
bar = w.statusBar(); real = bar.showMessage
bar.showMessage = lambda t, ms=0: (msgs.append(t), real(t, ms))[1]
subprocess.run(["sleep", "1.3"]); check("subprocess >1s ends with done (Ns)", any("done" in m and "sleep" in m for m in msgs) and any("running" in m for m in msgs))
msgs.clear(); subprocess.run(["false"]); check("subprocess non-zero exit shows failed (exit 1)", any("failed (exit 1)" in m for m in msgs))
msgs.clear()
try: subprocess.run(["/nonexistent/zz"])
except Exception: pass
check("subprocess exception shows error", any("error" in m or "خطأ" in m for m in msgs))
msgs.clear(); p = QProcess(); p.start("sleep", ["1.3"]); p.waitForFinished(5000)
for _ in range(20): app.processEvents(); time.sleep(0.02)
check("QProcess shows running then done", any("running: sleep" in m for m in msgs) and any("done: sleep" in m for m in msgs))
msgs.clear(); p2 = QProcess(); p2.start("sh", ["-c", "exit 3"]); p2.waitForFinished(5000)
for _ in range(20): app.processEvents(); time.sleep(0.02)
check("QProcess failure shows failed (exit 3)", any("failed (exit 3)" in m for m in msgs))
msgs.clear(); p3 = QProcess(); p3.start("/nonexistent/zz", []); 
for _ in range(20): app.processEvents(); time.sleep(0.02)
check("QProcess that cannot start shows an error", any("failed to start" in m for m in msgs))
print("FAILS:", F or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if F else 0)
