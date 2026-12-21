"""Row 339: the zoom keys the owner tried on Windows 3.92.39 did nothing.

He ran the shipped Windows exe and said, in his words, that the zoom in and out do not
work. Measured in the code: only "Ctrl+=", "Ctrl+-" and "Ctrl+0" were registered. On a
Windows keyboard "+" needs Shift, so Ctrl+plus never matched, and neither the numeric
pad's + and - nor Ctrl++ were bound at all. Ctrl+wheel did work, but only inside the
editor and the terminal - the panels, the tree and the labels never change size.

This checks what can be checked off Windows: that the four sequences are registered and
that the action still zooms an open editor. The Windows key handling itself has to be
measured on a Windows machine.
"""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc-4097-")
os.environ["HOME"] = HOME
os.environ["XDG_CONFIG_HOME"] = os.path.join(HOME, ".config")
PROJ = os.path.join(HOME, "demo")
os.makedirs(PROJ, exist_ok=True)
with open(os.path.join(PROJ, "app.py"), "w", encoding="utf-8") as _fh:
    _fh.write("def main():\n    print('hello from demo')\n")

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import i18n
from zcode.mainwindow import MainWindow



fails, checks = [], []


def ck(ok, what, detail=""):
    checks.append(what)
    print(("ok   " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        fails.append(what)


def pump(sec=0.6):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


i18n._CURRENT = "ar"
mw = MainWindow(PROJ)
mw.show()
pump(1.2)

zin = [s.toString() for s in mw.act_zin.shortcuts()]
zout = [s.toString() for s in mw.act_zout.shortcuts()]
print("   zoom in:", zin)
print("   zoom out:", zout)
ck("Ctrl+=" in zin, "the unshifted key still zooms in")
ck("Ctrl++" in zin, "Ctrl+plus zooms in (the key a Windows user actually presses)")
ck("Ctrl+Num++" in zin, "the numeric pad's + zooms in", str(zin))
ck(all(s for s in zin + zout), "no binding is an empty sequence", str(zin + zout))
ck("Ctrl+-" in zout, "Ctrl+minus zooms out")
ck("Ctrl+Num+-" in zout, "the numeric pad's - zooms out", str(zout))

mw.open_path(os.path.join(PROJ, "app.py"))
pump(0.8)
eds = mw._all_editors()
ck(len(eds) >= 1, "an editor is open to zoom", str(len(eds)))
if eds:
    e = eds[0]
    z0 = e.SendScintilla(e.SCI_GETZOOM)
    mw.act_zin.trigger()
    pump(0.3)
    z1 = e.SendScintilla(e.SCI_GETZOOM)
    print("   editor zoom %d -> %d" % (z0, z1))
    ck(z1 > z0, "triggering zoom in still raises the editor's zoom level", "%d -> %d" % (z0, z1))
    mw.act_zreset.trigger()
    pump(0.3)
    ck(e.SendScintilla(e.SCI_GETZOOM) == 0, "reset puts it back to 0")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
