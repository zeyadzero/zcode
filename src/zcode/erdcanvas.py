"""Real drawn ERD canvas (3.87.0) - replaces the Mermaid-text ER page.

Table boxes with their columns and PK/FK markers, relationship lines labelled
with the FK columns and an arrow at the referenced end. Boxes are draggable
(and the layout is saved per connection), the view pans and zooms, a table or
a group can be isolated to show only its FK neighbours, and the diagram
exports to PNG, SVG and PDF. Theme colors only (no hard-coded brand colors).

Data comes from the live connection: DBBackend.list_tables/list_columns plus
dbstudio.list_fks.
"""
import json
import os

from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import (QColor, QPainter, QPen, QFont, QPolygonF, QImage, QBrush,
                         QFontMetricsF)
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QComboBox,
                             QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsTextItem,
                             QFileDialog, QLabel)

from .dbstudio import list_fks
from . import userfile as _uf
from .i18n import T

TITLE_H = 24
ROW_H = 18
NOTE_H = 22          # one elided line for the table note
IDX_H = 15           # one line per index in the indexes block
BOX_W = 200
def _label_font(base=None):
    """The font a relationship label is drawn with (row 433).

    The size and the painting have to come from the same font: measuring with one and drawing
    with another is how a 40x16 patch ended up under a 124.8x23 text.
    """
    f = QFont(base if base is not None else QFont())
    f.setBold(True)
    f.setPointSizeF(max(9.0, f.pointSizeF()))
    return f


def _label_box_size(text, base=None):
    fm = QFontMetricsF(_label_font(base))
    return fm.horizontalAdvance(text) + 10, fm.height() + 2


def _on_accent():
    from .theme import is_dark, ui, _CURRENT, DEFAULT_THEME
    return QColor("#10131C") if is_dark(_CURRENT or DEFAULT_THEME) else QColor("#FFFDF6")


def _pal():
    """Colors from the app's own theme (theme colors only, dark and light)."""
    from .theme import ui
    c = ui()
    return {"bg": QColor(c["bg"]), "fg": QColor(c["text"]),
            "base": QColor(c["panel"]), "hi": QColor(c["accent"]),
            "border": QColor(c["border"]), "dim": QColor(c.get("dim", c["text"]))}


