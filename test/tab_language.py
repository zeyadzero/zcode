"""tab_language: in EN every tab/dock/menu-visible tab title is Latin-only; in AR none shows both languages (no ' | ')."""
import os, sys, tempfile, time, re, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QTabBar
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
AR = re.compile(r"[\u0600-\u06FF]")
bad = {}
for lang in ("en", "ar", "en"):
    w.set_language(lang); pump(.5)
    for bar in w.findChildren(QTabBar):
        if not bar.isVisibleTo(w): continue
        for i in range(bar.count()):
            t = bar.tabText(i)
            if lang == "en" and AR.search(t): bad.setdefault(lang, []).append(t)
            if " | " in t: bad.setdefault(lang + "_both", []).append(t)
print(json.dumps(bad, ensure_ascii=False), flush=True)
os._exit(1 if bad else 0)
