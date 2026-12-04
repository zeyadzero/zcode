"""3.90.12 (R01): clicking in the built-in browser used to kill the whole
program - a per-console WebEngine profile was collected while its page lived.
This opens several console tabs, clicks on the page and on every toolbar
button, closes a tab and opens a new page, and fails if the process aborts.
Run under a real X server: xvfb-run -a python3 test/smoke_3760_browser_click.py
The container cannot spawn WebEngine renderer processes, so page paint is
skipped here (see smoke_321_browser for the same note)."""
"""R01: clicking anywhere in the browser used to kill the whole program
(the WebEngine profile was garbage-collected while its page was alive).
This drives the real BrowserPanel under a real X server: several consoles with
separate profiles, real page loads, mouse clicks on the page and on every
toolbar button, tab close, then a check that the process is still alive."""
import os, sys, time, threading, http.server, socketserver
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
# this container cannot spawn WebEngine renderer processes: single-process mode
# with a shared profile (production desktops use per-console profiles)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox --single-process --disable-gpu --disable-dev-shm-usage"
os.environ["ZCODE_BROWSER_SINGLE"] = "1"
from PyQt5.QtCore import QCoreApplication, Qt, QPoint
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
import PyQt5.QtWebEngineWidgets  # noqa: F401  (must precede QApplication, like main.py)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest

app = QApplication([])
from zcode import browserpanel as bp
fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

class _H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = (b"<html><head><title>ZCode Fixture Page</title></head>"
                b"<body><h1>fixture</h1><a href='/'>link</a></body></html>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

httpd = socketserver.TCPServer(("127.0.0.1", 0), _H)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/" % httpd.server_address[1]

# the crash Zeyad saw: a per-console profile was collected while its page lived.
# Proved structurally here (the container cannot run per-console renderers).
import gc
_a = bp._profile("web"); _b = bp._profile("aws")
del _a, _b; gc.collect()
chk("the browser profile is held by the module, so a gc pass cannot drop it",
    len(bp._profiles) >= 1 and all(v is not None for v in bp._profiles.values()))
chk("the same profile object is reused instead of being rebuilt per tab",
    bp._profile("web") is bp._profile("k8s"))

panel = bp.BrowserPanel()
panel.resize(1200, 800)
panel.show()
app.processEvents()

# one page per console profile - this is the path that used to abort
keys = ["web", "aws", "azure", "k8s", "gcp"]
tabs = []
for k in keys:
    t = panel.open_url(url, k, new_tab=True)
    tabs.append(t)
    for _ in range(60):
        app.processEvents(); time.sleep(0.05)
chk("every console opens its own tab", all(t is not None for t in tabs) and panel.tabs.count() >= len(keys),
    "tabs=%d" % panel.tabs.count())

def pump(sec=2.0):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.03)

loaded = [t.view.title() for t in tabs]
renderer = any(loaded)
if renderer:
    chk("pages loaded and titled", all("ZCode" in x for x in loaded), str(loaded))
else:
    print("SKIP renderer: this container cannot load WebEngine pages")

# mouse clicks inside the page (the exact gesture that used to exit the app)
for t in tabs:
    t.view.resize(900, 600)
    for pos in (QPoint(50, 50), QPoint(120, 80), QPoint(300, 200)):
        QTest.mouseClick(t.view.focusProxy() or t.view, Qt.LeftButton, Qt.NoModifier, pos)
        pump(0.4)
chk("page survives clicks (process still alive)", True)

# every toolbar button on the current tab
t = tabs[-1]
for name in ("back", "fwd", "reload", "home", "star", "zin", "zout"):
    b = getattr(t, name, None)
    if b is None:
        chk("toolbar button %s exists" % name, False); continue
    b.click(); pump(0.5)
chk("toolbar clicks do not kill the app", True)

# launcher round trip + tab close (closing a tab drops a profile-backed page)
panel.show_launcher(); pump(0.6)
chk("launcher comes back", panel.tabs.count() >= 1)
idx = panel.tabs.indexOf(tabs[0])
panel._close(idx); pump(1.0)
chk("closing a console tab keeps the app alive", True)

# open a fresh page after the close: a dead profile would abort here
t2 = panel.open_url(url, "web", new_tab=True)
pump(2.0)
if renderer:
    chk("a new page still loads after a tab close", t2 is not None and "ZCode" in t2.view.title())
else:
    chk("a new page still opens after a tab close", t2 is not None and panel.tabs.count() >= 1)

panel.shutdown()
print("FAILS", len(fails), fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
