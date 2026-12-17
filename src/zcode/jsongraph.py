# -*- coding: utf-8 -*-
"""JSON to a graph: paste JSON or open a .json file and get boxes and edges.

Objects and arrays become a box with their children under them, every box carries
its key, its type and a short preview of its value, the wheel zooms and a drag
pans, a search lights up the matching keys and values, and clicking a box puts its
JSON path on the clipboard. A document too big to draw is said so on screen with
the exact count it stopped at - never a silent half picture.
"""
import json
import os

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QApplication, QFileDialog, QGraphicsPathItem, QGraphicsRectItem,
                             QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView,
                             QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                             QSplitter, QVBoxLayout, QWidget)

from .i18n import T, set_textT

MAX_NODES = 1200          # drawn boxes; past this the status says how many were left out
MAX_BYTES = 12_000_000    # a bigger file is refused before it is parsed

def _th():
    """The live theme, or None - the graph is drawn on a surface that has to
    belong to the window it sits in, not to a colour baked in at import."""
    try:
        from . import theme
        return theme
    except Exception:
        return None


def _dark():
    t = _th()
    if not t:
        return False
    # theme.is_dark takes the theme name; calling it with none raised, the
    # except below swallowed that, and every surface came out cream on a dark
    # theme because the failure looked like "not dark"
    try:
        return bool(t.is_dark(t.current()))
    except Exception:
        try:
            return bool(t.current() in t.DARK_THEMES)
        except Exception:
            return False


def _paper():
    t = _th()
    try:
        return QColor(t.ui()["bg"]) if _dark() else QColor("#fbf8f0")
    except Exception:
        return QColor("#fbf8f0")


def _edge():
    t = _th()
    try:
        return QColor(t.ui()["border"]) if _dark() else QColor("#b9b0a0")
    except Exception:
        return QColor("#b9b0a0")


def _ink(c):
    # Row 438: the fill is base.lighter(185) in BOTH themes, so the ink has to be the darker one in
    # both too. It used to be base.lighter(170) on the dark theme -- 1.10:1 against the fill, which
    # is the fill colour to the eye. Measured, not guessed.
    return c.darker(190)


COL = {"object": QColor("#3d6ea8"), "array": QColor("#7a5aa8"), "string": QColor("#2f7d4f"),
       "number": QColor("#a8703d"), "bool": QColor("#a8443d"), "null": QColor("#777777")}
HILITE = QColor("#ffe27a")
ROW = 44.0
GAP = 230.0


def kind_of(v):
    if isinstance(v, dict):
        return "object"
    if isinstance(v, list):
        return "array"
    if isinstance(v, bool):
        return "bool"
    if v is None:
        return "null"
    if isinstance(v, (int, float)):
        return "number"
    return "string"


def preview(v, kind):
    if kind == "object":
        return "{%d}" % len(v)
    if kind == "array":
        return "[%d]" % len(v)
    if kind == "string":
        return '"%s"' % (v if len(v) <= 40 else v[:37] + "...")
    if v is True:
        return "true"
    if v is False:
        return "false"
    if v is None:
        return "null"
    return str(v)


class _Node:
    __slots__ = ("path", "key", "kind", "rect", "text", "nchild")

    def __init__(self, path, key, kind, text, nchild=0):
        self.path, self.key, self.kind, self.text = path, key, kind, text
        self.rect = None
        self.nchild = nchild          # direct children, so a fold knows what it hides


def count_nodes(value, cap=2_000_000):
    """Every value in the document, so a cut-off note can say what was left out."""
    total, stack = 0, [value]
    while stack and total < cap:
        v = stack.pop()
        total += 1
        if isinstance(v, dict):
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
    return total


class _View(QGraphicsView):
    """Zoom with the wheel, pan with a drag."""

    def __init__(self):
        super().__init__()
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(_paper()))

    def showEvent(self, ev):
        super().showEvent(ev)
        # the brush above is set at construction, which happens before the app
        # applies its theme, so on a dark theme the page opened as a white slab
        # inside a dark window and stayed that way. Re-read the theme when the
        # page is actually shown, and again whenever the theme changes.
        self.setBackgroundBrush(QBrush(_paper()))
        self.viewport().update()

    def wheelEvent(self, ev):
        f = 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        cur = self.transform().m11()
        if 0.15 < cur * f < 4.0:
            self.scale(f, f)


