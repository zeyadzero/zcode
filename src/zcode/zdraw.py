"""Z Draw pro: draw.io-style diagram editor.
Multi-select + rubber band, soft groups, undo/redo, snap grid + alignment guides,
align/distribute, corner resize, zoom/pan, copy/paste, straight/orthogonal/curved
routed connectors with arrowheads and labels, styles/properties panel, cloud/k8s/
DevOps/network icon library, swimlane containers, layers, templates, PNG/PDF/SVG/HTML
export, auto-build from project files. Pure PyQt, no dependencies."""
import copy
import json
import html
import math
import os
import re
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QGraphicsView, QGraphicsScene, QGraphicsItem,
                             QInputDialog, QFileDialog, QListWidget, QListWidgetItem,
                             QMessageBox, QComboBox, QColorDialog, QMenu, QTabWidget,
                             QToolBar, QAction, QCheckBox)
from PyQt5.QtCore import Qt, QRect, QRectF, QPointF
from .theme import ui
from .hint import need, say
from .i18n import T, set_textT
from PyQt5.QtGui import (QPainter, QPen, QColor, QBrush, QFont, QPainterPath,
                         QPolygonF, QImage, QPdfWriter, QPageSize)

# how much of the shape a label may use, for the kinds that are not rectangles
LABEL_INSET = {"cloud": (0.62, 0.44), "ellipse": (0.66, 0.58), "router": (0.60, 0.50),
               "lb": (0.66, 0.48), "diamond": (0.60, 0.50), "user": (0.90, 0.28),
               "server": (0.80, 0.80)}
CYLINDER_KINDS = ("database", "cache", "aws_rds", "azure_storage", "gcp_gcs", "aws_s3")

# kind, label, color, category, badge
PALETTE = [
    ("service", "Service | خدمة", "#61AFEF", "Generic", "SVC"),
    ("rect", "Rectangle | مستطيل", "#8A94B8", "Generic", ""),
    ("ellipse", "Ellipse | بيضاوي", "#8A94B8", "Generic", ""),
    ("diamond", "Decision | قرار", "#E8B33C", "Generic", ""),
    ("text", "Text | نص", "#5C6784", "Generic", ""),
    ("note", "Note | ملاحظة", "#5C6784", "Generic", "TXT"),
    ("user", "User | مستخدم", "#C678DD", "Generic", ""),
    ("container", "Docker container", "#3EB6D8", "DevOps", "DKR"),
    ("pod", "K8s pod", "#7A6FF0", "Kubernetes", "POD"),
    ("k8s_deploy", "K8s deployment", "#7A6FF0", "Kubernetes", "DPL"),
    ("k8s_svc", "K8s service", "#7A6FF0", "Kubernetes", "SVC"),
    ("k8s_ingress", "K8s ingress", "#7A6FF0", "Kubernetes", "ING"),
    ("jenkins", "CI / Jenkins", "#D24933", "DevOps", "CI"),
    ("git", "Git repo", "#F05033", "DevOps", "GIT"),
    ("terraform", "Terraform", "#7B42BC", "DevOps", "TF"),
    ("ansible", "Ansible", "#333333", "DevOps", "ANS"),
    ("monitor", "Monitoring | مراقبة", "#3EB489", "DevOps", "MON"),
    ("aws_ec2", "AWS EC2", "#FF9900", "AWS", "EC2"),
    ("aws_s3", "AWS S3", "#569A31", "AWS", "S3"),
    ("aws_lambda", "AWS Lambda", "#FF9900", "AWS", "λ"),
    ("aws_rds", "AWS RDS", "#527FFF", "AWS", "RDS"),
    ("azure_vm", "Azure VM", "#0078D4", "Azure", "VM"),
    ("azure_storage", "Azure Storage", "#0078D4", "Azure", "BLOB"),
    ("azure_func", "Azure Functions", "#0062AD", "Azure", "Fx"),
    ("gcp_gce", "GCP Compute", "#4285F4", "GCP", "GCE"),
    ("gcp_gcs", "GCP Storage", "#4285F4", "GCP", "GCS"),
    ("gcp_gke", "GCP GKE", "#4285F4", "GCP", "GKE"),
    ("database", "Database | قاعدة بيانات", "#E8B33C", "Data", "DB"),
    ("queue", "Queue | طابور", "#E06C75", "Data", "MQ"),
    ("cache", "Cache | ذاكرة وسيطة", "#E06C75", "Data", "RDS"),
    ("server", "Server | خادم", "#3EB489", "Network", "SRV"),
    ("router", "Router | راوتر", "#3EB489", "Network", "RTR"),
    ("switch", "Switch | محوّل شبكة", "#3EB489", "Network", "SW"),
    ("firewall", "Firewall | جدار الحماية", "#E06C75", "Network", "FW"),
    ("lb", "Load balancer | موازن حمل", "#3EB489", "Network", "LB"),
    ("cloud", "Cloud / Internet | سحابة / إنترنت", "#8A94B8", "Network", "NET"),
    ("vpc", "VPC box", "#8A94B8", "Containers", ""),
    ("subnet", "Subnet box", "#5C6784", "Containers", ""),
    ("sticky", "Sticky note | ملاحظة لاصقة", "#E8C547", "Generic", ""),
    ("frame", "Frame | إطار", "#7AA2F7", "Generic", ""),
]

SHAPE_DIMS = {"service": (140, 64), "container": (140, 64), "pod": (140, 64),
              "database": (110, 80), "cloud": (150, 80), "server": (120, 90),
              "user": (80, 90), "queue": (140, 60), "note": (150, 60),
              "vpc": (340, 240), "subnet": (260, 180), "text": (120, 36),
              "diamond": (120, 80), "ellipse": (130, 70), "rect": (140, 64),
              "router": (110, 70), "switch": (120, 60), "firewall": (120, 70),
              "lb": (130, 60), "cache": (110, 80), "sticky": (180, 140),
              "frame": (420, 300)}
# category headers: an ordinary word becomes Arabic alone, a technical name stays Latin alone.
CATEGORY_PAIRS = {"Generic": "Generic | عام", "Data": "Data | بيانات",
                  "Network": "Network | شبكة", "Containers": "Containers | حاويات"}
KIND_INFO = {k: (lbl, col, cat, badge) for k, lbl, col, cat, badge in PALETTE}
GRID = 10
_ICONLIB = None


def _iconlib():
    global _ICONLIB
    if _ICONLIB is None:
        from .iconpack import IconLib
        _ICONLIB = IconLib()
    return _ICONLIB


