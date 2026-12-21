"""Tool-tab frames, shot from the INSTALLED package (3.92.58), not from the tree.

Owner's rule (21 Dec 15:10): a frame is only worth something if it shows the build that shipped.
So this script puts /opt/z-code of the installed root on sys.path first, and refuses to run if
the version it finds there is not the one the caller asked for.
"""
import os, sys, tempfile, subprocess, threading, time

ROOT = os.environ.get("ZC_INSTALL_ROOT", "/home/sandbox/debian-root")
PKG = os.path.join(ROOT, "opt", "z-code")
WANT = os.environ.get("ZC_WANT_VERSION", "3.92.59")

# Owner, 21 Dec 18:04: HOME was a mkdtemp path, so every tab that prints an absolute path
# printed a builder path (/tmp/zcf_...) and the frame was rejected. A real run has a real
# user home. Shot inside `unshare -r --mount` with a tmpfs on /home (evidence/zc56-plan.md),
# /home/zeyad can be created and the paths are real. Outside that, we fall back to a temp
# home and SAY it, so a frame shot that way is never mistaken for a clean one.
_home = os.environ.get("ZC_HOME") or "/home/zeyad"
try:
    os.makedirs(_home, exist_ok=True)
    if not os.access(_home, os.W_OK):
        raise OSError("not writable")
    home = _home
    print("HOME", home, "real")
except OSError:
    home = tempfile.mkdtemp(prefix="zcf_")
    print("HOME", home, "TEMP - every absolute path in this frame is a builder path")
    if os.environ.get("ZC_REQUIRE_CLEAN_HOME") == "1":
        print("REFUSED: ZC_REQUIRE_CLEAN_HOME=1 and /home/zeyad is not writable")
        raise SystemExit(4)
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
os.environ["USER"] = "zeyad"
os.environ["HOSTNAME"] = "zeyad-pc"
open(os.path.join(home, ".bashrc"), "w").write("PS1='zeyad@zeyad-pc:~$ '\n")
os.chdir(home)

sys.path.insert(0, PKG)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n
from zcode.mainwindow import MainWindow, CURRENT_VERSION

print("INSTALLED_VERSION", CURRENT_VERSION, "from", PKG)
if CURRENT_VERSION != WANT:
    print("REFUSED: installed version %s, wanted %s" % (CURRENT_VERSION, WANT))
    raise SystemExit(2)

proj = os.path.join(home, "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
open(os.path.join(proj, "app.yaml"), "w").write("name: demo\n")

w = MainWindow(proj)
w.set_language("ar")
i18n.apply_language(w, "ar", app)
w.resize(1400, 900)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)

out = os.environ.get("ZC_FRAME_OUT", "/tmp/zcframes")
os.makedirs(out, exist_ok=True)


def shot(path):
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    th = threading.Thread(target=lambda: subprocess.run(["scrot", "-o", path]))
    th.start(); th.join()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)


made = []
for i in range(w.tools_tabs.count()):
    w.tools_tabs.setCurrentIndex(i)
    for _ in range(40):
        app.processEvents(); time.sleep(0.02)
    label = w.tools_tabs.tabText(i)
    path = os.path.join(out, "tab-%02d.png" % i)
    shot(path)
    made.append((i, label, os.path.getsize(path)))
print("CAPTURED", len(made))
for m in made:
    print("  ", m)
