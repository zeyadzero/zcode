"""logo_contrast: for every Hub icon on every theme, classify (official/drawn/badge) and measure contrast of the icon's visible pixels vs the Hub background."""
import os, sys, tempfile, time, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QColor
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import hub as H, logos as L, theme as th
w = MainWindow(); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
def lum(c):
    v = [x/255 for x in (c.red(), c.green(), c.blue())]
    v = [x/12.92 if x <= .03928 else ((x+.055)/1.055)**2.4 for x in v]
    return .2126*v[0]+.7152*v[1]+.0722*v[2]
def kind(t):
    if H._match(L.TOOL, t) or H._match(H._OFFICIAL, t): return "official"
    if H._match(H._GLYPHS, t): return "drawn"
    return "badge"
titles = [t[0] for t in w.hub_collect()]
kinds = {t: kind(t) for t in titles}
res = {"counts": {k: sum(1 for v in kinds.values() if v == k) for k in ("official", "drawn", "badge")}, "kinds": kinds,
       "cloud_generic": {t: kinds[t] for t in titles if t.split(" | ")[0] in ("AWS", "Azure", "GCP", "Cloud")}, "low": {}}
for name in th.THEMES:
    w.apply_theme(name); pump(.15)
    bg = QColor(th.THEMES[name]["panel"])   # hub list background
    accent = th.THEMES[name]["accent"]
    low = []
    for t in titles:
        img = H._tool_icon(t, accent).pixmap(32, 32).toImage()
        n = 0; s = 0.0
        for y in range(32):
            for x in range(32):
                c = img.pixelColor(x, y)
                if c.alpha() > 200: n += 1; s += lum(c)
        if n < 20: low.append((t, "empty")); continue
        a, b = sorted((s/n, lum(bg)), reverse=True); cr = (a+.05)/(b+.05)
        if cr < 1.6: low.append((t, round(cr, 2)))
    res["low"][name] = low
json.dump(res, open("/downloads/review/s2_logo_contrast.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({"counts": res["counts"], "cloud": res["cloud_generic"], "low": {k: v for k, v in res["low"].items()}}, ensure_ascii=False), flush=True)
os._exit(0)
