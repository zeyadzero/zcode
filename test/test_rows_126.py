"""Row 126 -- theme, language and zoom survive a hard kill.

Two processes against one settings file: the first sets Nord / ar / zoom 4 and dies with
os._exit(0) -- no close, no clean shutdown -- and the second starts afterwards and must read
back theme=Nord, lang=ar, editor_zoom=4, and open its editor at Scintilla zoom 4.

Run: xvfb-run -a python3 test/test_rows_126.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHILD = os.path.join(HERE, "_row126_child.py")

SETTER = '''
import os, sys
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
from zcode.mainwindow import MainWindow
w = MainWindow(os.environ["HOME"])
w.apply_theme("Nord")
w.set_language("ar")
w.set_editor_zoom(4)          # the same call the zoom control makes
QSettings("Zeyad", "Z Code").sync()
print("SET theme=%%s lang=%%s zoom=%%s" %% (QSettings("Zeyad", "Z Code").value("theme_name", "?"), w.lang,
                                            w.editor_zoom))
os._exit(0)          # hard kill: no closeEvent, no shutdown
''' % (os.path.join(ROOT, "src"),)

READER = '''
import os, sys
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
from zcode.mainwindow import MainWindow
st = QSettings("Zeyad", "Z Code")
w = MainWindow(os.environ["HOME"])
w.show(); app.processEvents()
ed = w.current_editor()
print("READ theme=%%s lang=%%s zoom=%%s scintilla=%%s" %% (
    st.value("theme_name", "?"), st.value("lang", "?"), st.value("editor_zoom", "?"),
    (ed.SendScintilla(ed.SCI_GETZOOM) if ed is not None else "no editor")))
''' % (os.path.join(ROOT, "src"),)

fails = []


def check(name, got, want):
    ok = got == want
    print("%-52s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


home = tempfile.mkdtemp(prefix="r126-")
# a child with a fresh HOME cannot see the user-site packages (PyQt5 lives there), so the
# real site-packages is put on PYTHONPATH explicitly
import PyQt5  # noqa: E402
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=os.path.join(home, "cfg"),
           QT_QPA_PLATFORM="offscreen", PYTHONPATH=SITE)
os.makedirs(env["XDG_CONFIG_HOME"], exist_ok=True)

open(CHILD + ".set.py", "w").write(SETTER)
open(CHILD + ".read.py", "w").write(READER)

a = subprocess.run([sys.executable, CHILD + ".set.py"], env=env, capture_output=True, text=True, timeout=180)
print("   setter:", (a.stdout or a.stderr).strip().splitlines()[-1:])
b = subprocess.run([sys.executable, CHILD + ".read.py"], env=env, capture_output=True, text=True, timeout=180)
line = [x for x in (b.stdout or "").splitlines() if x.startswith("READ ")]
print("   reader:", line)
if not line:
    print(b.stderr[-400:])
    fails.append("the reader did not report")
else:
    d = dict(kv.split("=", 1) for kv in line[0][5:].split())
    check("126 the theme survived the kill", d.get("theme"), "Nord")
    check("126 the language survived the kill", d.get("lang"), "ar")
    check("126 the zoom survived the kill", d.get("zoom"), "4")
    check("126 the editor opens at that zoom", d.get("scintilla"), "4")

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