def _load_layouts():
    try:
        with open(_uf.userfile("erd_layouts.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_layout(conn_key, positions):
    data = _load_layouts()
    data[conn_key] = positions
    target = _uf.userfile("erd_layouts.json")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        json.dump(data, f)


class TableBox(QGraphicsItem):
    def __init__(self, name, columns, fks_for, scene_ref, note=None, enums=None,
                 indexes=None):
        """columns: [(name, type, notnull, pk)]; fks_for: {(col): (ref_table, ref_col)}

        note: the table's own Note from the text (DBML's table-level Note). It is
        printed inside the box under a rule, not kept in a tooltip, because a note
        nobody sees is not a note.
        """
        super().__init__()
        self.name = name
        self.columns = columns
        self.fks_for = fks_for
        self._scene_ref = scene_ref
        self.note = (note or "").strip()
        # row 197: a column whose type is an enum shows the values it can hold,
        # because "status" alone does not tell you what a status can be
        self.enums = dict(enums or {})
        # row 201: an optional layer colour for the title bar, set by the repo map
        # when the owner asks for the layer view. None keeps every other page as is.
        self.layer_color = None
        # row 197: the indexes block, drawn as one line each so a composite key is
        # visible as a key and not as two unrelated columns
        self.indexes = list(indexes or [])
        self.h = TITLE_H + ROW_H * max(1, len(columns))
        self.h += IDX_H * len(self.indexes)
        if self.note:
            self.h += NOTE_H
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
                      | QGraphicsItem.ItemSendsGeometryChanges)
        self.setZValue(1)

    def boundingRect(self):
        return QRectF(0, 0, BOX_W, self.h)

    def row_center(self, col):
        for i, (cn, _t, _nn, _pk) in enumerate(self.columns):
            if cn == col:
                return self.scenePos() + QPointF(BOX_W, TITLE_H + ROW_H * i + ROW_H / 2)
        return self.scenePos() + QPointF(BOX_W, TITLE_H / 2)

    def title_center(self):
        return self.scenePos() + QPointF(0, TITLE_H / 2)

    def index_labels(self):
        """One line per index: PK / UQ / IDX, the columns, and a name if it has one."""
        out = []
        for ix in self.indexes:
            tag = "PK" if ix.get("pk") else ("UQ" if ix.get("unique") else "IDX")
            cols = ix.get("cols") or []
            shown = cols[0] if len(cols) == 1 else "(%s)" % ", ".join(cols)
            nm = ix.get("name")
            out.append("%s  %s%s" % (tag, shown, ("  " + nm) if nm else ""))
        return out

    def column_label(self, cn, typ, nn, pk):
        """The text this column's row draws, kept in one place for the test."""
        mark = "PK  " if pk else ("FK  " if cn in self.fks_for else "")
        if typ in self.enums:
            shown = "%s: %s" % (typ, "|".join(self.enums[typ]))
        else:
            shown = (typ or "")[:18]
        return "%s%s  %s" % (mark, cn, shown)

    def paint(self, p, opt, widget=None):
        pal = _pal()
        r = self.boundingRect()
        sel = self.isSelected()
        p.setPen(QPen(pal["hi"] if sel else pal["border"], 2 if sel else 1))
        p.setBrush(self.layer_color if self.layer_color is not None else pal["hi"])
        p.drawRect(QRectF(0, 0, BOX_W, TITLE_H))
        p.setBrush(pal["base"])
        p.drawRect(QRectF(0, TITLE_H, BOX_W, self.h - TITLE_H))
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(_on_accent())
        p.drawText(QRectF(6, 0, BOX_W - 12, TITLE_H), Qt.AlignVCenter, self.name)
        f.setBold(False)
        p.setFont(f)
        for i, (cn, typ, nn, pk) in enumerate(self.columns):
            y = TITLE_H + ROW_H * i
            p.setPen(pal["fg"])
            # elided, not clipped: a long enum list used to be cut mid-word at the
            # box edge, which reads as a broken value (owner's rule, 05:04)
            p.drawText(QRectF(4, y, BOX_W - 8, ROW_H), Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self.column_label(cn, typ, nn, pk),
                                                  Qt.ElideRight, int(BOX_W - 12)))
        if self.indexes:
            f3 = QFont(p.font())
            f3.setPointSizeF(max(6.5, f3.pointSizeF() - 1.5))
            p.setFont(f3)
            p.setPen(pal["fg"])
            y0 = TITLE_H + ROW_H * max(1, len(self.columns))
            for i, line in enumerate(self.index_labels()):
                p.drawText(QRectF(6, y0 + IDX_H * i, BOX_W - 12, IDX_H),
                           Qt.AlignVCenter | Qt.TextSingleLine, line)
            f.setBold(False)
            p.setFont(f)
        if self.note:
            y = TITLE_H + ROW_H * max(1, len(self.columns)) + IDX_H * len(self.indexes)
            p.setPen(QPen(pal["border"], 1, Qt.DashLine))
            p.drawLine(QPointF(6, y), QPointF(BOX_W - 6, y))
            f2 = QFont(p.font())
            f2.setItalic(True)
            f2.setPointSizeF(max(6.5, f2.pointSizeF() - 1.5))
            p.setFont(f2)
            p.setPen(pal["fg"])
            # one line, elided by Qt: a note is not allowed to grow the box forever
            p.drawText(QRectF(6, y + 2, BOX_W - 12, NOTE_H - 4),
                       Qt.AlignVCenter | Qt.TextSingleLine,
                       p.fontMetrics().elidedText(self.note, Qt.ElideRight, int(BOX_W - 12)))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self._scene_ref:
            self._scene_ref.update_edges()
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, ev):
        if self._scene_ref:
            self._scene_ref.isolate([self.name])
        super().mouseDoubleClickEvent(ev)


