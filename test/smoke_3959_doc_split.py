"""The printed page beside the source: side by side, laid out on the paper the
source asks for, and redrawn as the source changes."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

A4 = "---\ntitle: CV\npaper: A4\nmargin: 20\nfont: 11\n---\n# Zeyad\n\n- one line\n"
root = tempfile.mkdtemp()
open(os.path.join(root, "CV.md"), "w", encoding="utf-8").write(A4)
page = VaultPage(root=root)
page.resize(1300, 820)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
page.open_note("CV.md")
app.processEvents()

ck(page.pageview.isVisible() is False, "the page view was showing before it was asked for")
ck(page.page_btn_view.isChecked() is False, "the page-view button was already pressed")

ck(page.toggle_page_view(True) is True, "toggle_page_view(True) did not show it")
ck(page.pageview.isVisible() is True, "the page view is still hidden")
ck(page.page_btn_view.isChecked() is True, "the button does not read as pressed")
ck(page.pageview.page_size_pt() == (595.0, 842.0),
   "A4 laid out as %r" % (page.pageview.page_size_pt(),))
ck(abs(page.pageview.content_width_pt() - (595.0 - 2 * 20 * 72.0 / 25.4)) < 1.0,
   "the margins did not come off the text width: %r" % page.pageview.content_width_pt())
ck(page.pageview.page_count() >= 1, "the page view drew %r pages" % page.pageview.page_count())

before = page.pageview.grab().toImage()
page.editor.setPlainText(A4 + "\n## Experience\n\n- the note engine\n- the PDF renderer\n")
QTest.qWait(500)
after = page.pageview.grab().toImage()
ck(after != before, "the drawn page did not change after the source changed")

long_note = A4 + "".join("\n## Section %d\n\n- a line\n- another line\n" % i for i in range(40))
page.editor.setPlainText(long_note)
QTest.qWait(600)
ck(page.pageview.page_count() >= 2,
   "a long source stayed on %r page(s)" % page.pageview.page_count())

page.editor.setPlainText(A4.replace("paper: A4", "paper: Letter"))
QTest.qWait(600)
ck(page.pageview.page_size_pt() == (612.0, 792.0),
   "Letter in the source laid out as %r" % (page.pageview.page_size_pt(),))
page.editor.setPlainText(A4.replace("margin: 20", "margin: 40"))
QTest.qWait(600)
ck(page.pageview.content_width_pt() < (595.0 - 2 * 20 * 72.0 / 25.4),
   "a wider margin did not narrow the text column")

page.editor.setPlainText(A4)
QTest.qWait(400)
page.toggle_page_view(False)
page.toggle_preview()
app.processEvents()
ck(page._preview_on is True, "the reading preview did not open")
page.toggle_page_view(True)
app.processEvents()
ck(page._preview_on is False, "the reading preview stayed open beside the printed page")
ck(page.preview.isVisible() is False, "the reading preview is still on screen")

ck(page.toggle_page_view(False) is False, "toggle_page_view(False) did not close it")
ck(page.pageview.isVisible() is False, "the page view is still on screen")
ck(page.editor.isVisible() is True, "closing the page view took the editor with it")

# 8. zoom: the two keys work, and the page stops where it is still a page
page.toggle_page_view(True)
app.processEvents()
z0 = page.pageview.zoom()
page.page_zoom_in()
app.processEvents()
ck(page.pageview.zoom() > z0, "Ctrl+= did not zoom the page in")
ck(page.pageview.width() >= 1, "the page view has no width after zooming")
page.page_zoom_out()
page.page_zoom_out()
ck(page.pageview.zoom() < z0, "Ctrl+- did not zoom the page out")
for _ in range(60):
    page.pageview.zoom_out()
ck(page.pageview.zoom() == 0.25, "zooming out ran past the small stop: %r" % page.pageview.zoom())
for _ in range(60):
    page.pageview.zoom_in()
ck(page.pageview.zoom() == 3.0, "zooming in ran past the large stop: %r" % page.pageview.zoom())
page.pageview.set_zoom(1.0)
app.processEvents()
ck(abs(page.pageview._scale() - (page.pageview.width() - 20) / 595.0) < 0.01,
   "at 100%% the sheet no longer fills the pane: scale %r" % page.pageview._scale())

# 9. page numbers: a long source, and going to a page by its number
page.editor.setPlainText(A4 + "".join("\n## Section %d\n\n- a line\n- another\n" % i for i in range(60)))
QTest.qWait(700)
n = page.pageview.page_count()
ck(n >= 3, "the long source made %r page(s), too few to test paging" % n)
ck(page.pageview.goto_page(1) == 1, "goto_page(1) did not land on 1")
ck(page.pageview.goto_page(n) == n, "goto_page(%d) did not land on it" % n)
ck(page.pageview.goto_page(0) == 1, "goto_page(0) did not clamp to 1")
ck(page.pageview.goto_page(999) == n, "goto_page(999) did not clamp to the last page")
ck(page.pageview.page_top(1) < page.pageview.page_top(n),
   "page %d starts above page 1" % n)
ck(page.pageview.page_top(n) > 0, "the last page starts at the top of the widget")
app.processEvents()

print("checks: %d" % checks)
if fails:
    print("FAIL")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("OK")
