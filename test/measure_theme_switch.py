"""R49: where does a theme switch spend its time? Phases timed with several editor tabs open."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode.mainwindow import MainWindow, THEMES, LEGACY, qss
from zcode.theme import app_palette, set_current
from PyQt5.QtWidgets import QApplication, QWidget
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1500, 950); w.show(); app.processEvents()
w._lazy_extras(); w._offer_recovery = lambda: None
d = tempfile.mkdtemp()
SRC = {"py": "def f(x):\n    return [i*2 for i in range(x)]  # c\n" * 200, "cpp": "#include <a>\nint main(){return 0;}\n" * 300,
       "yaml": "a:\n  - b: 1\n" * 300, "sh": "#!/bin/sh\necho $A | grep x\n" * 300, "json": '{"a": [1,2,3]}\n' * 300, "md": "# t\n*x* `c`\n" * 300}
for ext, body in SRC.items():
    p = os.path.join(d, "f." + ext); open(p, "w").write(body); w.open_path(p)
for _ in range(20): app.processEvents()
names = list(THEMES.keys())
def T(): return time.perf_counter()
def run(theme):
    t = {}; a = T()
    set_current(theme); QApplication.instance().setPalette(app_palette(theme)); t["palette"] = T() - a; a = T()
    s = qss(theme); t["qss_build"] = T() - a; a = T()
    from zcode.theme import set_root_qss
    set_root_qss(w, s); t["qss_apply(window-level)"] = T() - a; a = T()
    for x in w.findChildren(QWidget):
        x.update()
        rt = getattr(x, "refresh_theme", None)
        if callable(rt): rt()
    t["refresh_widgets(%d)" % len(w.findChildren(QWidget))] = T() - a; a = T()
    for e in w._all_editors(): e.apply_mode(theme)
    t["editors_apply_mode"] = T() - a; a = T()
    w.terminal.set_colors(theme); t["terminal"] = T() - a; a = T()
    w._retint_icons(); t["retint_icons"] = T() - a; a = T()
    w._refresh_file_icons(theme); t["file_icons"] = T() - a; a = T()
    app.processEvents(); t["event_loop_repaint"] = T() - a
    return t
run(names[0])
tot = []
for th in names[1:6]:
    a = T(); w.apply_theme(th); app.processEvents(); tot.append(T() - a)
    print("apply_theme(%s) end to end: %.0f ms" % (th, tot[-1] * 1000))
print("mean %.0f ms over %d switches, %d editors" % (sum(tot) / len(tot) * 1000, len(tot), len(list(w._all_editors()))))
r = run(names[7])
for k, v in sorted(r.items(), key=lambda kv: -kv[1]): print("  %-28s %7.0f ms" % (k, v * 1000))
os._exit(0)
