"""Theme audit: grab every tools tab under a theme and flag tabs whose pixels
clash with the theme (light-grey Qt defaults on a dark theme, or the reverse)."""
import os, sys, tempfile, time
sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-audit-")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.theme import is_dark, theme_by_name
# real theme names, not "dark"/"light": is_dark("dark") is False because that is
# not a theme name, so every "dark" run counted dark pixels as clashes and
# reported 0.78-0.97 on pages that are actually #111a2e. Row 320.
themes = (sys.argv[1] if len(sys.argv) > 1 else "Z Dark,Z Light").split(",")

# WORKAROUND, not a design: register row 319 is an open product DEFECT - a second
# MainWindow in the same process segfaults inside the paint sweep of its second
# grab (same theme, first window closed first). Until that is fixed each theme
# runs in its own process. Same coverage, no second window in one process.
for _t in themes:
    try:
        theme_by_name(_t)
    except ValueError as e:
        sys.stderr.write("audit_theme_tabs: %s\n" % e)
        sys.exit(2)

if len(themes) > 1 and not os.environ.get("ZC_AUDIT_CHILD"):
    import subprocess
    bad = 0
    for th in themes:
        env = dict(os.environ, ZC_AUDIT_CHILD="1")
        rc = subprocess.call([sys.executable, __file__, th] + sys.argv[2:], env=env)
        print("theme %s -> exit %d" % (th, rc), flush=True)
        bad += (rc != 0)
    sys.exit(1 if bad else 0)
shots = len(sys.argv) > 2 and sys.argv[2] == "shots"
bad = {}
tmp = tempfile.mkdtemp()
for th in themes:
    st = QSettings("Zeyad", "Z Code"); st.setValue("theme_name", th); st.sync()
    w = MainWindow(tmp); w.resize(1500, 900); w.show()
    for _ in range(20): app.processEvents(); time.sleep(0.02)
    dark = is_dark(th)
    tt = w.tools_tabs
    for i in range(tt.count()):
        tt.setCurrentIndex(i)
        for _ in range(5): app.processEvents()
        wid = tt.widget(i)
        for _ in range(5): app.processEvents(); time.sleep(0.03)
        from PyQt5.QtCore import QPoint, QRect
        tl = wid.mapTo(w, QPoint(0, 0))
        img = w.grab().copy(QRect(tl, wid.size())).toImage()   # real on-screen pixels
        n = clash = 0
        for y in range(0, img.height(), 3):
            for x in range(0, img.width(), 3):
                c = img.pixelColor(x, y)
                lum = 0.299*c.red() + 0.587*c.green() + 0.114*c.blue()
                n += 1
                if (dark and lum > 200) or ((not dark) and lum < 60):
                    clash += 1
        frac = clash / max(n, 1)
        name = tt.tabText(i)
        if frac > 0.08:
            bad.setdefault(name, []).append((th, round(frac, 2)))
        if shots and name.startswith(("Packages",)):
            t0 = time.time()
            while time.time() - t0 < 3: app.processEvents(); time.sleep(0.02)
            w.grab().save("/downloads/theme-%s-%s.png" % (th, name.split()[0].lower()))
    w.close()
print("CLASHING TABS:", bad or "none")
sys.stdout.flush()
# a check that always exits 0 cannot fail: a clash is a widget that kept Qt's
# default grey/white on a dark theme, which the user sees. Row 320.
os._exit(1 if bad else 0)
