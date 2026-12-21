"""Floating-dock theme frames: every theme with the explorer, tools and terminal docks torn off.
usage: shots_3775_float_themes.py OUTDIR [a:b]  (slice of THEMES for slow sandboxes)"""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="zhome"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer, QPoint
from PyQt5.QtTest import QTest
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.theme import THEMES, is_dark
out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="float-themes-")
os.makedirs(out, exist_ok=True)
a, b = (sys.argv[2].split(":") if len(sys.argv) > 2 else ("0", str(len(THEMES))))
proj = os.path.join(HOME, "projects", "demo-api"); os.makedirs(proj)
open(os.path.join(proj, "main.py"), "w").write("def add(a, b):\n    return a + b\n\nprint(add(1, 2))\n")
w = MainWindow(proj); w._offer_recovery = lambda: None; w.recovery.clear_all()
w.resize(1500, 900); w.show(); app.processEvents(); QTest.qWait(400)
w.open_path(os.path.join(proj, "main.py"))
docks = [("explorer", w.explorer_dock), ("tools", w.tools_dock), ("terminal", w.terminal_dock)]
for n, d in docks:
    d.setFloating(True)
w.explorer_dock.move(20, 120); w.tools_dock.move(420, 160); w.terminal_dock.move(220, 520)
for n, d in docks: d.resize(520, 380); d.show()
names = list(THEMES)[int(a):int(b)]
bad = []
for name in names:
    w.apply_theme(name); app.processEvents(); QTest.qWait(250)
    tag = name.replace(" ", "_")
    w.grab().save(os.path.join(out, "%s_main.png" % tag))
    for n, d in docks:
        pm = d.grab(); pm.save(os.path.join(out, "%s_%s.png" % (tag, n)))
        img = pm.toImage().convertToFormat(4)  # RGB32
        # a floating dock must follow the theme: its corner pixel has to match the theme's window colour class
        px = img.pixelColor(img.width() // 2, img.height() - 3)
        lum = (px.red() * 299 + px.green() * 587 + px.blue() * 114) / 1000
        if is_dark(name) and lum > 200 or (not is_dark(name)) and lum < 60:
            bad.append((name, n, px.name()))
    print("done", name, flush=True)
print("BAD", bad or "none")
sys.exit(1 if bad else 0)
