"""Text written at runtime (terminal banner, output panes, status line) must be
one language: run the real window with the saved language en / ar."""
import os, sys, tempfile, subprocess, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
lang = sys.argv[1] if len(sys.argv) > 1 else None
def run_child(l, plat):
    env = dict(os.environ)
    if plat:
        env["QT_QPA_PLATFORM"] = plat
    if plat == "xcb":
        env.setdefault("DISPLAY", ":99")
    return subprocess.run([sys.executable, __file__, l], capture_output=True, text=True, env=env)


if lang is None:
    fails = []
    for l in ("en", "ar"):
        r = run_child(l, os.environ.get("QT_QPA_PLATFORM") or "offscreen")
        # QtWebEngine needs a GL context, so under offscreen the child dies before it prints
        # anything. Retry once on the X display - the same fallback the suite runner uses.
        if "Failed to create OpenGL context" in (r.stdout + r.stderr):
            print("RT_PLATFORM", l, "offscreen has no GL context, retried on xcb/:99")
            r = run_child(l, "xcb")
        out = [x for x in r.stdout.splitlines() if x.startswith("RT")]
        print("\n".join(out))
        if "RT_FAIL" in r.stdout or not out:
            fails.append(l)
    print("FAILS:", fails or "none"); sys.exit(0)
cfg = tempfile.mkdtemp(prefix="zc-rt-")
os.environ["XDG_CONFIG_HOME"] = cfg
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QPlainTextEdit, QTextEdit, QLineEdit
import re
app = QApplication([])
QSettings("Zeyad", "Z Code").setValue("lang", lang)
from zcode.i18n import install_guards, AR_RE, apply_language
install_guards()
from zcode.mainwindow import MainWindow
w = MainWindow(None); w.show()
t = time.time()
while time.time() - t < 2.5: app.processEvents()
if os.environ.get("SHOT"): w.grab().save(os.environ["SHOT"] % lang)
bad = []; n = 0
for wd in w.findChildren((QPlainTextEdit, QTextEdit)):
    txt = wd.toPlainText()
    if not txt.strip() or txt.startswith("graph "): continue  # mermaid source is code
    n += 1
   
    if "|" in txt and AR_RE.search(txt) and re.search(r"[A-Za-z]{3,}", txt): bad.append(txt[:80])
    elif lang == "en" and AR_RE.search(txt): bad.append(txt[:80])
    elif lang == "ar" and re.search(r"\bready\b|\bType any command\b", txt): bad.append(txt[:80])
msg = w.statusBar().currentMessage()
if lang == "en" and AR_RE.search(msg): bad.append(msg)
print("RT", lang, "panes scanned:", n, "bad:", bad)
if bad: print("RT_FAIL")
