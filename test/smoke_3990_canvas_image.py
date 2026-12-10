"""Row 38 slice 5: a picture on the board, copied into the vault.

The file is copied under <vault>/assets/ so the board is not tied to where the
picture lived; a file that is not a picture is refused and nothing is added; the
picture comes back on a fresh board; and it is really painted (ink check)."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3990_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QImage, QColor
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultcanvas import NotesCanvasPage, NoteCanvasScene
from zcode.mdvault import Vault

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3990_")
Vault(root).write("a.md", "# A\n")
# a real picture to place, and a text file wearing a .png name
src = os.path.join(tempfile.mkdtemp(), "shot.png")
img = QImage(60, 40, QImage.Format_RGB32); img.fill(QColor("#c03a2b")); img.save(src)
fake = os.path.join(tempfile.mkdtemp(), "fake.png")
open(fake, "w").write("this is not a picture\n")

p = NotesCanvasPage(); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.2)
p.open_vault(root); app.processEvents(); time.sleep(0.2)
sc = p.scene
chk("no pictures to start", len(sc.images) == 0, len(sc.images))

p.image_ask = lambda: src
p.img_b.click()
app.processEvents(); time.sleep(0.2)
chk("one picture on the board", len(sc.images) == 1, list(sc.images))
rel = (list(sc.images) or ["assets/none.png"])[0]   # a red run reports failures instead of crashing
chk("it was copied into the vault", rel.startswith("assets/") and os.path.isfile(os.path.join(root, rel)), rel)
chk("with the original bytes", open(os.path.join(root, rel), "rb").read() == open(src, "rb").read())
chk("the strip says image", "image" in p.info.text() or "صورة" in p.info.text(), p.info.text())

card = sc.images.get(rel)
# the view scrolls when the board grows, so "the middle" is not a stable point:
# the honest claim is that the picture lands inside what the view shows
vis = p.view.mapToScene(p.view.viewport().rect()).boundingRect()
chk("it lands inside the visible part of the board",
    card is not None and vis.contains(card.pos()) and vis.contains(card.pos() + QPointF(card.pixmap().width(), card.pixmap().height())),
    (round(card.pos().x(), 1), round(card.pos().y(), 1), round(vis.x(), 1), round(vis.y(), 1),
     round(vis.width(), 1), round(vis.height(), 1)))
chk("and it is movable", card is not None and bool(card.flags() & card.ItemIsMovable))

# --- the picture is really painted
pix = card.pixmap() if card is not None else QImage(0,0,QImage.Format_RGB32)
chk("the card carries the picture's size", (pix.width(), pix.height()) == (60, 40), (pix.width(), pix.height()))
grab = p.view.viewport().grab().toImage()
want = QColor("#c03a2b"); ink = 0
for y in range(grab.height()):
    for x in range(grab.width()):
        c = grab.pixelColor(x, y)
        if abs(c.red() - want.red()) < 20 and abs(c.green() - want.green()) < 20 and abs(c.blue() - want.blue()) < 20:
            ink += 1
chk("the picture is painted on the board", ink > 500, ink)

# --- a file that is not a picture adds nothing
before = len(sc.images)
p.image_ask = lambda: fake
p.img_b.click(); app.processEvents(); time.sleep(0.15)
chk("a fake png adds nothing", len(sc.images) == before, len(sc.images))
chk("and says so", "not an image" in p.info.text() or "مش صورة" in p.info.text(), p.info.text())
chk("no assets file was copied for it", len(os.listdir(os.path.join(root, "assets"))) == 1,
    os.listdir(os.path.join(root, "assets")))

# --- it survives a reload, in the same place
fresh = NoteCanvasScene(); fresh.load(root)
chk("a fresh board has the picture", len(fresh.images) == 1, len(fresh.images))
fcard = fresh.images.get(list(fresh.images)[0]) if fresh.images else None
chk("in the same place", fcard is not None and card is not None
    and abs(fcard.pos().x() - card.pos().x()) < 2 and abs(fcard.pos().y() - card.pos().y()) < 2,
    None if (fcard is None or card is None) else (round(fcard.pos().x(), 1), round(card.pos().x(), 1)))

# --- a second picture with the same name does not overwrite the first
p.image_ask = lambda: src
p.img_b.click(); app.processEvents(); time.sleep(0.2)
chk("two pictures now", len(sc.images) == 2, list(sc.images))
chk("the second got its own file", any(r.endswith("shot-2.png") for r in sc.images), list(sc.images))

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
