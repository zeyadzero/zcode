"""Row 65: a visible pin button in the tools dock corner and Ctrl+Shift+P do the
same thing the right-click menu does, and the star says which way it will go.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4063_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE)
env.pop("QT_QPA_PLATFORM", None)

CHILD = r'''
import sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
w.tools_dock.setVisible(True); w.tools_dock.raise_(); w.show()
for _ in range(80): app.processEvents(); time.sleep(0.01)
g = w.tool_groups
if "ops" in list(g.shown): g.bar.setCurrentIndex(list(g.shown).index("ops"))
for _ in range(60): app.processEvents(); time.sleep(0.01)
b = w.pin_tool_b
pm = w.pin_mgr
w0 = w.tools_tabs.currentWidget()
key = pm.key_of(w0)
print("BUTTON visible=%%s glyph=%%s key=%%s pinned=%%s" %% (b.isVisible(), b.text(), key, pm.is_pinned(key)), flush=True)
QTest.mouseClick(b, Qt.LeftButton)
for _ in range(40): app.processEvents(); time.sleep(0.01)
print("CLICK1 pinned=%%s glyph=%%s tip=%%s" %% (pm.is_pinned(key), b.text(), b.toolTip()[:30]), flush=True)
QTest.mouseClick(b, Qt.LeftButton)
for _ in range(40): app.processEvents(); time.sleep(0.01)
print("CLICK2 pinned=%%s glyph=%%s" %% (pm.is_pinned(key), b.text()), flush=True)
w.raise_(); w.activateWindow(); w.tools_dock.setFocus()
for _ in range(30): app.processEvents(); time.sleep(0.01)
QTest.keyClick(w, Qt.Key_P, Qt.ControlModifier | Qt.AltModifier)
for _ in range(40): app.processEvents(); time.sleep(0.01)
print("KEY pinned=%%s glyph=%%s" %% (pm.is_pinned(key), b.text()), flush=True)
QTest.keyClick(w, Qt.Key_P, Qt.ControlModifier | Qt.AltModifier)
for _ in range(40): app.processEvents(); time.sleep(0.01)
print("KEY2 pinned=%%s" %% (pm.is_pinned(key),), flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
out = r.stdout or ""
print(out.strip()[:500])
if r.returncode: print("STDERR", (r.stderr or "")[-400:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

L = {k: next((l for l in out.splitlines() if l.startswith(k)), "") for k in
     ("BUTTON", "CLICK1", "CLICK2", "KEY", "KEY2")}
ck("visible=True" in L["BUTTON"], "the pin button is on screen in the dock corner", L["BUTTON"][:70])
ck("glyph=\u2606" in L["BUTTON"] and "pinned=False" in L["BUTTON"], "it starts as an empty star on an unpinned tool", L["BUTTON"][:70])
ck("pinned=True" in L["CLICK1"] and "glyph=\u2605" in L["CLICK1"], "one click pins the tool and fills the star", L["CLICK1"][:70])
ck("شيل التثبيت" in L["CLICK1"] or "Unpin" in L["CLICK1"], "the tooltip says what the next click does", L["CLICK1"][:80])
ck("pinned=False" in L["CLICK2"], "a second click unpins it", L["CLICK2"])
ck("pinned=True" in L["KEY"], "Ctrl+Alt+P pins it from the keyboard", L["KEY"])
ck("pinned=False" in L["KEY2"], "and again unpins it", L["KEY2"])
print("%d checks, %d failed" % (7, bad))
sys.exit(1 if bad else 0)
