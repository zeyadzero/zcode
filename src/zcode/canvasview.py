"""The canvas board: cards you can see, drag, and join with arrows.

The document lives in canvasdoc.py; this is the drawing. A card is a rounded box
with its text inside, an arrow is a line between two cards that follows them when
they move, and `to_doc()` reads the positions back so what is on screen is what
gets saved.
"""
import os
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import (QDialog, QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem, QTextBrowser,
                             QGraphicsScene, QGraphicsTextItem, QGraphicsView, QHBoxLayout,
                             QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout)

from . import canvasdoc


class NodeItem(QGraphicsRectItem):
    """One card on the board."""

    def __init__(self, data):
        QGraphicsRectItem.__init__(self, 0, 0, float(data.get("width") or 250),
                                   float(data.get("height") or 140))
        self.data = dict(data)
        self.node_id = data.get("id")
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setPos(float(data.get("x") or 0), float(data.get("y") or 0))
        self.label = QGraphicsTextItem(self)
        self.label.setDefaultTextColor(QColor("#e8edf6"))
        f = QFont()
        f.setPointSize(11)
        self.label.setFont(f)
        # 16 in from the edge, not 12: the rounded corner is 10 and the border
        # sits on it, so text any closer gets its first letter shaved
        self.label.setPos(16, 14)
        self.label.setTextWidth(max(self.rect().width() - 32, 40))
        # the words are drawn, not clicked: a press belongs to the card so a drag
        # moves the card instead of putting a cursor in the text
        self.label.setAcceptedMouseButtons(Qt.NoButton)
        self.set_text(self.text())

    # -- what the card says --------------------------------------------
    def text(self):
        kind = self.data.get("type")
        if kind == "file":
            return self.data.get("file") or ""
        if kind == "link":
            return self.data.get("url") or ""
        return self.data.get("text") or ""

    def set_text(self, text):
        self.label.setPlainText(text)
        if self.data.get("type") == "sticky":
            # a light note needs dark words: the default light label on a yellow
            # sticky measured as unreadable contrast on the frame
            self.label.setDefaultTextColor(QColor("#2b2b2b"))
        # Arabic reads from the right: left-aligned text inside a card puts the
        # start of the sentence in the wrong place
        from PyQt5.QtCore import Qt as _Qt
        opt = self.label.document().defaultTextOption()
        opt.setAlignment(_Qt.AlignRight if any("\u0600" <= ch <= "\u06ff" for ch in text)
                         else _Qt.AlignLeft)
        self.label.document().setDefaultTextOption(opt)

    # -- the drawing ---------------------------------------------------
    def paint(self, painter, option, widget=None):
        painter.setRenderHint(painter.Antialiasing, True)
        r = self.rect()
        path = QPainterPath()
        if self.data.get("type") == "sticky":
            # a note has square corners: the rounded corner is what makes a box
            # read as a card, and the note is deliberately not one
            path.addRect(r.adjusted(1, 1, -1, -1))
        else:
            path.addRoundedRect(r.adjusted(1, 1, -1, -1), 10, 10)
        sticky = self.data.get("type") == "sticky"
        if sticky:
            # a sticky note is a note, not a box: square corners, its own colour,
            # and a border darker than the fill so it is still a card on a dark board
            col = QColor(self.data.get("color") or "#ffd966")
            if not col.isValid():
                col = QColor("#ffd966")
            fill = col
            edge = col.darker(125)
        else:
            fill = QColor("#1d2433")
            edge = QColor("#33405a")
        border = QColor("#5b7fc7") if self.isSelected() else edge
        painter.setBrush(QBrush(fill))
        painter.setPen(QPen(border, 2 if self.isSelected() else 1))
        painter.drawPath(path)
        # a card with comments says so on its own corner: a comment nobody can see
        # is a comment nobody reads
        cm = self.data.get("comments") or []
        if cm:
            painter.setBrush(QBrush(QColor("#5b7fc7")))
            painter.setPen(QPen(QColor("#2b3a55"), 1))
            painter.drawEllipse(QPointF(r.width() - 17, 17), 11, 11)
            painter.setPen(QPen(QColor("#ffffff")))
            f = QFont()
            f.setPointSize(8)
            f.setBold(True)
            painter.setFont(f)
            painter.drawText(QRectF(r.width() - 28, 6, 22, 22), Qt.AlignCenter, str(len(cm)))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            sc = self.scene()
            if sc is not None and hasattr(sc, "update_edges"):
                sc.update_edges()
        return QGraphicsRectItem.itemChange(self, change, value)


