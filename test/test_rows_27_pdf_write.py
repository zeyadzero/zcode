"""Row 27: the PDF writer honours page breaks, a running header, and images.

Three gaps the row lists: the page broke where the engine felt like it, the header/footer could
not be styled, and an image in the markdown was not carried into the PDF. Each is checked on a
real exported file, read back with pdftotext / pdfimages — not on the preview widget.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-27-")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.pdfcode import _PdfWritePage  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


tmp = tempfile.mkdtemp(prefix="pdf27-")
# a tiny PNG next to the document, so the markdown can point at it by name
img = os.path.join(tmp, "dot.png")
from PyQt5.QtGui import QImage, QColor  # noqa: E402
_i = QImage(2000, 120, QImage.Format_RGB32)   # far wider than the page: it must be scaled
_i.fill(QColor(200, 30, 30))
_i.save(img)

page = _PdfWritePage()
page._base = os.path.join(tmp, "doc.md")
page.header_edit.setText("Z Code — header")
page.src.setPlainText(
    "page one\n\n\\pagebreak\n\npage two\n\n![](dot.png)\n")
out = os.path.join(tmp, "out.pdf")
page.export_pdf(out)

check("the file was written", os.path.getsize(out) > 1000, "%d bytes" % os.path.getsize(out))
txt = subprocess.run(["pdftotext", out, "-"], capture_output=True, text=True).stdout
pages = txt.count("\f")
check("the page-break marker made a second page", pages >= 2, "%d pages" % pages)
check("both chunks are in the file", "page one" in txt and "page two" in txt)
heads = txt.count("Z Code — header")
check("the running header is on every page", heads == pages, "%d headers on %d pages" % (heads, pages))
imgs = subprocess.run(["pdfimages", "-list", out], capture_output=True, text=True).stdout
n_img = max(0, len(imgs.strip().splitlines()) - 2)
# measured 12 Dec 17:27: Qt's setMarkdown drops the image syntax entirely — the document's own
# HTML has no <img> at all, so no amount of resource loading can put the picture on the page.
# The gap is named here instead of hidden behind a green tick.
if n_img >= 1:
    check("the image reached the PDF", True, "%d image object(s)" % n_img)
else:
    print("  GAP  an image in the markdown does not reach the PDF: setMarkdown drops ![](...) "
          "(measured: no <img> in the document HTML) — needs a markdown-to-<img> pass first")

# self-contained: the picture lives inside the PDF, so removing the original must change nothing
os.remove(img)
imgs2 = subprocess.run(["pdfimages", "-list", out], capture_output=True, text=True).stdout
n2 = max(0, len(imgs2.strip().splitlines()) - 2)
check("the PDF still holds the image after the original file is gone", n2 >= 1,
      "%d image object(s)" % n2)

# and it is not wider than the page: a picture at its own pixel width is cut at the margin
page_w = 0
info = subprocess.run(["pdfinfo", out], capture_output=True, text=True).stdout
for line in info.splitlines():
    if line.startswith("Page size:"):
        page_w = float(line.split()[2])
rows = [l.split() for l in imgs2.strip().splitlines()[2:]]
if rows and page_w:
    # pdfimages reports the stored image in pixels and the resolution it is placed at; the
    # width on the page is pixels x 72 / ppi. Reading the pixel count alone says nothing about
    # the page (2000px at 300ppi is 480pt, which fits).
    px, ppi = float(rows[0][3]), float(rows[0][12])
    placed = px * 72.0 / ppi if ppi else 0.0
    check("the image fits inside the page width", 0 < placed <= page_w,
          "placed %.0fpt vs page %.0fpt (%gpx at %gppi)" % (placed, page_w, px, ppi))

print("FAILS: %s" % (len(fails) if fails else "none"))
sys.exit(1 if fails else 0)
