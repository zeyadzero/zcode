#!/usr/bin/env python3
"""The file panel's PDF preview: two pages, a counter, prev/next and a zoom (row 205).

0.9.320 had no PDF preview at all, while the guide described one. The viewer
renders with pdftoppm (poppler-utils) as a child process; when the tool is
missing the panel must say what is missing in one line - never a dead button
and never a silent nothing.

This test builds a two-page PDF by hand (no library), loads it in the panel and
checks the counter, both page images, the prev/next limits, that a zoom really
renders bigger, and the missing-tool message.

exit 0 = every check holds, 1 = one does not. SKIP (exit 0) when pdftoppm is
not installed on this machine, because then nothing can be measured.
"""
import os
import shutil
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="zt-pdf-")
os.environ["HOME"] = HOME
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk  # noqa: E402
import zterminal as ZT  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def pump(seconds=0.4):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


def make_pdf(path, pages=2):
    """A hand-built PDF: page 1 blue, page 2 red, 200x200 points each."""
    objs = []
    kids = " ".join("%d 0 R" % (3 + i) for i in range(pages))
    objs.append("<< /Type /Catalog /Pages 2 0 R >>")
    objs.append("<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, pages))
    for _ in range(pages):
        objs.append(None)                      # page objects, filled below
    for i in range(pages):
        objs[2 + i] = ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
                       "/Contents %d 0 R >>" % (3 + pages + i))
    for i in range(pages):
        colour = "0 0 1" if i == 0 else "1 0 0"
        body = "%s rg 20 20 160 160 re f" % colour
        objs.append("<< /Length %d >>\nstream\n%s\nendstream"
                    % (len(body), body))
    out = ["%PDF-1.4"]
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(sum(len(x) + 1 for x in out))
        out.append("%d 0 obj\n%s\nendobj" % (n, body))
    xref_at = sum(len(x) + 1 for x in out)
    out.append("xref\n0 %d" % (len(objs) + 1))
    out.append("0000000000 65535 f ")
    for off in offsets:
        out.append("%010d 00000 n " % off)
    out.append("trailer\n<< /Size %d /Root 1 0 R >>" % (len(objs) + 1))
    out.append("startxref\n%d\n%%%%EOF" % xref_at)
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path


if shutil.which("pdftoppm") is None or shutil.which("pdfinfo") is None:
    print("SKIP: poppler-utils (pdftoppm/pdfinfo) is not installed on this "
          "machine, so the PDF preview cannot be measured here")
    print("SKIP pdf_viewer_test")
    sys.exit(0)

app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(1.0)
app.win.show_all()
pump(1.0)
panel = app.filepanel

tmp = tempfile.mkdtemp(prefix="zt-pdfdoc-")
doc = make_pdf(os.path.join(tmp, "two-pages.pdf"), pages=2)

check(panel._pdf_count(doc) == 2,
      "pdfinfo reports two pages (%r)" % (panel._pdf_count(doc),))
ok = panel._pdf_load(doc)
pump(1.5)
check(ok, "the two-page PDF renders")
check("1 / 2" in panel.pdf_label.get_text(),
      "the counter says page 1 / 2 (%r)" % (panel.pdf_label.get_text(),))
pb0 = panel.pdf_imgs[0].get_pixbuf()
pb1 = panel.pdf_imgs[1].get_pixbuf()
check(pb0 is not None and pb1 is not None,
      "both page images hold a picture (%r, %r)" % (pb0 is not None, pb1 is not None))
check(not panel.pdf_prev.get_sensitive(), "previous is insensitive on the first page")
check(not panel.pdf_next.get_sensitive(),
      "next is insensitive on a two-page document (there is no page 3 to show)")

before_w = pb0.get_width() if pb0 is not None else 0
panel._pdf_zoom_by(1)
pump(1.5)
after = panel.pdf_imgs[0].get_pixbuf()
after_w = after.get_width() if after is not None else 0
check(after_w > before_w,
      "zoom in renders a wider page (%d -> %d px)" % (before_w, after_w))

# a four-page document: next really moves the window of two pages
doc4 = make_pdf(os.path.join(tmp, "four-pages.pdf"), pages=4)
panel._pdf_load(doc4)
pump(1.5)
check("1 / 4" in panel.pdf_label.get_text(),
      "a four-page document starts at page 1 / 4 (%r)" % (panel.pdf_label.get_text(),))
check(panel.pdf_next.get_sensitive(), "next is sensitive while more pages follow")
panel._pdf_step(2)
pump(1.5)
check("3 / 4" in panel.pdf_label.get_text(),
      "next moves to page 3 / 4 (%r)" % (panel.pdf_label.get_text(),))
panel._pdf_step(-2)
pump(1.5)
check("1 / 4" in panel.pdf_label.get_text(),
      "previous comes back to 1 / 4 (%r)" % (panel.pdf_label.get_text(),))

# no poppler-utils: one clear line, not a dead button
real_which = shutil.which
shutil.which = lambda name: None if name in ("pdftoppm", "pdfinfo") else real_which(name)
real_selected = panel.selected
panel.selected = lambda: (doc, False)
try:
    panel._pdf_load(doc)
    panel._preview_sel(None)
    pump(0.4)
    text = panel.preview.get_buffer().get_text(
        panel.preview.get_buffer().get_start_iter(),
        panel.preview.get_buffer().get_end_iter(), True)
finally:
    shutil.which = real_which
    panel.selected = real_selected
check("poppler-utils" in text and "pdftoppm" in text,
      "without the tool the panel says what is missing (%r)" % (text[:80],))

shutil.rmtree(tmp, ignore_errors=True)
print("pdf_viewer: 13 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
