import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
from zcode import plugins as P
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show(); app.processEvents(); w._lazy_extras(); app.processEvents()
pi = w.plugins_info
cat = P.bundled_catalog()
chk(len(cat) >= 4, "catalog has bundled plugins: %s" % [c[0] for c in cat])
chk(all(" | " in d for _f, d in cat), "every bundled description is bilingual")
n0 = w.tools_tabs.count()
for fn, _d in cat:
    pi._install_bundled(fn)
app.processEvents()
chk(w.tools_tabs.count() == n0 + len(cat), "installing adds tabs live (%d -> %d)" % (n0, w.tools_tabs.count()))
chk(all(os.path.exists(os.path.join(P.PLUGIN_DIR, f)) for f, _ in cat), "files copied into plugin folder")
pi._toggle("json_pretty.py", False); app.processEvents()
chk(w.tools_tabs.count() == n0 + len(cat) - 1 and "json_pretty.py" in P.load_disabled(), "disable removes tab live and persists")
pi._toggle("json_pretty.py", True); app.processEvents()
chk(w.tools_tabs.count() == n0 + len(cat), "enable brings tab back live")
pi._remove("uuid_time.py"); app.processEvents()
chk(not os.path.exists(os.path.join(P.PLUGIN_DIR, "uuid_time.py")) and w.tools_tabs.count() == n0 + len(cat) - 1, "remove deletes file and tab")
src = os.path.join(tempfile.mkdtemp(), "mine.py")
open(src, "w").write('"""Mine | بتاعتي"""\nfrom PyQt5.QtWidgets import QLabel\ndef register(api):\n    api.set_setting("k", 5)\n    api.add_tab("Mine | بتاعتي", QLabel("hi"))\n')
pi.install_path(src); app.processEvents()
chk(w.tools_tabs.count() == n0 + len(cat), "install from file works")
a2 = w._plugin_api.clone_for("mine.py")
chk(a2.get_setting("k") == 5, "plugin settings api persists")
open(src, "w").write("def register(api):\n    raise RuntimeError('boom')\n")
pi.install_path(src); app.processEvents()
chk(any(e[0] == "mine.py" for e in pi.errors), "broken plugin is reported, app survives")
pi._remove("mine.py")
for f, _ in cat: P.remove_plugin(f)
print("FAILS:", bad); sys.exit(1 if bad else 0)