class FrameItem(QGraphicsRectItem):
    """An area on the board, drawn behind the cards so it is a floor, not a cover.

    The title sits above the rectangle: inside it would sit under the first card
    the area was made for, which is exactly the card the title describes."""

    def __init__(self, data):
        QGraphicsRectItem.__init__(self, 0, 0, float(data.get("width") or 600),
                                   float(data.get("height") or 400))
        self.data = dict(data)
        self.node_id = data.get("id")
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setPos(float(data.get("x") or 0), float(data.get("y") or 0))
        self.setZValue(-5)
        self.title = QGraphicsTextItem(self)
        self.title.setDefaultTextColor(QColor("#9fb4d8"))
        f = QFont()
        f.setPointSize(10)
        f.setBold(True)
        self.title.setFont(f)
        self.title.setPos(8, -26)
        self.title.setPlainText(data.get("title") or "")

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(painter.Antialiasing, True)
        r = self.rect()
        pen = QPen(QColor("#5b7fc7") if self.isSelected() else QColor("#3d5273"), 2)
        pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(120, 150, 210, 26)))
        painter.drawRect(r.adjusted(1, 1, -1, -1))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            sc = self.scene()
            if sc is not None and hasattr(sc, "update_edges"):
                sc.update_edges()
        return QGraphicsRectItem.itemChange(self, change, value)


class EdgeItem(QGraphicsPathItem):
    """An arrow between two cards, redrawn whenever either one moves."""

    def __init__(self, data, src, dst):
        QGraphicsPathItem.__init__(self)
        self.data = dict(data)
        self.src = src
        self.dst = dst
        self.setPen(QPen(QColor("#6f86b8"), 2))
        self.setZValue(-1)
        self.update_path()

    def _center(self, item):
        r = item.sceneBoundingRect()
        return r.center()

    @staticmethod
    def _border_point(rect, towards):
        """Where a line from the card's centre towards `towards` leaves the card."""
        c = rect.center()
        dx, dy = towards.x() - c.x(), towards.y() - c.y()
        if dx == 0 and dy == 0:
            return c
        sx = (rect.width() / 2.0) / abs(dx) if dx else float("inf")
        sy = (rect.height() / 2.0) / abs(dy) if dy else float("inf")
        s = min(sx, sy)
        return QPointF(c.x() + dx * s, c.y() + dy * s)

    def update_path(self):
        # a line drawn centre to centre runs underneath both cards and its head
        # disappears behind the far card; it has to start and end on the edges
        a = self._border_point(self.src.sceneBoundingRect(), self._center(self.dst))
        b = self._border_point(self.dst.sceneBoundingRect(), self._center(self.src))
        path = QPainterPath(a)
        path.lineTo(b)
        # a head at the far end, so the direction is readable without a legend
        dx, dy = b.x() - a.x(), b.y() - a.y()
        n = (dx * dx + dy * dy) ** 0.5 or 1.0
        ux, uy = dx / n, dy / n
        size = 11.0
        left = QPointF(b.x() - ux * size - uy * size * 0.5,
                       b.y() - uy * size + ux * size * 0.5)
        right = QPointF(b.x() - ux * size + uy * size * 0.5,
                        b.y() - uy * size - ux * size * 0.5)
        path.addPolygon(QPolygonF([b, left, right, b]))
        self.setPath(path)


