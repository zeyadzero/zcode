"""Row 38 slice 3: a double-click on empty board space makes a note there.

The note is a real file in the vault, its card sits where the click was, a name
that is already taken does not overwrite the note that has it, and a double
click on a card makes nothing."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3988_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultcanvas import NotesCanvasPage, NoteCanvasScene, BOX_W, BOX_H
from zcode.mdvault import Vault

def body(root, rel):
    """A missing note reads as empty, so a red run reports failures instead of crashing."""
    try:
        return Vault(root).read(rel) or ""
    except Exception:
        return ""

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3988_")
v = Vault(root)
for name in ("a", "b"):
    v.write(name + ".md", "# %s\n" % name.upper())

p = NotesCanvasPage(); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.2)
p.open_vault(root); app.processEvents(); time.sleep(0.2)
p.name_ask = lambda: "خطة الأسبوع"
sc = p.scene
chk("two notes to start", len(sc.boxes) == 2, len(sc.boxes))

empty = p.view.mapFromScene(QPointF(600, 400))
QTest.mouseDClick(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, empty)
app.processEvents(); time.sleep(0.2)

notes = sorted(Vault(root).notes())
chk("the note file exists", "خطة-الأسبوع.md" in notes, notes)
chk("its first line is its title", body(root, "خطة-الأسبوع.md").startswith("# خطة-الأسبوع"))
chk("a card appeared", len(sc.boxes) == 3, len(sc.boxes))
chk("the strip says new note", ("new note" in p.info.text()) or ("نوتة جديدة" in p.info.text()), p.info.text())
shown = p.info.text()
chk("one language only in the strip (T() trap)",
    ("new note" in shown) != ("نوتة جديدة" in shown), shown)
chk("and the note's own name survives", "خطة-الأسبوع" in shown, shown)

box = sc.boxes.get("خطة-الأسبوع.md")
want = QPointF(600, 400)   # the point aimed at; the view rounds through ints
chk("the card sits where the click was", box is not None and abs(box.pos().x() - want.x()) < 2 and abs(box.pos().y() - want.y()) < 2,
    None if box is None else (round(box.pos().x(), 1), round(box.pos().y(), 1), round(want.x(), 1), round(want.y(), 1)))

fresh = NoteCanvasScene(); n2, e2, u2 = fresh.load(root)
chk("a fresh board sees three notes", n2 == 3, n2)
fb = fresh.boxes.get("خطة-الأسبوع.md")
chk("and the card keeps its place", fb is not None and abs(fb.pos().x() - want.x()) < 2,
    None if fb is None else round(fb.pos().x(), 1))

# --- a double click on a card makes nothing
before = len(sc.boxes)
centre_a = p.view.mapFromScene(sc.boxes["a.md"].scenePos() + QPointF(BOX_W / 2, BOX_H / 2))
QTest.mouseDClick(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, centre_a)
app.processEvents(); time.sleep(0.15)
chk("double-click on a card creates nothing", len(sc.boxes) == before, len(sc.boxes))
chk("and writes no file", len(list(Vault(root).notes())) == 3, list(Vault(root).notes()))

# --- a name that is taken gets -2, and the note that had it is untouched
p.name_ask = lambda: "a"
QTest.mouseDClick(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, p.view.mapFromScene(QPointF(200, 500)))
app.processEvents(); time.sleep(0.2)
notes2 = sorted(Vault(root).notes())
chk("no note was overwritten", (body(root, "a.md") or "").startswith("# A"), body(root, "a.md"))
chk("the new one took -2", "a-2.md" in notes2, notes2)
chk("four notes on the board", len(sc.boxes) == 4, len(sc.boxes))

# --- an empty name makes nothing
p.name_ask = lambda: ""
cnt = len(sc.boxes)
QTest.mouseDClick(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, p.view.mapFromScene(QPointF(300, 520)))
app.processEvents(); time.sleep(0.15)
chk("an empty name creates nothing", len(sc.boxes) == cnt, len(sc.boxes))

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
