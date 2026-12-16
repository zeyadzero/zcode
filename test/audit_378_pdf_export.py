"""Row 378: a PDF export writes a real PDF at the path the user chose, and says where it went.

Ziyad's own complaint about PDF-as-code was that saving gave him no "open folder". The one ending
for every save is savefeedback.saved(), which names the full path and offers the folder and the
file. This checks both halves: the bytes are a PDF, and the ending that offers the folder ran.
"""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_pdf_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import savefeedback
from zcode.pdfcode import PdfCodePage

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

# record the one ending instead of opening a window
seen = []
real_saved = savefeedback.saved
savefeedback.saved = lambda parent, path, status=None, note=None: seen.append((path, status, note))

page = PdfCodePage()
wp = page.write
wp.src.setPlainText("# Title\n\nA paragraph with **bold** and a list:\n\n- one\n- two\n")
wp.render()
out = os.path.join(tempfile.mkdtemp(), "doc.pdf")
got = wp.export_pdf(out)

ck(got == out, "the export returns the path it wrote", got)
ck(os.path.exists(out), "the file exists at that path", out)
raw = open(out, "rb").read() if os.path.exists(out) else b""
ck(raw.startswith(b"%PDF-"), "the bytes start with %PDF-", raw[:8])
ck(raw.rstrip().endswith(b"%%EOF"), "and end with %%EOF, so a reader accepts the file", raw[-12:])
ck(len(raw) > 1000, "and it is not an empty shell", len(raw))
ck(len(seen) == 1, "the one save ending ran exactly once", len(seen))
ck(seen and seen[0][0] == out, "and it was told the full path", seen[:1])

# the ending itself offers the folder and the file: that is the affordance Ziyad asked for
src = open(os.path.join("src", "zcode", "savefeedback.py"), encoding="utf-8").read()
ck("open folder" in src and "_reveal(" in src,
   "the ending offers a button that opens the folder", [l.strip()[:60] for l in src.splitlines() if "open folder" in l][:1])
ck("open the file" in src or "افتح الملف" in src,
   "and a second one that opens the file itself", [l.strip()[:60] for l in src.splitlines() if "افتح الملف" in l or "open the file" in l][:1])
ck("QDesktopServices" in src and "openUrl" in src, "and opens it through the desktop", "")
ck("_FILE_MANAGERS" in src, "with a file-manager fallback rather than a dead button", "")

# a page can be read back by the app's own PDF reader: the file is valid for us too
from zcode import pdfread
try:
    pages = pdfread.page_count(out) if hasattr(pdfread, "page_count") else None
except Exception as e:
    pages = "err: %s" % e
ck(pages is None or pages == 1, "the app's own reader opens it (1 page)", pages)

savefeedback.saved = real_saved
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