class CanvasScene(QGraphicsScene):
    """Holds the cards and arrows of one board."""

    def __init__(self, parent=None):
        QGraphicsScene.__init__(self, parent)
        self.nodes = []
        self.edges = []
        self.setBackgroundBrush(QBrush(QColor("#141a26")))

    def update_edges(self):
        for e in self.edges:
            e.update_path()

    def node_by_id(self, node_id):
        for n in self.nodes:
            if n.node_id == node_id:
                return n
        return None

    def add_node(self, data):
        it = FrameItem(data) if data.get("type") == "frame" else NodeItem(data)
        self.addItem(it)
        self.nodes.append(it)
        return it

    def add_edge(self, data, src, dst):
        it = EdgeItem(data, src, dst)
        self.addItem(it)
        self.edges.append(it)
        return it

    def load(self, doc):
        """Draw a whole document."""
        for it in list(self.nodes) + list(self.edges):
            self.removeItem(it)
        self.nodes, self.edges = [], []
        for n in doc.get("nodes") or []:
            self.add_node(n)
        for e in doc.get("edges") or []:
            src = self.node_by_id(e.get("fromNode"))
            dst = self.node_by_id(e.get("toNode"))
            if src is None or dst is None:
                continue          # a line to nothing is not drawn; problems() says it
            self.add_edge(e, src, dst)
        self.update_edges()
        return len(self.nodes), len(self.edges)

    def to_doc(self, doc=None):
        """The document as it is on screen now: positions come from the cards."""
        out = dict(doc) if doc else canvasdoc.blank()
        nodes = []
        for it in self.nodes:
            d = dict(it.data)
            d["x"], d["y"] = int(it.pos().x()), int(it.pos().y())
            d["width"], d["height"] = int(it.rect().width()), int(it.rect().height())
            nodes.append(d)
        out["nodes"] = nodes
        out["edges"] = [dict(e.data) for e in self.edges]
        return out


