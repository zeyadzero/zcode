"""Row 76 -- the server-only page re-reads its state when the user looks at it.

The row: the marking was a snapshot taken at build time, so a server that came up later stayed
"unavailable" until someone found the re-check button. Now showing the page, and switching to its
tab, both re-read it.

Run: xvfb-run -a python3 test/test_rows_76_server_page_refresh.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import cloudpanel  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


page = cloudpanel.ServerFeaturesPage() if hasattr(cloudpanel, "ServerFeaturesPage") else None
if page is None:
    for nm in dir(cloudpanel):
        obj = getattr(cloudpanel, nm)
        if isinstance(obj, type) and hasattr(obj, "refresh") and hasattr(obj, "rows") is False:
            pass
    # fall back: find the class that owns the re-check button
    for nm in dir(cloudpanel):
        obj = getattr(cloudpanel, nm)
        if isinstance(obj, type) and obj.__module__ == "zcode.cloudpanel":
            try:
                inst = obj()
            except Exception:
                continue
            if hasattr(inst, "refresh_btn") and hasattr(inst, "rows"):
                page = inst
                break
check("76 the server-only page was found", page is not None, True)
if page is None:
    sys.exit(1)

calls = []
real = page.refresh
page.refresh = lambda: (calls.append(1), real())[1]

page.show()
app.processEvents()
check("76 showing the page re-reads the state", len(calls) >= 1, True, extra="calls=%d" % len(calls))

before = len(calls)
page.hide()
page.show()
app.processEvents()
check("76 showing it again re-reads it again", len(calls) > before, True, extra="calls=%d" % len(calls))

src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "cloudpanel.py"), encoding="utf-8").read()
check("76 the page overrides showEvent", "def showEvent(self, ev):" in src, True)
check("76 and the tab switch refreshes it too", "self.server.refresh() if self.tabs.currentWidget()" in src, True)
check("76 the re-check button is still there", page.refresh_btn is not None, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
