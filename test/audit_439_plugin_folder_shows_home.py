"""Row 439 -- the plugins tab showed the whole absolute home path in its folder label.

Row 435 fixed the same shape in the canvas tab: an internal absolute path on screen. Here the
folder label under "Folder | المجلد:" printed /home/<user>/.zcode/plugins. It must show
~/.zcode/plugins and keep the real path in the tooltip. The check reads the label the page
actually built, not the helper, so a page that forgets to use it still fails.

Run: xvfb-run -a python3 test/audit_439_plugin_folder_shows_home.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication([])
from zcode import plugins  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%-64s %s  %s" % (name, "OK  " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


if os.environ.get("ZC439_NOPATCH"):  # the label as it was before the fix -- the test must go red
    plugins.short_path = lambda p=None: plugins.PLUGIN_DIR

api = plugins.PluginAPI("")
w = plugins.PluginManagerWidget(api, [])
app.processEvents()

labels = [l.text() for l in w.findChildren(QLabel)]
home = os.path.expanduser("~")
hits = [t for t in labels if t == plugins.PLUGIN_DIR or (home and t.startswith(home + os.sep))]
check("439 the folder label does not print the absolute home path", not hits, "found %s" % hits[:2])

shown = [t for t in labels if ".zcode" in t and "plugins" in t]
check("439 the folder label is there and shows ~", bool(shown) and shown[0].startswith("~"),
      "%s" % (shown[:1],))

tips = [l.toolTip() for l in w.findChildren(QLabel) if l.toolTip()]
check("439 the tooltip keeps the real path", plugins.PLUGIN_DIR in tips, "%s" % (tips[:2],))

print("\n%s" % ("FAILED: %d" % len(fails) if fails else "all checks passed"))
sys.exit(1 if fails else 0)
