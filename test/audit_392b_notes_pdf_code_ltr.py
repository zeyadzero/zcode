"""Row 392 (side effect): the notes PDF keeps its code left-to-right on an RTL page.

The LTR pass added for the runbook PDF lives in pdfdoc.document(), which the notes PDF export
(vaultui._write_note_pdf) also uses - a note is the older path, and a fix that repairs the new
one while breaking the old one is not a fix. Measured on a real note file with Arabic paragraphs
and a fenced code block:

  a  the note exports to a real PDF
  b  the code block's lines are drawn left-to-right (the marker stays on the left)
  c  the Arabic paragraph is still right-to-left

    xvfb-run -a python3 test/audit_392b_notes_pdf_code_ltr.py
    ZC392_MUTATION=rtlcode xvfb-run -a python3 test/audit_392b_notes_pdf_code_ltr.py   (must go red)
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_392b_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                          # noqa: E402
from PyQt5.QtWidgets import QApplication             # noqa: E402

app = QApplication([])
from zcode import pdfdoc, vaultui                     # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


MUT = os.environ.get("ZC392_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
if MUT == "rtlcode":
    pdfdoc._code_left_to_right = lambda d, source: None

NOTE = """---
title: دفتر الشغل
dir: rtl
paper: A4
---

# خطوات النشر

نشغّل الحاويات ثم نقرأ السجل:

```bash
docker ps --format '{{.Names}}'
kubectl -n shopdb get pods
```

وبعد كده نراجع الفروق في الملف.
"""

out = os.path.join(os.environ["HOME"], "note.pdf")
vaultui._write_note_pdf(NOTE, out)
ck(os.path.exists(out) and open(out, "rb").read(5) == b"%PDF-",
   "the note exports to a real PDF", "%d bytes" % (os.path.getsize(out) if os.path.exists(out) else 0))

from zcode.mdvault import parse_properties, split_frontmatter   # noqa: E402
_head, body = split_frontmatter(NOTE)
setup = pdfdoc.setup_from_frontmatter(parse_properties(NOTE))
ck(setup.get("dir") == "rtl", "the note's own frontmatter asks for a right-to-left page", str(setup.get("dir")))
doc = pdfdoc.document(body, setup)
code, arabic = {}, {}
b = doc.begin()
while b.isValid():
    t = b.text().strip()
    if t.startswith(("docker ps", "kubectl")):
        code[t[:14]] = b.charFormat().layoutDirection()
    if "خطوات" in t or "نراجع" in t:
        arabic[t[:14]] = b.charFormat().layoutDirection()
    b = b.next()
ck(len(code) == 2, "both code lines are in the document", str(sorted(code)))
ck(code and all(d == Qt.LeftToRight for d in code.values()),
   "the code lines are drawn left-to-right, so their markers and quotes stay put", str(code))
ck(arabic and all(d != Qt.LeftToRight for d in arabic.values()),
   "and the Arabic paragraphs stay right-to-left", str(arabic))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