class ShapeItem(QGraphicsItem):
    def __init__(self, kind, label, x=0, y=0):
        super().__init__()
        self.kind = kind
        self.label = label
        self.w, self.h = SHAPE_DIMS.get(kind, (140, 64))
        self.color = KIND_INFO.get(kind, ("", "#61AFEF", "", ""))[1]
        self.layer = "default"
        self.group_id = None
        self.edges = []
        self.icon_id = None
        self.comments = []
        self._label_pt = 9
        self._resizing = False
        self._frame_anchor = QPointF(x, y)
        self._moving_kids = False
        if kind == "frame":
            # a frame sits behind the items it holds
            self.setZValue(-5)
        self.setPos(x, y)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        if kind in ("vpc", "subnet"):
            self.setZValue(-3)

    def boundingRect(self):
        m = 14
        return QRectF(-self.w / 2 - m, -self.h / 2 - m, self.w + 2 * m, self.h + 2 * m)

    def _handle_rect(self):
        return QRectF(self.w / 2 - 4, self.h / 2 - 4, 12, 12)

    def _path(self):
        w, h = self.w / 2, self.h / 2
        p = QPainterPath()
        k = self.kind
        if k in ("database", "cache", "aws_rds", "azure_storage", "gcp_gcs", "aws_s3"):
            p.addEllipse(-w, -h, self.w, 18)
            p.moveTo(-w, -h + 9)
            p.lineTo(-w, h - 9)
            p.arcTo(-w, h - 18, self.w, 18, 180, 180)
            p.lineTo(w, -h + 9)
        elif k == "cloud":
            p.addEllipse(-w * 0.6, -h * 0.5, w * 1.2, h * 0.8)
            p.addEllipse(-w, -h * 0.2, w, h * 0.7)
            p.addEllipse(0, -h * 0.2, w, h * 0.7)
        elif k == "user":
            p.addEllipse(-14, -h, 28, 28)
            p.moveTo(0, -h + 28); p.lineTo(0, h - 20)
            p.moveTo(-20, -h + 44); p.lineTo(20, -h + 44)
            p.moveTo(0, h - 20); p.lineTo(-16, h)
            p.moveTo(0, h - 20); p.lineTo(16, h)
        elif k == "server":
            for i in range(3):
                p.addRoundedRect(-w, -h + i * (self.h / 3 + 3), self.w, self.h / 3, 4, 4)
        elif k == "diamond":
            p.moveTo(0, -h); p.lineTo(w, 0); p.lineTo(0, h); p.lineTo(-w, 0); p.closeSubpath()
        elif k == "ellipse":
            p.addEllipse(-w, -h, self.w, self.h)
        elif k == "router":
            p.addEllipse(-w, -h, self.w, self.h)
            p.moveTo(-w * 0.5, 0); p.lineTo(w * 0.5, 0)
            p.moveTo(0, -h * 0.5); p.lineTo(0, h * 0.5)
        elif k == "switch":
            p.addRect(-w, -h, self.w, self.h)
            p.moveTo(-w * 0.6, -h * 0.3); p.lineTo(w * 0.6, -h * 0.3)
            p.moveTo(-w * 0.6, h * 0.3); p.lineTo(w * 0.6, h * 0.3)
        elif k == "firewall":
            p.addRect(-w, -h, self.w, self.h)
            bh = self.h / 3
            for r in range(3):
                off = 0 if r % 2 == 0 else self.w / 4
                p.moveTo(-w + off, -h + r * bh); p.lineTo(-w + off, -h + (r + 1) * bh)
                p.moveTo(-w, -h + r * bh); p.lineTo(w, -h + r * bh)
        elif k == "lb":
            p.addEllipse(-w * 0.4, -h * 0.5, w * 0.8, h * 0.5)
            p.moveTo(-w * 0.5, h * 0.5); p.lineTo(0, 0)
            p.moveTo(w * 0.5, h * 0.5); p.lineTo(0, 0)
        else:
            r = 10 if k in ("container", "pod", "k8s_deploy") else 4
            p.addRoundedRect(-w, -h, self.w, self.h, r, r)
        return p

    def paint(self, p, _opt, _w):
        self._paint_body(p, _opt, _w)
        self._paint_comment_badge(p)

    def _paint_comment_badge(self, p):
        """An open comment shows as a small bubble on the item's top-right corner,
        whatever kind it is (row 41). Resolved comments leave no mark."""
        open_count = len([c for c in self.comments if not c.get("resolved")])
        if not open_count:
            return
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.w / 2 - 18, -self.h / 2 - 10, 26, 20)
        p.setPen(QPen(QColor("#2B2B2B"), 1.0))
        p.setBrush(QBrush(QColor(ui().get("accent", "#7AA2F7"))))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(QPen(QColor("#101418")))
        f = QFont()
        f.setPointSize(8)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, str(open_count))

    def _paint_body(self, p, _opt, _w):
        p.setRenderHint(QPainter.Antialiasing)
        if self.kind == "icon" and self.icon_id:
            from .iconpack import IconLib
            pm = _iconlib().pixmap(self.icon_id, int(min(self.w, self.h)))
            if not pm.isNull():
                p.drawPixmap(int(-self.w / 2), int(-self.h / 2), pm)
            if self.isSelected():
                p.setPen(QPen(QColor(ui().get("accent", "#7AA2F7")), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h))
                p.setBrush(QBrush(QColor(ui().get("accent", "#7AA2F7"))))
                p.drawRect(self._handle_rect())
            p.setPen(QPen(QColor(ui()["text"])))
            f = QFont(); f.setPointSize(9); f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(-self.w / 2 - 10, self.h / 2 + 2, self.w + 20, 20),
                       Qt.AlignCenter, self.label)
            return
        if self.kind == "sticky":
            # A sticky is paper, not a node (row 41): a solid sheet with a soft edge
            # and text that wraps inside it, so it reads as something written on
            # rather than a box with a badge. Everything else on the canvas is
            # untouched - this branch returns before the shared node drawing.
            p.setPen(QPen(QColor(self.color).darker(118), 1.4))
            p.setBrush(QBrush(QColor(self.color)))
            p.drawRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h))
            p.setPen(QPen(QColor("#2B2B2B")))
            f = QFont()
            f.setPointSize(9)
            p.setFont(f)
            p.drawText(QRectF(-self.w / 2 + 9, -self.h / 2 + 9, self.w - 18, self.h - 18),
                       Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.label)
            if self.isSelected():
                p.setPen(QPen(QColor(ui().get("accent", "#7AA2F7")), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h))
                p.setBrush(QBrush(QColor(ui().get("accent", "#7AA2F7"))))
                p.drawRect(self._handle_rect())
            return
        if self.kind == "frame":
            # A frame is a container, not a node (row 41): a tinted area with a
            # dashed edge and a title band, drawn behind its contents. Like the
            # sticky it returns before the shared node drawing, so nothing that
            # already existed is drawn any differently.
            c = QColor(self.color)
            fill = QColor(c)
            fill.setAlpha(26)
            p.setPen(QPen(c, 1.6, Qt.DashLine))
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h), 6, 6)
            p.setPen(QPen(QColor(ui().get("text", "#D8DEE9"))))
            f = QFont()
            f.setPointSize(10)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(-self.w / 2 + 10, -self.h / 2 + 6, self.w - 20, 22),
                       Qt.AlignLeft | Qt.AlignVCenter, self.label)
            if self.isSelected():
                p.setPen(QPen(QColor(ui().get("accent", "#7AA2F7")), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h))
                p.setBrush(QBrush(QColor(ui().get("accent", "#7AA2F7"))))
                p.drawRect(self._handle_rect())
            return
        swim = self.kind in ("vpc", "subnet")
        sel = self.isSelected()
        pen = QPen(QColor(self.color), 2.5 if sel else 1.8)
        if swim:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        if self.kind != "user":
            p.setBrush(QBrush(QColor(self.color + ("10" if swim else "22"))))
        p.drawPath(self._path())
        badge = KIND_INFO.get(self.kind, ("", "", "", ""))[3]
        if badge and not swim:
            p.setPen(QPen(QColor(self.color)))
            f = QFont(); f.setPointSize(7); f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(-self.w / 2 + 4, -self.h / 2 + 2, 44, 14), Qt.AlignLeft, badge)
        p.setPen(QPen(QColor(ui()["text"])))
        f = QFont(); f.setPointSize(9); f.setBold(not swim)
        p.setFont(f)
        if swim:
            p.drawText(QRectF(-self.w / 2 + 8, -self.h / 2 + 4, self.w - 16, 22),
                       Qt.AlignLeft | Qt.AlignTop, self.label)
        else:
            ly = self.h / 2 + 16 if self.kind in ("user", "server") else 0
            # a rounded or pointed shape is not a rectangle, so the label gets the box
            # that fits inside it and the font shrinks until the words fit (row 41).
            # Rectangular kinds keep the box and the size they always had.
            inset = LABEL_INSET.get(self.kind)
            if inset is None and self.kind in CYLINDER_KINDS:
                inset = (0.80, 0.50)
            if inset:
                bw, bh2 = self.w * inset[0], self.h * inset[1]
                size = 9
                while size > 6:
                    f.setPointSize(size)
                    p.setFont(f)
                    br = p.fontMetrics().boundingRect(
                        QRect(0, 0, int(bw), int(bh2)), Qt.AlignCenter | Qt.TextWordWrap, self.label)
                    if br.height() <= bh2:
                        break
                    size -= 1
                f.setPointSize(size)
                p.setFont(f)
                self._label_pt = size
                p.drawText(QRectF(-bw / 2, -bh2 / 2 + ly, bw, bh2),
                           Qt.AlignCenter | Qt.TextWordWrap, self.label)
            else:
                self._label_pt = 9
                p.drawText(QRectF(-self.w / 2 - 10, -self.h / 2 + ly, self.w + 20, self.h),
                           Qt.AlignCenter | Qt.TextWordWrap, self.label)
        if sel:
            p.setPen(QPen(QColor(ui().get("accent", "#7AA2F7")), 1.4))
            p.setBrush(QBrush(QColor(ui().get("accent", "#7AA2F7"))))
            p.drawRect(self._handle_rect())

    def frame_rect(self):
        return QRectF(self.pos().x() - self.w / 2, self.pos().y() - self.h / 2, self.w, self.h)

    def frame_members(self):
        """The items a frame holds: those whose centre is inside it, minus any that
        belong to a smaller frame nested inside it, so nothing moves twice."""
        sc = self.scene()
        if sc is None:
            return []
        frames = [i for i in sc.items() if isinstance(i, ShapeItem) and i.kind == "frame"]
        out = []
        for it in sc.items():
            if not isinstance(it, ShapeItem) or it.kind == "frame" or it is self:
                continue
            c = it.pos()
            if not self.frame_rect().contains(c):
                continue
            inside = [f for f in frames if f.frame_rect().contains(c)]
            if inside and min(inside, key=lambda f: f.w * f.h) is not self:
                continue
            out.append(it)
        return out

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            sc = self.scene()
            panel = getattr(sc, "panel", None) if sc else None
            if panel and panel.snap_on and not self._resizing:
                value = QPointF(round(value.x() / GRID) * GRID, round(value.y() / GRID) * GRID)
            if panel:
                panel.pending_guides = True
        elif change == QGraphicsItem.ItemPositionHasChanged:
            for e in self.edges:
                e.update_line()
            sc0 = self.scene()
            if sc0 is not None and getattr(sc0, "panel", None) is not None:
                cv = getattr(sc0.panel, "canvas", None)
                if cv is not None:
                    cv.grow_scene()
            if self.kind == "frame" and not self._moving_kids:
                d = self.pos() - self._frame_anchor
                self._frame_anchor = self.pos()
                if not d.isNull():
                    self._moving_kids = True
                    try:
                        for it in self.frame_members():
                            it.setPos(it.pos() + d)
                    finally:
                        self._moving_kids = False
        return super().itemChange(change, value)

    def mousePressEvent(self, ev):
        if self.isSelected() and self._handle_rect().contains(ev.pos()):
            self._resizing = True
            self._rz_start = (ev.pos(), self.w, self.h)
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._resizing:
            d = ev.pos() - self._rz_start[0]
            self.prepareGeometryChange()
            self.w = max(50, self._rz_start[1] + d.x() * 2)
            self.h = max(28, self._rz_start[2] + d.y() * 2)
            for e in self.edges:
                e.update_line()
            sc1 = self.scene()
            if sc1 is not None and getattr(sc1, "panel", None) is not None:
                cv1 = getattr(sc1.panel, "canvas", None)
                if cv1 is not None:
                    cv1.grow_scene()
            self.update()
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._resizing:
            self._resizing = False
            sc = self.scene()
            if sc and getattr(sc, "panel", None):
                sc.panel.commit_undo()
            ev.accept()
            return
        super().mouseReleaseEvent(ev)


