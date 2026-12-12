"""Row 39 -- the notes preview draws tables, and it follows the box as it is typed.

The row's two remaining gaps: "the preview does not draw tables or anything past the basics" and
"it updates when you save or open the preview, not with every character". Both are measured here on
the real renderer and on the real panel's typing path.

Run: xvfb-run -a python3 test/test_rows_39_preview_tables.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import notepreview, vaultstore  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r39-")
note = "table.md"
open(os.path.join(d, note), "w", encoding="utf-8").write(
    "# جدول\n\n| الاسم | العدد |\n|---|---|\n| ألف | 1 |\n| باء | 2 |\n\n"
    "## Table\n\n| name | qty |\n|---|---|\n| alpha | 10 |\n| beta | 20 |\n")

class StubVault(object):
    """What notepreview.render asks of a vault: read one note."""
    def __init__(self, root):
        self.root = root
    def read(self, rel):
        return open(os.path.join(self.root, rel), encoding="utf-8").read()

vault = StubVault(d)
html = notepreview.render(vault, note, rtl=False)
print("   rendered %d chars" % len(html))
check("39 a markdown table becomes a real table", "<table" in html, True)
check("39 the header row is a thead", "<thead>" in html, True)
check("39 both data rows are there", html.count("<tr>") >= 3, True, "(%d rows)" % html.count("<tr>"))
check("39 the cell text survives", "alpha" in html and "beta" in html, True)

rtl = notepreview.render(vault, note, rtl=True)
check("39 the right-to-left render still draws a table", "<table" in rtl, True)

# the preview follows the box while typing: the panel arms a 250 ms timer on textChanged
from zcode.vaultui import VaultPage  # noqa: E402
panel = VaultPage(None)
try:
    panel.vault = StubVault(d)
except Exception:
    pass
panel.resize(1100, 700)
panel.show()
app.processEvents()
try:
    panel.current = note
    # the preview only re-renders while it is on screen: that is the point of the timer
    panel._preview_on = True
    panel.preview.show()
    app.processEvents()
    panel.editor.setPlainText("# x\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
    app.processEvents()
    armed = panel._prev_timer.isActive()
    print("   after typing: timer armed=%s interval=%d ms" % (armed, panel._prev_timer.interval()))
    check("39 typing arms the preview timer (250 ms), it does not wait for a save", armed, True)
    panel.render_preview()
    app.processEvents()
    check("39 and the pane holds a table after the render", "<table" in panel.preview.toHtml().lower(), True)
except Exception as e:
    print("   panel path raised: %s: %s" % (type(e).__name__, e))
    check("39 the preview is driven by typing, not by saving", False, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
