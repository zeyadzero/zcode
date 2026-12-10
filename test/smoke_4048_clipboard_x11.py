"""The vault's Copy really puts the value on the X clipboard, read from outside.

An offscreen test can only see Qt's own clipboard. This one starts a real X
display (Xvfb + xfwm4), clicks a row in the vault with a real mouse event,
presses Copy, and then reads the clipboard with xclip and xsel - two programs
that are not the app - while the app keeps running. If the value is not there,
a user on a real desktop cannot paste the password.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails, checks = [], []


def ck(ok, what, detail=""):
    checks.append(what)
    if not ok:
        fails.append("%s %s" % (what, detail))
        print("FAIL", what, detail)


HELPER = r'''
import os, sys, time, threading, subprocess, tempfile
os.environ.pop("QT_QPA_PLATFORM", None)
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
app = QApplication([])
from zcode import i18n
from zcode.vaultpanel import VaultPage
i18n._CURRENT = "ar"
p = VaultPage(); p.resize(700, 400); p.move(100, 80)
p.store.path = os.environ["VAULT_PATH"]
p.store.create("master-password-123")
p.store.add("github", "ghp_SECRET_VALUE", "work")
p._refresh(); p.show(); p.raise_(); p.activateWindow()
app.processEvents(); time.sleep(0.4); app.processEvents()
i18n.apply_language(p, "ar", app); app.processEvents(); time.sleep(0.2)
item = p.table.item(0, 0)
rect = p.table.visualItemRect(item)
QTest.mouseClick(p.table.viewport(), Qt.LeftButton, Qt.NoModifier, rect.center())
app.processEvents(); time.sleep(0.2); app.processEvents()
print("ROW", p.table.currentRow(), p._selected())
p.copy_entry(); app.processEvents(); time.sleep(0.3); app.processEvents()
print("IN", QApplication.clipboard().text())
out = {}
def rd(tool, args):
    try:
        r = subprocess.run([tool] + args, capture_output=True, text=True, timeout=8)
        out[tool] = r.stdout
    except Exception as e:
        out[tool] = "ERR %%s" %% e
ts = [threading.Thread(target=rd, args=("xclip", ["-selection", "clipboard", "-o"])),
      threading.Thread(target=rd, args=("xsel", ["-b", "-o"]))]
[t.start() for t in ts]
t0 = time.time()
while time.time() - t0 < 6 and len(out) < 2:
    app.processEvents(); time.sleep(0.05)
print("OUT", out.get("xclip"), "|", out.get("xsel"))
print("STATUS", p.status.text())
_shot = os.environ.get("SHOT")
if _shot:
    app.processEvents(); time.sleep(0.3)
    subprocess.run(["scrot", "-o", _shot], env=dict(os.environ))
    print("SHOT", _shot)
''' % (os.path.join(ROOT, "src"),)

home = tempfile.mkdtemp(prefix="zc-4048-home-")
helper = os.path.join(home, "helper.py")
open(helper, "w", encoding="utf-8").write(HELPER)

have_x = shutil.which("Xvfb") and shutil.which("scrot") and shutil.which("xclip")
ck(bool(have_x), "Xvfb, xfwm4 and xclip are installed", "missing a tool")
if not have_x:
    print("%d checks, %d failed" % (len(checks), len(fails)))
    sys.exit(1)

disp = ":98"
for f in ("/tmp/.X98-lock", "/tmp/.X11-unix/X98"):
    try:
        os.remove(f)
    except OSError:
        pass
xvfb = subprocess.Popen(["Xvfb", disp, "-screen", "0", "1024x768x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
env = dict(os.environ, DISPLAY=disp, VAULT_PATH=os.path.join(home, "v.enc"), SHOT=os.environ.get("SHOT", ""))
env.pop("QT_QPA_PLATFORM", None)
wm = None
if shutil.which("xfwm4"):
    wm = subprocess.Popen(["xfwm4", "--compositor=off"], env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
try:
    r = subprocess.run([sys.executable, helper], env=env, capture_output=True, text=True, timeout=90)
    out = r.stdout
    if r.returncode != 0 or not out.strip():
        print("HELPER rc=%s stderr=%s" % (r.returncode, r.stderr[-800:]))
    print(out.strip()[:600])
    row = re.search(r"ROW (-?\d+) (\S+)", out)
    ck(bool(row) and row.group(1) == "0" and row.group(2) == "github",
       "a real click selects the row", out[:200])
    ck("IN ghp_SECRET_VALUE" in out, "Qt's own clipboard has the value", out[:200])
    outside = re.search(r"OUT (\S+) \| (\S+)", out)
    ck(bool(outside) and outside.group(1) == "ghp_SECRET_VALUE",
       "xclip (outside the app) reads the value", out[:200])
    ck(bool(outside) and outside.group(2) == "ghp_SECRET_VALUE",
       "xsel (outside the app) reads the value", out[:200])
    ck("STATUS" in out and re.search(u"[\u0600-\u06ff]", out.split("STATUS", 1)[1]),
       "the status line says it in Arabic", out[-160:])
finally:
    for p in (wm, xvfb):
        if p is not None:
            p.terminate()
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()

print("%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