class Edge(QGraphicsItem):
    """Connector between two shapes. style: straight | ortho | curved."""
    def __init__(self, a, b, label="", style="straight", color=""):
        super().__init__()
        self.a, self.b, self.label = a, b, label
        self.style = style
        self.color = color
        a.edges.append(self)
        b.edges.append(self)
        self.setZValue(-1)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.update_line()

    def update_line(self):
        self.prepareGeometryChange()
        self._p1, self._p2 = self.a.pos(), self.b.pos()
        self._path = self._route()

    def _route(self):
        p1, p2 = self._p1, self._p2
        path = QPainterPath(p1)
        if self.style == "ortho":
            if abs(p2.x() - p1.x()) > abs(p2.y() - p1.y()):
                mx = (p1.x() + p2.x()) / 2
                path.lineTo(mx, p1.y()); path.lineTo(mx, p2.y()); path.lineTo(p2)
            else:
                my = (p1.y() + p2.y()) / 2
                path.lineTo(p1.x(), my); path.lineTo(p2.x(), my); path.lineTo(p2)
        elif self.style == "curved":
            dx = (p2.x() - p1.x()) / 2
            path.cubicTo(QPointF(p1.x() + dx, p1.y()), QPointF(p2.x() - dx, p2.y()), p2)
        else:
            path.lineTo(p2)
        return path

    def boundingRect(self):
        return self._path.boundingRect().adjusted(-20, -20, 20, 20)

    def shape(self):
        from PyQt5.QtGui import QPainterPathStroker
        st = QPainterPathStroker(); st.setWidth(12)
        return st.createStroke(self._path)

    def _end_segment(self):
        """Direction of the last segment for the arrowhead."""
        if self.style == "ortho":
            p1, p2 = self._p1, self._p2
            if abs(p2.x() - p1.x()) > abs(p2.y() - p1.y()):
                prev = QPointF((p1.x() + p2.x()) / 2, p2.y())
            else:
                prev = QPointF(p2.x(), (p1.y() + p2.y()) / 2)
            return prev, p2
        return self._p1, self._p2

    def paint(self, p, _opt, _w):
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(self.color) if self.color else QColor(ui()["dim"])
        if self.isSelected():
            col = QColor(ui().get("accent", "#7AA2F7"))
        p.setPen(QPen(col, 2.2 if self.isSelected() else 1.8))
        p.setBrush(Qt.NoBrush)
        p.drawPath(self._path)
        prev, tip = self._end_segment()
        dx, dy = tip.x() - prev.x(), tip.y() - prev.y()
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        tipx = tip.x() - ux * (self.b.w / 2 + 4)
        tipy = tip.y() - uy * (self.b.h / 2 + 4)
        left = QPointF(tipx - ux * 12 - uy * 6, tipy - uy * 12 + ux * 6)
        right = QPointF(tipx - ux * 12 + uy * 6, tipy - uy * 12 - ux * 6)
        p.setBrush(QBrush(col))
        p.drawPolygon(QPolygonF([QPointF(tipx, tipy), left, right]))
        if self.label:
            p.setPen(QPen(QColor(ui()["text"])))
            f = QFont(); f.setPointSize(8)
            p.setFont(f)
            mid = self._path.pointAtPercent(0.5)
            p.drawText(QPointF(mid.x(), mid.y() - 6), self.label)

    def mouseDoubleClickEvent(self, ev):
        self._build_style_menu().exec_(ev.screenPos())

    def _build_style_menu(self):
        """Row 162: built here, shown by the double click, so a rig can press a style."""
        menu = QMenu()
        for s in ("straight", "ortho", "curved"):
            menu.addAction("style: " + s, lambda st=s: self._set_style(st))
        menu.addAction(T("edit label | تسمية الوصلة"), self._edit_label)
        return menu

    def _set_style(self, st):
        self.style = st
        self.update_line()
        self.update()
        sc = self.scene()
        if sc and getattr(sc, "panel", None):
            sc.panel.commit_undo()

    def _edit_label(self):
        lbl, ok = QInputDialog.getText(None, "edge label | تسمية الوصلة", "label:", text=self.label)
        if ok:
            self.label = lbl
            self.update()


class DrawCanvas(QGraphicsView):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self._scene = QGraphicsScene(self)
        self._scene.panel = panel
        # the rect below is the starting size only: grow_scene() stretches it with the
        # content, so the canvas is not a fixed 4,800x3,600 box (row 41)
        self._scene.setSceneRect(-2400, -1800, 4800, 3600)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self._connect_src = None
        self._panning = False
        self._pre_drag = None
        self.refresh_theme()

    def grow_scene(self):
        """Stretch the scene rect to hold the content plus a margin, and never shrink it.

        Without this the canvas is clamped to the 4,800x3,600 rect it starts with, which
        is what the row measured. There is still a rect, because the scrollbars are driven
        by one, but it follows the drawing instead of capping it."""
        r = self._scene.itemsBoundingRect().adjusted(-2400, -1800, 2400, 1800)
        r = r.united(self._scene.sceneRect())
        if r != self._scene.sceneRect():
            self._scene.setSceneRect(r)

    def refresh_theme(self):
        from .theme import ui as _ui
        self.setStyleSheet("background:%s;border:none;" % _ui()["editor_bg"])
        self._scene.update()

    # ---------- zoom (clamped: unbounded zoom made the grid loop draw millions of lines) ----------
    ZOOM_MIN, ZOOM_MAX = 0.1, 8.0

    def scale(self, sx, sy=None):
        sy = sx if sy is None else sy
        cur = self.transform().m11()
        new = min(self.ZOOM_MAX, max(self.ZOOM_MIN, cur * sx))
        if cur > 0 and abs(new - cur) > 1e-9:
            f = new / cur
            super().scale(f, f)

    # ---------- grid + guides ----------
    def drawBackground(self, p, rect):
        super().drawBackground(p, rect)
        if not self.panel.grid_on:
            return
        p.setPen(QPen(QColor(ui()["dim"] + "33"), 0.5))
        step = GRID * 4
        if step * self.transform().m11() < 6:
            return  # grid would be a smear and cost thousands of lines
        rect = rect.intersected(self._scene.sceneRect().adjusted(-400, -400, 400, 400))
        x = int(rect.left()) - (int(rect.left()) % step)
        while x < rect.right():
            p.drawLine(x, int(rect.top()), x, int(rect.bottom())); x += step
        y = int(rect.top()) - (int(rect.top()) % step)
        while y < rect.bottom():
            p.drawLine(int(rect.left()), y, int(rect.right()), y); y += step

    def drawForeground(self, p, rect):
        guides = self._compute_guides()
        if guides:
            pen = QPen(QColor("#E06C75"), 1, Qt.DashLine)
            p.setPen(pen)
            for g in guides:
                # QPointF, not raw floats: drawLine(int, int, int, int) rejects a float
                # coordinate and the guide silently never drew (found on the mind-map frame)
                if g[0] == "v":
                    p.drawLine(QPointF(g[1], g[2]), QPointF(g[1], g[3]))
                else:
                    p.drawLine(QPointF(g[2], g[1]), QPointF(g[3], g[1]))

    def _compute_guides(self):
        sel = [i for i in self._scene.selectedItems() if isinstance(i, ShapeItem)]
        if not sel or not getattr(self.panel, "pending_guides", False):
            return []
        others = [i for i in self.panel.items() if i not in sel]
        guides = []
        for s in sel:
            cx, cy = s.pos().x(), s.pos().y()
            for o in others:
                if abs(o.pos().x() - cx) < 4:
                    guides.append(("v", cx, min(cy, o.pos().y()) - 60, max(cy, o.pos().y()) + 60))
                if abs(o.pos().y() - cy) < 4:
                    guides.append(("h", cy, min(cx, o.pos().x()) - 60, max(cx, o.pos().x()) + 60))
        return guides[:6]

    # ---------- mouse ----------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_start = ev.pos()
            self.setCursor(Qt.ClosedHandCursor)
            ev.accept()
            return
        item = self.itemAt(ev.pos())
        if self.panel.connect_mode and isinstance(item, ShapeItem):
            if self._connect_src is None:
                self._connect_src = item
                item.setSelected(True)
            else:
                lbl, ok = QInputDialog.getText(self, "تسمية الوصلة | edge label", "label (optional): | التسمية (اختيارية):")
                if self._connect_src is not item:
                    self._scene.addItem(Edge(self._connect_src, item, lbl if ok else ""))
                    self.panel.commit_undo()
                self._connect_src.setSelected(False)
                self._connect_src = None
                self.panel.set_connect(False)
            return
        if isinstance(item, ShapeItem) and item.group_id and not (ev.modifiers() & Qt.ControlModifier):
            for s in self.panel.items():
                if s.group_id == item.group_id:
                    s.setSelected(True)
        if isinstance(item, (ShapeItem, Edge)):
            self._pre_drag = self.panel.to_model()
        self.panel.pending_guides = True
        super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            ev.accept()
            return
        super().mouseReleaseEvent(ev)
        self.panel.pending_guides = False
        if self._pre_drag is not None:
            if self._pre_drag != self.panel.to_model():
                self.panel.push_undo(self._pre_drag)
            self._pre_drag = None
        self.viewport().update()

    def mouseMoveEvent(self, ev):
        if self._panning:
            d = ev.pos() - self._pan_start
            self._pan_start = ev.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            ev.accept()
            return
        super().mouseMoveEvent(ev)
        if getattr(self.panel, "pending_guides", False):
            self.viewport().update()

    def wheelEvent(self, ev):
        factor = 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    # ---------- keys + context ----------
    def keyPressEvent(self, ev):
        k, m = ev.key(), ev.modifiers()
        if k == Qt.Key_Delete:
            self.panel.delete_selected()
        elif k == Qt.Key_Z and m & Qt.ControlModifier:
            self.panel.undo()
        elif k in (Qt.Key_Y,) and m & Qt.ControlModifier:
            self.panel.redo()
        elif k == Qt.Key_C and m & Qt.ControlModifier:
            self.panel.copy_selected()
        elif k == Qt.Key_V and m & Qt.ControlModifier:
            self.panel.paste()
        elif k == Qt.Key_G and m & Qt.ControlModifier and not (m & Qt.ShiftModifier):
            self.panel.group_selected()
        elif k == Qt.Key_G and m & Qt.ControlModifier and (m & Qt.ShiftModifier):
            self.panel.ungroup_selected()
        elif k == Qt.Key_A and m & Qt.ControlModifier:
            for it in self.panel.items() + self.panel.edges():
                if it.isVisible():
                    it.setSelected(True)
        elif ev.key() == Qt.Key_Plus and m & Qt.ControlModifier:
            self.scale(1.15, 1.15)
        elif ev.key() == Qt.Key_Minus and m & Qt.ControlModifier:
            self.scale(1 / 1.15, 1 / 1.15)
        else:
            super().keyPressEvent(ev)

    def contextMenuEvent(self, ev):
        self._build_context_menu(self.itemAt(ev.pos())).exec_(ev.globalPos())

    def _build_context_menu(self, item):
        """Row 162: built here, shown by contextMenuEvent, so a rig can press the real actions."""
        menu = QMenu(self)
        if isinstance(item, ShapeItem):
            menu.addAction(T("rename | إعادة تسمية"), lambda: self.panel.rename_item(item))
            menu.addAction(T("comment... | تعليق"), lambda: self.panel.add_comment_to(item))
            menu.addAction(T("color... | لون"), lambda: self.panel.color_item(item))
            menu.addSeparator()
            am = menu.addMenu("align | محاذاة")
            for key, lbl in (("left", "left | يسار"), ("center", "center | نص"),
                             ("right", "right | يمين"), ("top", "top | أعلى"),
                             ("middle", "middle | وسط"), ("bottom", "bottom | أسفل")):
                am.addAction(lbl, lambda kk=key: self.panel.align_selected(kk))
            am.addAction(T("distribute H | توزيع أفقي"), lambda: self.panel.distribute_selected("h"))
            am.addAction(T("distribute V | توزيع رأسي"), lambda: self.panel.distribute_selected("v"))
            menu.addAction(T("group | تجميع Ctrl+G"), self.panel.group_selected)
            menu.addAction(T("ungroup | فك التجميع"), self.panel.ungroup_selected)
            lm = menu.addMenu("layer | طبقة")
            for lay in self.panel.layer_names():
                lm.addAction(lay, lambda ln=lay: self.panel.set_layer(item, ln))
            menu.addSeparator()
            menu.addAction(T("delete | حذف"), self.panel.delete_selected)
        else:
            menu.addAction(T("paste | لصق  Ctrl+V"), self.panel.paste)
            menu.addAction(T("select all | تحديد الكل  Ctrl+A"), lambda: [
                it.setSelected(True) for it in self.panel.items()])
            menu.addSeparator()
            menu.addAction(T("zoom fit | ملاءمة"), self.panel.zoom_fit)
            # the pair has to resolve to the canvas's language like every other action here
            menu.addAction(T("zoom reset 100% | إعادة التكبير ١٠٠٪"), lambda: self.resetTransform())
        return menu


