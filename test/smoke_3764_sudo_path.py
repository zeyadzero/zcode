#!/usr/bin/env python3
"""smoke_3764 (R30 follow-up): the part of the Root path that Z Code owns, on a real pty.

Real sudo cannot elevate on this machine (no-new-privileges), so the password
asker below is a TEST DOUBLE named `sudo` that reads a hidden password from the
tty with echo off, rejects a wrong one with "Sorry, try again." and accepts the
right one. What is proved is Z Code's side:
  - the Root button writes b"sudo -i /usr/bin/bash\\r" into the pty: the chosen shell, because bare
    sudo -i starts root's own login shell instead (terminal.py:733-737)
  - the password is typed into the pty at the prompt, and the screen never shows it
  - a wrong password gives a re-prompt in the same tab, the right one then enters the shell
  - Ctrl+C at the prompt aborts and the tab is usable again
  - the secret is not in any file under HOME or /tmp afterwards, nor in the typed-line buffer
Not proved here: real sudo and PAM (run the 3-line checklist on a real machine).
"""
import os, sys, tempfile, time, glob

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="z3764home")
os.environ["HOME"] = HOME
SECRET = "Zs3cr3t-PW-9471"
bindir = tempfile.mkdtemp(prefix="z3764bin")
with open(os.path.join(bindir, "sudo"), "w") as f:
    f.write('''#!/bin/sh
trap 'echo; echo "sudo: aborted"; exit 1' INT
n=0
while [ $n -lt 3 ]; do
  printf "[sudo] password for zeyad: "
  stty -echo; read -r pw; stty echo; echo
  if [ "$pw" = "%s" ]; then echo "Z3764_AUTH_OK $*"; exec /bin/sh; fi
  echo "Sorry, try again."; n=$((n+1))
done
echo "sudo: 3 incorrect password attempts"; exit 1
''' % SECRET)
os.chmod(os.path.join(bindir, "sudo"), 0o755)
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]

from PyQt5.QtWidgets import QApplication, QToolButton
app = QApplication([])
from zcode import terminal as T
fails = []
def chk(n, c, x=""):
    print(("ok   " if c else "FAIL ") + n, x)
    if not c: fails.append(n)
def pump(s=2.0):
    e = time.time() + s
    while time.time() < e:
        app.processEvents(); time.sleep(0.03)
def scr(t): return t.view.toPlainText()

writes = []
orig = T.PtyTerminal.write
def spy(self, data):
    writes.append(bytes(data)); return orig(self, data)
T.PtyTerminal.write = spy

w = T.TerminalTabs(); w.resize(900, 400); w.show(); pump(1.5)
btn = [b for b in w.findChildren(QToolButton) if b.text().startswith("Root")][0]
writes.clear()
btn.click(); pump(3.0)
t = w.current()
chk("the button wrote sudo -i with the chosen shell and a return", writes == [b"sudo -i /usr/bin/bash\r"], repr(writes))
chk("the prompt is on screen", "password for zeyad:" in scr(t), repr(scr(t)[-80:]))

def type_line(tab, s):
    for ch in s:
        tab.write(ch.encode()); pump(0.02)
    tab.write(b"\r"); pump(1.5)

type_line(t, "wrong-pass")
chk("wrong password: Sorry, try again and a new prompt in the same tab",
    "Sorry, try again." in scr(t) and scr(t).count("password for zeyad:") >= 2, repr(scr(t)[-120:]))
chk("the typed wrong password is not on the screen", "wrong-pass" not in scr(t))
type_line(t, SECRET)
chk("right password: the shell is entered", "Z3764_AUTH_OK -i" in scr(t), repr(scr(t)[-100:]))
chk("the secret is never shown on the screen", SECRET not in scr(t))
t.write(b"echo AFTER_$((6*7))\r"); pump(1.0)
chk("the tab works after the prompt", "AFTER_42" in scr(t))
chk("the typed-line buffer holds no secret", SECRET.encode() not in bytes(getattr(t, "_rb_buf", b"")))

# Ctrl+C at the prompt
w.root_shell(); pump(3.0)
t2 = w.current()
chk("second root tab shows the prompt", "password for zeyad:" in scr(t2))
t2.write(b"half-typed"); pump(0.3)
t2.write(b"\x03"); pump(1.5)
chk("Ctrl+C aborts the prompt", "sudo: aborted" in scr(t2), repr(scr(t2)[-80:]))
t2.write(b"echo STILL_$((1+1))\r"); pump(1.0)
chk("the tab is usable after the abort", "STILL_2" in scr(t2))

# log scan: the secret is in no file Z Code or the shell wrote
hits = []
for root in (HOME, tempfile.gettempdir()):
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            try:
                if os.path.getsize(p) < 5_000_000 and SECRET.encode() in open(p, "rb").read():
                    hits.append(p)
            except OSError:
                pass
hits = [h for h in hits if not h.endswith("smoke_3764_sudo_path.py") and "z3764bin" not in h]
chk("the secret is in no file under HOME or the temp folder", not hits, str(hits[:3]))
print("FAILS", len(fails), fails); sys.stdout.flush(); os._exit(1 if fails else 0)