class CanvasView(QGraphicsView):
    """The board on screen: drag a card to move it, and it is saved where it is."""

    # the board changed: a card added or moved, an arrow drawn, a file written.
    # The window around it listens instead of guessing when to refresh its counts.
    changed = pyqtSignal()

    def __init__(self, parent=None):
        QGraphicsView.__init__(self, parent)
        self.canvas = CanvasScene(self)
        self.setScene(self.canvas)
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        # a scrollbar sits on top of whatever is at the view's edge, which reads as
        # a strip stuck to the card; the board is panned and fitted instead
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setObjectName("canvasView")
        self.doc = canvasdoc.blank()
        self.path = ""

    # -- the document --------------------------------------------------
    def load_doc(self, doc):
        """Draw a document that did not come from a file."""
        self.doc = doc
        n, e = self.canvas.load(doc)
        self._fit()
        return n, e

    def open_path(self, path):
        """Load a board from a file; a missing file is a new empty board."""
        self.path = path
        self.doc = canvasdoc.load(path)
        n, e = self.canvas.load(self.doc)
        self._fit()
        return n, e

    def save(self, path=None):
        """Write what is on screen to the board's file."""
        target = path or self.path
        if not target:
            raise ValueError("no path for this board")
        self.doc = self.canvas.to_doc(self.doc)
        canvasdoc.save(target, self.doc, backup=True)
        self.path = target
        return target

    # -- editing -------------------------------------------------------
    def add_card(self, text, x=40, y=40, kind="text"):
        """A new card in the middle of what is on screen.

        A second card added with the same default corner used to land exactly on the
        first one: the board showed one card while the counter said two (measured on
        the language frame, 10 Dec 05:10). Walk right until the corner is free, then
        wrap to the next row.
        """
        x, y = self._free_spot(x, y)
        node = canvasdoc.add_text(self.doc, text, x, y)
        if kind == "file":
            node.update({"type": "file", "file": text})
            node.pop("text", None)
        it = self.canvas.add_node(node)
        self.canvas.update_edges()
        self._fit()
        self.changed.emit()
        return it

    def _free_spot(self, x=40, y=40):
        """A corner nothing is standing on, walking right and then wrapping.

        A second card added with the same default corner used to land exactly on the
        first one: the board showed one card while the counter said two (measured on
        the language frame, 10 Dec 05:10)."""
        taken = [(n.get("x", 0), n.get("y", 0), n.get("width", 250)) for n in self.doc.get("nodes", [])]
        gap = 24
        guard = 0
        while any(abs(x - tx) < 8 and abs(y - ty) < 8 for tx, ty, _w in taken) and guard < 200:
            right = [tx + w for tx, ty, w in taken if abs(y - ty) < 8]
            x = (max(right) + gap) if right else x + 250 + gap
            if x > 40 + 3 * (250 + gap):
                x, y = 40, y + 140 + gap
            guard += 1
        return x, y

    def add_sticky(self, text, color=None):
        """A sticky note in a free corner, in the next colour of the palette.

        The colour walks with the count of notes already there, so two notes on one
        board are two colours instead of one block of yellow."""
        if color is None:
            n = len([x for x in self.doc.get("nodes", []) if x.get("type") == "sticky"])
            color = canvasdoc.STICKY_COLORS[n % len(canvasdoc.STICKY_COLORS)]
        x, y = self._free_spot(40, 40)
        node = canvasdoc.add_sticky(self.doc, text, x, y, color)
        it = self.canvas.add_node(node)
        self.canvas.update_edges()
        self._fit()
        self.changed.emit()
        return it

    def add_frame(self, title):
        """A titled area: around the selected cards when there are any, else a
        plain 600x400 corner. An area made for two cards has to hold them both, so
        the selection decides the rectangle instead of a guessed default."""
        sel = [it for it in self.canvas.selectedItems()
               if getattr(it, "node_id", None) and it.data.get("type") != "frame"]
        if sel:
            rect = sel[0].sceneBoundingRect()
            for it in sel[1:]:
                rect = rect.united(it.sceneBoundingRect())
            pad = 28
            x, y = int(rect.x()) - pad, int(rect.y()) - pad - 8
            w, h = int(rect.width()) + 2 * pad, int(rect.height()) + 2 * pad + 8
        else:
            x, y = self._free_spot(40, 40)
            w, h = 600, 400
        node = canvasdoc.add_frame(self.doc, title, x, y, w, h)
        it = self.canvas.add_node(node)
        # the cards keep their place on top of the new floor
        for other in self.canvas.nodes:
            if other is not it and other.data.get("type") != "frame":
                other.setZValue(0)
        self.changed.emit()
        return it

    def connect(self, from_id, to_id, label=""):
        """Join two cards with an arrow, refusing one that points at nothing."""
        src = self.canvas.node_by_id(from_id)
        dst = self.canvas.node_by_id(to_id)
        if src is None or dst is None:
            raise KeyError(from_id if src is None else to_id)
        # a board drawn from a document that was handed in may not carry its cards
        # in self.doc yet; an arrow must not be refused for that
        for it in (src, dst):
            if canvasdoc.node(self.doc, it.node_id) is None:
                self.doc.setdefault("nodes", []).append(dict(it.data))
        edge = canvasdoc.connect(self.doc, from_id, to_id, label)
        it = self.canvas.add_edge(edge, src, dst)
        self.canvas.update_edges()
        self.changed.emit()
        return it

    def move_node(self, node_id, x, y):
        it = self.canvas.node_by_id(node_id)
        if it is None:
            raise KeyError(node_id)
        it.setPos(x, y)
        self.canvas.update_edges()
        self.changed.emit()
        return it

    def counts(self):
        return len(self.canvas.nodes), len(self.canvas.edges)

    # -- joining two cards by dragging from one to the other -----------
    # A press within HANDLE px of a card's right edge starts a line; the line
    # follows the cursor, and letting go over another card makes the arrow. Letting
    # go over nothing throws the line away instead of leaving a half arrow.
    HANDLE = 16

    def handle_at(self, pos):
        """The card whose right edge is under `pos` (a scene position), or None."""
        for it in self.canvas.nodes:
            r = it.sceneBoundingRect()
            if (r.right() - self.HANDLE <= pos.x() <= r.right() + 2
                    and r.top() <= pos.y() <= r.bottom()):
                return it
        return None

    def begin_link(self, node_id):
        """Start a line from a card; returns the card it started from or None."""
        it = self.canvas.node_by_id(node_id) if isinstance(node_id, str) else node_id
        if it is None:
            return None
        self._link_from = it
        self._link_line = QGraphicsPathItem()
        self._link_line.setPen(QPen(QColor("#8fa6d8"), 2, Qt.DashLine))
        self._link_line.setZValue(-1)
        self.canvas.addItem(self._link_line)
        self.update_link(it.sceneBoundingRect().center())
        return it

    def update_link(self, scene_pos):
        """Stretch the line that is being dragged to `scene_pos`."""
        if getattr(self, "_link_from", None) is None or self._link_line is None:
            return None
        a = self._link_from.sceneBoundingRect().center()
        path = QPainterPath(a)
        path.lineTo(scene_pos)
        self._link_line.setPath(path)
        return path

    def finish_link(self, scene_pos):
        """Drop the line: an arrow when it lands on another card, nothing otherwise."""
        src = getattr(self, "_link_from", None)
        if src is None:
            return None
        if self._link_line is not None:
            self.canvas.removeItem(self._link_line)
        self._link_line = None
        self._link_from = None
        target = None
        for it in self.canvas.items(scene_pos):
            while it is not None and not isinstance(it, NodeItem):
                it = it.parentItem()
            if isinstance(it, NodeItem):
                target = it
                break
        if target is None or target is src:
            return None
        return self.connect(src.node_id, target.node_id)

    def mousePressEvent(self, event):
        pos = self.mapToScene(event.pos())
        hit = self.handle_at(pos)
        if event.button() == Qt.LeftButton and hit is not None:
            self.begin_link(hit)
            event.accept()
            return
        QGraphicsView.mousePressEvent(self, event)

    def mouseMoveEvent(self, event):
        if getattr(self, "_link_from", None) is not None:
            self.update_link(self.mapToScene(event.pos()))
            event.accept()
            return
        QGraphicsView.mouseMoveEvent(self, event)

    def mouseReleaseEvent(self, event):
        if getattr(self, "_link_from", None) is not None:
            self.finish_link(self.mapToScene(event.pos()))
            event.accept()
            return
        QGraphicsView.mouseReleaseEvent(self, event)

    def resizeEvent(self, event):
        """A window that changed size still shows the whole board: the fit that ran
        on open would otherwise leave the edge cards half out again."""
        QGraphicsView.resizeEvent(self, event)
        # the viewport's new size is not final inside the event, so fit once now
        # and once when the layout has settled
        self._fit()
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, self._fit)

    def _fit(self):
        """Show the whole board, with a margin, so no card sits half out of view."""
        r = self.canvas.itemsBoundingRect()
        if r.isNull():
            return
        # a fit into a viewport that has not been laid out yet picks a wild zoom
        # (a 30px-wide viewport gives a 10x board), so wait until it has a size
        vp = self.viewport().size()
        if vp.width() < 200 or vp.height() < 200:
            return
        # the margin is in scene units and grows with the board, so a big board
        # still keeps its edge cards off the frame
        pad = max(40.0, min(r.width(), r.height()) * 0.08)
        self.fitInView(r.adjusted(-pad, -pad, pad, pad), Qt.KeepAspectRatio)


