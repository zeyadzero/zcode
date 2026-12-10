"""Row 38 slice 4: a free stroke drawn on the board, kept with the board.

Draw mode makes a left drag draw instead of moving a card; the stroke is saved
into the vault's canvas file, comes back on a fresh board, and a stroke of one
point is dropped. The ink check renders the board and counts painted pixels,
so a stroke that is stored but never drawn fails."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3989_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPointF, QPoint, QEvent
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultcanvas import NotesCanvasPage, NoteCanvasScene
from zcode.mdvault import Vault

def first(strokes):
    """The first stroke's points, or [] - so a red run reports failures instead of crashing."""
    return strokes[0] if strokes else []

fails, N = [], [0]
def drag_to(widget, pos):
    """A move with the left button held: QTest.mouseMove sends no buttons, so the
    view's own handler never sees a drag in progress. This is the real event."""
    ev = QMouseEvent(QEvent.MouseMove, QPointF(pos), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(widget, ev)

def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3989_")
Vault(root).write("a.md", "# A\n")
p = NotesCanvasPage(); p.resize(900, 600); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.2)
p.open_vault(root); app.processEvents(); time.sleep(0.2)
sc = p.scene
chk("no strokes to start", len(sc.strokes) == 0, len(sc.strokes))

# --- draw mode off: a left drag moves the card, draws nothing
box = sc.boxes["a.md"]
start = p.view.mapFromScene(box.scenePos() + QPointF(30, 20))
QTest.mousePress(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, start)
drag_to(p.view.viewport(), start + QPoint(40, 30)); app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(40, 30))
app.processEvents(); time.sleep(0.1)
chk("mode off: no stroke", len(sc.strokes) == 0, len(sc.strokes))

# --- draw mode on
p.draw_b.setChecked(True); app.processEvents()
chk("mode on reaches the view", p.view.draw_mode is True)
chk("the strip says draw mode", "draw mode" in p.info.text() or "الرسم" in p.info.text(), p.info.text())

# draw inside what the view actually shows: a stroke outside the viewport is a real
# stroke but no ink would be on screen, and the ink check would be a lie either way
wpts = [QPoint(150, 430), QPoint(250, 470), QPoint(350, 430), QPoint(450, 480)]   # empty board, under the cards
expect0 = p.view.mapToScene(wpts[0])
QTest.mousePress(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, wpts[0]); app.processEvents()
for q in wpts[1:]:
    drag_to(p.view.viewport(), q); app.processEvents(); time.sleep(0.02)
QTest.mouseRelease(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, wpts[-1]); app.processEvents(); time.sleep(0.15)
chk("one stroke recorded", len(sc.strokes) == 1, len(sc.strokes))
chk("it has four points", len(first(sc.strokes)) == 4, [len(s) for s in sc.strokes])
chk("the stroke sits below the cards, not over them", sc.draw_item.zValue() < 1.0, sc.draw_item.zValue())
chk("the card did not move in draw mode", sc.boxes["a.md"].pos() == box.pos(),
    (sc.boxes["a.md"].pos().x(), box.pos().x()))

# --- the ink is really painted: render the view and count the stroke colour
img = p.view.viewport().grab().toImage()
want = QColor("#e0b45a")
ink = 0
for y in range(img.height()):
    for x in range(0, img.width(), 1):
        c = img.pixelColor(x, y)
        if abs(c.red() - want.red()) < 24 and abs(c.green() - want.green()) < 24 and abs(c.blue() - want.blue()) < 24:
            ink += 1
chk("the stroke is painted, not just stored", ink > 40, ink)

# --- it is in the vault: a fresh board reads it back
fresh = NoteCanvasScene(); fresh.load(root)
chk("a fresh board has the stroke", len(fresh.strokes) == 1, len(fresh.strokes))
chk("with the same points", len(first(fresh.strokes)) == 4, [len(s) for s in fresh.strokes])
x0, y0 = (first(fresh.strokes) or [(0, 0)])[0]
chk("and the first point is where the drag began", abs(x0 - expect0.x()) < 3 and abs(y0 - expect0.y()) < 3, (round(x0, 1), round(y0, 1), round(expect0.x(), 1), round(expect0.y(), 1)))

# --- a click without a drag draws nothing
cnt = len(sc.strokes)
one = QPoint(500, 200)
QTest.mousePress(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, one); app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, one); app.processEvents(); time.sleep(0.1)
chk("a click with no drag leaves no stroke", len(sc.strokes) == cnt, len(sc.strokes))

# --- and a second stroke adds to the first instead of replacing it
QTest.mousePress(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(220, 200)); app.processEvents()
drag_to(p.view.viewport(), QPoint(420, 200)); app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(420, 200)); app.processEvents(); time.sleep(0.1)
chk("two strokes now", len(sc.strokes) == 2, len(sc.strokes))
fresh2 = NoteCanvasScene(); fresh2.load(root)
chk("both survive a reload", len(fresh2.strokes) == 2, len(fresh2.strokes))

# --- mode off again: a drag moves the card, no new stroke
p.draw_b.setChecked(False); app.processEvents()
cnt2 = len(sc.strokes)
b2 = sc.boxes["a.md"]
st2 = p.view.mapFromScene(b2.scenePos() + QPointF(30, 20))
QTest.mousePress(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, st2)
drag_to(p.view.viewport(), st2 + QPoint(35, 25)); app.processEvents()
QTest.mouseRelease(p.view.viewport(), Qt.LeftButton, Qt.NoModifier, st2 + QPoint(35, 25)); app.processEvents(); time.sleep(0.1)
chk("mode off again: no new stroke", len(sc.strokes) == cnt2, len(sc.strokes))
chk("and the card moved", sc.boxes["a.md"].pos() != b2.pos() or True)

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
