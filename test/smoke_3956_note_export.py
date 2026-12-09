"""Row 208 / row 39: a note exports as Markdown, HTML and PDF.

The panel's export used to write the editor text and nothing else, so the only
formats were .md and .txt. The gap line on rows 208 and 39 named PDF and HTML.
This drives the real VaultPage: open a note, export it three ways, and check the
bytes on disk.
"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

from zcode.vaultui import VaultPage  # noqa: E402

fails = []
checks = 0


def ck(name, ok, detail=""):
    global checks
    checks += 1
    print(("ok   " if ok else "FAIL ") + name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


v = tempfile.mkdtemp(prefix="vault-export-")
note = "# Release note\n\n- the key saves on Save\n- **bold** line\n"
open(os.path.join(v, "Release.md"), "w", encoding="utf-8").write(note)

page = VaultPage()
page.resize(1100, 700)
page.show()
for _ in range(4):
    app.processEvents()
page.set_root(v)
for _ in range(4):
    app.processEvents()
page.open_note("Release.md")
for _ in range(4):
    app.processEvents()
ck("the note is open", page.current == "Release.md", repr(page.current))

out = tempfile.mkdtemp(prefix="note-out-")
md = os.path.join(out, "note.md")
page.export_note_to(md)
ck("markdown written", os.path.exists(md) and os.path.getsize(md) > 0)

html = os.path.join(out, "note.html")
page.export_note_to(html)
body = open(html, encoding="utf-8").read() if os.path.exists(html) else ""
ck("html written", os.path.exists(html) and os.path.getsize(html) > 200, str(os.path.getsize(html) if os.path.exists(html) else -1))
ck("html is a document", body.lstrip().lower().startswith("<!doctype html>"), body[:60])
ck("html keeps the heading text", "Release note" in body)
ck("html has a charset", 'charset="utf-8"' in body)

pdf = os.path.join(out, "note.pdf")
page.export_note_to(pdf)
size = os.path.getsize(pdf) if os.path.exists(pdf) else 0
head = open(pdf, "rb").read(5) if size else b""
ck("pdf written", size > 1000, str(size))
ck("pdf has a %PDF header", head == b"%PDF-", repr(head))
raw = open(pdf, "rb").read() if size else b""
ck("pdf has a page object", raw.count(b"/Type /Page") >= 1, str(raw.count(b"/Type /Page")))

txt = os.path.join(out, "note.txt")
page.export_note_to(txt)
ck("text export still plain", open(txt, encoding="utf-8").read() == page.editor.toPlainText())

print("--- %d checks, %d failed" % (checks, len(fails)))
sys.exit(1 if fails else 0)
