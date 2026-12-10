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

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (QFileDialog, QGraphicsItem, QGraphicsScene, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from .erdcanvas import ErdView
from .i18n import T
from .mdvault import Vault, strip_code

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
        sel = bool(opt.state & opt.State_Selected) if opt is not None else False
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
                   T("%d links | %d روابط" % (self.n_links, self.n_links)))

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


class NoteCanvasScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.boxes = {}
        self.edges = []
        self.unresolved = 0
        self.root = ""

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
        self.update_edges()
        return len(self.boxes), len(self.edges), self.unresolved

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

    def save(self, root=None):
        """Write the board into the vault: one line per note with where it sits."""
        root = root or self.root
        path = os.path.join(root, CANVAS_FILE)
        nodes = [{"rel": rel, "x": round(x, 1), "y": round(y, 1)}
                 for rel, (x, y) in sorted(self.positions().items())]
        data = {"version": 1, "nodes": nodes}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return path

    def bounds(self):
        r = self.itemsBoundingRect()
        return r if not r.isEmpty() else QRectF(0, 0, BOX_W, BOX_H)


class NotesCanvasPage(QWidget):
    """The tools tab: a vault path, a board, save and fit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.path_e = QLineEdit()
        self.path_e.setPlaceholderText(T("مجلد الخزنة | vault folder"))
        self.open_b = QPushButton(T("افتح | open"))
        self.save_b = QPushButton(T("احفظ اللوحة | save canvas"))
        self.save_b.setObjectName("accent")
        self.fit_b = QPushButton(T("ملاءمة | fit"))
        self.info = QLabel("")
        for w in (self.path_e, self.open_b, self.save_b, self.fit_b):
            bar.addWidget(w)
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)
        self.scene = NoteCanvasScene()
        self.view = ErdView(self.scene)
        lay.addWidget(self.view, 1)
        self.open_b.clicked.connect(self.open_vault)
        self.save_b.clicked.connect(self.save_canvas)
        self.fit_b.clicked.connect(self.fit)

    def open_vault(self, path=None):
        root = path or self.path_e.text().strip()
        if not root:
            root = QFileDialog.getExistingDirectory(self, T("اختار مجلد الخزنة | pick the vault folder"))
        if not root:
            return
        self.path_e.setText(root)
        n, e, u = self.scene.load(root)
        self.info.setText(T("%d notes · %d links · %d unresolved | %d ملاحظة · %d رابط · %d غير محلول"
                            % (n, e, u, n, e, u)))
        self.fit()

    def save_canvas(self):
        if not self.scene.root:
            return None
        p = self.scene.save()
        self.info.setText(T("saved | اتحفظت: %s" % p))
        return p

    def fit(self):
        if not self.scene.boxes:
            return
        self.view.fitInView(self.scene.bounds().adjusted(-30, -30, 30, 30), Qt.KeepAspectRatio)