class JsonGraph(QWidget):
    """Paste or open JSON, draw it as a graph, copy any box's path."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nodes = []
        self._items = {}
        self._edges = []
        self._data = None
        self._collapsed = set()
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        hint = QLabel(
            "الصق JSON أو افتح ملف .json: بيترسم كصناديق ووصلات، كل صندوق عليه المفتاح ونوع القيمة "
            "وقيمتها باختصار. عجلة الماوس بتقرّب وتباعد، والسحب بيمشّي اللوحة، والبحث بينوّر المطابق، "
            "والضغط على صندوق بينسخ مساره (زي $.items[0].name). | Paste JSON or open a .json file: it "
            "is drawn as boxes and edges, each box carrying the key, the value type and a short preview. "
            "The wheel zooms, a drag pans, search lights up the matches and jumps to the first one, "
            "clicking a box copies its JSON path, dragging a box moves it with its edges, and a "
            "double-click folds or unfolds a branch.")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        self.open_b = QPushButton("افتح ملف | open file")
        self.open_b.clicked.connect(self.open_file)
        row.addWidget(self.open_b)
        self.draw_b = QPushButton("ارسم | draw")
        self.draw_b.setObjectName("accent")
        self.draw_b.clicked.connect(self.draw)
        row.addWidget(self.draw_b)
        # Row 198: the graph could only be looked at. It now exports as PNG or SVG, and it takes a
        # file dropped on the page, not only one picked from the dialog.
        self.export_b = QPushButton(T("صدّر صورة | export image"))
        self.export_b.clicked.connect(self.export_image)
        row.addWidget(self.export_b)
        self.find_e = QLineEdit()
        self.find_e.setPlaceholderText("ابحث في المفاتيح والقيم | search keys and values")
        self.find_e.returnPressed.connect(self.find)
        row.addWidget(self.find_e, 1)
        self.find_b = QPushButton("ابحث | find")
        self.find_b.clicked.connect(self.find)
        row.addWidget(self.find_b)
        self.fit_b = QPushButton("ملاءمة الشاشة | fit")
        self.fit_b.clicked.connect(self.fit)
        row.addWidget(self.fit_b)
        lay.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText('{"name": "zcode", "tags": ["ide", "pyqt"], "n": 3, "ok": true}')
        self.text.setMinimumWidth(260)
        split.addWidget(self.text)
        self.scene = QGraphicsScene(self)
        self.view = _View()
        self.view.setScene(self.scene)
        self.view.mousePressEvent = self._click      # click a box -> its JSON path is copied
        self.view.mouseMoveEvent = self._move        # a dragged box drags its edges with it
        self.view.mouseDoubleClickEvent = self._dblclick   # double-click folds a branch
        split.addWidget(self.view)
        split.setSizes([320, 900])
        lay.addWidget(split, 1)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        set_textT(self.status, "لا يوجد رسم بعد | nothing drawn yet")

    # -- input ---------------------------------------------------------
    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        for u in ev.mimeData().urls():
            path = u.toLocalFile()
            if path and path.lower().endswith(".json"):
                self.open_path(path)
                ev.acceptProposedAction()
                return
        set_textT(self.status, "الإفلات بياخد ملف .json بس | a drop takes a .json file only")

    def open_path(self, path):
        """Open one JSON file by path: the dialog and a drop both land here."""
        try:
            size = os.path.getsize(path)
        except OSError as e:
            set_textT(self.status, "تعذّرت قراءة %s: %s | could not read %s: %s" % (path, e, path, e))
            return None
        if size > MAX_BYTES:
            set_textT(self.status, "الملف أكبر من السقف | the file is above the cap")
            return None
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            set_textT(self.status, "تعذّرت قراءة %s: %s | could not read %s: %s" % (path, e, path, e))
            return None
        self.text.setPlainText(text)
        self.draw()
        return path

    def export_image(self, path=None):
        """The drawing as a PNG or an SVG (row 198)."""
        from PyQt5.QtCore import QRectF, QSize
        from PyQt5.QtGui import QImage, QPainter
        if not self.scene.items():
            set_textT(self.status, "لا يوجد رسم للتصدير | nothing drawn to export")
            return None
        if not path:
            path, _f = QFileDialog.getSaveFileName(self, T("صدّر الرسم | export the drawing"),
                                                   "graph.png", "PNG (*.png);;SVG (*.svg)")
        if not path:
            return None
        rect = self.scene.itemsBoundingRect().adjusted(-20, -20, 20, 20)
        try:
            if path.lower().endswith(".svg"):
                from PyQt5.QtSvg import QSvgGenerator
                gen = QSvgGenerator()
                gen.setFileName(path)
                gen.setSize(QSize(int(rect.width()), int(rect.height())))
                gen.setViewBox(QRectF(0, 0, rect.width(), rect.height()))
                gen.setTitle("Z Code JSON graph")
                p = QPainter(gen)
                self.scene.render(p, QRectF(0, 0, rect.width(), rect.height()), rect)
                p.end()
            else:
                img = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
                img.fill(Qt.white)
                p = QPainter(img)
                self.scene.render(p, QRectF(0, 0, rect.width(), rect.height()), rect)
                p.end()
                if not img.save(path, "PNG"):
                    set_textT(self.status, "فشل حفظ الصورة | the image was not saved")
                    return None
        except Exception as e:
            set_textT(self.status, "فشل التصدير: %s | export failed: %s" % (e, e))
            return None
        from .savefeedback import saved
        saved(self, path, note=T("الرسم اتصدّر | the drawing was exported"))
        return path

    def open_file(self):
        p, _f = QFileDialog.getOpenFileName(self, T("افتح ملف JSON | open a JSON file"),
                                           os.path.expanduser("~"), "JSON (*.json);;All files (*)")
        if not p:
            return
        try:
            size = os.path.getsize(p)
        except OSError as e:
            set_textT(self.status, "تعذّرت قراءة %s: %s | could not read %s: %s" % (p, e, p, e))
            return
        if size > MAX_BYTES:
            set_textT(self.status,
                      "الملف %d ميجا وأكبر من السقف (%d ميجا) فلن تُحاول فتحه | the file is %d MB, "
                      "above the %d MB cap, so it is not opened"
                      % (size // 1_000_000, MAX_BYTES // 1_000_000, size // 1_000_000,
                         MAX_BYTES // 1_000_000))
            return
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            set_textT(self.status, "تعذّرت قراءة %s: %s | could not read %s: %s" % (p, e, p, e))
            return
        self.text.setPlainText(text)
        self.draw()

    def draw(self):
        raw = self.text.toPlainText().strip()
        if not raw:
            set_textT(self.status, "الصق JSON أو افتح ملف الأول | paste JSON or open a file first")
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            self.scene.clear()
            self._nodes, self._items = [], {}
            set_textT(self.status,
                      "JSON غلط عند سطر %d عمود %d: %s | invalid JSON at line %d column %d: %s"
                      % (e.lineno, e.colno, e.msg, e.lineno, e.colno, e.msg))
            return
        self._data = data
        # Row 198: the folds are keyed by JSON path, so a redraw keeps them; clearing them here
        # meant every Draw press unfolded the whole document again.
        self._render()

    def _render(self):
        """Draw the kept document, honouring the folds, then say what is on screen."""
        self.scene.clear()
        self._nodes, self._items, self._edges = [], {}, []
        self._draw(self._data, "", "$", 0, [0])
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40))
        self.fit()
        kinds = {}
        for n in self._nodes:
            kinds[n.kind] = kinds.get(n.kind, 0) + 1
        drawn = len(self._nodes)
        total = count_nodes(self._data)
        left = max(0, total - drawn)
        cut_ar = (" · اقتُطع عند %d صندوق، و%d غير مرسومة" % (MAX_NODES, left)) if drawn >= MAX_NODES else ""
        cut_en = (" · cut off at %d boxes, %d not drawn" % (MAX_NODES, left)) if drawn >= MAX_NODES else ""
        kinds_txt = ", ".join("%s %d" % (k, v) for k, v in sorted(kinds.items()))
        fold_ar = (" · %d فرع مطوي" % len(self._collapsed)) if self._collapsed else ""
        fold_en = (" · %d branch(es) folded" % len(self._collapsed)) if self._collapsed else ""
        set_textT(self.status,
                  "حاويات: %d (%s)%s%s | %d boxes (%s)%s%s"
                  % (drawn, kinds_txt, cut_ar, fold_ar, drawn, kinds_txt, cut_en, fold_en))

    # -- drawing -------------------------------------------------------
    def _draw(self, value, key, path, depth, cursor):
        """Place one box and its children under it, then the edges. cursor[0] is the
        next free row, so leaves never overlap and a parent sits between its children."""
        kind = kind_of(value)
        label = (key + ": " if key else "") + preview(value, kind)
        has_kids = isinstance(value, (dict, list)) and len(value) > 0
        folded = has_kids and path in self._collapsed
        if folded:
            label += "  (+%d)" % len(value)
        node = _Node(path, key, kind, label, len(value) if has_kids else 0)
        self._nodes.append(node)
        children = []
        if has_kids and not folded:
            items = value.items() if isinstance(value, dict) else list(enumerate(value))
            for k, v in items:
                if len(self._nodes) >= MAX_NODES:
                    break
                sub = path + ("." + str(k) if isinstance(value, dict) else "[%d]" % k)
                children.append(self._draw(v, str(k), sub, depth + 1, cursor))
        if children:
            y = (children[0].rect.center().y() + children[-1].rect.center().y()) / 2.0
        else:
            y = cursor[0] * ROW
            cursor[0] += 1
        w = max(80.0, 8.2 * len(label) + 24.0)
        node.rect = QRectF(depth * GAP, y - 13.0, w, 26.0)
        self._paint(node)
        for ch in children:
            self._edge(node, ch)
        return node

    def _paint(self, node):
        base = COL[node.kind]
        rect = self.scene.addRect(node.rect, QPen(base.darker(125)), QBrush(base.lighter(185)))
        rect.setData(0, node.path)
        rect.setToolTip(node.path)
        # a box can be picked up and moved; the label must not eat the press
        rect.setFlag(QGraphicsRectItem.ItemIsMovable, True)
        rect.setFlag(QGraphicsRectItem.ItemIsSelectable, True)
        rect.setFlag(QGraphicsRectItem.ItemSendsGeometryChanges, True)
        rect.setCursor(Qt.OpenHandCursor)
        txt = self.scene.addSimpleText(node.text)
        f = QFont()
        f.setPointSizeF(8.6)
        txt.setFont(f)
        txt.setBrush(QBrush(_ink(base)))
        txt.setAcceptedMouseButtons(Qt.NoButton)
        br = txt.boundingRect()
        txt.setPos(node.rect.left() + 9, node.rect.center().y() - br.height() / 2.0)
        self._items[node.path] = (rect, txt)

    def _edge(self, a, b):
        item = self.scene.addPath(QPainterPath(), QPen(_edge(), 1.4))
        item.setZValue(-1)
        self._edges.append({"item": item, "a": a.path, "b": b.path})
        self._edge_path(self._edges[-1])

    def _edge_path(self, edge):
        """Recompute one edge from where its two boxes are now, so a moved box keeps it."""
        ia = self._items.get(edge["a"])
        ib = self._items.get(edge["b"])
        if not ia or not ib:
            return
        ra, rb = ia[0].sceneBoundingRect(), ib[0].sceneBoundingRect()
        p1 = QPointF(ra.right(), ra.center().y())
        p2 = QPointF(rb.left(), rb.center().y())
        mid = (p1.x() + p2.x()) / 2.0
        path = QPainterPath(p1)
        path.cubicTo(QPointF(mid, p1.y()), QPointF(mid, p2.y()), p2)
        edge["item"].setPath(path)

    def _update_edges(self):
        for e in self._edges:
            self._edge_path(e)

    # -- interaction ---------------------------------------------------
    def _click(self, ev):
        pos = self.view.mapToScene(ev.pos())
        for it in self.scene.items(pos):
            path = it.data(0)
            if path:
                QApplication.clipboard().setText(path)
                set_textT(self.status, "المسار اتنسخ: %s | path copied: %s" % (path, path))
                # NoDrag so the press moves the box itself; ScrollHandDrag would pan instead
                self.view.setDragMode(QGraphicsView.NoDrag)
                QGraphicsView.mousePressEvent(self.view, ev)
                return
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        QGraphicsView.mousePressEvent(self.view, ev)

    def _move(self, ev):
        QGraphicsView.mouseMoveEvent(self.view, ev)
        if self._edges and ev.buttons():
            self._update_edges()

    def _dblclick(self, ev):
        """Double-click a box that has children to fold or unfold that branch."""
        pos = self.view.mapToScene(ev.pos())
        for it in self.scene.items(pos):
            path = it.data(0)
            if path:
                node = next((n for n in self._nodes if n.path == path), None)
                if node is not None and node.nchild:
                    if path in self._collapsed:
                        self._collapsed.discard(path)
                    else:
                        self._collapsed.add(path)
                    self._render()
                return
        QGraphicsView.mouseDoubleClickEvent(self.view, ev)

    def find(self):
        needle = self.find_e.text().strip().lower()
        if not needle:
            set_textT(self.status, "اكتب شيئًا للبحث عنه | type something to search for")
            return
        hits = 0
        first = None
        for n in self._nodes:
            hit = needle in (n.key or "").lower() or needle in n.text.lower()
            items = self._items.get(n.path)
            if items:
                base = COL[n.kind]
                items[0].setBrush(QBrush(HILITE if hit else base.lighter(185)))
            if hit:
                hits += 1
                if first is None and items:
                    first = items[0]
        if first is not None:
            self.view.centerOn(first)          # a match you cannot see is not a match
            set_textT(self.status, "الحاويات المطابقة: %d من %d · اللوحة قفزت على أول واحد | "
                      "%d matching box(es) of %d · jumped to the first one"
                      % (hits, len(self._nodes), hits, len(self._nodes)))
        else:
            set_textT(self.status, "الصناديق المطابقة: %d من %d | %d matching box(es) of %d"
                      % (hits, len(self._nodes), hits, len(self._nodes)))

    def fit(self):
        if not self.scene.items():
            return
        self.view.fitInView(self.scene.itemsBoundingRect().adjusted(-20, -20, 20, 20),
                            Qt.KeepAspectRatio)
