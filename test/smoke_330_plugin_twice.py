"""Row 330: enabling the same plugin twice must not add its tab twice.

Measured 15 Dec 06:19 on the tree before the fix: a second _enable() took the tool strip from
60 to 61 tabs and left three "Demo plugin" tabs in it. That is the same shape as row 324 - a
code path that adds a tab without asking whether it is already there.
"""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
home = tempfile.mkdtemp(prefix="zc-plug330-")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import plugins

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" - " + str(detail)) if detail else ""))
    if not ok:
        fails.append(name)

os.makedirs(plugins.PLUGIN_DIR, exist_ok=True)
fn = "demo_plugin.py"
open(os.path.join(plugins.PLUGIN_DIR, fn), "w").write(
    "from PyQt5.QtWidgets import QWidget, QLabel\n"
    "def register(api):\n"
    "    w = QWidget()\n"
    "    QLabel('demo', w)\n"
    "    api.add_tab('Demo plugin', w)\n")

from zcode.mainwindow import MainWindow
w = MainWindow(); w.show()
def pump(s=0.3):
    t = time.time()
    while time.time() - t < s:
        app.processEvents(); time.sleep(0.01)
pump(0.8)
pi = w.plugins_info

def demo_tabs():
    return [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())
            if "Demo" in w.tools_tabs.tabText(i)]

check("the plugin starts enabled with exactly one tab", len(demo_tabs()) == 1, demo_tabs())
n1 = w.tools_tabs.count()
ok2 = pi._enable(fn); pump(0.2)
n2 = w.tools_tabs.count()
check("enabling it again says it worked", ok2)
check("enabling it again adds no tab (%d -> %d)" % (n1, n2), n2 == n1, demo_tabs())
ok3 = pi._enable(fn); pump(0.2)
n3 = w.tools_tabs.count()
check("and a third time still adds none (%d -> %d)" % (n2, n3), n3 == n2, demo_tabs())
check("the plugin is listed once", len(demo_tabs()) == 1, demo_tabs())

w.close(); pump(0.2)
print("%d failure(s)" % len(fails))
sys.stdout.flush()
os._exit(1 if fails else 0)