TEMPLATES = {
    "3-tier web app": {
        "items": [
            {"kind": "user", "label": "User", "x": -320, "y": -60},
            {"kind": "lb", "label": "Load Balancer", "x": -120, "y": -60},
            {"kind": "service", "label": "Web x2", "x": 80, "y": -140},
            {"kind": "service", "label": "API", "x": 80, "y": 20},
            {"kind": "database", "label": "PostgreSQL", "x": 300, "y": -60},
            {"kind": "cache", "label": "Redis", "x": 300, "y": 60},
        ],
        "edges": [{"a": 0, "b": 1}, {"a": 1, "b": 2, "label": "http"},
                  {"a": 1, "b": 3}, {"a": 3, "b": 4, "label": "sql"},
                  {"a": 3, "b": 5, "label": "cache"}],
    },
    "k8s microservices": {
        "items": [
            {"kind": "cloud", "label": "Internet", "x": -340, "y": 0},
            {"kind": "k8s_ingress", "label": "Ingress", "x": -140, "y": 0},
            {"kind": "k8s_svc", "label": "frontend svc", "x": 60, "y": -100},
            {"kind": "k8s_svc", "label": "api svc", "x": 60, "y": 60},
            {"kind": "k8s_deploy", "label": "frontend deploy", "x": 280, "y": -100},
            {"kind": "k8s_deploy", "label": "api deploy", "x": 280, "y": 60},
            {"kind": "database", "label": "StatefulSet DB", "x": 460, "y": 60},
        ],
        "edges": [{"a": 0, "b": 1}, {"a": 1, "b": 2}, {"a": 1, "b": 3},
                  {"a": 2, "b": 4}, {"a": 3, "b": 5}, {"a": 5, "b": 6, "style": "ortho"}],
    },
    "CI/CD pipeline": {
        "items": [
            {"kind": "git", "label": "Git repo", "x": -400, "y": 0},
            {"kind": "jenkins", "label": "CI build", "x": -200, "y": 0},
            {"kind": "container", "label": "Docker image", "x": 0, "y": 0},
            {"kind": "pod", "label": "K8s deploy", "x": 200, "y": 0},
            {"kind": "monitor", "label": "Monitoring | مراقبة", "x": 400, "y": 0},
        ],
        "edges": [{"a": 0, "b": 1, "label": "push"}, {"a": 1, "b": 2, "label": "build"},
                  {"a": 2, "b": 3, "label": "deploy"}, {"a": 3, "b": 4, "label": "metrics"}],
    },
    "VPC network": {
        "items": [
            {"kind": "vpc", "label": "VPC 10.0.0.0/16", "x": 0, "y": 0},
            {"kind": "subnet", "label": "public subnet", "x": -80, "y": -60},
            {"kind": "subnet", "label": "private subnet", "x": -80, "y": 80},
            {"kind": "cloud", "label": "Internet", "x": -380, "y": -60},
            {"kind": "router", "label": "IGW", "x": -240, "y": -60},
            {"kind": "server", "label": "bastion", "x": -80, "y": -70},
            {"kind": "aws_ec2", "label": "app EC2", "x": -80, "y": 70},
            {"kind": "aws_rds", "label": "RDS", "x": 90, "y": 80},
        ],
        "edges": [{"a": 3, "b": 4}, {"a": 4, "b": 5, "style": "ortho"},
                  {"a": 6, "b": 7, "label": "sql", "style": "curved"}],
    },
}