class GroupFrame(QGraphicsItem):
    """A dashed box around a TableGroup, with the group's name at its top.

    Row 197: the DSL can name a set of tables as one block. A name that is only
    in the text is a comment; this draws it, so the grouping is visible on the
    canvas the same way the notes are.
    """

    def __init__(self, name, rect):
        super().__init__()
        self.name = name
        self._rect = rect
        self.setZValue(-1)

    def boundingRect(self):
        return self._rect

    def paint(self, p, opt, widget=None):
        pal = _pal()
        p.setPen(QPen(pal["border"], 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(self._rect, 10, 10)
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(pal["fg"])
        p.drawText(QRectF(self._rect.left() + 12, self._rect.top() + 4,
                          self._rect.width() - 24, 20),
                   Qt.AlignLeft | Qt.AlignVCenter, self.name)


class EdgeLabel(QGraphicsItem):
    """The relationship's label, drawn above every line (rows 433, 437).

    The label used to be painted inside the Edge item, so it shared the line's z-order: its own
    line ran through the words, and another edge's line could cross the patch. A separate item
    at a higher z is the only arrangement where the words are always on top.
    """

    def __init__(self, edge):
        super().__init__()
        self.edge = edge
        self.setZValue(3)
        self.setAcceptedMouseButtons(Qt.NoButton)

    def boundingRect(self):
        r = self.edge.label_rect()
        return r.adjusted(-2, -2, 2, 2)

    def paint(self, p, opt, widget=None):
        pal = _pal()
        r = self.edge.label_rect()
        if not os.environ.get("ZC437_NOPATCH"):
            p.fillRect(r, QBrush(pal["bg"]))
        f = _label_font(p.font())
        p.setFont(f)
        p.setPen(pal["hi"])
        p.drawText(r, Qt.AlignCenter, self.edge.label())


class Edge(QGraphicsItem):
    def __init__(self, src_box, col, dst_box, ref_col):
        super().__init__()
        self.src, self.col, self.dst, self.ref_col = src_box, col, dst_box, ref_col
        # row 433: above the boxes (TableBox is 1), so a label that lands over a table is
        # readable instead of painted under it - measured 17 Dec 19:23: boxes 1.0, edges 0.0,
        # and `user_id -> id` was cut by the users box in the frame and in the SVG.
        self.setZValue(2)

    def _ends(self):
        a = self.src.row_center(self.col)
        b = self.dst.row_center(self.ref_col)
        if self.src is self.dst or abs(a.x() - b.x()) < 1:
            b = self.dst.title_center()
        return a, b

    def _clip_to_border(self, p, q, rect):
        """The point where the segment p->q leaves `rect`, for a p that starts inside it.

        Row 436: the line was drawn from the middle of a row to the middle of another row, so
        it ran across the table's own text. A relationship is drawn between the tables, so it
        starts where it leaves the box.
        """
        if not rect.contains(p):
            return p
        lo, hi = 0.0, 1.0
        for _ in range(30):
            mid = (lo + hi) / 2.0
            if rect.contains(p + (q - p) * mid):
                lo = mid
            else:
                hi = mid
        return p + (q - p) * lo

    def drawn_ends(self):
        """The two ends of the line as it is painted: on the box borders, not inside them."""
        a, b = self._ends()
        try:
            a2 = self._clip_to_border(a, b, self.src.sceneBoundingRect())
            b2 = self._clip_to_border(b, a, self.dst.sceneBoundingRect())
            return a2, b2
        except Exception:
            return a, b

    def boundingRect(self):
        a, b = self._ends()
        return QRectF(a, b).normalized().adjusted(-60, -30, 60, 30)

    def label(self):
        """The text of the relationship: `col -> ref_col` (row 433)."""
        return "%s -> %s" % (self.col, self.ref_col)

    def _label_size(self):
        """The label's own box, measured from the font that draws it (row 433).

        A fixed 40x16 patch was the bug: `user_id -> id` is 124.8x23 at this font, so the text
        ran past its patch and covered the table rows underneath (measured 17 Dec 19:29).
        """
        sc = self.scene()
        return _label_box_size(self.label(), sc.font() if sc is not None else None)

    def label_rect(self):
        """Where the label goes: the middle of the longest free stretch along the line.

        Row 433, owner's rule (17 Dec 19:31): the label belongs in the gap between the two
        boxes, not on top of a table. The line runs from a row of the source table to a row of
        the target, so most of it is inside the two boxes; this walks the line and keeps the
        widest run where the label's whole box covers no table. When nothing is free the
        least-covering point is used, and the drawing shows the overlap instead of hiding it.
        """
        a, b = self._ends()
        w, h = self._label_size()
        sc = self.scene()
        boxes = []
        if sc is not None and getattr(sc, "boxes", None):
            boxes = [bx.sceneBoundingRect() for bx in sc.boxes.values()]

        def rect_at(t):
            p = a + (b - a) * t
            return QRectF(p.x() - w / 2, p.y() - h / 2, w, h)

        def free(r):
            return not any(r.intersected(bx).width() > 0 and r.intersected(bx).height() > 0
                           for bx in boxes)

        steps = 200
        best, run_start = None, None
        for i in range(steps + 1):
            t = i / float(steps)
            if free(rect_at(t)):
                if run_start is None:
                    run_start = t
                if best is None or (t - run_start) > (best[1] - best[0]):
                    best = (run_start, t)
            else:
                run_start = None
        if best is not None:
            # Row 441: the label used to sit ON the line, so its own patch hid the line and the
            # relationship read as text. Try beside the line first (perpendicular offset), and
            # only sit on the line when nothing beside it is free.
            t = (best[0] + best[1]) / 2.0
            if os.environ.get("ZC441_NOPATCH"):   # the label as it was: on the line, patch over it
                return rect_at(t)
            p0 = a + (b - a) * t
            d = b - a
            n = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
            nx, ny = -d.y() / n, d.x() / n
            # the rect is axis-aligned, so on a diagonal line its corners come closer to the
            # line than h/2: the clearance has to be the rect's own extent along the
            # perpendicular, or the line clips a corner (measured: 6 of 201 samples inside).
            clear = (w / 2.0) * abs(nx) + (h / 2.0) * abs(ny) + 5
            for k in (clear, -clear, clear + h, -(clear + h)):
                q = QPointF(p0.x() + nx * k, p0.y() + ny * k)
                r = QRectF(q.x() - w / 2, q.y() - h / 2, w, h)
                if free(r):
                    return r
            # Row 441 (owner, 22:08): "a red test is better than a label on the line". The label
            # keeps its clearance even when nothing beside the line is free; the drawing shows the
            # overlap instead of hiding the relationship.
            q = QPointF(p0.x() + nx * clear, p0.y() + ny * clear)
            return QRectF(q.x() - w / 2, q.y() - h / 2, w, h)
        # a layout the user dragged can leave a gap narrower than the label. Then the label
        # steps off the line (above or below it) instead of sitting on a table (row 433).
        d = b - a
        n = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
        nx, ny = -d.y() / n, d.x() / n
        for t in (0.5, 0.42, 0.58, 0.3, 0.7, 0.22, 0.78):
            base = a + (b - a) * t
            for k in (h / 2 + 6, h + 8, h * 1.6, -(h / 2 + 6), -(h + 8), -(h * 1.6)):
                q = QPointF(base.x() + nx * k, base.y() + ny * k)
                r = QRectF(q.x() - w / 2, q.y() - h / 2, w, h)
                if free(r):
                    return r
        # last resort: walk the line and try both sides at every step, and keep the position
        # whose label covers the least of any table -- never one sitting on the line.
        best_r, best_area = None, None
        for i in range(steps + 1):
            base = a + (b - a) * (i / float(steps))
            for k in (clear, -clear, clear + h, -(clear + h)):
                q = QPointF(base.x() + nx * k, base.y() + ny * k)
                r = QRectF(q.x() - w / 2, q.y() - h / 2, w, h)
                area = 0.0
                for bx in boxes:
                    inter = r.intersected(bx)
                    if inter.width() > 0 and inter.height() > 0:
                        area += inter.width() * inter.height()
                if best_area is None or area < best_area:
                    best_area, best_r = area, r
        if best_r is not None:
            return best_r
        base = a + (b - a) * 0.5
        d = b - a
        n = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
        nx, ny = -d.y() / n, d.x() / n
        clear = (w / 2.0) * abs(nx) + (h / 2.0) * abs(ny) + 5
        q = QPointF(base.x() + nx * clear, base.y() + ny * clear)
        return QRectF(q.x() - w / 2, q.y() - h / 2, w, h)

    def fk_is_unique(self):
        """True when the FK column is also the primary key: that relationship is one-to-one."""
        cols = getattr(self.src, "columns", None) or []
        for c in cols:
            name = c[0] if isinstance(c, (tuple, list)) else c
            if name == self.col:
                pk = c[3] if isinstance(c, (tuple, list)) and len(c) > 3 else False
                return bool(pk)
        return False

    def _unit(self, a, b):
        d = b - a
        n = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
        return d.x() / n, d.y() / n

    def crow_points(self, end, ux, uy, many=True, size=12.0):
        """The marker at one end of the relationship (row 197).

        A crow's foot is three prongs for the "many" side, one bar for the "one" side, so a
        one-to-many relationship reads as one at a glance instead of every line looking the same.
        Returned as points so a test can count them without reading pixels.
        """
        base = QPointF(end.x() - size * ux, end.y() - size * uy)
        px, py = -uy, ux
        if not many:
            half = size * 0.5
            return [QPointF(base.x() - half * px, base.y() - half * py),
                    QPointF(base.x() + half * px, base.y() + half * py)]
        return [QPointF(end.x(), end.y()),
                QPointF(base.x() - size * 0.6 * px, base.y() - size * 0.6 * py),
                QPointF(base.x() + size * 0.6 * px, base.y() + size * 0.6 * py)]

    def paint(self, p, opt, widget=None):
        pal = _pal()
        a, b = self.drawn_ends()
        p.setPen(QPen(pal["hi"], 1.4))
        p.drawLine(a, b)
        # row 197: the "many" end gets a crow's foot, the "one" end a bar
        ux, uy = self._unit(a, b)
        p.setBrush(Qt.NoBrush)
        one_to_one = self.fk_is_unique()
        many = self.crow_points(a, ux, uy, many=not one_to_one)
        p.drawLine(many[1], many[0])
        p.drawLine(many[2], many[0])
        one = self.crow_points(b, ux, uy, many=False)
        p.drawLine(one[0], one[1])
        # arrow at the referenced end
        d = b - a
        n = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
        ux, uy = d.x() / n, d.y() / n
        tip = b
        p1 = QPointF(tip.x() - 10 * ux - 5 * uy, tip.y() - 10 * uy + 5 * ux)
        p2 = QPointF(tip.x() - 10 * ux + 5 * uy, tip.y() - 10 * uy - 5 * ux)
        p.setBrush(pal["hi"])
        p.drawPolygon(QPolygonF([tip, p1, p2]))
        # the label is a separate item above every line (EdgeLabel, rows 433/437)


class M2MEdge(QGraphicsItem):
    """Row 197: one dashed line between the two ends of a join table, marked N:N.

    The two real foreign keys stay drawn (they are true); this is the relation the model
    actually means, and without it the picture reads as two unrelated one-to-manys.
    """

    def __init__(self, left_box, right_box, junction_name):
        super().__init__()
        self.left, self.right, self.junction_name = left_box, right_box, junction_name
        self.setZValue(-2)          # under the boxes and under the real edges
        self.setFlag(self.ItemIsSelectable, False)

    def label(self):
        return "N:N"

    def _ends(self):
        """Where the line leaves one box and meets the other: on the box edges, not the
        centres, or the line runs underneath both boxes and nobody sees it."""
        ra = self.left.sceneBoundingRect()
        rb = self.right.sceneBoundingRect()
        a, b = ra.center(), rb.center()

        def edge(rect, toward):
            cx, cy = rect.center().x(), rect.center().y()
            dx, dy = toward.x() - cx, toward.y() - cy
            if dx == 0 and dy == 0:
                return toward
            hw, hh = rect.width() / 2.0, rect.height() / 2.0
            sx = hw / abs(dx) if dx else float("inf")
            sy = hh / abs(dy) if dy else float("inf")
            k = min(sx, sy)
            return QPointF(cx + dx * k, cy + dy * k)

        return edge(ra, b), edge(rb, a)

    def boundingRect(self):
        a, b = self._ends()
        return QRectF(a, b).normalized().adjusted(-30, -18, 30, 18)

    def paint(self, p, opt, widget=None):
        a, b = self._ends()
        pen = QPen(_on_accent())
        pen.setStyle(Qt.DashLine)
        pen.setWidthF(2.0)
        pen.setDashPattern([4.0, 3.0])      # explicit: a hairline dash reads as solid
        p.setPen(pen)
        p.drawLine(a, b)
        # row 433: the label takes the first point along the line whose patch covers no box.
        # Above the boxes is not enough on its own: a label drawn over a table hides that
        # table's own text (measured 17 Dec 19:27: both labels' 40x16 patches intersected a
        # box at the midpoint).
        box = self.label_rect()
        p.fillRect(box, QBrush(_pal()["bg"] if isinstance(_pal(), dict) and "bg" in _pal()
                               else QColor("#101418")))
        f = p.font()
        f.setBold(True)
        f.setPointSizeF(max(9.0, f.pointSizeF()))
        p.setFont(f)
        p.setPen(QPen(QColor(255, 255, 255, 235)))   # readable on the patch in both themes
        p.drawText(box, Qt.AlignCenter, self.label())


class ErdScene(QGraphicsScene):
    """Owns the boxes/edges for one connection's schema."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.conn_key = ""
        self.boxes = {}       # table -> TableBox
        self.edges = []
        self._all_tables = []
        self._columns = {}
        self._fks = []
        self.m2m = []
        self.group_frames = []
        self.backend = None

    def load(self, backend, conn_key):
        self.backend = backend
        self.conn_key = conn_key
        self._all_tables = [t for t in backend.list_tables() if not t.startswith("sqlite_")]
        self._columns = {}
        for t in self._all_tables:
            try:
                self._columns[t] = backend.list_columns(t)
            except Exception:
                self._columns[t] = []
        try:
            self._fks = [(a, c, rt, rc) for a, c, rt, rc in list_fks(backend)
                         if a in self._columns and rt in self._columns]
        except Exception:
            self._fks = []
        self.show_tables(self._all_tables)

    def show_tables(self, tables):
        self.clear()
        self.boxes = {}
        self.edges = []
        saved = _load_layouts().get(self.conn_key, {})
        # row 433: the space between boxes is sized by the relationship labels, not by a
        # constant. `user_id -> id` is 129.6x23 at this font and the old 80px column gap was
        # narrower than the label, so every label had to sit on a table.
        need_w, need_h = 0.0, 0.0
        for _t, _c, _rt, _rc in self._fks:
            _w, _h = _label_box_size("%s -> %s" % (_c, _rc), self.font())
            need_w, need_h = max(need_w, _w), max(need_h, _h)
        gap_x = max(80, int(need_w) + 20)
        step_y = max(220, int(need_h) + 20 + 120)
        fk_cols = {}
        for t, c, rt, rc in self._fks:
            fk_cols.setdefault(t, {})[c] = (rt, rc)
        for i, t in enumerate(tables):
            box = TableBox(t, self._columns.get(t, []), fk_cols.get(t, {}), self,
                           note=getattr(self, "_notes", {}).get(t),
                           enums=getattr(self, "_enums", {}),
                           indexes=getattr(self, "_indexes", {}).get(t, []))
            if t in saved:
                box.setPos(saved[t][0], saved[t][1])
            else:
                box.setPos(60 + (i % 4) * (BOX_W + gap_x), 60 + (i // 4) * step_y)
            self.addItem(box)
            self.boxes[t] = box
        for t, c, rt, rc in self._fks:
            if t in self.boxes and rt in self.boxes:
                e = Edge(self.boxes[t], c, self.boxes[rt], rc)
                self.addItem(e)
                self.addItem(EdgeLabel(e))
                self.edges.append(e)
        self.m2m = []
        try:
            from . import erddsl as _E
            for left, junction, right in getattr(self, "m2m_pairs", []):
                if left in self.boxes and right in self.boxes:
                    me = M2MEdge(self.boxes[left], self.boxes[right], junction)
                    self.addItem(me)
                    self.m2m.append(me)
        except Exception:
            pass
        self.update_edges()

    def show_groups(self, groups):
        """Draw one dashed frame per TableGroup, around the boxes it names."""
        for it in getattr(self, "group_frames", []):
            self.removeItem(it)
        self.group_frames = []
        for name, members in (groups or {}).items():
            rect = QRectF()
            for m in members:
                b = self.boxes.get(m)
                if b is not None:
                    rect = rect.united(b.sceneBoundingRect())
            if rect.isNull():
                continue
            rect = rect.adjusted(-26, -34, 26, 26)
            gf = GroupFrame(name, rect)
            self.addItem(gf)
            self.group_frames.append(gf)

    def update_edges(self):
        for e in self.edges:
            e.prepareGeometryChange()
            e.update()
        for e in getattr(self, "m2m", []):
            e.prepareGeometryChange()
            e.update()

    def isolate(self, names):
        keep = set(names)
        for t, c, rt, rc in self._fks:
            if t in keep:
                keep.add(rt)
            if rt in keep:
                keep.add(t)
        self.show_tables([t for t in self._all_tables if t in keep])

    def show_all(self):
        self.show_tables(self._all_tables)

    def save_layout(self):
        _save_layout(self.conn_key, {t: [b.pos().x(), b.pos().y()] for t, b in self.boxes.items()})

    # ---------- export ----------
    def _target_rect(self):
        # row 434: every item, not only the boxes. The union of the boxes plus 30px cut a
        # relationship label that stood further out: on a four-table schema the scene ran
        # x -20..300 while the export carried viewBox 10 10 260 468, so 30 units were clipped
        # from each side and the PNG showed a line running into its own edge (17 Dec 19:26).
        r = self.itemsBoundingRect()
        return r.adjusted(-30, -30, 30, 30) if not r.isNull() else QRectF(0, 0, 400, 300)

    def export_png(self, path, scale=2):
        r = self._target_rect()
        img = QImage(int(r.width() * scale), int(r.height() * scale), QImage.Format_ARGB32)
        img.fill(_pal()["bg"])
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        self.render(p, QRectF(img.rect()), r)
        p.end()
        img.save(path)
        return path

    def export_svg(self, path):
        from PyQt5.QtSvg import QSvgGenerator
        r = self._target_rect()
        gen = QSvgGenerator()
        gen.setFileName(path)
        gen.setSize(r.size().toSize())
        gen.setViewBox(r)
        gen.setTitle("Z Code ERD")
        p = QPainter(gen)
        self.render(p, QRectF(QPointF(0, 0), r.size()), r)
        p.end()
        return path

    def export_pdf(self, path):
        from PyQt5.QtPrintSupport import QPrinter
        from PyQt5.QtCore import QSizeF
        r = self._target_rect()
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(path)
        pr.setPageSizeMM(QSizeF(max(100, min(1189, r.width())), max(100, min(841, r.height()))))
        p = QPainter(pr)
        page = pr.pageRect()
        self.render(p, QRectF(0, 0, page.width(), page.height()), r)
        p.end()
        return path


class ErdView(QGraphicsView):
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.Antialiasing)
        self.setBackgroundBrush(_pal()["bg"])
        # RubberBandDrag, not ScrollHandDrag: with hand-drag the view swallowed the
        # press and a box could never be moved. Empty space now rubber-bands, a box drags.
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def refresh_theme(self):
        self.setBackgroundBrush(_pal()["bg"])

    def showEvent(self, ev):
        # the brush was fixed at construction, so a light theme still got a dark canvas
        self.refresh_theme()
        super().showEvent(ev)

    def mousePressEvent(self, ev):
        # ScrollHandDrag on the whole view meant the view panned instead of the
        # box moving, so a "draggable" box could never actually be dragged.
        # A box under the cursor moves itself; empty space still pans.
        self.setDragMode(QGraphicsView.NoDrag if self.itemAt(ev.pos()) is not None
                         else QGraphicsView.ScrollHandDrag)
        super().mousePressEvent(ev)

    def wheelEvent(self, ev):
        f = 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        if 0.1 < self.transform().m11() * f < 8:
            self.scale(f, f)


class ErdPage(QWidget):
    """The ER diagram sub-tab page: toolbar + the canvas."""

    def __init__(self, get_backends, parent=None):
        super().__init__(parent)
        self._get_backends = get_backends
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.conn = QComboBox()
        self.refresh_b = QPushButton("تحديث | refresh")
        self.all_b = QPushButton("كل الجداول | show all")
        self.iso_b = QPushButton("عزل المحدد وما يجاوره | isolate selection + neighbours")
        self.png_b = QPushButton("PNG")
        self.svg_b = QPushButton("SVG")
        self.pdf_b = QPushButton("PDF")
        self.info = QLabel("")
        for wgt in (self.conn, self.refresh_b, self.all_b, self.iso_b, self.png_b, self.svg_b, self.pdf_b):
            bar.addWidget(wgt)
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)
        self.scene = ErdScene()
        self.view = ErdView(self.scene)
        lay.addWidget(self.view, 1)
        self.refresh_b.clicked.connect(self.reload)
        self.all_b.clicked.connect(self.scene.show_all)
        self.iso_b.clicked.connect(self._isolate_sel)
        self.png_b.clicked.connect(lambda: self._export("png"))
        self.svg_b.clicked.connect(lambda: self._export("svg"))
        self.pdf_b.clicked.connect(lambda: self._export("pdf"))
        self.conn.currentIndexChanged.connect(self.reload)

    def showEvent(self, ev):
        self._fill_conns()
        super().showEvent(ev)

    def _fill_conns(self):
        cur = self.conn.currentText()
        self.conn.blockSignals(True)
        self.conn.clear()
        for name in self._get_backends():
            self.conn.addItem(name)
        if cur:
            i = self.conn.findText(cur)
            if i >= 0:
                self.conn.setCurrentIndex(i)
        self.conn.blockSignals(False)
        if self.conn.count() and not self.scene.boxes:
            self.reload()

    def reload(self):
        name = self.conn.currentText()
        b = self._get_backends().get(name)
        if not b or not b.is_sql:
            self.info.setText(T("اتصل بقاعدة SQL أولًا | connect to a SQL connection first"))
            return
        try:
            self.scene.load(b, name)
            self.view.fitInView(self.scene._target_rect(), Qt.KeepAspectRatio)
            self.info.setText(T("الجداول: %d، العلاقات: %d | %d tables, %d relations"
                              % (len(self.scene.boxes), len(self.scene.edges),
                                 len(self.scene.boxes), len(self.scene.edges))))
        except Exception as e:
            self.info.setText(T("خطأ | error: %s" % e))

    def _isolate_sel(self):
        names = [b.name for b in self.scene.boxes.values() if b.isSelected()]
        if names:
            self.scene.isolate(names)
        self.info.setText(T("الجداول الظاهرة: %d | %d tables shown" % (len(self.scene.boxes), len(self.scene.boxes))))

    def _export(self, kind):
        if not self.scene.boxes:
            self.info.setText(T("لا يوجد رسم بعد | nothing to export"))
            return
        self.scene.save_layout()
        path, _ = QFileDialog.getSaveFileName(self, T("Export | تصدير ") + kind.upper(), "erd." + kind,
                                              "*." + kind)
        if not path:
            return
        try:
            getattr(self.scene, "export_" + kind)(path)
            from .savefeedback import saved
            saved(self, path, status=self.info)
        except Exception as e:
            self.info.setText(T("خطأ | error: %s" % e))

    def hideEvent(self, ev):
        try:
            self.scene.save_layout()
        except Exception:
            pass
        super().hideEvent(ev)
