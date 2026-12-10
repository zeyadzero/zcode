"""Row 38 slice 2: right-drag from one card to another writes a real [[link]].

The link goes into the note file, not into the board, so the vault sees it too.
Checks run through real mouse events on the view, and the frame's numbers are
read back from the files and from the scene, not from the strip's own words."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3987_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultcanvas import NotesCanvasPage, BOX_W, BOX_H, links_in
from zcode.mdvault import Vault

fails = []
NCHK = [0]
def chk(name, cond, got=""):
    NCHK[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3987_")
v = Vault(root)
for name in ("a", "b", "c"):
    v.write(name + ".md", "# %s\n\nbody of %s\n" % (name.upper(), name))

p = NotesCanvasPage(); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.2)
p.open_vault(root); app.processEvents(); time.sleep(0.2)

sc = p.scene
chk("three notes, no links to start", len(sc.boxes) == 3 and len(sc.edges) == 0, (len(sc.boxes), len(sc.edges)))
chk("nothing unresolved to start", sc.unresolved == 0, sc.unresolved)

def centre(rel):
    b = sc.boxes[rel]
    return p.view.mapFromScene(b.scenePos() + QPointF(BOX_W / 2.0, BOX_H / 2.0))

pos_a, pos_b, pos_c = centre("a.md"), centre("b.md"), centre("c.md")
pos_before = sc.boxes["a.md"].pos()

# --- right-drag a -> b
QTest.mousePress(p.view.viewport(), Qt.RightButton, Qt.NoModifier, pos_a)
app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.RightButton, Qt.NoModifier, pos_b)
app.processEvents(); time.sleep(0.1)

text_a = Vault(root).read("a.md")
chk("a.md now carries [[b]]", "b" in links_in(text_a) and "[[b]]" in text_a, links_in(text_a))
chk("one edge on the board", len(sc.edges) == 1, len(sc.edges))
chk("still three notes", len(sc.boxes) == 3, len(sc.boxes))
chk("the card did not jump", sc.boxes["a.md"].pos() == pos_before,
    (sc.boxes["a.md"].pos().x(), sc.boxes["a.md"].pos().y(), pos_before.x(), pos_before.y()))
chk("the strip says linked", "linked" in p.info.text(), p.info.text())

# --- the link is in the vault, not only on screen: a fresh board reads it back
from zcode.vaultcanvas import NoteCanvasScene
fresh = NoteCanvasScene(); n2, e2, u2 = fresh.load(root)
chk("a fresh board finds the link", (n2, e2, u2) == (3, 1, 0), (n2, e2, u2))

# --- dragging the same pair again does not write a second line
QTest.mousePress(p.view.viewport(), Qt.RightButton, Qt.NoModifier, centre("a.md"))
app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.RightButton, Qt.NoModifier, centre("b.md"))
app.processEvents(); time.sleep(0.1)
text_a2 = Vault(root).read("a.md")
chk("no duplicate [[b]]", text_a2.count("[[b]]") == 1, text_a2.count("[[b]]"))
chk("still one edge", len(sc.edges) == 1, len(sc.edges))
chk("the strip says already linked", "already" in p.info.text(), p.info.text())

# --- a drop on empty space writes nothing
b_before = Vault(root).read("b.md")
QTest.mousePress(p.view.viewport(), Qt.RightButton, Qt.NoModifier, centre("b.md"))
app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.RightButton, Qt.NoModifier, p.view.mapFromScene(QPointF(-500, -500)))
app.processEvents(); time.sleep(0.1)
chk("b.md unchanged by an empty drop", Vault(root).read("b.md") == b_before)
chk("still one edge after the empty drop", len(sc.edges) == 1, len(sc.edges))
chk("the strip says empty space", "empty" in p.info.text(), p.info.text())

# --- and a link between two other notes works the same way
QTest.mousePress(p.view.viewport(), Qt.RightButton, Qt.NoModifier, centre("c.md"))
app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.RightButton, Qt.NoModifier, centre("a.md"))
app.processEvents(); time.sleep(0.1)
chk("c -> a written", "a" in links_in(Vault(root).read("c.md")) and "[[a]]" in Vault(root).read("c.md"), links_in(Vault(root).read("c.md")))
chk("two edges now", len(sc.edges) == 2, len(sc.edges))

print("\n%d checks, %d failed" % (NCHK[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
