#!/usr/bin/env python3
"""A PDF and a sound file inside a note: drawn, or said to be missing.

Row 39 / Obsidian's embeds. Measured on the HTML the preview gets and on the file the
renderer writes: a PDF becomes a picture of its first page and the picture exists on
disk, the same PDF twice renders once (cache), a PDF that is not there is a visible
box, and a sound file becomes a link to the system player. The "missing" branch is
proven able to fire by pointing an embed at a file that does not exist.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import notepreview

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


TINY_PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R>>endobj
4 0 obj<</Length 44>>stream
1 0 0 RG 10 10 m 190 190 l S
endstream
endobj
trailer<</Root 1 0 R>>
"""


class V:
    """The smallest thing render() needs: a folder, its notes, and path_of()."""

    def __init__(self, root):
        self.root = root

    def path_of(self, rel):
        return os.path.join(self.root, rel)

    def notes(self):
        return []

    def read(self, rel):
        with open(self.path_of(rel), encoding="utf-8") as fh:
            return fh.read()


root = tempfile.mkdtemp(prefix="embeds-")
with open(os.path.join(root, "paper.pdf"), "wb") as fh:
    fh.write(TINY_PDF)
with open(os.path.join(root, "voice.mp3"), "wb") as fh:
    fh.write(b"\xff\xfb\x90\x00" + b"\x00" * 200)
v = V(root)

ck(shutil.which("pdftoppm") is not None, "a PDF renderer is on this machine")

png, why = notepreview.pdf_first_page(os.path.join(root, "paper.pdf"))
ck(png is not None and os.path.isfile(png), "the first page renders to a real file: %r %r" % (png, why))
ck(os.path.getsize(png) > 200 if png else False, "and the picture has ink in it, not zero bytes")
png2, _ = notepreview.pdf_first_page(os.path.join(root, "paper.pdf"))
ck(png2 == png, "the second ask returns the same cached picture instead of rendering again")

html_pdf = notepreview._embed(v, "paper.pdf", set(), 0)
ck('class="embed"' in html_pdf and "<img" in html_pdf, "the PDF embed draws a picture: %r" % (html_pdf[:80],))
ck("missing" not in html_pdf, "and it is not the missing box")

html_gone = notepreview._embed(v, "nope.pdf", set(), 0)
ck("missing" in html_gone, "a PDF that is not there is a visible box: %r" % (html_gone[:80],))

html_audio = notepreview._embed(v, "voice.mp3", set(), 0)
ck("file://" in html_audio and "voice.mp3" in html_audio, "a sound file becomes a link to play it")
ck("missing" not in html_audio, "an existing sound file is not the missing box")

html_noaudio = notepreview._embed(v, "gone.wav", set(), 0)
ck("missing" in html_noaudio, "a sound file that is not there is a visible box")

# an image still works exactly as before
with open(os.path.join(root, "pic.png"), "wb") as fh:
    fh.write(b"\x89PNG\r\n\x1a\n")
ck("<img" in notepreview._embed(v, "pic.png", set(), 0), "an image embed is still an image")

# and a note embed still follows into the note
with open(os.path.join(root, "other.md"), "w", encoding="utf-8") as fh:
    fh.write("# أخرى\n\nنص\n")
got = notepreview._embed(v, "other.md", set(), 0)
ck("embedtitle" in got and "أخرى" in got, "a note embed still shows the note's text")

if fails:
    print("smoke_4014_embeds: %d checks, %d failed" % (checks, len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("smoke_4014_embeds: %d checks, all green" % checks)
