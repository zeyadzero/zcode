"""A document is source: the note carries its page setup, the PDF is rendered
from it, and a PDF can be brought in as source once with an honest report of
what the import kept."""
import os, re, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode import pdfdoc

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

CV = """---
title: Zeyad Hossameldeen
author: Zeyad Hossameldeen
paper: A4
margin: 20
font: 11
dir: auto
---
# Zeyad Hossameldeen

## Experience

- Z Code, the DevOps IDE: built the note engine and the PDF renderer
- Two lines that are long enough to wrap on an A4 page at eleven points
"""

# 1. the frontmatter is read, and a wrong value never stops a render
setup = pdfdoc.setup_from_frontmatter({"paper": "A4", "margin": "20", "font": "11", "dir": "rtl", "title": "CV"})
ck(setup["paper"] == "A4", "paper was not read: %r" % setup["paper"])
ck(setup["margin"] == 20, "margin was not read: %r" % setup["margin"])
ck(setup["font"] == 11, "font was not read: %r" % setup["font"])
ck(setup["dir"] == "rtl", "dir was not read: %r" % setup["dir"])
ck(setup["title"] == "CV", "title was not read: %r" % setup["title"])
bad = pdfdoc.setup_from_frontmatter({"paper": "A99", "margin": "wide", "font": "999", "dir": "sideways"})
ck(bad["paper"] == "A4", "an unknown paper did not fall back: %r" % bad["paper"])
ck(bad["margin"] == pdfdoc.DEFAULTS["margin"], "a bad margin did not fall back: %r" % bad["margin"])
ck(bad["font"] == pdfdoc.DEFAULTS["font"], "a bad font did not fall back: %r" % bad["font"])
ck(bad["dir"] == "auto", "a bad dir did not fall back: %r" % bad["dir"])

# 2. the paper asked for in the source is the paper in the PDF
tmp = tempfile.mkdtemp()
def media(path):
    raw = open(path, "rb").read()
    m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", raw)
    return (float(m.group(1)), float(m.group(2))) if m else None

a4 = os.path.join(tmp, "a4.pdf")
pdfdoc.export_pdf(CV, a4, pdfdoc.setup_from_frontmatter({"paper": "A4"}))
ck(os.path.getsize(a4) > 1000, "the A4 PDF is empty")
w, h = media(a4)
ck(abs(w - 595) < 2 and abs(h - 842) < 2, "A4 came out %sx%s points" % (w, h))

letter = os.path.join(tmp, "letter.pdf")
pdfdoc.export_pdf(CV, letter, pdfdoc.setup_from_frontmatter({"paper": "Letter"}))
w2, h2 = media(letter)
ck(abs(w2 - 612) < 2 and abs(h2 - 792) < 2, "Letter came out %sx%s points" % (w2, h2))
ck((w, h) != (w2, h2), "changing the paper did not change the page")

# 3. the direction in the source reaches the laid-out document
from PyQt5.QtCore import Qt
d_rtl = pdfdoc.document("# x", pdfdoc.setup_from_frontmatter({"dir": "rtl"}))
ck(d_rtl.defaultTextOption().textDirection() == Qt.RightToLeft, "dir: rtl did not lay the page out right to left")
d_ltr = pdfdoc.document("# x", pdfdoc.setup_from_frontmatter({"dir": "ltr"}))
ck(d_ltr.defaultTextOption().textDirection() == Qt.LeftToRight, "dir: ltr did not lay the page out left to right")

# 4. a PDF comes back in as source, and the report says what it kept and lost
text, report = pdfdoc.import_pdf(a4, title="CV")
ck(report["available"] is True, "the importer reported unavailable: %r" % report.get("reason"))
ck(report["pages"] >= 1, "the import counted %r pages" % report["pages"])
ck("Zeyad Hossameldeen" in text, "the imported source lost the name")
ck("the note engine" in text, "the imported source lost the body text")
ck(text.startswith("---"), "the imported source has no frontmatter")
ck("imported_from:" in text, "the imported source does not say where it came from")
ck(any("columns" in k for k in report["dropped"]), "the report does not name the columns as lost")
ck(any("image" in k for k in report["dropped"]), "the report does not name the images as lost")
ck(any("text in reading order" == k for k in report["kept"]), "the report does not name the text as kept")

# 5. without the reader the import says so instead of pretending
real = pdfdoc.shutil.which
pdfdoc.shutil.which = lambda _n: None
try:
    none_text, none_report = pdfdoc.import_pdf(a4)
finally:
    pdfdoc.shutil.which = real
ck(none_text == "", "the import produced text with no reader installed")
ck(none_report["available"] is False, "the import did not report the missing reader")
ck(none_report.get("reason"), "the missing reader came with no reason")

# 6. the path the button takes reads the frontmatter too: a note that asks for
#    Letter prints Letter, and the frontmatter does not land in the page
from zcode.vaultui import _write_note_pdf
note = os.path.join(tmp, "note-letter.pdf")
_write_note_pdf("---\npaper: Letter\ntitle: CV\n---\n# Hello\n\nbody line\n", note)
w3, h3 = media(note)
ck(abs(w3 - 612) < 2 and abs(h3 - 792) < 2, "a note asking for Letter printed %sx%s points" % (w3, h3))
import subprocess
flat = subprocess.run(["pdftotext", note, "-"], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
ck("Hello" in flat, "the note's body did not reach the page")
ck("paper:" not in flat, "the frontmatter was printed as if it were text")

print("checks: %d" % checks)
if fails:
    print("FAIL")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("OK")
