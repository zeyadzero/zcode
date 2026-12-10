"""Row 38 slice 6: the first page of a PDF on the board.

The PDF is copied into the vault and its first page is rendered by poppler - the
same renderer the PDF import already needs. With no renderer the board says so
and adds nothing: an empty card would claim a page it never drew."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3991_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultcanvas import NotesCanvasPage, NoteCanvasScene
from zcode.mdvault import Vault
from zcode import pdfdoc

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3991_")
Vault(root).write("a.md", "# A\n")
pdf = os.path.join(tempfile.mkdtemp(), "report.pdf")
pdfdoc.export_pdf("# صفحة تجربة\n\nسطر في الصفحة الأولى.\n", pdf)
chk("the test PDF was made", os.path.isfile(pdf) and os.path.getsize(pdf) > 500, os.path.getsize(pdf) if os.path.isfile(pdf) else "missing")

p = NotesCanvasPage(); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.2)
p.open_vault(root); app.processEvents(); time.sleep(0.2)
sc = p.scene
chk("no pictures to start", len(sc.images) == 0, len(sc.images))

p.pdf_ask = lambda: pdf
p.pdf_b.click(); app.processEvents(); time.sleep(0.6)
chk("one card on the board", len(sc.images) == 1, list(sc.images))
rel = (list(sc.images) or [""])[0]
chk("the card is the rendered page", rel.endswith(".png") and "-page1" in rel, rel)
chk("the PDF itself was copied into the vault",
    os.path.isfile(os.path.join(root, "assets", "report.pdf")), os.listdir(os.path.join(root, "assets")))
card = sc.images.get(rel)
chk("the card knows which PDF it came from", card is not None and getattr(card, "pdf_rel", "") == "assets/report.pdf",
    None if card is None else getattr(card, "pdf_rel", ""))
chk("the page is bigger than a thumbnail", card is not None and card.pixmap().width() > 400,
    None if card is None else card.pixmap().width())
chk("the strip says pdf", "pdf" in p.info.text().lower(), p.info.text())

grab = p.view.viewport().grab().toImage()
ink = 0
for y in range(grab.height()):
    for x in range(grab.width()):
        c = grab.pixelColor(x, y)
        if c.red() > 150 and c.green() > 150 and c.blue() > 150:
            ink += 1
chk("the page is painted (light page on the dark board)", ink > 5000, ink)

fresh = NoteCanvasScene(); fresh.load(root)
chk("a fresh board has the page", len(fresh.images) == 1, len(fresh.images))

# --- no renderer: nothing is added and the strip says why
p.pdf_ask = lambda: pdf
old_path = os.environ.get("PATH", "")
os.environ["PATH"] = "/nonexistent"
try:
    before = len(sc.images)
    p.pdf_b.click(); app.processEvents(); time.sleep(0.3)
    chk("no renderer adds nothing", len(sc.images) == before, len(sc.images))
    chk("and says there is no renderer", "no PDF renderer" in p.info.text() or "عارض" in p.info.text(), p.info.text())
finally:
    os.environ["PATH"] = old_path

# --- a text file named .pdf is refused
bad = os.path.join(tempfile.mkdtemp(), "bad.pdf"); open(bad, "w").write("not a pdf\n")
before2 = len(sc.images)
p.pdf_ask = lambda: bad
p.pdf_b.click(); app.processEvents(); time.sleep(0.3)
chk("a fake pdf adds nothing", len(sc.images) == before2, len(sc.images))
chk("and says it could not read it", "could not read" in p.info.text() or "مش مقروء" in p.info.text(), p.info.text())
leftovers = [f for f in os.listdir(os.path.join(root, "assets")) if "bad" in f]
chk("and left no file behind in the vault", leftovers == [], leftovers)

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
