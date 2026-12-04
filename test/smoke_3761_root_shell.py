#!/usr/bin/env python3
"""smoke_3761 (R30): the Root button in the terminal header.

A stand-in sudo is put first on PATH (this machine cannot elevate: sudo
refuses under no-new-privs), so what is proved here is the button, the tab it
opens, the command it types and the SSH-tab path. The stand-in prints the
prompt text and then runs a shell, like sudo does after the password.

  - the header carries a Root button whose tooltip names sudo -i
  - pressing it opens a new tab titled root and runs sudo -i in it
  - in an SSH tab it elevates that session instead of opening a new tab
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="z3761home")

bindir = tempfile.mkdtemp(prefix="z3761bin")
sudo = os.path.join(bindir, "sudo")
with open(sudo, "w") as f:
    f.write("#!/bin/sh\n"
            'echo "[sudo] password for zeyad:"\n'
            'echo "Z3761_ROOT_OK $*"\n'
            'exec /bin/sh\n')
os.chmod(sudo, 0o755)
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]

from PyQt5.QtWidgets import QApplication, QToolButton  # noqa: E402

app = QApplication([])
from zcode.terminal import TerminalTabs  # noqa: E402

fails = []


def chk(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def pump(sec=3.0):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def screen(tab):
    try:
        return tab.view.toPlainText()
    except Exception:
        return ""


w = TerminalTabs()
w.resize(900, 400)
w.show()
pump(1.5)

root_btn = None
for b in w.findChildren(QToolButton):
    if b.text().startswith("Root"):
        root_btn = b
        break
chk("the terminal header has a Root button", root_btn is not None)
if root_btn is not None:
    chk("its tooltip says how it elevates", "sudo -i" in root_btn.toolTip())

start = w.tabs.count()
root_btn.click()
pump(4.0)
chk("pressing it opens one new tab", w.tabs.count() == start + 1,
    "tabs=%d" % w.tabs.count())
cur = w.current()
chk("the new tab is titled root", w.tabs.tabText(w.tabs.currentIndex()) == "root",
    w.tabs.tabText(w.tabs.currentIndex()))
chk("sudo -i ran inside that tab", "Z3761_ROOT_OK -i" in screen(cur),
    repr(screen(cur)[-120:]))
chk("sudo asked for its password in the terminal", "password for" in screen(cur))

# an SSH session elevates in place instead of opening a local root tab
w.tabs.setTabText(w.tabs.currentIndex(), "ssh:box.example")
before = w.tabs.count()
root_btn.click()
pump(3.0)
chk("in an SSH tab it elevates the session it is in", w.tabs.count() == before,
    "tabs=%d" % w.tabs.count())
chk("the SSH session ran sudo -i", screen(w.current()).count("Z3761_ROOT_OK") >= 2,
    repr(screen(w.current())[-120:]))

w.shutdown() if hasattr(w, "shutdown") else None
print("FAILS", len(fails), fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
