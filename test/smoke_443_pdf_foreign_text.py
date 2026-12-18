"""Row 443: a PDF written by another tool gives up its text.

Measured 18 Dec 01:25 on a LibreOffice file: pdftotext took 106 characters out of it and the
reader said "this page draws no text". Two causes, both in the reader:
  * the page's /Font points at a dictionary object instead of holding one inline, so the page's
    fonts (and their ToUnicode tables) were invisible;
  * the font writes one byte per glyph, and every string was read as two-byte codes, so each
    glyph became a code that is not in the table.

The file here is built in the test with the same shape LibreOffice writes - indirect /Font,
single-byte ToUnicode codes, hex Tj strings - so the test does not need an office suite.

  a  the page text is the text the file draws
  b  the words survive in order, not as scattered glyphs

    python3 test/smoke_443_pdf_foreign_text.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode.pdfread import parse_pdf                                  # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


LINE1 = "Quarterly report"
LINE2 = "Revenue grew by twelve percent"
# one code per character, the way a subset font numbers its glyphs
chars = sorted(set(LINE1 + LINE2 + " "))
codes = {ch: i + 1 for i, ch in enumerate(chars)}


def hexs(text):
    return "".join("%02X" % codes[ch] for ch in text)


bfchar = "\n".join("<%02X> <%04X>" % (codes[ch], ord(ch)) for ch in chars)
content = ("BT\n/F1 10 Tf\n56.8 776.789 Td<%s>Tj\nET\n"
           "BT\n/F1 10 Tf\n56.8 765.489 Td<%s>Tj\nET\n" % (hexs(LINE1), hexs(LINE2))).encode()

objs = [
    b"<</Type/Catalog/Pages 2 0 R>>",
    b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
    b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources 4 0 R/Contents 7 0 R>>",
    b"<</Font 5 0 R/ProcSet[/PDF/Text]>>",
    b"<</F1 6 0 R>>",
    b"<</Type/Font/Subtype/TrueType/BaseFont/AAAAAA+LiberationMono/FirstChar 0/LastChar %d"
    b"/Encoding/WinAnsiEncoding/ToUnicode 8 0 R>>" % len(chars),
    b"<</Length %d>>stream\n" % len(content) + content + b"\nendstream",
    ("<</Length %d>>stream\n/CMapType 2 def\n"
     "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n%d beginbfchar\n%s\nendbfchar\n"
     "endstream" % (len(bfchar) + 80, len(chars), bfchar)).encode(),
]
parts = [b"%PDF-1.6\n"]
for i, body in enumerate(objs, 1):
    parts.append(b"%d 0 obj\n" % i + body + b"\nendobj\n")
parts.append(b"trailer\n<</Root 1 0 R/Size %d>>\n%%%%EOF\n" % (len(objs) + 1))
path = os.path.join(tempfile.mkdtemp(prefix="zc443_"), "foreign.pdf")
open(path, "wb").write(b"".join(parts))

doc = parse_pdf(path)
text = doc.page_text(0)
ck(LINE1 in text and LINE2 in text, "a  the page text is the text the file draws", repr(text)[:120])
ck(text.strip().split("\n")[0].strip() == LINE1, "b  the words survive in order", repr(text)[:120])

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
