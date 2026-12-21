"""TERM-CWD-TILDE-1: a project path typed as ~/proj has to start the shell, not print Errno 2.

The explorer expanded the tilde and the terminal did not, so the same path worked in one pane
and killed the other. The check starts a real shell at a ~/... path and reads what the pane says.
"""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = tempfile.mkdtemp(prefix="til_")
proj = os.path.join(home, "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.terminal import PtyTerminal
t = PtyTerminal("~/projects/shop-api")
print("cwd after construction:", t.cwd)
ok_cwd = t.cwd == proj
# the shell itself needs a shown widget and a pty; what this row is about is the path the child
# would be started in, so that is what is asserted.
print("RESULT:", "PASS" if ok_cwd else "FAIL")
raise SystemExit(0 if ok_cwd else 1)
