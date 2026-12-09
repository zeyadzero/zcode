"""Which page am I on: the pane says it while the reader scrolls, jumps and
closes, so a long note never leaves them guessing."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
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

body = "---\ntitle: Long\npaper: A4\nmargin: 20\nfont: 11\n---\n# Zeyad\n"
body += "".join("\n## Section %d\n\n- a line of the long note\n- another line\n" % i
                for i in range(70))
root = tempfile.mkdtemp()
open(os.path.join(root, "Long.md"), "w", encoding="utf-8").write(body)
page = VaultPage(root=root)
page.resize(1300, 820)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
page.open_note("Long.md")
app.processEvents()

# closed: no page label at all
ck(page.page_lbl.text() == "", "the page label already read %r before the page view was open"
   % page.page_lbl.text())

ck(page.toggle_page_view(True) is True, "toggle_page_view(True) did not show the page view")
QTest.qWait(300)
n = page.pageview.page_count()
ck(n >= 2, "the long note laid out as %r pages, the test needs at least 2" % n)
ck(page.page_lbl.text() == "page 1 of %d" % n,
   "the label at the top of the note read %r, not page 1 of %d" % (page.page_lbl.text(), n))

# scrolling down one whole page must move the label with it
bar = page.page_scroll.verticalScrollBar()
ck(bar.maximum() > 0, "the pane cannot scroll, so no scroll position can be tested")
step = page.pageview._page_h * page.pageview._scale() + page.pageview._gap
bar.setValue(int(round(page.pageview._pad + step)) + 2)
QTest.qWait(400)
ck(page.page_lbl.text() == "page 2 of %d" % n,
   "after scrolling one page the label read %r, not page 2 of %d" % (page.page_lbl.text(), n))

# page_at agrees with the scroll maths at the edges
ck(page.pageview.page_at(0) == 1, "page_at(0) said page %r" % page.pageview.page_at(0))
ck(page.pageview.page_at(10 ** 7) == n, "page_at(very far down) said page %r, not %d"
   % (page.pageview.page_at(10 ** 7), n))

# jumping to the last page moves the label too (the same scroll page_goto does)
page.pageview.goto_page(n)
page.page_scroll.verticalScrollBar().setValue(int(page.pageview.page_top(n)))
QTest.qWait(300)
ck(page.page_lbl.text() == "page %d of %d" % (n, n),
   "after the jump the label read %r, not page %d of %d" % (page.page_lbl.text(), n, n))

# closing clears it
page.toggle_page_view(False)
QTest.qWait(200)
ck(page.page_lbl.text() == "", "the label still read %r after the page view closed"
   % page.page_lbl.text())

# one language at a time: the Arabic build says صفحة, the English build does not
from zcode import i18n
i18n.apply_language(page, "ar")
page.toggle_page_view(True)
QTest.qWait(300)
ck("صفحة" in page.page_lbl.text(), "the Arabic label read %r" % page.page_lbl.text())
ck("page" not in page.page_lbl.text(), "the Arabic label still carries English: %r"
   % page.page_lbl.text())
i18n.apply_language(page, "en")
page._page_scrolled()
ck("page" in page.page_lbl.text(), "the English label read %r" % page.page_lbl.text())
ck("صفحة" not in page.page_lbl.text(), "the English label still carries Arabic: %r"
   % page.page_lbl.text())
i18n.apply_language(page, "ar")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
