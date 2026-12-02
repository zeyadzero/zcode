import os, sys, tempfile, time, stat
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from zcode.rootmode import prepare
e = {}
chk(prepare(e, 1000) == [] and e == {}, "non-root: untouched")
e = {"XDG_RUNTIME_DIR": "/run/user/1000"}
n = prepare(e, 0)
chk("--no-sandbox" in e["QTWEBENGINE_CHROMIUM_FLAGS"] and len(n) == 1, "root: --no-sandbox added + one warning")
chk(e["XDG_RUNTIME_DIR"].endswith("runtime-root") and stat.S_IMODE(os.stat(e["XDG_RUNTIME_DIR"]).st_mode) == 0o700, "root: private runtime dir 0700")
e = {"QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu --no-sandbox"}
prepare(e, 0)
chk(e["QTWEBENGINE_CHROMIUM_FLAGS"].count("--no-sandbox") == 1, "no duplicate flag")
# browser tiles: click every console tile, no abort, clean quit
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(); os.environ["HOME"] = tempfile.mkdtemp()
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")
from PyQt5.QtCore import Qt, QCoreApplication, QTimer
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
from PyQt5 import QtWebEngineWidgets
from PyQt5.QtWidgets import QApplication, QPushButton
app = QApplication([])
from zcode import browserpanel as bp
p = bp.BrowserPanel(); p.resize(900, 600); p.show()
def pump(s):
    t = time.time()
    while time.time() - t < s: app.processEvents()
pump(0.5)
btns = {b.text(): b for b in p.findChildren(QPushButton)}
for name in ("AWS Console", "Azure Portal", "Kubernetes Docs", "AWS Console"):
    p.show_launcher(); btns[name].click(); pump(1)
chk(p.tabs.count() == 5, "four tile clicks opened four tabs, app alive")
chk(len({id(bp._profile(k)) for k in ("aws", "azure")}) == 2 and bp._profile("aws") is bp._profile("aws"), "profiles cached once per key")
print("FAILS: " + (", ".join(fails) if fails else "none"), flush=True)
QTimer.singleShot(0, app.quit)
rc = app.exec_()
print("clean quit rc", rc, flush=True)
sys.exit(1 if fails else rc)
