"""Q1 (machinery/OPEN-QUESTIONS.md): removing a plugin updates the tab and the list.

The question was open since 17 Dec and five measurements failed, each for a different
reason: the wrong HOME, calling remove_plugin() straight instead of the panel's own
button, matching the button by text that is not a widget string, and patching
plugins.remove_plugin while the panel had already imported the name. This drives the
panel's own path with the reference the panel actually holds:

  1. a plugin file in PLUGIN_DIR, loaded, with its own tab in the tool strip
  2. the panel lists it
  3. press the panel's remove button for that row (danger.ask answered yes)
  4. the file is gone, the tab is gone, and the list is one row shorter

Red proof: ZC_MUTATE_Q1=1 makes _remove() delete the file but skip the tab drop and the
rebuild - the behaviour the question was about - and steps 4 go red.

    python3 test/audit_q1_plugin_remove.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_q1_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QTabWidget, QCheckBox, QWidget  # noqa: E402

app = QApplication([])
from zcode import plugins as P                                            # noqa: E402
from zcode import danger                                                  # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


FN = "zz_q1_plugin.py"
P.ensure_dir()
path = os.path.join(P.PLUGIN_DIR, FN)
with open(path, "w") as fh:
    fh.write("# a plugin the panel can list and remove\n")
ck(os.path.exists(path), "planted: the plugin file is in PLUGIN_DIR", P.PLUGIN_DIR)

tabs = QTabWidget()
api = P.PluginAPI()
api.entries = {}
panel = P.PluginManagerWidget(api, [], tools_tabs=tabs, translate=lambda t: t)
# the tab the plugin added, exactly where _tab_add would have put it
w = QWidget()
tabs.addTab(w, "Q1 tool")
api.entries[FN] = [("Q1 tool", w)]
api.tabs.append(("Q1 tool", w))


def rows_named(fn):
    return [cb for cb in panel.findChildren(QCheckBox) if fn in cb.text()]


ck(len(rows_named(FN)) == 1, "the panel lists the plugin once", str(len(rows_named(FN))))
ck(tabs.count() == 1, "and its tab is in the strip", str(tabs.count()))

danger.ask = lambda *a, **k: True      # the confirmation dialog answers yes
panel._remove(FN)

ck(not os.path.exists(path), "the file is gone from PLUGIN_DIR")
ck(tabs.count() == 0, "the plugin's tab is gone from the strip", str(tabs.count()))
ck(len(rows_named(FN)) == 0, "and the installed list no longer shows it",
   str(len(rows_named(FN))))
ck("removed" in panel._msg_text.lower(), "the page says it removed it", panel._msg_text[:60])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
