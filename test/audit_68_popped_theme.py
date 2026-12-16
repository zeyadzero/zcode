"""Row 68: a popped-out tool window follows a theme change.

The row was closed by a rig session whose frames are not on disk. This measures the same
thing from the widgets: pop a tool out into its own window, switch the theme twice, and read
the popped window's own pixels - corner and average - before and after. A window that keeps
its old colours is the defect the row described.

    xvfb-run -a python3 test/audit_68_popped_theme.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
import zcode.mainwindow as MW                 # noqa: E402
from zcode import hub                         # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=30):
    for _ in range(k):
        app.processEvents()


def shot(win):
    img = win.grab().toImage()
    w, h = img.width(), img.height()
    px = img.pixelColor(w - 3, h - 3)
    total = 0
    cnt = 0
    for y in range(0, h, 7):
        for x in range(0, w, 7):
            c = img.pixelColor(x, y)
            total += c.red() + c.green() + c.blue()
            cnt += 1
    return (px.red(), px.green(), px.blue()), total / max(cnt, 1) / 3.0


MUT = os.environ.get("ZC68_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
def apply(theme):
    """The theme, applied the way the app does it - or the way it used to, on request."""
    if MUT == "mainonly":
        # pre-fix: only the main window was restyled, so the popped window kept its paint
        from zcode.theme import set_root_qss, qss
        set_root_qss(w, qss(theme))
        w.update()
    else:
        w.apply_theme(theme)

w = MW.MainWindow()
w.show()
pump(40)

# a tool page to pop out
page = None
title = ""
try:
    g = w.tool_groups
    for i in range(len(g.shown)):
        g.bar.setCurrentIndex(i)
        pump(3)
        if w.tools_tabs.count():
            w.tools_tabs.setCurrentIndex(0)
            pump(3)
            page = w.tools_tabs.widget(0)
            title = w.tools_tabs.tabText(0)
            if page is not None:
                break
except Exception as e:                                  # noqa: BLE001
    print("HARNESS ERROR: could not reach a tool page: %s" % e)
    sys.exit(2)
ck(page is not None, "a tool page was found to pop out", title[:40])
if page is None:
    raise SystemExit(2)

dw = hub.pop_out_page(w, page, title or "tool")
pump(30)
ck(dw is not None and dw.isVisible(), "the tool opened in its own window")
ck(dw.windowTitle().startswith("Z Code - "), "the popped window has its own title",
   dw.windowTitle()[:40])

apply("Solarized Light")
pump(30)
corner_a, avg_a = shot(dw)
apply("Dracula")
pump(30)
corner_b, avg_b = shot(dw)

print("  corner before %s -> after %s" % (corner_a, corner_b))
print("  average before %.1f -> after %.1f" % (avg_a, avg_b))
ck(corner_a != corner_b, "the popped window's own corner pixel changed with the theme")
ck(abs(avg_a - avg_b) > 5.0, "the popped window's whole surface moved, not just its frame",
   "%.1f -> %.1f" % (avg_a, avg_b))
ck(sum(corner_b) < 200, "the dark theme made the popped window dark", str(corner_b))
ck(dw.isVisible(), "the popped window is still up after the change")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