class Presenter(QDialog):
    """The board as a run of slides: one card at a time, big, in reading order.

    It takes the whole screen and keeps nothing: leaving puts the board back exactly
    as it was, because a presentation is a way of looking, not a change."""

    def __init__(self, slides, parent=None):
        QDialog.__init__(self, parent)
        from .i18n import T
        self.setObjectName("board_presenter")
        self.slides = list(slides)
        self.index = 0
        self.setWindowTitle(T("Presentation | عرض"))
        self.setWindowState(Qt.WindowFullScreen)
        lay = QVBoxLayout(self)
        self.word = QLabel("")
        self.word.setWordWrap(True)
        self.word.setAlignment(Qt.AlignCenter)
        self.word.setObjectName("presenter_text")
        lay.addWidget(self.word, 1)
        self.count = QLabel("")
        self.count.setAlignment(Qt.AlignCenter)
        self.count.setObjectName("hint")
        lay.addWidget(self.count)
        self._show()

    def _show(self):
        from .i18n import T
        if not self.slides:
            self.word.setText(T("nothing to present on this board | لا يوجد شيء لِعرضه على اللوحة"))
            self.count.setText("")
            return
        s = self.slides[self.index]
        self.word.setText(s["text"])
        col = s.get("color")
        # a sticky keeps its own colour on the big screen too, with dark words on it
        if col:
            self.word.setStyleSheet("QLabel#presenter_text{background:%s;color:#2b2b2b;"
                                    "font-size:34px;padding:40px;border-radius:6px}" % col)
        else:
            self.word.setStyleSheet("QLabel#presenter_text{font-size:34px;padding:40px}")
        self.count.setText(T("slide %d of %d | شريحة %d من %d"
                             % (self.index + 1, len(self.slides),
                                self.index + 1, len(self.slides))))

    def next_slide(self):
        if self.index + 1 < len(self.slides):
            self.index += 1
            self._show()
            return self.index
        return None

    def prev_slide(self):
        if self.index > 0:
            self.index -= 1
            self._show()
            return self.index
        return None

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Right, Qt.Key_Down, Qt.Key_Space, Qt.Key_PageDown):
            self.next_slide()
            return
        if e.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_PageUp):
            self.prev_slide()
            return
        if e.key() == Qt.Key_Escape:
            self.close()
            return
        QDialog.keyPressEvent(self, e)