class DrawPanel(QWidget):
    def __init__(self, get_cwd=None, parent=None):
        super().__init__()
        self._file = None
        self.get_cwd = get_cwd or (lambda: os.path.expanduser("~"))
        self.connect_mode = False
        self.grid_on = True
        self.snap_on = True
        self.pending_guides = False
        self._undo, self._redo = [], []
        self._clipboard = None
        self._group_seq = 0

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # left: shape library by category
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(4, 4, 4, 4)
        self.side_tabs = QTabWidget()
        shapes_w = QWidget()
        shl = QVBoxLayout(shapes_w)
        shl.setContentsMargins(0, 0, 0, 0)
        shl.addWidget(QLabel(T("المكتبة | library")))
        self.pal = QListWidget()
        seen = []
        for kind, label, color, cat, _b in PALETTE:
            if cat not in seen:
                seen.append(cat)
                hdr = QListWidgetItem("— " + T(CATEGORY_PAIRS.get(cat, cat)) + " —")
                hdr.setFlags(Qt.NoItemFlags)
                hdr.setForeground(QColor(ui()["dim"]))
                self.pal.addItem(hdr)
            it = QListWidgetItem(T(label))
            it.setData(Qt.UserRole, kind)
            it.setForeground(QColor(color))
            self.pal.addItem(it)
        self.pal.itemDoubleClicked.connect(self._add_shape)
        shl.addWidget(self.pal, 1)
        shl.addWidget(QLabel(T("انقر مرتين للإضافة | double-click adds")))
        self.side_tabs.addTab(shapes_w, T("أشكال | Shapes"))
        self.side_tabs.addTab(self._build_icons_tab(), T("أيقونات | Icons"))
        sl.addWidget(self.side_tabs, 1)
        side.setMaximumWidth(210)
        lay.addWidget(side)

        # center: toolbar + canvas
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        tb = QToolBar()
        tb.setIconSize(tb.iconSize())
        def act(text, fn, checkable=False, checked=False, tip=""):
            a = QAction(text, self)
            a.setCheckable(checkable)
            if checkable:
                a.setChecked(checked)
                a.toggled.connect(fn)
            else:
                a.triggered.connect(fn)
            if tip:
                a.setToolTip(tip)
            tb.addAction(a)
            return a
        act("↶", self.undo, tip="undo | تراجع Ctrl+Z")
        act("↷", self.redo, tip="redo | إعادة Ctrl+Y")
        tb.addSeparator()
        self.conn_act = act("⇄", self.set_connect, checkable=True, tip="connect | وصّل عنصرين")
        act("copy | نسخ", self.copy_selected, tip="copy | نسخ Ctrl+C")
        act("paste | لصق", self.paste, tip="paste | لصق Ctrl+V")
        act("group | جمّع", self.group_selected, tip="group | تجميع Ctrl+G")
        act("ungrp | فك التجميع", self.ungroup_selected, tip="ungroup | فك التجميع  Ctrl+Shift+G")
        act("del | مسح", self.delete_selected, tip="delete | حذف Del")
        tb.addSeparator()
        act("grid | شبكة", self._toggle_grid, checkable=True, checked=True, tip="show grid")
        act("snap | التصاق", self._toggle_snap, checkable=True, checked=True, tip="snap to grid")
        tb.addSeparator()
        act("open | فتح", self.open_diagram, tip="open .zdraw/.drawio/.xml/.mmd | فتح ملف")
        act("save | حفظ", self.save_diagram, tip="save | احفظ Ctrl+S")
        act("save as | حفظ باسم", self.save_diagram_as, tip="save as .zdraw or .drawio | حفظ كـ")
        tb.addSeparator()
        act("z+", lambda: self._zoom_by(1.2))
        act("z-", lambda: self._zoom_by(1 / 1.2))
        act("fit | ملاءمة", self.zoom_fit)
        act("present | عرض", self.start_present, tip="present the frames one by one | اعرض الفريمات واحدة واحدة")
        tb.addSeparator()
        act("auto | تلقائي", self.auto_build, tip="auto-build from project | ابني من المشروع")
        act("layout | ترتيب", self.auto_layout, tip="lay the drawing out by its own connectors | رتّب العناصر على الوصلات")
        act("mind map | خريطة ذهنية", self.mind_map, tip="a radial map around the selected shape | خريطة حوالين العنصر المحدد")
        self.tpl = QComboBox()
        self.tpl.addItem("template... | قالب")
        # the template key indexes TEMPLATES, so it stays English in the data and
        # the item shows both languages: an Arabic window listed "3-tier web app"
        # and "VPC network" as bare English
        _TPL_AR = {"3-tier web app": "تطبيق ويب ٣ طبقات", "VPC network": "شبكة VPC"}
        for _k in sorted(TEMPLATES):
            self.tpl.addItem("%s | %s" % (_k, _TPL_AR.get(_k, _k)), _k)
        self.tpl.activated.connect(self._load_template)
        tb.addWidget(self.tpl)
        ml.addWidget(tb)
        self.canvas = DrawCanvas(self)
        ml.addWidget(self.canvas, 1)
        # presentation bar (row 41): shown only while presenting, so it cannot
        # change how the canvas behaves for anyone who never presses «عرض»
        self.present_bar = QWidget()
        pb = QHBoxLayout(self.present_bar)
        pb.setContentsMargins(4, 2, 4, 2)
        self.present_label = QLabel("")
        pb.addWidget(self.present_label, 1)
        for txt, fn in (("السابق | prev", self.present_prev), ("التالي | next", self.present_next),
                        ("إنهاء | exit", self.present_exit)):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            pb.addWidget(b)
        self.present_bar.setVisible(False)
        ml.addWidget(self.present_bar)
        lay.addWidget(mid, 1)

        # right: properties + layers + export
        right = QWidget()
        # wide enough for the three tabs (props / layers / comments) to fit: at 210 the
        # last one was cut 32 px past the panel edge, which is what the frame showed
        right.setMinimumWidth(290)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(4, 4, 4, 4)
        rtabs = QTabWidget()
        props = QWidget()
        pl = QVBoxLayout(props)
        pl.addWidget(QLabel(T("الخصائص | properties")))
        self.p_label = QLabel("—")
        pl.addWidget(self.p_label)
        rn = QPushButton("rename | إعادة تسمية")
        rn.clicked.connect(lambda: self._for_selected(self.rename_item))
        pl.addWidget(rn)
        cc = QPushButton("fill color... | لون التعبئة")
        cc.clicked.connect(lambda: self._for_selected(self.color_item))
        pl.addWidget(cc)
        pl.addWidget(QLabel(T("connector style | نمط السهم:")))
        self.edge_style = QComboBox()
        self.edge_style.addItems(["straight | مستقيم", "ortho | معقوف", "curved | منحني"])
        self.edge_style.currentTextChanged.connect(self._set_selected_edge_style)
        pl.addWidget(self.edge_style)
        el = QPushButton("edge label... | تسمية الوصلة")
        el.clicked.connect(self._edit_selected_edge_label)
        pl.addWidget(el)
        pl.addStretch(1)
        rtabs.addTab(props, "خصائص | Props")
        layers_w = QWidget()
        ll = QVBoxLayout(layers_w)
        self.layer_list = QListWidget()
        self.layer_list.itemChanged.connect(self._layer_toggled)
        ll.addWidget(self.layer_list, 1)
        addl = QPushButton("new layer | طبقة جديدة")
        addl.clicked.connect(self._new_layer)
        ll.addWidget(addl)
        rtabs.addTab(layers_w, "طبقات | Layers")
        cm = QWidget()
        cl = QVBoxLayout(cm)
        self.cmt_list = QListWidget()
        cl.addWidget(self.cmt_list, 1)
        badd = QPushButton("add comment | إضافة تعليق")
        badd.clicked.connect(self._add_comment_selected)
        cl.addWidget(badd)
        bres = QPushButton("resolve | تم")
        bres.clicked.connect(self._resolve_comment)
        cl.addWidget(bres)
        rtabs.addTab(cm, "تعليقات | Comments")
        rtabs.currentChanged.connect(lambda _i: self._refresh_comments())
        # if a future label is longer, scroll instead of silently clipping a tab
        rtabs.setUsesScrollButtons(True)
        rl.addWidget(rtabs, 1)
        ex = QPushButton("PNG | صورة")
        ex.clicked.connect(self.export_png)
        rl.addWidget(ex)
        ex2 = QPushButton("PDF")
        ex2.clicked.connect(self.export_pdf)
        rl.addWidget(ex2)
        ex3 = QPushButton("SVG متحرك | animated SVG")
        ex3.clicked.connect(lambda: self.export_svg(False))
        rl.addWidget(ex3)
        ex4 = QPushButton("HTML تفاعلي | interactive HTML")
        ex4.clicked.connect(lambda: self.export_svg(True))
        rl.addWidget(ex4)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        rl.addWidget(self.status)
        right.setMaximumWidth(300)
        lay.addWidget(right)
        # the editing chrome: hidden while presenting so a projector shows the frame
        # and nothing else (row 41), and put back exactly as it was on exit
        self._chrome = [tb, self.side_tabs, right]
        self._refresh_layers()

    def _build_icons_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        self.icon_search = QComboBox()
        self.icon_search.setEditable(True)
        self.icon_search.setPlaceholderText("بحث | search icons...")
        self.icon_search.lineEdit().textChanged.connect(self._refresh_icon_list)
        l.addWidget(self.icon_search)
        self.icon_cat = QComboBox()
        self.icon_cat.addItem("all")
        self.icon_cat.addItems(_iconlib().categories())
        self.icon_cat.currentTextChanged.connect(self._refresh_icon_list)
        l.addWidget(self.icon_cat)
        from PyQt5.QtWidgets import QListView
        self.icon_list = QListWidget()
        self.icon_list.setViewMode(QListView.IconMode)
        self.icon_list.setIconSize(self.icon_list.iconSize().__class__(40, 40))
        self.icon_list.setResizeMode(QListView.Adjust)
        self.icon_list.itemDoubleClicked.connect(self._add_icon_node)
        l.addWidget(self.icon_list, 1)
        imp = QPushButton("استورد حزمة رسمية... | import official pack")
        imp.setToolTip("Download the official AWS/Azure/GCP asset package, pick the folder/zip | "
                       "نزّل حزمة AWS/Azure/GCP الرسمية من موقعهم واختر المجلد أو ملف zip")
        imp.clicked.connect(self._import_pack)
        l.addWidget(imp)
        lic = QLabel(T(_iconlib().licenses_text()))
        lic.setObjectName("licenses")  # legal attribution: licence ids stay verbatim
        lic.setWordWrap(True)
        lic.setStyleSheet("color:%s;font-size:9px;" % ui()["dim"])
        l.addWidget(lic)
        self._refresh_icon_list()
        return w

    def _refresh_icon_list(self, *_a):
        from PyQt5.QtGui import QIcon
        self.icon_list.clear()
        q = self.icon_search.currentText()
        cat = self.icon_cat.currentText()
        for rec in _iconlib().search(q, cat)[:120]:
            it = QListWidgetItem(QIcon(_iconlib().pixmap(rec["id"], 40)), rec["name"])
            it.setData(Qt.UserRole, rec["id"])
            it.setToolTip(rec["id"] + " — " + rec["license"])
            self.icon_list.addItem(it)

    def _add_icon_node(self, item):
        icon_id = item.data(Qt.UserRole)
        label, ok = QInputDialog.getText(self, "الاسم | label", "label:", text=item.text())
        if not ok:
            return
        self._snapshot_push()
        n = len(self.items())
        s = ShapeItem("icon", label or item.text(), (n % 5) * 170 - 300, (n // 5) * 130 - 100)
        s.w = s.h = 72
        s.icon_id = icon_id
        s.layer = self._current_layer()
        self.canvas._scene.addItem(s)

    def _import_pack(self):
        path = QFileDialog.getExistingDirectory(self, "مجلد الحزمة | pack folder")
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "zip الحزمة | pack zip", "", "zip (*.zip)")
        if not path:
            return
        count, msg = _iconlib().import_pack(path)
        if count:
            from .iconpack import dest_dir
            from .savefeedback import saved
        cats = _iconlib().categories()
        self.icon_cat.clear()
        self.icon_cat.addItem("all")
        self.icon_cat.addItems(cats)
        self._refresh_icon_list()
        self.status.setText(msg)
        if count:
            saved(self, dest_dir(path), status=self.status)

    # ---------- helpers ----------
    def items(self):
        return [i for i in self.canvas._scene.items() if isinstance(i, ShapeItem)]

    def edges(self):
        return [i for i in self.canvas._scene.items() if isinstance(i, Edge)]

    def _selected_shapes(self):
        return [i for i in self.canvas._scene.selectedItems() if isinstance(i, ShapeItem)]

    def _for_selected(self, fn):
        sel = self.canvas._scene.selectedItems()
        if not need(self, sel, "Select a shape on the canvas first. | اختر شكلًا على اللوحة أولًا."):
            return
        for it in sel:
            fn(it)

    def _toggle_grid(self, on):
        self.grid_on = on
        self.canvas.viewport().update()

    def _toggle_snap(self, on):
        self.snap_on = on

    # ---------- undo / redo ----------
    def push_undo(self, model):
        self._undo.append(model)
        del self._undo[:-50]
        self._redo.clear()

    def commit_undo(self):
        """Push current state AFTER a mutation that already happened (invert)."""
        if self._undo or self.items():
            pass  # mutations record pre-state via canvas/_pre_drag or explicit push
        self.status.setText("")

    def _snapshot_push(self):
        self.push_undo(self.to_model())

    def undo(self):
        if not self._undo:
            self.status.setText(T("لا يوجد ما يُتراجع عنه | nothing to undo"))
            return
        self._redo.append(self.to_model())
        self.load_model(self._undo.pop())
        self.status.setText(T("تم التراجع ✓ | undone"))

    def redo(self):
        if not self._redo:
            self.status.setText(T("لا يوجد ما يُعاد | nothing to redo"))
            return
        self._undo.append(self.to_model())
        self.load_model(self._redo.pop())
        self.status.setText(T("تمت الإعادة ✓ | redone"))

    # ---------- editing ----------
    def _add_shape(self, item):
        kind = item.data(Qt.UserRole)
        if not kind:
            return
        label, ok = QInputDialog.getText(self, "الاسم | label", "label:", text=kind)
        if not ok:
            return
        self._snapshot_push()
        label = label or kind
        n = len(self.items())
        s = ShapeItem(kind, label, (n % 5) * 170 - 300, (n // 5) * 130 - 100)
        s.layer = self._current_layer()
        self.canvas._scene.addItem(s)

    def delete_selected(self):
        sel = self.canvas._scene.selectedItems()
        if not sel:
            self.status.setText(T("حدّد عنصرًا أولًا | select something to delete first"))
            return
        self._snapshot_push()
        self.status.setText(T("تم حذف %d | deleted %d" % (len(sel), len(sel))))
        for it in sel:
            if isinstance(it, Edge):
                for node in (it.a, it.b):
                    if it in node.edges:
                        node.edges.remove(it)
                self.canvas._scene.removeItem(it)
            elif isinstance(it, ShapeItem):
                for e in list(it.edges):
                    self.canvas._scene.removeItem(e)
                self.canvas._scene.removeItem(it)

    def copy_selected(self):
        sel = self._selected_shapes()
        if not sel:
            self.status.setText(T("حدّد شكلًا أولًا | select a shape to copy first"))
            return
        idx = {id(s): i for i, s in enumerate(sel)}
        self._clipboard = {
            "items": [{"kind": s.kind, "label": s.label, "x": s.pos().x(), "y": s.pos().y(),
                       "w": s.w, "h": s.h, "color": s.color, "layer": s.layer} for s in sel],
            "edges": [{"a": idx[id(e.a)], "b": idx[id(e.b)], "label": e.label, "style": e.style}
                      for e in self.edges() if e.a in sel and e.b in sel],
        }
        self.status.setText(T("تم نسخ %d | copied" % len(sel)))

    def paste(self):
        if not self._clipboard:
            self.status.setText(T("الحافظة فارغة - انسخ شكلًا أولًا | clipboard is empty - copy a shape first"))
            return
        self._snapshot_push()
        self.canvas._scene.clearSelection()
        shapes = []
        for it in self._clipboard["items"]:
            s = ShapeItem(it["kind"], it["label"], it["x"] + 24, it["y"] + 24)
            s.w, s.h, s.color = it["w"], it["h"], it["color"]
            s.layer = it.get("layer", "default")
            self.canvas._scene.addItem(s)
            s.setSelected(True)
            shapes.append(s)
        for e in self._clipboard["edges"]:
            self.canvas._scene.addItem(
                Edge(shapes[e["a"]], shapes[e["b"]], e.get("label", ""), e.get("style", "straight")))
        self.status.setText(T("تم لصق %d | pasted %d" % (len(shapes), len(shapes))))

    def group_selected(self):
        sel = self._selected_shapes()
        if len(sel) < 2:
            self.status.setText(T("حدّد شكلين على الأقل للتجميع | select at least 2 shapes to group"))
            return
        self._group_seq += 1
        gid = self._group_seq
        for s in sel:
            s.group_id = gid
        self.status.setText(T("تم التجميع | grouped %d" % len(sel)))

    def ungroup_selected(self):
        sel = [s for s in self._selected_shapes() if s.group_id is not None]
        if not sel:
            self.status.setText(T("لم تُحدَّد أي مجموعة | no grouped shape selected"))
            return
        for s in self._selected_shapes():
            s.group_id = None
        self.status.setText(T("تم فك التجميع ✓ | ungrouped %d" % len(sel)))

    def rename_item(self, it):
        if not isinstance(it, ShapeItem):
            return
        label, ok = QInputDialog.getText(self, "إعادة تسمية | rename", "label:", text=it.label)
        if ok and label.strip():
            self._snapshot_push()
            it.label = label.strip()
            it.update()

    def color_item(self, it):
        if isinstance(it, ShapeItem):
            c = QColorDialog.getColor(QColor(it.color), self, "fill | لون")
            if c.isValid():
                self._snapshot_push()
                it.color = c.name()
                it.update()
        elif isinstance(it, Edge):
            c = QColorDialog.getColor(QColor(it.color or ui()["dim"]), self, "edge | لون")
            if c.isValid():
                it.color = c.name()
                it.update()

    def _set_selected_edge_style(self, st):
        st = st.split(" | ")[0]  # bilingual label -> internal style name
        for it in self.canvas._scene.selectedItems():
            if isinstance(it, Edge):
                it.style = st
                it.update_line()
                it.update()

    def _edit_selected_edge_label(self):
        for it in self.canvas._scene.selectedItems():
            if isinstance(it, Edge):
                it._edit_label()
                return
        self.status.setText(T("حدّد وصلة أولًا | select an edge first"))

    # ---------- align / distribute ----------
    def align_selected(self, mode):
        sel = self._selected_shapes()
        if len(sel) < 2:
            self.status.setText(T("حدد عنصرين+ | select 2+"))
            return
        self._snapshot_push()
        if mode == "left":
            v = min(s.pos().x() - s.w / 2 for s in sel)
            for s in sel: s.setPos(v + s.w / 2, s.pos().y())
        elif mode == "right":
            v = max(s.pos().x() + s.w / 2 for s in sel)
            for s in sel: s.setPos(v - s.w / 2, s.pos().y())
        elif mode == "center":
            v = sum(s.pos().x() for s in sel) / len(sel)
            for s in sel: s.setPos(v, s.pos().y())
        elif mode == "top":
            v = min(s.pos().y() - s.h / 2 for s in sel)
            for s in sel: s.setPos(s.pos().x(), v + s.h / 2)
        elif mode == "bottom":
            v = max(s.pos().y() + s.h / 2 for s in sel)
            for s in sel: s.setPos(s.pos().x(), v - s.h / 2)
        elif mode == "middle":
            v = sum(s.pos().y() for s in sel) / len(sel)
            for s in sel: s.setPos(s.pos().x(), v)

    def distribute_selected(self, axis):
        sel = sorted(self._selected_shapes(),
                     key=lambda s: s.pos().x() if axis == "h" else s.pos().y())
        if len(sel) < 3:
            self.status.setText(T("حدد 3+ | select 3+"))
            return
        self._snapshot_push()
        if axis == "h":
            lo, hi = sel[0].pos().x(), sel[-1].pos().x()
            step = (hi - lo) / (len(sel) - 1)
            for i, s in enumerate(sel):
                s.setPos(lo + i * step, s.pos().y())
        else:
            lo, hi = sel[0].pos().y(), sel[-1].pos().y()
            step = (hi - lo) / (len(sel) - 1)
            for i, s in enumerate(sel):
                s.setPos(s.pos().x(), lo + i * step)

    # ---------- layers ----------
    def layer_names(self):
        names = ["default"]
        for s in self.items():
            if s.layer not in names:
                names.append(s.layer)
        return names

    def _current_layer(self):
        it = self.layer_list.currentItem()
        return it.data(Qt.UserRole) if it else "default"

    def _refresh_layers(self):
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        for name in self.layer_names():
            it = QListWidgetItem(name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            it.setData(Qt.UserRole, name)
            self.layer_list.addItem(it)
        self.layer_list.blockSignals(False)

    def _layer_toggled(self, item):
        name = item.data(Qt.UserRole)
        vis = item.checkState() == Qt.Checked
        for s in self.items():
            if s.layer == name:
                s.setVisible(vis)
                for e in s.edges:
                    e.setVisible(e.a.isVisible() and e.b.isVisible())

    def _new_layer(self):
        name, ok = QInputDialog.getText(self, "طبقة | layer", "name:")
        if ok and name.strip():
            self._refresh_layers()
            it = QListWidgetItem(name.strip())
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            it.setData(Qt.UserRole, name.strip())
            self.layer_list.addItem(it)

    def set_layer(self, item, name):
        if isinstance(item, ShapeItem):
            item.layer = name
            self._refresh_layers()

    # ---------- connect mode ----------
    def set_connect(self, on):
        self.connect_mode = on
        if hasattr(self, "conn_act"):
            self.conn_act.setChecked(on)
        if not on:
            self.canvas._connect_src = None
        self.status.setText(T("انقر شكلين للتوصيل | click two shapes") if on else "")

    # ---------- files ----------
    def open_diagram(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "فتح | open", "",
            "Diagrams (*.zdraw *.drawio *.xml *.mmd);;Z Draw (*.zdraw);;draw.io (*.drawio *.xml);;Mermaid (*.mmd)")
        if not path:
            return
        try:
            self.open_path(path)
        except Exception as e:
            self.status.setText(T("فشل الفتح | open failed: %s" % e))

    def open_path(self, path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        low = path.lower()
        if low.endswith((".zdraw", ".json")):
            model = json.loads(text)
        elif low.endswith((".drawio", ".xml")):
            from . import drawiofmt
            model = drawiofmt.drawio_to_model(text)
        elif low.endswith(".mmd"):
            from . import drawiofmt
            model = drawiofmt.mmd_to_model(text)
        else:
            raise ValueError(T("صيغة غير مدعومة | unsupported: ") + os.path.splitext(path)[1])
        self._snapshot_push()
        self.load_model(model)
        self._file = path if low.endswith(".zdraw") else None
        self.status.setText(T("تم الفتح ✓ | opened: ") + os.path.basename(path))

    def save_diagram(self):
        if getattr(self, "_file", None):
            self.save_path(self._file)
        else:
            self.save_diagram_as()

    def save_diagram_as(self):
        path, filt = QFileDialog.getSaveFileName(
            self, "حفظ باسم | save as", "diagram.zdraw",
            "Z Draw (*.zdraw);;draw.io (*.drawio)")
        if not path:
            return
        if "." not in os.path.basename(path):
            path += ".drawio" if "drawio" in filt else ".zdraw"
        self.save_path(path)
        self._file = path if path.lower().endswith(".zdraw") else None

    def save_path(self, path):
        from . import drawiofmt
        if path.lower().endswith((".drawio", ".xml")):
            text = drawiofmt.model_to_drawio(self.to_model(),
                                             name=os.path.splitext(os.path.basename(path))[0])
        else:
            text = json.dumps(self.to_model(), indent=1, ensure_ascii=False)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        from .savefeedback import saved
        saved(self, path, status=self.status)

    # ---------- model ----------
    def to_model(self):
        items = self.items()
        idx = {id(s): i for i, s in enumerate(items)}
        return {
            "items": [{"kind": s.kind, "label": s.label, "x": s.pos().x(), "y": s.pos().y(),
                       "w": s.w, "h": s.h, "color": s.color, "layer": s.layer,
                       "group": s.group_id, "icon": s.icon_id,
                       "comments": list(s.comments)} for s in items],
            "edges": [{"a": idx[id(e.a)], "b": idx[id(e.b)], "label": e.label,
                       "style": e.style, "color": e.color}
                      for e in self.edges() if id(e.a) in idx and id(e.b) in idx],
        }

    def clear(self):
        self.canvas._scene.clear()

    def load_model(self, model):
        self.clear()
        shapes = []
        for it in model["items"]:
            s = ShapeItem(it["kind"], it["label"], it["x"], it["y"])
            if "w" in it:
                s.w, s.h = it["w"], it["h"]
            if it.get("color"):
                s.color = it["color"]
            s.layer = it.get("layer", "default")
            s.group_id = it.get("group")
            s.icon_id = it.get("icon")
            s.comments = list(it.get("comments") or [])
            self.canvas._scene.addItem(s)
            shapes.append(s)
        for e in model["edges"]:
            self.canvas._scene.addItem(
                Edge(shapes[e["a"]], shapes[e["b"]], e.get("label", ""),
                     e.get("style", "straight"), e.get("color", "")))
        self._refresh_layers()
        self.canvas.grow_scene()
        self.canvas.centerOn(QPointF(0, 0))

    def auto_layout(self):
        """Lay the shapes out by their own connectors (row 41): one column per hop from
        the root, so a diagram that grew by dragging reads as a tree. The root is the
        selected shape, else the busiest one. Anything with no connector goes in a
        final column instead of being left where it happened to sit."""
        nodes = [i for i in self.items() if i.kind != "frame"]
        if len(nodes) < 2:
            set_textT(self.status, "يلزم عنصران على الأقل | need at least two items to lay out")
            return
        self._snapshot_push()
        adj = {id(n): [] for n in nodes}
        for e in self.edges():
            if id(e.a) in adj and id(e.b) in adj:
                adj[id(e.a)].append(e.b)
                adj[id(e.b)].append(e.a)
        sel = [n for n in self._selected_shapes() if n.kind != "frame"]
        root = sel[0] if sel else max(nodes, key=lambda n: len(adj[id(n)]))
        depth = {id(root): 0}
        queue = [root]
        while queue:
            cur = queue.pop(0)
            for nxt in adj[id(cur)]:
                if id(nxt) not in depth:
                    depth[id(nxt)] = depth[id(cur)] + 1
                    queue.append(nxt)
        loose_col = (max(depth.values()) + 1) if depth else 0
        cols = {}
        for n in nodes:
            cols.setdefault(depth.get(id(n), loose_col), []).append(n)
        x0, dx, dy = -(len(cols) - 1) * 120, 240, 120
        for d, group in sorted(cols.items()):
            for k, n in enumerate(group):
                n.setPos(QPointF(x0 + d * dx, (k - (len(group) - 1) / 2.0) * dy))
        self.canvas.grow_scene()
        set_textT(self.status, "ترتيب تلقائي: %d عنصر في %d عمود | auto layout: %d items in %d columns"
                  % (len(nodes), len(cols), len(nodes), len(cols)))

    def mind_map(self):
        """A radial map around the selected shape (row 41): its neighbours on the first
        ring, their neighbours on a wider ring near their parent's angle. The centre
        stays exactly where it is, so the map grows around the idea rather than moving it."""
        import math
        shapes = [i for i in self.items() if i.kind != "frame"]
        sel = [n for n in self._selected_shapes() if n.kind != "frame"]
        if not sel:
            # same rule as auto layout: the selected shape, else the busiest one
            if not shapes:
                set_textT(self.status, "لا توجد عناصر لرسم خريطة | nothing to map")
                return
            deg = {}
            for e in self.edges():
                deg[id(e.a)] = deg.get(id(e.a), 0) + 1
                deg[id(e.b)] = deg.get(id(e.b), 0) + 1
            # deterministic tie-break so the same drawing always gives the same map:
            # busiest, then topmost, then leftmost
            centre = sorted(shapes, key=lambda n: (-deg.get(id(n), 0),
                                                  round(n.pos().y()), round(n.pos().x())))[0]
        else:
            centre = sel[0]
        nodes = [i for i in shapes if i is not centre]
        if not nodes:
            set_textT(self.status, "لا توجد عناصر أخرى لرسمها حوله | nothing else to place around it")
            return
        self._snapshot_push()
        adj = {id(n): [] for n in nodes}
        for e in self.edges():
            if id(e.a) == id(centre) and id(e.b) in adj:
                adj[id(e.b)].append(centre)
            elif id(e.b) == id(centre) and id(e.a) in adj:
                adj[id(e.a)].append(centre)
            elif id(e.a) in adj and id(e.b) in adj:
                adj[id(e.a)].append(e.b)
                adj[id(e.b)].append(e.a)
        ring1 = [n for n in nodes if centre in adj[id(n)]]
        placed = {id(centre): 0.0}
        cx, cy = centre.pos().x(), centre.pos().y()
        R1, R2 = 260.0, 520.0
        for k, n in enumerate(ring1):
            ang = -math.pi / 2 + (2 * math.pi * k / max(1, len(ring1)))
            placed[id(n)] = ang
            n.setPos(QPointF(cx + R1 * math.cos(ang), cy + R1 * math.sin(ang)))
        rest = [n for n in nodes if id(n) not in placed]
        for n in rest:
            parent_ang = None
            for p in adj[id(n)]:
                if id(p) in placed:
                    parent_ang = placed[id(p)]
                    break
            if parent_ang is None:
                continue
            sibs = [m for m in rest if any(id(p) in placed and placed[id(p)] == parent_ang
                                          for p in adj[id(m)])]
            i = sibs.index(n)
            spread = min(0.6, 0.9 / max(1, len(sibs)))
            ang = parent_ang + (i - (len(sibs) - 1) / 2.0) * spread
            placed[id(n)] = ang
            n.setPos(QPointF(cx + R2 * math.cos(ang), cy + R2 * math.sin(ang)))
        self.canvas.grow_scene()
        set_textT(self.status, "خريطة ذهنية: %d عنصر حوالين المركز | mind map: %d shapes around the centre"
                  % (len(placed) - 1, len(placed) - 1))

    # ---------- presentation (row 41) ----------
    def _present_frames_list(self):
        frames = [i for i in self.items() if i.kind == "frame"]
        frames.sort(key=lambda f: (round(f.pos().y() / 100), f.pos().x()))
        return frames

    def start_present(self):
        frames = self._present_frames_list()
        if not frames:
            set_textT(self.status, "لا يوجد فريم للعرض - أضف فريمًا أولاً | nothing to present - add a frame first")
            return
        self._present_frames = frames
        self._present_i = 0
        self._present_transform = self.canvas.transform()
        self._present_chrome = [(w, w.isVisible()) for w in self._chrome]
        for w in self._chrome:
            w.setVisible(False)
        # the scrollbars are editing chrome too (row 41): on a projector the frame
        # and the bar should be the only things on screen
        self._present_bars = (self.canvas.horizontalScrollBarPolicy(),
                              self.canvas.verticalScrollBarPolicy())
        self.canvas.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.canvas.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.present_bar.setVisible(True)
        self._present_show(0)

    def present_next(self):
        self._present_show(getattr(self, "_present_i", 0) + 1)

    def present_prev(self):
        self._present_show(getattr(self, "_present_i", 0) - 1)

    def _present_show(self, i):
        frames = getattr(self, "_present_frames", [])
        if not frames:
            return
        self._present_i = max(0, min(i, len(frames) - 1))
        f = frames[self._present_i]
        keep = set(id(x) for x in f.frame_members())
        keep.add(id(f))
        for it in self.items():
            it.setVisible(id(it) in keep)
        for e in self.edges():
            e.setVisible(id(e.a) in keep and id(e.b) in keep)
        self.canvas.fitInView(f.frame_rect().adjusted(-20, -20, 20, 20), Qt.KeepAspectRatio)
        set_textT(self.present_label, "فريم %d من %d | frame %d of %d"
                  % (self._present_i + 1, len(frames), self._present_i + 1, len(frames)))

    def present_exit(self):
        for it in self.items():
            it.setVisible(True)
        for e in self.edges():
            e.setVisible(True)
        self._present_frames = []
        self.present_bar.setVisible(False)
        for w, vis in getattr(self, "_present_chrome", []):
            w.setVisible(vis)
        self._present_chrome = []
        bars = getattr(self, "_present_bars", None)
        if bars is not None:
            self.canvas.setHorizontalScrollBarPolicy(bars[0])
            self.canvas.setVerticalScrollBarPolicy(bars[1])
        self._present_bars = None
        t = getattr(self, "_present_transform", None)
        if t is not None:
            self.canvas.setTransform(t)
        else:
            self.canvas.resetTransform()
        set_textT(self.status, "خرجت من العرض | left the presentation")

    def _comment_target(self):
        sel = self._selected_shapes()
        return sel[0] if sel else None

    def add_comment_to(self, item):
        import time as _t
        text, ok = QInputDialog.getMultiLineText(
            self, "تعليق | comment", "comment | تعليق:", "")
        if not ok or not text.strip():
            return
        self._snapshot_push()
        item.comments.append({"author": os.environ.get("USER", "you"),
                              "text": text.strip(), "resolved": False,
                              "ts": _t.strftime("%Y-%m-%d %H:%M")})
        item.update()
        self._refresh_comments()
        self.status.setText(T("تمت إضافة تعليق | comment added"))

    def _add_comment_selected(self):
        it = self._comment_target()
        if it is None:
            self.status.setText(T("اختر عنصر الأول | select an item first"))
            return
        self.add_comment_to(it)

    def _resolve_comment(self):
        it = self._comment_target()
        row = self.cmt_list.currentRow()
        if it is None or not (0 <= row < len(it.comments)):
            self.status.setText(T("اختر تعليق الأول | pick a comment first"))
            return
        self._snapshot_push()
        it.comments[row]["resolved"] = True
        it.update()
        self._refresh_comments()

    def _refresh_comments(self):
        if not hasattr(self, "cmt_list"):
            return
        self.cmt_list.clear()
        it = self._comment_target()
        if it is None:
            return
        for c in it.comments:
            mark = "✓ " if c.get("resolved") else ""
            self.cmt_list.addItem("%s%s — %s (%s)" % (
                mark, c.get("author", ""), c.get("text", ""), c.get("ts", "")))

    def _load_template(self, _i):
        name = self.tpl.currentData() or self.tpl.currentText()
        if name not in TEMPLATES:
            return
        self._snapshot_push()
        self.load_model(copy.deepcopy(TEMPLATES[name]))
        self.tpl.setCurrentIndex(0)
        self.status.setText(T("template | قالب: ") + name)

    def _zoom_by(self, f):
        self.canvas.scale(f, f)
        set_textT(self.status, "zoom %d%% | تكبير %d%%" % (round(self.canvas.transform().m11() * 100), round(self.canvas.transform().m11() * 100)))

    def zoom_fit(self):
        if not self.items():
            self.status.setText(T("لا توجد عناصر للملاءمة | nothing to fit - the canvas is empty"))
            return
        self.canvas.fitInView(self.canvas._scene.itemsBoundingRect().adjusted(-60, -60, 60, 60),
                              Qt.KeepAspectRatio)
        self.status.setText(T("تمت ملاءمة الحجم ✓ | fitted to view"))

    # ---------- export ----------
    def to_svg(self, animated=True):
        m = self.to_model()
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="700" viewBox="-500 -350 1000 700">',
                 '<rect x="-500" y="-350" width="1000" height="700" fill="#0D1426"/>']
        anim = ('<animate attributeName="stroke-dashoffset" from="20" to="0" dur="0.7s" repeatCount="indefinite"/>'
                if animated else '')
        for e in m["edges"]:
            a, b = m["items"][e["a"]], m["items"][e["b"]]
            ax, ay, bx, by = a["x"], a["y"], b["x"], b["y"]
            if e.get("style") == "ortho":
                if abs(bx - ax) > abs(by - ay):
                    pts = f'{ax},{ay} {(ax+bx)/2},{ay} {(ax+bx)/2},{by} {bx},{by}'
                else:
                    pts = f'{ax},{ay} {ax},{(ay+by)/2} {bx},{(ay+by)/2} {bx},{by}'
                parts.append(f'<polyline class="edge" data-a="{e["a"]}" data-b="{e["b"]}" points="{pts}" fill="none" stroke="#8A94B8" stroke-width="2" stroke-dasharray="10 10">{anim}</polyline>')
            elif e.get("style") == "curved":
                dx = (bx - ax) / 2
                parts.append(f'<path class="edge" data-a="{e["a"]}" data-b="{e["b"]}" d="M {ax} {ay} C {ax+dx} {ay} {bx-dx} {by} {bx} {by}" fill="none" stroke="#8A94B8" stroke-width="2" stroke-dasharray="10 10">{anim}</path>')
            else:
                parts.append(f'<line class="edge" data-a="{e["a"]}" data-b="{e["b"]}" x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="#8A94B8" stroke-width="2" stroke-dasharray="10 10">{anim}</line>')
            if e.get("label"):
                mx, my = (ax + bx) / 2, (ay + by) / 2 - 6
                parts.append(f'<text x="{mx}" y="{my}" fill="#C6CEE0" font-size="11" text-anchor="middle">{html.escape(e["label"])}</text>')
        for i, it in enumerate(m["items"]):
            x, y, w, h, c = it["x"], it["y"], it["w"], it["h"], it["color"]
            k = it["kind"]
            badge = KIND_INFO.get(k, ("", "", "", ""))[3]
            parts.append(f'<g class="node" data-id="{i}">')
            if k == "icon" and it.get("icon"):
                b64 = _iconlib().svg_base64(it["icon"])
                parts.append(f'<image x="{x - w/2}" y="{y - h/2}" width="{w}" height="{h}" href="data:image/svg+xml;base64,{b64}"/>')
                parts.append(f'<text x="{x}" y="{y + h/2 + 15}" fill="#E8ECF5" font-size="12" font-weight="bold" text-anchor="middle">{html.escape(it["label"])}</text></g>')
                continue
            if k in ("database", "cache", "aws_rds", "azure_storage", "gcp_gcs", "aws_s3"):
                parts.append(f'<ellipse cx="{x}" cy="{y - h/2 + 9}" rx="{w/2}" ry="9" fill="{c}22" stroke="{c}" stroke-width="2"/>')
                parts.append(f'<path d="M {x - w/2} {y - h/2 + 9} L {x - w/2} {y + h/2 - 9} A {w/2} 9 0 0 0 {x + w/2} {y + h/2 - 9} L {x + w/2} {y - h/2 + 9}" fill="{c}22" stroke="{c}" stroke-width="2"/>')
            elif k == "cloud":
                parts.append(f'<ellipse cx="{x}" cy="{y}" rx="{w/2}" ry="{h/2.4}" fill="{c}22" stroke="{c}" stroke-width="2"/>')
            elif k == "ellipse":
                parts.append(f'<ellipse cx="{x}" cy="{y}" rx="{w/2}" ry="{h/2}" fill="{c}22" stroke="{c}" stroke-width="2"/>')
            elif k == "diamond":
                parts.append(f'<polygon points="{x},{y-h/2} {x+w/2},{y} {x},{y+h/2} {x-w/2},{y}" fill="{c}22" stroke="{c}" stroke-width="2"/>')
            elif k == "user":
                parts.append(f'<circle cx="{x}" cy="{y - h/2 + 14}" r="14" fill="none" stroke="{c}" stroke-width="2"/>'
                             f'<line x1="{x}" y1="{y - h/2 + 28}" x2="{x}" y2="{y + h/2 - 18}" stroke="{c}" stroke-width="2"/>'
                             f'<line x1="{x - 20}" y1="{y - h/2 + 44}" x2="{x + 20}" y2="{y - h/2 + 44}" stroke="{c}" stroke-width="2"/>'
                             f'<line x1="{x}" y1="{y + h/2 - 18}" x2="{x - 16}" y2="{y + h/2}" stroke="{c}" stroke-width="2"/>'
                             f'<line x1="{x}" y1="{y + h/2 - 18}" x2="{x + 16}" y2="{y + h/2}" stroke="{c}" stroke-width="2"/>')
                parts.append(f'<text x="{x}" y="{y + h/2 + 16}" fill="#E8ECF5" font-size="12" text-anchor="middle">{html.escape(it["label"])}</text></g>')
                continue
            else:
                rx = 10 if k in ("container", "pod", "k8s_deploy") else 4
                dash = ' stroke-dasharray="8 5"' if k in ("vpc", "subnet") else ''
                parts.append(f'<rect x="{x - w/2}" y="{y - h/2}" width="{w}" height="{h}" rx="{rx}" fill="{c}22" stroke="{c}" stroke-width="2"{dash}/>')
            if badge:
                parts.append(f'<text x="{x - w/2 + 5}" y="{y - h/2 + 13}" fill="{c}" font-size="9" font-weight="bold">{badge}</text>')
            parts.append(f'<text x="{x}" y="{y + 4}" fill="#E8ECF5" font-size="12" font-weight="bold" text-anchor="middle">{html.escape(it["label"])}</text></g>')
        parts.append('</svg>')
        return "\n".join(parts)

    def export_svg(self, as_html):
        if not self.items():
            self.status.setText(T("فاضي | canvas empty"))
            return
        svg = self.to_svg(animated=True)
        if as_html:
            js = """<script>
document.querySelectorAll('.node').forEach(n => n.addEventListener('click', () => {
  const id = n.dataset.id;
  document.querySelectorAll('.edge').forEach(e => {
    const on = e.dataset.a === id || e.dataset.b === id;
    e.setAttribute('stroke', on ? '#E8B33C' : '#8A94B8');
    e.setAttribute('stroke-width', on ? '3.5' : '2');
  });
  document.querySelectorAll('.node').forEach(m => m.style.opacity = (m === n) ? '1' : '0.55');
  n.style.opacity = '1';
}));
</script>"""
            body = ("<!doctype html><html><head><meta charset='utf-8'><title>Z Draw</title>"
                    "<style>body{margin:0;background:#0D1426;display:flex;justify-content:center}"
                    ".node{cursor:pointer}</style></head><body>" + svg + js + "</body></html>")
            filt, default = "HTML (*.html)", "diagram.html"
        else:
            body = svg
            filt, default = "SVG (*.svg)", "diagram.svg"
        path, _ = QFileDialog.getSaveFileName(self, "تصدير | export", default, filt)
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
            from .savefeedback import saved
            saved(self, path, status=self.status)

    def export_png(self):
        if not self.items():
            self.status.setText(T("فاضي | canvas empty"))
            return
        path, _ = QFileDialog.getSaveFileName(self, "PNG | صورة", "diagram.png", "PNG (*.png)")
        if not path:
            return
        rect = self.canvas._scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        img = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
        img.fill(QColor(ui()["editor_bg"]))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        self.canvas._scene.render(p, source=rect)
        p.end()
        img.save(path)
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def export_pdf(self):
        if not self.items():
            self.status.setText(T("فاضي | canvas empty"))
            return
        path, _ = QFileDialog.getSaveFileName(self, "PDF", "diagram.pdf", "PDF (*.pdf)")
        if not path:
            return
        writer = QPdfWriter(path)
        writer.setPageSize(QPageSize(QPageSize.A4))
        writer.setResolution(150)
        p = QPainter(writer)
        rect = self.canvas._scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        target = QRectF(0, 0, writer.width(), writer.height())
        self.canvas._scene.render(p, target, rect, Qt.KeepAspectRatio)
        p.end()
        from .savefeedback import saved
        saved(self, path, status=self.status)

    # ---------- auto-build from project ----------
    def auto_build(self):
        model = autobuild(self.get_cwd())
        if not model["items"]:
            self.status.setText(T("ملقتش Dockerfile/compose/k8s | nothing found"))
            return
        self._snapshot_push()
        self.load_model(model)
        self.status.setText(T("تم البناء من المشروع ✓ | built from project"))


def autobuild(root):
    """Scan a project and build an architecture model. Returns {"items","edges"}."""
    items, edges = [], []

    def add(kind, label):
        items.append({"kind": kind, "label": label,
                      "x": (len(items) % 4) * 200 - 300, "y": (len(items) // 4) * 150 - 140,
                      "w": SHAPE_DIMS.get(kind, (140, 64))[0],
                      "h": SHAPE_DIMS.get(kind, (140, 64))[1],
                      "color": KIND_INFO.get(kind, ("", "#61AFEF", "", ""))[1],
                      "layer": "default", "group": None})
        return len(items) - 1

    found = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".venv")]
        for fn in files:
            fp = os.path.join(dirpath, fn)
            if fn in ("docker-compose.yml", "docker-compose.yaml", "compose.yml"):
                found.append(("compose", fp))
            elif fn == "Dockerfile":
                found.append(("dockerfile", fp))
            elif fn.endswith((".yaml", ".yml")) and _looks_k8s(fp):
                found.append(("k8s", fp))
            elif fn in ("requirements.txt", "package.json"):
                found.append(("app", fp))
        if len(found) > 24:
            break

    for kind, fp in found[:24]:
        if kind == "compose":
            for svc, image in _compose_services(fp)[:8]:
                k = "database" if re.search(r"postgres|mysql|mongo|maria", image, re.I) else \
                    "cache" if re.search(r"redis|memcache", image, re.I) else \
                    "queue" if re.search(r"kafka|rabbit|queue", image, re.I) else "container"
                add(k, svc)
        elif kind == "dockerfile":
            add("container", "Dockerfile:" + (os.path.basename(os.path.dirname(fp)) or "app"))
        elif kind == "k8s":
            for k_kind, name in _k8s_kinds(fp)[:6]:
                kk = {"Pod": "pod", "Deployment": "k8s_deploy", "StatefulSet": "database",
                      "Ingress": "k8s_ingress", "Service": "k8s_svc"}.get(k_kind, "service")
                add(kk, "%s/%s" % (k_kind, name))
        elif kind == "app":
            add("service", os.path.basename(fp))
    dbs = [i for i, it in enumerate(items) if it["kind"] in ("database", "queue", "cache")]
    apps = [i for i, it in enumerate(items) if it["kind"] in ("container", "service", "pod", "k8s_deploy")]
    for a in apps:
        for d in dbs[:2]:
            if a != d:
                edges.append({"a": a, "b": d, "label": "", "style": "ortho"})
    return {"items": items, "edges": edges}


def _looks_k8s(fp):
    try:
        with open(fp, encoding="utf-8", errors="ignore") as f:
            head = f.read(2000)
        return "apiVersion:" in head and "kind:" in head
    except OSError:
        return False


def _compose_services(fp):
    out = []
    try:
        with open(fp, encoding="utf-8", errors="ignore") as f:
            in_svc = False
            cur = None
            for line in f:
                if re.match(r"^services:\s*$", line):
                    in_svc = True
                    continue
                if in_svc:
                    m = re.match(r"^  (\w[\w-]*):\s*$", line)
                    if m:
                        cur = m.group(1)
                        out.append([cur, ""])
                        continue
                    if re.match(r"^\S", line):
                        in_svc = False
                        continue
                    m = re.match(r"^\s+image:\s*(\S+)", line)
                    if m and cur:
                        out[-1][1] = m.group(1)
    except OSError:
        pass
    return [(n, i) for n, i in out]


def _k8s_kinds(fp):
    out = []
    try:
        kind = name = None
        with open(fp, encoding="utf-8", errors="ignore") as f:
            for line in f:
                m = re.match(r"^kind:\s*(\w+)", line)
                if m:
                    kind = m.group(1)
                m = re.match(r"^\s+name:\s*([\w.-]+)", line)
                if m and kind and name is None:
                    name = m.group(1)
                if kind and name:
                    out.append((kind, name))
                    kind = name = None
    except OSError:
        pass
    return out
