"""Save the page from inside the page view: the same sheet that is on screen
becomes a PDF, with the paper the source asked for, and the panel says where."""
import os, re, subprocess, sys, tempfile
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

body = "---\ntitle: A5 note\npaper: A5\nmargin: 18\nfont: 11\n---\n# زيزو\n"
body += "".join("\n## القسم %d\n\n- سطر\n- سطر تاني\n" % i for i in range(40))
root = tempfile.mkdtemp()
open(os.path.join(root, "A5.md"), "w", encoding="utf-8").write(body)
page = VaultPage(root=root)
page.resize(1300, 820)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
page.open_note("A5.md")
app.processEvents()

# with no note open there is nothing to print, and the panel says so
blank = VaultPage(root=tempfile.mkdtemp())
blank.refresh()
out = blank.page_save_pdf_to(os.path.join(tempfile.mkdtemp(), "none.pdf"))
ck(out == "", "saving with no note open returned %r" % out)
ck(blank.status.text().strip() != "", "saving with no note open said nothing")

page.toggle_page_view(True)
QTest.qWait(300)
n = page.pageview.page_count()
ck(n >= 2, "the note laid out as %r pages, the test needs at least 2" % n)

dest = os.path.join(tempfile.mkdtemp(), "out.pdf")
got = page.page_save_pdf_to(dest)
ck(got == dest, "page_save_pdf_to returned %r, expected %r" % (got, dest))
ck(os.path.exists(dest), "no file was written at %s" % dest)
ck(os.path.getsize(dest) > 1000, "the PDF is %r bytes" % os.path.getsize(dest))
ck(dest in page.status.text(), "the status line does not carry the path: %r" % page.status.text())

# the PDF has as many pages as the pane was showing
info = subprocess.run(["pdfinfo", dest], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
m = re.search(r"^Pages:\s+(\d+)", info, re.M)
ck(bool(m), "pdfinfo did not report a page count:\n%s" % info[:300])
if m:
    ck(int(m.group(1)) == n, "the PDF has %s pages, the pane showed %d" % (m.group(1), n))

# and it is A5, because the source asked for A5
m = re.search(r"^Page size:\s+([\d.]+) x ([\d.]+)", info, re.M)
ck(bool(m), "pdfinfo did not report a page size:\n%s" % info[:300])
if m:
    w, h = float(m.group(1)), float(m.group(2))
    ck(abs(w - 419.5) < 2 and abs(h - 595.3) < 2,
       "the PDF page is %r x %r points, not A5 (419.5 x 595.3)" % (w, h))

# a path without .pdf still ends up as a PDF
bare = os.path.join(tempfile.mkdtemp(), "bare")
got = page.page_save_pdf_to(bare)
ck(got == bare + ".pdf", "a path without .pdf came back as %r" % got)
ck(os.path.exists(bare + ".pdf"), "the .pdf file was not written")

# an unwritable place says so instead of claiming success
bad = "/proc/definitely/not/writable/x.pdf"
got = page.page_save_pdf_to(bad)
ck(got == "", "writing to an impossible path returned %r" % got)
ck(not os.path.exists(bad), "something was written to %s" % bad)

# the button exists, is on the panel, and carries the action in one language
ck(hasattr(page, "page_save_btn"), "the page pane has no save button")
ck(page.page_save_btn.text().strip() != "", "the save button has no text")
from zcode import i18n
for lang, want_ar in (("ar", True), ("en", False)):
    i18n.apply_language(page, lang)
    page.retranslate()
    t = page.page_save_btn.text()
    ck(" | " not in t, "the %s save button shows both languages: %r" % (lang, t))
    ck(bool(i18n.AR_RE.search(t)) == want_ar,
       "the %s save button is in the other language: %r" % (lang, t))
i18n.apply_language(page, "ar")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
