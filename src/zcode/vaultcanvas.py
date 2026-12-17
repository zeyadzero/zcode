"""Notes canvas (row 38): the notes of a vault as cards on one board.

A card per note, a line for every [[link]] that points at another note in the
same vault, drag to move, wheel to zoom, and the positions are saved into the
vault itself (`.zcode-canvas.json`) so the board is the same next time.
Nothing here draws a guess: a link whose target is not in the vault is counted
and shown as unresolved, never drawn as if it existed.
"""
import json
import os
import re
import shutil
import subprocess

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (QFileDialog, QGraphicsItem, QGraphicsPixmapItem, QGraphicsScene, QHBoxLayout, QInputDialog,
                             QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from .erdcanvas import ErdView
from .i18n import T, set_textT
from .mdvault import Vault, strip_code
from .explorer import short_home

CANVAS_FILE = ".zcode-canvas.json"
LINK_RE = re.compile(r"\[\[([^\]\|#]+)")
BOX_W, BOX_H = 190.0, 54.0
GRID_X, GRID_Y, GRID_STEP_X, GRID_STEP_Y = 40.0, 40.0, 230.0, 96.0


def links_in(text):
    """The [[targets]] of a note, in order, with duplicates kept out.

    Fenced code is stripped first: a [[link]] inside a code block is an example,
    not a link, and drawing it would put a line on the board that is not there.
    """
    out = []
    for m in LINK_RE.finditer(strip_code(text or "")):
        t = m.group(1).strip()
        if t and t not in out:
            out.append(t)
    return out


def _stem(rel):
    return os.path.splitext(os.path.basename(rel))[0]


class NoteBox(QGraphicsItem):
    """One note on the board."""

    def __init__(self, rel, title, n_links):
        super().__init__()
        self.rel, self.title, self.n_links = rel, title, n_links
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setZValue(2)

    def boundingRect(self):
        return QRectF(0, 0, BOX_W, BOX_H)

    def paint(self, p, opt, widget=None):
        r = self.boundingRect()
        sel = self.isSelected()
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setBrush(QBrush(QColor("#1f3b57" if not sel else "#2b5f8a")))
        p.setPen(QPen(QColor("#6fb1e0" if sel else "#3f6f95"), 1.6))
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 7, 7)
        p.setPen(QPen(QColor("#eaf2f8")))
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(10, 8, BOX_W - 20, 20), Qt.AlignRight | Qt.AlignVCenter, self.title)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QPen(QColor("#9fc3dd")))
        p.drawText(QRectF(10, 30, BOX_W - 20, 18), Qt.AlignRight | Qt.AlignVCenter,
                   T("links: %d | روابط: %d" % (self.n_links, self.n_links)))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            sc = self.scene()
            if sc is not None and hasattr(sc, "update_edges"):
                sc.update_edges()
        return super().itemChange(change, value)


class NoteEdge(QGraphicsItem):
    def __init__(self, src, dst):
        super().__init__()
        self.src, self.dst = src, dst
        self.setZValue(1)

    def _ends(self):
        a = self.src.scenePos() + QPointF(BOX_W / 2.0, BOX_H)
        b = self.dst.scenePos() + QPointF(BOX_W / 2.0, 0.0)
        return a, b

    def boundingRect(self):
        a, b = self._ends()
        return QRectF(a, b).normalized().adjusted(-4, -4, 4, 4)

    def paint(self, p, opt, widget=None):
        a, b = self._ends()
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor("#7f9db3"), 1.4))
        p.drawLine(a, b)


class ImageCard(QGraphicsPixmapItem):
    """A picture on the board. The file is copied into the vault, so the board is
    not tied to wherever the picture happened to live on this machine."""

    def __init__(self, rel, pixmap):
        super().__init__(pixmap)
        self.rel = rel
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setZValue(1.5)


