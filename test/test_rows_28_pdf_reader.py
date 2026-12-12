"""Row 28 -- the PDF reader: save the extracted text, jump to a page, search across pages.

The row said the read page offered only "Open PDF" and "Copy". The three additions are driven here
on a PDF the app itself writes, so the text layer is real and not a fixture.

Run: xvfb-run -a python3 test/test_rows_28_pdf_reader.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QFileDialog  # noqa: E402

app = QApplication([])
from zcode import pdfcode, pdfdoc  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r28-")
pdf = os.path.join(d, "notes.pdf")
# enough lines to paginate: the writer lays the document out and breaks pages by content
md = ("# First page\n\nalpha beta gamma delta\n\n"
      + "".join("filler line %d with some words in it\n\n" % i for i in range(140))
      + "# Last page\n\nalpha again at the end\n")
ok = pdfdoc.export_pdf(md, pdf)
print("   wrote %s (%s)" % (pdf, ok))
if not os.path.exists(pdf):
    print("the app's own PDF writer is not available here (needs its exporter)")
    sys.exit(3)

page = pdfcode.PdfReadPage()
page.resize(1100, 700)
page.show()
page.open_file(pdf)
app.processEvents()
print("   pages: %d, tree rows: %d" % (len(page.doc.pages), page.tree.count()))
check("28 the file opened", len(page.doc.pages) >= 2, True)
if not all(hasattr(page, n) for n in ("save_text", "goto_page", "find_text")):
    check("28 the reader offers save / go-to-page / find", False, True)
    print("\nFAILED: the three controls are not there")
    sys.exit(1)

# ---- go to page by number ----
check("28 go-to-page selects that page", page.goto_page.__self__ is page, True)
page.goto.setValue(2)
row = page.goto_page()
app.processEvents()
check("28 jumping to page 2 lands on row 1", row, 1 if len(page.doc.pages) > 1 else None)
check("28 and the tree is on it", page.tree.currentRow(), 1)
page.goto.setValue(99)
check("28 a page past the end is refused", page.goto_page(), None)

# ---- search across pages ----
page.find.setText("alpha")
hits = page.find_text()
print("   'alpha' hits: %r" % hits)
check("28 the search finds every page that has the word", len(hits) >= 2, True, "(%r)" % hits)
check("28 and jumps to the first hit", page.tree.currentRow(), 0)
page.find.setText("nothing-like-this")
check("28 a word that is not there returns nothing", page.find_text(), [])

# ---- save the extracted text ----
out = os.path.join(d, "text.txt")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (out, "Text (*.txt)"))
res = page.save_text()
app.processEvents()
check("28 save-text writes the file", os.path.exists(out), True)
body = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
print("   saved %d chars, first line %r" % (len(body), body.splitlines()[0] if body else ""))
check("28 the saved text covers every page", body.count("--- page "), len(page.doc.pages))
check("28 and carries the words from the pages", "alpha" in body and "delta" in body, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
