#!/usr/bin/env python3
"""Row 427 - the two WebEngine pages must not pass silently.

Checks, in order:
  1. the shipped deb declares python3-pyqt5.qtwebengine as a hard Depends;
  2. the rpm spec declares the same thing under its own name (python3-qt5-webengine);
  3. with WebEngine importable, a browser tab is a real QWebEngineView and the
     "not in this build" text is nowhere on it;
  4. with WebEngine blocked at import, the panel shows the honest message instead
     of crashing - the fallback is a message, never a silent empty page.
"""
import os, re, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails, checks = [], 0

def ck(name, ok, detail=""):
    global checks
    checks += 1
    print(("OK   " if ok else "FAIL ") + name + ("  " + detail if detail else ""))
    if not ok:
        fails.append(name)

# 1 - deb control of the newest package on disk
debs = sorted(f for f in os.listdir(os.path.join(ROOT, "dist")) if f.endswith("_all.deb"))
ck("a deb is on disk to inspect", bool(debs), str(debs[-3:]))
control = ""
if debs:
    ctl = subprocess.run(["dpkg-deb", "-f", os.path.join(ROOT, "dist", debs[-1]), "Depends"],
                         capture_output=True, text=True)
    control = ctl.stdout
ck("newest deb Depends names python3-pyqt5.qtwebengine",
   "python3-pyqt5.qtwebengine" in control, debs[-1] if debs else "")

# 2 - rpm spec
spec = open(os.path.join(ROOT, "build_rpm.sh"), encoding="utf-8").read()
ck("rpm spec Requires names python3-qt5-webengine",
   re.search(r"^Requires:.*python3-qt5-webengine", spec, re.M) is not None)

# 3 - present: a real view, no fallback text
probe = r'''
import sys
sys.path.insert(0, %r)
from PyQt5.QtCore import Qt, QCoreApplication
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
from zcode import browserpanel as bp
from PyQt5.QtWidgets import QApplication
app = QApplication([])
print("HAS", bp.HAS_WEBENGINE)
p = bp.BrowserPanel()
tab = p._new_tab("web")
view = getattr(tab, "view", None)
print("VIEW", type(view).__name__ if view is not None else "None")
from PyQt5.QtWidgets import QLabel
print("FALLBACK", any("not in this build" in w.text() for w in p.findChildren(QLabel)))
''' % os.path.join(ROOT, "src")
env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
r = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, env=env)
out = r.stdout
ck("with WebEngine present HAS_WEBENGINE is True", "HAS True" in out, out.strip().replace("\n", " | ")[:200])
ck("a new tab is a real QWebEngineView", "VIEW QWebEngineView" in out, out.strip().replace("\n"," | ")[:200])
ck("the fallback text is not on a tab", "FALLBACK False" in out, out.strip().replace("\n"," | ")[:200])

# 4 - blocked: honest message, no crash
probe2 = r'''
import sys, importlib.abc
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "PyQt5.QtWebEngineWidgets":
            raise ImportError("blocked for the test")
        return None
sys.meta_path.insert(0, Block())
sys.path.insert(0, %r)
from PyQt5.QtCore import Qt, QCoreApplication
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
from zcode import browserpanel as bp
from PyQt5.QtWidgets import QApplication, QLabel
app = QApplication([])
print("HAS", bp.HAS_WEBENGINE)
p = bp.BrowserPanel()
labels = [w.text() for w in p.findChildren(QLabel)]
print("MSG", any("not in this build" in t for t in labels))
print("TABS", p.tabs)
''' % os.path.join(ROOT, "src")
r2 = subprocess.run([sys.executable, "-c", probe2], capture_output=True, text=True, env=env)
out2 = r2.stdout
ck("with WebEngine blocked HAS_WEBENGINE is False", "HAS False" in out2, (out2 or r2.stderr).strip().replace("\n"," | ")[:220])
ck("the panel says so in words", "MSG True" in out2, out2.strip().replace("\n"," | ")[:200])

print()
print("%d checks, %d failed" % (checks, len(fails)))
if fails:
    print("FAILS:", len(fails))
    sys.exit(1)