class CanvasDialog(QDialog):
    """A board in its own window: the cards, a box for new text, and save.

    It saves what is on screen when it closes, so a board that was moved around is
    not left only in memory."""

    def __init__(self, path, parent=None):
        QDialog.__init__(self, parent)
        from .i18n import T
        self.setObjectName("canvas_dialog")
        self.setWindowTitle(T("Board | اللوحة"))
        self.view = CanvasView(self)
        lay = QVBoxLayout(self)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.box = QLineEdit()
        self.box.setObjectName("canvas_new_text")
        self.box.setPlaceholderText(T("a card's text | نص الكارت الجديد"))
        row.addWidget(self.box, 1)
        self.add_btn = QPushButton(T("Add a card | ضيف كارت"))
        self.add_btn.clicked.connect(self.add_from_box)
        row.addWidget(self.add_btn)
        self.map_btn = QPushButton(T("Mind map | خريطة ذهنية"))
        self.map_btn.setToolTip(T("a topic in the middle and its branches around it, joined by arrows | "
                                  "موضوع في النص وفروعه حواليه بسهام"))
        self.map_btn.clicked.connect(self.mind_map)
        row.addWidget(self.map_btn)
        self.present_btn = QPushButton(T("Present | عرض"))
        self.present_btn.setToolTip(T("show the cards one at a time, full screen, in reading order | "
                                      "اعرض الكروت واحدة واحدة على الشاشة كلها بترتيب القراية"))
        self.present_btn.clicked.connect(self.present)
        row.addWidget(self.present_btn)
        self.cmt_btn = QPushButton(T("Comment | تعليق"))
        self.cmt_btn.setToolTip(T("comment on the selected card, and read what is on it | "
                                  "علّق على الكارت المحدَّد واقرأ ما عليه"))
        self.cmt_btn.clicked.connect(self.comment_selected)
        row.addWidget(self.cmt_btn)
        self.cmt_view_btn = QPushButton(T("Comments | التعليقات"))
        self.cmt_view_btn.setToolTip(T("read the comments on the selected card | "
                                       "اقرا تعليقات الكارت المحدَّد"))
        self.cmt_view_btn.clicked.connect(self.show_comments)
        row.addWidget(self.cmt_view_btn)
        self.tidy_btn = QPushButton(T("Tidy | ترتيب"))
        self.tidy_btn.setToolTip(T("square the cards up in a grid, keeping their order | "
                                   "رتّب الكروت في شبكة بنفس ترتيبها"))
        self.tidy_btn.clicked.connect(self.tidy_board)
        row.addWidget(self.tidy_btn)
        self.tmpl_btn = QPushButton(T("Template | قالب"))
        self.tmpl_btn.setToolTip(T("start the board from a ready set of cards | "
                                   "ابدأ اللوحة بمجموعة كروت جاهزة"))
        self.tmpl_btn.clicked.connect(self.template_menu)
        row.addWidget(self.tmpl_btn)
        self.frame_btn = QPushButton(T("Area | إطار"))
        self.frame_btn.setToolTip(T("a titled area on the board, drawn under the cards | "
                                    "منطقة بعنوان على اللوحة، بتترسم تحت الكروت"))
        self.frame_btn.clicked.connect(self.add_frame_from_box)
        row.addWidget(self.frame_btn)
        self.sticky_btn = QPushButton(T("Sticky note | ملاحظة لاصقة"))
        self.sticky_btn.setToolTip(T("a note on the board, in its own colour, beside the cards | "
                                     "ملاحظة على اللوحة بلونها جنب الكروت"))
        self.sticky_btn.clicked.connect(self.add_sticky_from_box)
        row.addWidget(self.sticky_btn)
        self.save_btn = QPushButton(T("Save | حفظ"))
        self.save_btn.clicked.connect(self.save)
        row.addWidget(self.save_btn)
        lay.addLayout(row)
        self.hint = QLabel("")
        self.hint.setObjectName("hint")
        lay.addWidget(self.hint)
        self.view.open_path(path)
        self.view.changed.connect(self._say)
        self.resize(900, 640)
        try:
            from .theme import restyle_window
            restyle_window(self)
        except Exception:
            pass
        self._say()

    def showEvent(self, event):
        """Fit once the window really has its size, not while it is still being built."""
        QDialog.showEvent(self, event)
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, self.view._fit)
        QTimer.singleShot(80, self.view._fit)

    def _say(self):
        from .i18n import T, isolate, current_lang
        n, e = self.view.counts()
        # the Arabic side starts with a word, not a digit: a line that begins with a
        # number is laid out left to right and the number lands at the far left of
        # an Arabic sentence (the same fault Zeyad saw in zeroshell)
        # an area is not a card: counting it as one made a board of two cards and one
        # area read "3 cards" on the frame (10 Dec 05:20)
        areas = len([x for x in self.view.doc.get("nodes", []) if x.get("type") == "frame"])
        cards = n - areas
        text = T("%d card(s), %d area(s), %d arrow(s) | الكروت: %d · المناطق: %d · الأسهم: %d"
                 % (cards, areas, e, cards, areas, e))
        if current_lang() == "ar":
            # a line that starts with a digit is laid out left to right, which puts
            # the number at the far left of an Arabic sentence; an RLM at the start
            # sets the paragraph's own direction to right to left
            text = "\u200f" + isolate(text)
            self.hint.setLayoutDirection(Qt.RightToLeft)
        else:
            text = isolate(text)
            self.hint.setLayoutDirection(Qt.LeftToRight)
        self.hint.setText(text)

    def add_from_box(self):
        text = self.box.text().strip()
        if not text:
            return None
        it = self.view.add_card(text)
        self.box.clear()
        self._say()
        return it

    def template_menu(self):
        """The templates by name, and the one picked goes on the board."""
        chosen = self._build_template_menu().exec_(
            self.tmpl_btn.mapToGlobal(self.tmpl_btn.rect().bottomLeft()))
        if chosen is None:
            return None
        return self.add_template(chosen.data())

    def _build_template_menu(self):
        """Row 162: built here, shown by template_menu, so a rig can press a template by name."""
        from .i18n import T
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        for name in canvasdoc.template_names():
            act = menu.addAction(T(name))
            act.setData(name)
        return menu

    def add_frame_from_box(self):
        """An area titled with what is in the box, or with a plain name."""
        from .i18n import T
        title = self.box.text().strip()
        if not title:
            n = len([x for x in self.view.doc.get("nodes", []) if x.get("type") == "frame"])
            title = T("Area %d | إطار %d" % (n + 1, n + 1))
        it = self.view.add_frame(title)
        self.box.clear()
        self._say()
        return it

    def comment_selected(self):
        """A comment on the one selected card, from the box."""
        from .i18n import T
        sel = [it for it in self.view.canvas.selectedItems()
               if getattr(it, "node_id", None) and it.data.get("type") != "frame"]
        if len(sel) != 1:
            self.hint.setText(T("pick one card first | اختر كارت واحد الأول"))
            return None
        text = self.box.text().strip()
        if not text:
            self.hint.setText(T("type the comment in the box first | اكتب التعليق في الخانة الأول"))
            return None
        it = sel[0]
        if canvasdoc.node(self.view.doc, it.node_id) is None:
            self.view.doc.setdefault("nodes", []).append(dict(it.data))
        entry = canvasdoc.add_comment(self.view.doc, it.node_id, text)
        it.data["comments"] = canvasdoc.comments_of(self.view.doc, it.node_id)
        it.update()
        self.box.clear()
        self._say()
        return entry

    def show_comments(self):
        """What was said on the selected card, and when."""
        from .i18n import T
        sel = [it for it in self.view.canvas.selectedItems()
               if getattr(it, "node_id", None) and it.data.get("type") != "frame"]
        if len(sel) != 1:
            self.hint.setText(T("pick one card first | اختر كارت واحد الأول"))
            return None
        cm = canvasdoc.comments_of(self.view.doc, sel[0].node_id)
        dlg = QDialog(self)
        dlg.setWindowTitle(T("Comments | التعليقات"))
        lay = QVBoxLayout(dlg)
        view = QTextBrowser()
        rows = []
        for c in cm:
            # the words and the date go on separate lines: on one line the date's
            # digits and the Arabic sentence were laid out against each other and the
            # comment read scrambled (measured on the frame, 10 Dec 05:26)
            rows.append("%s\n%s" % (c.get("text"), "\u202a%s\u202c" % c.get("at")))
        view.setPlainText("\n\n".join(rows) if rows else T("no comments on this card | لا توجد تعليقات على هذا الكارت"))
        lay.addWidget(view)
        close = QPushButton(T("Close | إغلاق"))
        close.clicked.connect(dlg.accept)
        lay.addWidget(close)
        dlg.resize(460, 320)
        dlg.show()
        return dlg

    def mind_map(self):
        """A topic and its branches, from a small box of their own."""
        from .i18n import T
        dlg = QDialog(self)
        dlg.setWindowTitle(T("Mind map | خريطة ذهنية"))
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(T("the topic | الموضوع")))
        topic = QLineEdit()
        lay.addWidget(topic)
        lay.addWidget(QLabel(T("the branches, one per line | الفروع، واحد في كل سطر")))
        branches = QPlainTextEdit()
        branches.setPlaceholderText(T("branch one\nbranch two | فرع أول\nفرع تاني"))
        lay.addWidget(branches)
        rowb = QHBoxLayout()
        ok = QPushButton(T("Make it | اعملها"))
        ok.clicked.connect(dlg.accept)
        rowb.addWidget(ok)
        no = QPushButton(T("Cancel | إلغاء"))
        no.clicked.connect(dlg.reject)
        rowb.addWidget(no)
        lay.addLayout(rowb)
        dlg.resize(420, 320)
        if dlg.exec_() != QDialog.Accepted:
            return None
        lines = [l for l in branches.toPlainText().split("\n") if l.strip()]
        name = topic.text().strip()
        if not name or not lines:
            self.hint.setText(T("a map needs a topic and at least one branch | "
                                "الخريطة محتاجة موضوع وفرع واحد على الأقل"))
            return None
        x, y = self.view._free_spot(60, 60)
        centre, made = canvasdoc.mindmap(self.view.doc, name, lines, x, y)
        for n in [centre] + made:
            self.view.canvas.add_node(n)
        for e in [e for e in self.view.doc["edges"]
                  if e.get("fromNode") == centre["id"]]:
            src = self.view.canvas.node_by_id(e["fromNode"])
            dst = self.view.canvas.node_by_id(e["toNode"])
            if src is not None and dst is not None:
                self.view.canvas.add_edge(e, src, dst)
        self.view.canvas.update_edges()
        self.view._fit()
        self._say()
        return centre, made

    def present(self):
        """The board as slides, from the cards as they are on screen now."""
        from .i18n import T
        self.view.doc = self.view.canvas.to_doc(self.view.doc)
        sl = canvasdoc.slides(self.view.doc)
        if not sl:
            self.hint.setText(T("nothing to present on this board | لا يوجد شيء لِعرضه على اللوحة"))
            return None
        dlg = Presenter(sl, self)
        dlg.show()
        return dlg

    def tidy_board(self):
        """Square the cards up, and say how many moved.

        The document is read back from the widgets first: a card that was dragged
        lives in the widget until the board is saved, so tidying the document alone
        would order the cards by where they used to be."""
        from .i18n import T
        self.view.doc = self.view.canvas.to_doc(self.view.doc)
        n = canvasdoc.tidy(self.view.doc)
        for it in self.view.canvas.nodes:
            if it.data.get("type") == "frame":
                continue
            d = canvasdoc.node(self.view.doc, it.node_id)
            if d is not None:
                it.setPos(int(d.get("x") or 0), int(d.get("y") or 0))
                it.data["x"], it.data["y"] = d.get("x"), d.get("y")
        self.view.canvas.update_edges()
        self.view._fit()
        self.view.changed.emit()
        self._say()
        return n

    def add_template(self, name):
        """A template on the board, in a corner nothing is standing on."""
        x, y = self.view._free_spot(60, 60)
        from .i18n import T
        made = canvasdoc.apply_template(self.view.doc, name, x, y, tr=T)
        for n in made:
            self.view.canvas.add_node(n)
        self.view.canvas.update_edges()
        self.view._fit()
        self._say()
        return made

    def add_sticky_from_box(self):
        """A sticky note from the box, and a line saying so when the box is empty.

        The text is not invented: an empty box puts nothing on the board and says
        what to do, because a blank note is indistinguishable from a bug."""
        text = self.box.text().strip()
        if not text:
            from .i18n import T
            self.hint.setText(T("type the note's text in the box first | اكتب نص الملاحظة في الخانة الأول"))
            return None
        it = self.view.add_sticky(text)
        self.box.clear()
        self._say()
        return it

    def save(self):
        path = self.view.save()
        from .i18n import T
        self.hint.setText(T("saved: %s | تم الحفظ: %s" % (path, path)))
        self.saved_path = path
        self._say()
        return path

    def closeEvent(self, event):
        """Closing keeps the work: the board is written before the window goes."""
        try:
            if self.view.counts() != (0, 0) or os.path.exists(self.view.path):
                self.save()
        except OSError:
            pass
        QDialog.closeEvent(self, event)
