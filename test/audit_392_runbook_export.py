"""Row 392: the runbook leaves the app as a document - a PDF or a Markdown file.

Row 392 was open because the panel's controls had no export at all. This drives the panel's own
Export action against a real session log:

  a  Markdown: the file lands where the user asked, and it is the built text (the step title,
     the command, the explanation), not a second renderer's guess
  b  PDF: the file is a real PDF (%PDF header, more than one page-worth of bytes), and the text
     inside it carries the runbook's own steps (pdftotext, when it is on the box)
  c  a name typed without an extension gets the extension of the format picked in the dialog

    xvfb-run -a python3 test/audit_392_runbook_export.py
    ZC392_MUTATION=mdonly xvfb-run -a python3 test/audit_392_runbook_export.py   (must go red)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_392_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                             # noqa: E402
from PyQt5.QtWidgets import QApplication, QFileDialog   # noqa: E402

app = QApplication([])
from zcode import pdfdoc, runbookpanel, zrunbook       # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


MUT = os.environ.get("ZC392_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

if MUT == "noisolate":
    # the page before the isolation pass: a path's first slash joins the neighbouring Arabic word
    pdfdoc._isolate_latin = lambda source: source
if MUT == "rawheading":
    # the heading before the fix: two halves with no islands, so the number drifted to the middle
    zrunbook._iso = lambda t: t
if MUT == "rtlcode":
    # the first runbook PDF, before the fix: code drawn in the page's right-to-left direction
    from zcode import pdfdoc as _pdfdoc
    _pdfdoc._code_left_to_right = lambda d, source: None
if MUT == "mdonly":
    # the plausible wrong export: "PDF" that is really the Markdown copied to a .pdf name
    zrunbook.export_pdf = lambda log, dest, title=None, keep_failed=False: \
        zrunbook.export_markdown(log, dest, title=title)

# a real session: one command with its cwd and exit code, and one edit with its explanation
stamp = "20261217-0005"
os.makedirs(zrunbook.SESSIONS, exist_ok=True)
log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
now = time.time()
rows = [
    {"t": now, "exit": 0, "cwd": "/srv/shop", "cmd": "docker ps --format '{{.Names}}'"},
    {"t": now + 1, "type": "edit", "path": "/srv/shop/app.py", "added": 2, "removed": 1,
     "diff": "--- a/app.py\n+++ b/app.py\n-print(1)\n+print(2)\n",
     "explain": {"new_file": False, "en": "changes the greeting", "ar": "بيغيّر التحية",
                 "points": [["one line changed", "سطر واحد اتغيّر"]]}},
]
with open(log, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

panel = runbookpanel.RunbookPanel(get_terminal=lambda: None, open_file=lambda p: None)
pump()
panel.refresh()
pump()
found = [panel.list.item(i).text() for i in range(panel.list.count())]
ck(any(stamp in t for t in found), "the session is in the panel's list", str(found)[:80])
for i in range(panel.list.count()):
    if stamp in panel.list.item(i).text():
        panel.list.setCurrentRow(i)
pump()

out = tempfile.mkdtemp(prefix="zc-392-out-")
answers = []


def fake_save(parent, caption, start, filters, *a, **k):
    dest, choice = answers.pop(0)
    return dest, choice


QFileDialog.getSaveFileName = staticmethod(fake_save)

# a) Markdown
md_dest = os.path.join(out, "runbook.md")
answers.append((md_dest, "Markdown (*.md)"))
panel.export_selected()
pump()
ck(os.path.exists(md_dest), "Markdown export wrote the file the user picked", md_dest)
md = open(md_dest, encoding="utf-8").read() if os.path.exists(md_dest) else ""
ck("docker ps" in md, "the exported Markdown carries the recorded command")
ck("/srv/shop/app.py" in md, "and the edited file")
ck("بيغيّر التحية" in md, "and the Arabic explanation, as the build writes it")

# b) PDF
pdf_dest = os.path.join(out, "runbook.pdf")
answers.append((pdf_dest, "PDF (*.pdf)"))
panel.export_selected()
pump()
ck(os.path.exists(pdf_dest), "PDF export wrote the file the user picked", pdf_dest)
head = open(pdf_dest, "rb").read(5) if os.path.exists(pdf_dest) else b""
ck(head == b"%PDF-", "and it is a PDF, not another format under a .pdf name", repr(head))
size = os.path.getsize(pdf_dest) if os.path.exists(pdf_dest) else 0
ck(size > 2000, "with a page's worth of content in it", "%d bytes" % size)
if shutil.which("pdftotext") and size:
    txt = subprocess.run(["pdftotext", pdf_dest, "-"], capture_output=True, text=True).stdout
    ck("docker ps" in txt, "the text inside the PDF is the runbook's own step", txt[:80].replace("\n", " "))
    ck("/srv/shop/app.py" in txt, "including the edited path")
else:
    print("  pdftotext is not on this box, so the PDF's inner text was not read back")

# b2) the composite heading: number first, path in one piece, on a right-to-left page
_iso = pdfdoc.document(md, pdfdoc.setup_from_frontmatter({"dir": "rtl"}))
_blocks = []
_b = _iso.begin()
while _b.isValid():
    _blocks.append(_b.text())
    _b = _b.next()
_head = [t for t in _blocks if "/srv/shop/app.py" in t and t.lstrip().startswith("2.")]
ck(bool(_head), "the step heading is one line and starts with its number", (_head[0][:60] if _head else ""))
_h = _head[0] if _head else ""
ck(_h.count("/srv/shop/app.py") == 2,
   "the path appears once in each half, not split", str(_h.count("/srv/shop/app.py")))
ck("\u2066Edit file" in _h and "\u2066تعديل ملف" in _h,
   "each half of the heading is its own island, so the number cannot drift", repr(_h[:40]))
_para = [t for t in _blocks if "نراجع" in t or "خطوات" in t]
ck(not _para or all("\u2066" not in t for t in _blocks if t.startswith("2.")),
   "the heading itself is not run-by-run isolated (that pulled the number out of place)")

# b2b) a path inside a paragraph is one island, so its first slash cannot join the Arabic word
_pdir = [t for t in _blocks if "المجلد" in t]
ck(bool(_pdir), "the directory line is in the document", str(_pdir)[:70])
ck(_pdir and "\u2066/srv/shop\u2069" in _pdir[0],
   "and its path is isolated as one run", repr(_pdir[0][:50]) if _pdir else "")

# b2c) the English half of a bilingual line keeps its word order (row 414)
_bul = [t for t in _blocks if "line changed" in t]
ck(bool(_bul), "the point line is in the document", str(_bul)[:80])
ck(_bul and "one line changed" in _bul[0].replace("\u2066", "").replace("\u2069", "")
   and "changed line one" not in _bul[0],
   "its English half keeps its word order ('one line changed', not 'changed line one')",
   repr(_bul[0][:60]) if _bul else "")
_ln = [t for t in _blocks if "Lines" in t and "أسطر" in t]
ck(bool(_ln), "the lines/stat line is in the document")
ck(_ln and "+2 / -1" in _ln[0].replace("\u2066", "").replace("\u2069", ""),
   "and its +2 / -1 is not split as if it were the pair separator",
   repr(_ln[0])[:70] if _ln else "")

# b3) a diff line keeps its marker on the left: the page is RTL, the code is not
_doc = pdfdoc.document(md, pdfdoc.setup_from_frontmatter({"dir": "rtl"}))
_dirs = {}
_b = _doc.begin()
while _b.isValid():
    if _b.text().strip() in ("-print(1)", "+print(2)", "--- a/app.py", "+++ b/app.py"):
        _dirs[_b.text().strip()] = _b.charFormat().layoutDirection()
    _b = _b.next()
ck(len(_dirs) >= 3, "the diff's own lines are in the document", str(sorted(_dirs)))
ck(_dirs and all(d == Qt.LeftToRight for d in _dirs.values()),
   "and every diff line is drawn left-to-right, so the marker stays on the left", str(_dirs))

# c) a name with no extension takes the format chosen in the dialog
bare = os.path.join(out, "bare")
answers.append((bare, "PDF (*.pdf)"))
panel.export_selected()
pump()
ck(os.path.exists(bare + ".pdf"), "a name typed without an extension becomes a .pdf when PDF was chosen",
   str([f for f in os.listdir(out) if f.startswith("bare")]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