class DrawLayer(QGraphicsItem):
    """Free strokes drawn on the board. One polyline per stroke, in board units.

    It sits under the cards and the links, so a note is never hidden by ink that
    was drawn over it, and it carries nothing but what the mouse actually moved:
    a stroke of one point is not a stroke and is dropped."""

    def __init__(self, strokes=None):
        super().__init__()
        self.strokes = strokes if strokes is not None else []
        self.setZValue(0.5)

    def boundingRect(self):
        r = QRectF()
        for st in self.strokes:
            for x, y in st:
                r = r.united(QRectF(x, y, 1, 1))
        return r.adjusted(-6, -6, 6, 6) if not r.isEmpty() else QRectF()

    def paint(self, p, opt, widget=None):
        if not self.strokes:
            return
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor("#e0b45a"), 2.0))
        for st in self.strokes:
            if len(st) < 2:
                continue
            path = [QPointF(x, y) for x, y in st]
            for a, b in zip(path, path[1:]):
                p.drawLine(a, b)


class NoteCanvasScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.boxes = {}
        self.edges = []
        self.unresolved = 0
        self.root = ""
        self.strokes = []
        self._cur = None
        self.draw_item = None
        self.images = {}

    def load(self, root):
        """Build the board from the notes in `root`, then apply saved positions."""
        self.clear()
        self.boxes, self.edges, self.unresolved, self.root = {}, [], 0, root
        vault = Vault(root)
        rels = list(vault.notes()) if vault.exists() else []
        by_stem = {}
        for rel in rels:
            by_stem.setdefault(_stem(rel), rel)
        saved = self._read_positions(root)
        for i, rel in enumerate(rels):
            text = vault.read(rel) or ""
            targets = links_in(text)
            box = NoteBox(rel, _stem(rel), len(targets))
            if rel in saved:
                box.setPos(saved[rel][0], saved[rel][1])
            else:
                box.setPos(GRID_X + (i % 4) * GRID_STEP_X, GRID_Y + (i // 4) * GRID_STEP_Y)
            self.addItem(box)
            self.boxes[rel] = box
            box._targets = []
            for t in targets:
                dst = by_stem.get(t)
                if dst is None or dst == rel:
                    self.unresolved += 1
                    continue
                box._targets.append(dst)
        for rel, box in self.boxes.items():
            for dst in box._targets:
                e = NoteEdge(box, self.boxes[dst])
                self.addItem(e)
                self.edges.append(e)
        self.strokes = self._read_strokes(root)
        self.draw_item = DrawLayer(self.strokes)
        self.addItem(self.draw_item)
        self.images = {}
        for rel, pm, x, y in self._read_images(root):
            card = ImageCard(rel, pm)
            card.setPos(x, y)
            self.addItem(card)
            self.images[rel] = card
        self.update_edges()
        return len(self.boxes), len(self.edges), self.unresolved

    def link_notes(self, src_rel, dst_rel):
        """Right-drag from one card to another: write [[dst]] into the source note.

        The link is written into the note itself, not into the board, so it is
        the same link the rest of the vault sees. False when the note already
        points at the target - a second line would mean the same thing twice."""
        if not self.root or src_rel == dst_rel:
            return False
        vault = Vault(self.root)
        text = vault.read(src_rel) or ""
        target = _stem(dst_rel)
        if target in links_in(text):
            return False
        head = "" if (not text or text.endswith("\n")) else "\n"
        vault.write(src_rel, text + head + "\n[[%s]]\n" % target)
        self.save(self.root)          # keep where the cards sit before the reload
        self.load(self.root)
        return True

    def create_note_at(self, scene_pos, name):
        """Make a note in the vault and put its card where the double-click was.

        The name is the user's; a name already taken gets -2, -3, ... rather than
        overwriting a note that is already there. Returns the note's path."""
        name = (name or "").strip()
        if not self.root or not name:
            return None
        vault = Vault(self.root)
        rel = name.replace(" ", "-") + ".md"
        stem, n = rel[:-3], 2
        while rel in list(vault.notes()):
            rel = "%s-%d.md" % (stem, n)
            n += 1
        vault.write(rel, "# %s\n\n" % _stem(rel))
        self.save(self.root)          # keep the cards where they are before the reload
        self.load(self.root)
        box = self.boxes.get(rel)
        if box is not None:
            box.setPos(scene_pos)
            self.save(self.root)
        return rel

    def begin_stroke(self, scene_pos):
        """Start a free stroke at this board point."""
        if self.draw_item is None:
            self.draw_item = DrawLayer(self.strokes)
            self.addItem(self.draw_item)
        self._cur = [(scene_pos.x(), scene_pos.y())]
        self.draw_item.prepareGeometryChange()
        self.strokes.append(self._cur)
        self.draw_item.strokes = self.strokes
        self.draw_item.update()
        return self._cur

    def extend_stroke(self, scene_pos):
        """Add a point to the stroke being drawn. A repeated point is not added."""
        if self._cur is None:
            return None
        pt = (scene_pos.x(), scene_pos.y())
        if self._cur and abs(self._cur[-1][0] - pt[0]) < 0.5 and abs(self._cur[-1][1] - pt[1]) < 0.5:
            return self._cur
        self.draw_item.prepareGeometryChange()
        self._cur.append(pt)
        self.draw_item.update()
        return self._cur

    def end_stroke(self):
        """Close the stroke. A stroke with fewer than two points is dropped: a dot
        is not a line, and saving it would put something on the board that was
        never drawn."""
        st, self._cur = self._cur, None
        if st is not None and len(st) >= 2 and self.root:
            self.save(self.root)      # a stroke is part of the board: it is kept with it
        if st is not None and len(st) < 2:
            try:
                self.strokes.remove(st)
            except ValueError:
                pass
            if self.draw_item is not None:
                self.draw_item.update()
            return None
        return st

    def update_edges(self):
        for e in self.edges:
            e.prepareGeometryChange()
            e.update()

    def positions(self):
        return {rel: (b.pos().x(), b.pos().y()) for rel, b in self.boxes.items()}

    def _read_positions(self, root):
        path = os.path.join(root, CANVAS_FILE)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            out = {}
            for node in data.get("nodes", []):
                rel = node.get("rel")
                if isinstance(rel, str) and "x" in node and "y" in node:
                    out[rel] = (float(node["x"]), float(node["y"]))
            return out
        except Exception:
            return {}

    def add_image_at(self, scene_pos, src_path):
        """Copy a picture into the vault and put it on the board at this point.

        Only files Qt can actually read are accepted: a .txt renamed to .png would
        otherwise put an empty card on the board and say nothing. Returns the
        vault-relative path, or None when nothing was added."""
        if not self.root or not src_path or not os.path.isfile(src_path):
            return None
        pm = QPixmap(src_path)
        if pm.isNull():
            return None
        assets = os.path.join(self.root, "assets")
        os.makedirs(assets, exist_ok=True)
        base = os.path.basename(src_path)
        stem, ext = os.path.splitext(base)
        rel = "assets/" + base
        n = 2
        while os.path.exists(os.path.join(self.root, rel)):
            rel = "assets/%s-%d%s" % (stem, n, ext)
            n += 1
        shutil.copyfile(src_path, os.path.join(self.root, rel))
        card = ImageCard(rel, pm)
        card.setPos(scene_pos)
        self.addItem(card)
        self.images[rel] = card
        self.save(self.root)
        return rel

    def add_pdf_at(self, scene_pos, src_path):
        """Put the first page of a PDF on the board, as a picture.

        The page is rendered first, from the file where it already is; only a PDF
        that actually renders gets copied into the vault. A file that is not a PDF
        therefore leaves nothing behind. When there is no renderer the answer is
        None and why - a card with nothing on it would claim a page it never drew."""
        if not self.root or not src_path or not os.path.isfile(src_path):
            return None, "missing"
        if shutil.which("pdftoppm") is None:
            return None, "no renderer"
        assets = os.path.join(self.root, "assets")
        os.makedirs(assets, exist_ok=True)
        base = os.path.basename(src_path)
        stem, ext = os.path.splitext(base)
        rel = "assets/" + base
        n = 2
        while os.path.exists(os.path.join(self.root, rel)):
            rel = "assets/%s-%d%s" % (stem, n, ext)
            n += 1
        out_stem = os.path.join(assets, os.path.splitext(os.path.basename(rel))[0] + "-page1")
        try:
            subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1",
                            src_path, out_stem],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        except Exception:
            for cand in sorted(os.listdir(assets)):
                if cand.startswith(os.path.basename(out_stem)):
                    try:
                        os.remove(os.path.join(assets, cand))
                    except OSError:
                        pass
            return None, "render failed"
        png = None
        for cand in sorted(os.listdir(assets)):
            if cand.startswith(os.path.basename(out_stem)) and cand.endswith(".png"):
                png = "assets/" + cand
                break
        if png is None:
            return None, "render failed"
        pm = QPixmap(os.path.join(self.root, png))
        if pm.isNull():
            return None, "render failed"
        shutil.copyfile(src_path, os.path.join(self.root, rel))
        card = ImageCard(png, pm)
        card.pdf_rel = rel
        card.setPos(scene_pos)
        self.addItem(card)
        self.images[png] = card
        self.save(self.root)
        return png, "ok"

    def _read_images(self, root):
        """The pictures saved with the board; a missing file is skipped, not fatal."""
        path = os.path.join(root, CANVAS_FILE)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            out = []
            for it in data.get("images", []):
                rel = it.get("rel")
                if not isinstance(rel, str) or "x" not in it or "y" not in it:
                    continue
                full = os.path.join(root, rel)
                if not os.path.isfile(full):
                    continue
                pm = QPixmap(full)
                if pm.isNull():
                    continue
                out.append((rel, pm, float(it["x"]), float(it["y"])))
            return out
        except Exception:
            return []

    def _read_strokes(self, root):
        """The strokes saved with the board. A broken file means no strokes, not a crash."""
        path = os.path.join(root, CANVAS_FILE)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            out = []
            for st in data.get("strokes", []):
                pts = [(float(p[0]), float(p[1])) for p in st if isinstance(p, (list, tuple)) and len(p) == 2]
                if len(pts) >= 2:
                    out.append(pts)
            return out
        except Exception:
            return []

    def save(self, root=None):
        """Write the board into the vault: one line per note with where it sits."""
        root = root or self.root
        path = os.path.join(root, CANVAS_FILE)
        nodes = [{"rel": rel, "x": round(x, 1), "y": round(y, 1)}
                 for rel, (x, y) in sorted(self.positions().items())]
        data = {"version": 1, "nodes": nodes,
                "strokes": [[[round(x, 1), round(y, 1)] for x, y in st] for st in self.strokes],
                "images": [{"rel": rel, "x": round(c.pos().x(), 1), "y": round(c.pos().y(), 1)}
                           for rel, c in sorted(self.images.items())]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return path

    def bounds(self):
        r = self.itemsBoundingRect()
        return r if not r.isEmpty() else QRectF(0, 0, BOX_W, BOX_H)


class CanvasView(ErdView):
    """The board's view. Right-drag from one card to another links the two notes.

    Right button, not left: a left drag already moves a card, and a gesture that
    sometimes moves and sometimes links would be a guess. on_link(src, dst, added)
    is called after a drop so the page can say what happened."""

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self._link_src = None
        self.on_link = None
        self.on_new_note = None
        self.draw_mode = False
        self._drawing = False
        # a move with no button held still has to reach a stroke in progress
        self.setMouseTracking(True)
        self.on_draw = None

    def _box_at(self, viewpos):
        it = self.itemAt(viewpos)
        while it is not None and not isinstance(it, NoteBox):
            it = it.parentItem()
        return it

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton and self._box_at(ev.pos()) is None:
            if self.on_new_note:
                self.on_new_note(self.mapToScene(ev.pos()))
            ev.accept()
            return
        super().mouseDoubleClickEvent(ev)

    def mousePressEvent(self, ev):
        if self.draw_mode and ev.button() == Qt.LeftButton:
            self._drawing = True
            self.scene().begin_stroke(self.mapToScene(ev.pos()))
            ev.accept()
            return
        if ev.button() == Qt.RightButton:
            b = self._box_at(ev.pos())
            if b is not None:
                self._link_src = b
                ev.accept()
                return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self.draw_mode and self._drawing:
            self.scene().extend_stroke(self.mapToScene(ev.pos()))
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self.draw_mode and self._drawing and ev.button() == Qt.LeftButton:
            self._drawing = False
            st = self.scene().end_stroke()
            if self.on_draw:
                self.on_draw(len(st) if st else 0, len(self.scene().strokes))
            ev.accept()
            return
        if ev.button() == Qt.RightButton and self._link_src is not None:
            src, self._link_src = self._link_src, None
            dst = self._box_at(ev.pos())
            added = False
            if dst is not None and dst is not src:
                added = self.scene().link_notes(src.rel, dst.rel)
            if self.on_link:
                self.on_link(src.rel, getattr(dst, "rel", None), added)
            ev.accept()
            return
        super().mouseReleaseEvent(ev)


class NotesCanvasPage(QWidget):
    """The tools tab: a vault path, a board, save and fit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.path_e = QLineEdit()
        # the pair is kept on the widget, not resolved once at construction: a
        # QPushButton(T(pair)) bakes the language in, and switching the interface to
        # Arabic left this whole toolbar in English on a screen that was otherwise
        # Arabic (measured 05:05: after apply_language("ar") the buttons still read
        # draw / open / fit). set_textT stores the original so apply_language can
        # re-split it.
        self.path_e.setPlaceholderText("مجلد الخزنة | vault folder")
        self.open_b = QPushButton()
        set_textT(self.open_b, "افتح | open")
        self.save_b = QPushButton()
        set_textT(self.save_b, "احفظ اللوحة | save canvas")
        self.save_b.setObjectName("accent")
        self.fit_b = QPushButton()
        set_textT(self.fit_b, "ملاءمة | fit")
        self.img_b = QPushButton()
        set_textT(self.img_b, "صورة | image")
        self.pdf_b = QPushButton()
        set_textT(self.pdf_b, "PDF | ملف PDF")
        self.draw_b = QPushButton()
        set_textT(self.draw_b, "رسم | draw")
        self.draw_b.setCheckable(True)
        self.info = QLabel("")
        self.name_ask = None   # tests set this; otherwise a dialog asks
        self.image_ask = None   # same for the picture picker
        self.pdf_ask = None     # and for the PDF picker
        for w in (self.path_e, self.open_b, self.save_b, self.fit_b, self.img_b, self.pdf_b, self.draw_b):
            bar.addWidget(w)
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)
        self.scene = NoteCanvasScene()
        self.view = CanvasView(self.scene)
        self.view.on_link = self._linked
        self.view.on_new_note = self._new_note_at
        self.view.on_draw = self._drew
        lay.addWidget(self.view, 1)
        self.open_b.clicked.connect(self.open_vault)
        self.save_b.clicked.connect(self.save_canvas)
        self.fit_b.clicked.connect(self.fit)
        self.draw_b.toggled.connect(self.set_draw_mode)
        self.img_b.clicked.connect(self.add_image)
        self.pdf_b.clicked.connect(self.add_pdf)

    def open_vault(self, path=None):
        root = path or self.path_e.text().strip()
        if not root:
            root = QFileDialog.getExistingDirectory(self, T("اختار مجلد الخزنة | pick the vault folder"))
        if not root:
            return
        # row 435: the field is an input as well as a display, so the two halves are one fix -
        # `~/vault` has to open, and a real path has to be shown as `~/vault` (rows 429, 432).
        root = os.path.expanduser(root)
        self.path_e.setText(short_home(root))
        n, e, u = self.scene.load(root)
        set_textT(self.info, ("notes: %d · links: %d · unresolved: %d | ملاحظات: %d · روابط: %d · غير محلول: %d"
                            % (n, e, u, n, e, u)))
        self.fit()

    def _new_note_at(self, scene_pos):
        """A double-click on empty board space makes a note there."""
        if not self.scene.root:
            return None
        if self.name_ask is not None:
            name = self.name_ask()
        else:
            name, ok = QInputDialog.getText(self, T("اسم الملاحظة الجديدة | new note name"),
                                            T("الاسم | name"))
            if not ok:
                name = ""
        rel = self.scene.create_note_at(scene_pos, name)
        if rel:
            n, e, u = len(self.scene.boxes), len(self.scene.edges), self.scene.unresolved
            self.info.setText(T("new note | نوتة جديدة") + " " + _stem(rel) + " · "
                              + T("notes: %d · links: %d · unresolved: %d"
                                  " | ملاحظات: %d · روابط: %d · غير محلول: %d" % (n, e, u, n, e, u)))
        return rel

    def add_image(self):
        """Put a picture on the board, in the middle of what the view shows."""
        if not self.scene.root:
            return None
        src = self.image_ask() if self.image_ask is not None else QFileDialog.getOpenFileName(
            self, T("اختار صورة | pick an image"), "", T("صور | images (*.png *.jpg *.jpeg *.bmp *.gif)"))[0]
        if not src:
            return None
        centre = self.view.mapToScene(self.view.viewport().rect().center())
        rel = self.scene.add_image_at(centre, src)
        if rel:
            self.info.setText(T("image | صورة") + " " + rel + " · "
                              + T("pictures: %d | صور: %d" % (len(self.scene.images), len(self.scene.images))))
        else:
            self.info.setText(T("not an image, nothing added | ليس صورة، لم يُضف شيء"))
        return rel

    def add_pdf(self):
        """Put the first page of a PDF on the board."""
        if not self.scene.root:
            return None
        src = self.pdf_ask() if self.pdf_ask is not None else QFileDialog.getOpenFileName(
            self, T("اختار ملف PDF | pick a PDF"), "", "PDF (*.pdf)")[0]
        if not src:
            return None
        centre = self.view.mapToScene(self.view.viewport().rect().center())
        rel, why = self.scene.add_pdf_at(centre, src)
        if rel:
            self.info.setText(T("pdf page on the board | صفحة PDF على اللوحة") + " " + rel)
        elif why == "no renderer":
            self.info.setText(T("no PDF renderer on this machine, nothing added | لا يوجد عارض PDF على هذا الجهاز، لم يُضف شيء"))
        else:
            self.info.setText(T("could not read that PDF, nothing added | تعذّرت قراءة الملف، لم يُضف شيء"))
        return rel

    def set_draw_mode(self, on):
        """Draw mode: a left drag on the board draws instead of moving a card."""
        self.view.draw_mode = bool(on)
        self.info.setText(T("draw mode on | وضع الرسم شغال") if on
                          else T("draw mode off | وضع الرسم مقفول"))

    def _drew(self, pts, strokes):
        self.info.setText(T("stroke %d points · total %d strokes | خط %d نقطة · الإجمالي %d خطوط"
                            % (pts, strokes, pts, strokes)))

    def _linked(self, src_rel, dst_rel, added):
        """Say what the drop did, in the strip - nothing is claimed that did not happen."""
        if dst_rel is None:
            set_textT(self.info, ("link dropped on empty space | الرابط اترمي على الفاضي"))
            return
        if added:
            n, e, u = len(self.scene.boxes), len(self.scene.edges), self.scene.unresolved
            self.info.setText(T("linked | اتربط") + " " + _stem(src_rel) + " -> " + _stem(dst_rel) + " · "
                              + T("notes: %d · links: %d · unresolved: %d"
                                  " | ملاحظات: %d · روابط: %d · غير محلول: %d" % (n, e, u, n, e, u)))
        else:
            self.info.setText(T("already linked | الرابط موجود أصلًا") + " "
                              + _stem(src_rel) + " -> " + _stem(dst_rel))

    def save_canvas(self):
        if not self.scene.root:
            return None
        p = self.scene.save()
        self.info.setText(T("saved | تم الحفظ:") + " " + p)
        return p

    def fit(self):
        if not self.scene.boxes:
            return
        self.view.fitInView(self.scene.bounds().adjusted(-30, -30, 30, 30), Qt.KeepAspectRatio)
