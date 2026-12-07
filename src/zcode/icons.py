"""Flat vector icons drawn with QPainter - no asset files, always crisp,
tinted per theme."""
from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QPolygonF


def _pix(size=32):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    return pm


def _pen(p, color, width=2.4):
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)


def icon(name, color="#E8B33C", size=32):
    pm = _pix(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 32.0
    p.scale(s, s)
    _pen(p, color)
    p.setBrush(Qt.NoBrush)

    if name == "run":
        p.setBrush(QBrush(QColor(color)))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(10, 7), QPointF(25, 16), QPointF(10, 25)]))
    elif name == "debug":
        # bug: body + head + legs
        p.drawEllipse(QRectF(10, 12, 12, 14))
        p.drawEllipse(QRectF(12.5, 6, 7, 7))
        for x1, y1, x2, y2 in ((10, 16, 4, 12), (10, 20, 4, 20), (10, 24, 4, 28),
                               (22, 16, 28, 12), (22, 20, 28, 20), (22, 24, 28, 28)):
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif name == "open":
        p.drawLine(QPointF(4, 26), QPointF(4, 8))
        p.drawLine(QPointF(4, 8), QPointF(13, 8))
        p.drawLine(QPointF(13, 8), QPointF(16, 12))
        p.drawLine(QPointF(16, 12), QPointF(28, 12))
        p.drawLine(QPointF(28, 12), QPointF(28, 26))
        p.drawLine(QPointF(28, 26), QPointF(4, 26))
    elif name == "save":
        p.drawRect(QRectF(5, 5, 22, 22))
        p.drawRect(QRectF(10, 5, 12, 8))
        p.drawRect(QRectF(11, 18, 10, 9))
    elif name == "lint":
        p.drawLine(QPointF(6, 17), QPointF(13, 24))
        p.drawLine(QPointF(13, 24), QPointF(26, 9))
    elif name == "theme":
        # moon
        p.drawArc(QRectF(6, 5, 22, 22), 60 * 16, 240 * 16)
        p.drawArc(QRectF(12, 5, 22, 22), -120 * 16, 240 * 16)
    elif name == "terminal":
        p.drawRect(QRectF(4, 6, 24, 20))
        p.drawLine(QPointF(9, 12), QPointF(14, 16))
        p.drawLine(QPointF(14, 16), QPointF(9, 20))
        p.drawLine(QPointF(16, 21), QPointF(23, 21))
    elif name == "tools":
        # wrench-ish: circle + handle
        p.drawArc(QRectF(5, 5, 13, 13), 30 * 16, 300 * 16)
        p.drawLine(QPointF(15, 15), QPointF(26, 26))
    elif name == "files":
        p.drawRect(QRectF(7, 5, 13, 22))
        p.drawLine(QPointF(11, 11), QPointF(17, 11))
        p.drawLine(QPointF(11, 16), QPointF(17, 16))
        p.drawLine(QPointF(11, 21), QPointF(15, 21))
        p.drawLine(QPointF(20, 5), QPointF(26, 11))
        p.drawLine(QPointF(26, 11), QPointF(26, 27))
        p.drawLine(QPointF(26, 27), QPointF(20, 27))
    elif name == "preview":
        p.drawEllipse(QRectF(5, 10, 22, 12))
        p.drawEllipse(QRectF(13, 13, 6, 6))
    elif name == "search":
        p.drawEllipse(QRectF(6, 6, 13, 13))
        p.drawLine(QPointF(16.5, 16.5), QPointF(26, 26))
    elif name == "replace":
        p.drawLine(QPointF(7, 10), QPointF(25, 10))
        p.drawLine(QPointF(21, 6), QPointF(25, 10))
        p.drawLine(QPointF(25, 10), QPointF(21, 14))
        p.drawLine(QPointF(25, 22), QPointF(7, 22))
        p.drawLine(QPointF(11, 18), QPointF(7, 22))
        p.drawLine(QPointF(7, 22), QPointF(11, 26))
    elif name == "palette":
        p.drawRect(QRectF(4, 8, 24, 14))
        p.drawLine(QPointF(8, 13), QPointF(12, 13))
        p.drawLine(QPointF(15, 13), QPointF(19, 13))
        p.drawLine(QPointF(22, 13), QPointF(24, 13))
        p.drawLine(QPointF(8, 18), QPointF(20, 18))
    elif name == "split":
        p.drawRect(QRectF(5, 6, 22, 20))
        p.drawLine(QPointF(16, 6), QPointF(16, 26))
    elif name == "globe":
        p.drawEllipse(QRectF(6, 6, 20, 20))
        p.drawArc(QRectF(11, 6, 10, 20), 0, 360 * 16)
        p.drawLine(QPointF(6, 16), QPointF(26, 16))
    elif name == "plus":
        p.drawLine(QPointF(16, 8), QPointF(16, 24))
        p.drawLine(QPointF(8, 16), QPointF(24, 16))
    elif name == "git":
        p.drawEllipse(QRectF(5, 5, 6, 6))
        p.drawEllipse(QRectF(21, 5, 6, 6))
        p.drawEllipse(QRectF(5, 21, 6, 6))
        p.drawLine(QPointF(8, 11), QPointF(8, 21))
        p.drawLine(QPointF(24, 11), QPointF(24, 16))
        p.drawLine(QPointF(24, 16), QPointF(8, 16))
    elif name == "cheatsheet":
        p.drawRect(QRectF(7, 5, 18, 22))
        p.drawLine(QPointF(11, 11), QPointF(21, 11))
        p.drawLine(QPointF(11, 16), QPointF(21, 16))
        p.drawLine(QPointF(11, 21), QPointF(18, 21))
    elif name == "cloud":
        # generic cloud - NOT any vendor's mark
        p.drawArc(QRectF(6, 12, 12, 12), 90 * 16, 180 * 16)
        p.drawArc(QRectF(10, 6, 14, 14), 0 * 16, 200 * 16)
        p.drawArc(QRectF(18, 12, 10, 10), -40 * 16, 130 * 16)
        p.drawLine(QPointF(6, 23), QPointF(26, 23))
    elif name == "clock":
        p.drawEllipse(QRectF(5, 5, 22, 22))
        p.drawLine(QPointF(16, 16), QPointF(16, 9))
        p.drawLine(QPointF(16, 16), QPointF(21, 19))
    elif name == "book":
        p.drawLine(QPointF(16, 8), QPointF(16, 27))
        p.drawArc(QRectF(4, 6, 12, 20), 90 * 16, 180 * 16)
        p.drawArc(QRectF(16, 6, 12, 20), -90 * 16, 180 * 16)
        p.drawLine(QPointF(4, 26), QPointF(4, 8))
        p.drawLine(QPointF(28, 26), QPointF(28, 8))
        p.drawLine(QPointF(4, 26), QPointF(16, 27))
        p.drawLine(QPointF(28, 26), QPointF(16, 27))
    elif name == "lock":
        p.drawRect(QRectF(8, 14, 16, 13))
        p.drawArc(QRectF(10, 4, 12, 14), 0, 180 * 16)
        p.drawEllipse(QRectF(14.5, 18.5, 3, 3))
    elif name == "bolt":
        p.drawPolygon(QPolygonF([QPointF(18, 4), QPointF(9, 18),
                                 QPointF(15, 18), QPointF(13, 28),
                                 QPointF(23, 13), QPointF(17, 13)]))
    elif name == "doc":
        p.drawLine(QPointF(8, 4), QPointF(8, 28))
        p.drawLine(QPointF(8, 4), QPointF(19, 4))
        p.drawLine(QPointF(19, 4), QPointF(24, 9))
        p.drawLine(QPointF(24, 9), QPointF(24, 28))
        p.drawLine(QPointF(24, 28), QPointF(8, 28))
        for y in (12, 17, 22):
            p.drawLine(QPointF(12, y), QPointF(20, y))
    elif name == "plug":
        p.drawRect(QRectF(9, 12, 14, 9))
        p.drawLine(QPointF(12, 12), QPointF(12, 6))
        p.drawLine(QPointF(20, 12), QPointF(20, 6))
        p.drawLine(QPointF(16, 21), QPointF(16, 27))
    elif name == "pulse":
        p.drawLine(QPointF(3, 17), QPointF(10, 17))
        p.drawLine(QPointF(10, 17), QPointF(14, 7))
        p.drawLine(QPointF(14, 7), QPointF(19, 26))
        p.drawLine(QPointF(19, 26), QPointF(23, 17))
        p.drawLine(QPointF(23, 17), QPointF(29, 17))
    elif name == "servers":
        for y in (5, 13, 21):
            p.drawRect(QRectF(6, y, 20, 7))
            p.drawEllipse(QRectF(9, y + 2.2, 2.6, 2.6))
            p.drawLine(QPointF(15, y + 3.5), QPointF(23, y + 3.5))
    elif name == "monitor":
        p.drawRoundedRect(QRectF(4, 6, 24, 16), 2, 2)
        p.drawLine(QPointF(16, 22), QPointF(16, 27))
        p.drawLine(QPointF(10, 27), QPointF(22, 27))
    elif name == "box":
        p.drawPolygon(QPolygonF([QPointF(16, 4), QPointF(27, 10), QPointF(27, 22),
                                 QPointF(16, 28), QPointF(5, 22), QPointF(5, 10)]))
        p.drawLine(QPointF(5, 10), QPointF(16, 16))
        p.drawLine(QPointF(27, 10), QPointF(16, 16))
        p.drawLine(QPointF(16, 16), QPointF(16, 28))
    elif name == "shield":
        p.drawLine(QPointF(16, 4), QPointF(26, 8))
        p.drawLine(QPointF(26, 8), QPointF(26, 16))
        p.drawArc(QRectF(6, 8, 20, 24), 0, -180 * 16)
        p.drawLine(QPointF(6, 8), QPointF(16, 4))
        p.drawLine(QPointF(6, 8), QPointF(6, 16))
        p.drawLine(QPointF(11.5, 16.5), QPointF(15, 20.5))
        p.drawLine(QPointF(15, 20.5), QPointF(21, 12))
    elif name == "tag":
        p.drawPolygon(QPolygonF([QPointF(5, 5), QPointF(17, 5),
                                 QPointF(27, 15), QPointF(15, 27),
                                 QPointF(5, 27)]))
        p.drawEllipse(QRectF(9, 13, 4, 4))
    elif name == "db":
        p.drawEllipse(QRectF(7, 4, 18, 8))
        p.drawLine(QPointF(7, 8), QPointF(7, 24))
        p.drawLine(QPointF(25, 8), QPointF(25, 24))
        p.drawArc(QRectF(7, 12, 18, 8), 0, -180 * 16)
        p.drawArc(QRectF(7, 20, 18, 8), 0, -180 * 16)
    elif name == "link":
        p.drawArc(QRectF(4, 11, 12, 10), 90 * 16, 270 * 16)
        p.drawArc(QRectF(16, 11, 12, 10), -90 * 16, 270 * 16)
        p.drawLine(QPointF(11, 16), QPointF(21, 16))
    elif name == "flow":
        p.drawRect(QRectF(12, 4, 8, 6))
        p.drawRect(QRectF(4, 22, 8, 6))
        p.drawRect(QRectF(20, 22, 8, 6))
        p.drawLine(QPointF(16, 10), QPointF(16, 15))
        p.drawLine(QPointF(16, 15), QPointF(8, 15))
        p.drawLine(QPointF(16, 15), QPointF(24, 15))
        p.drawLine(QPointF(8, 15), QPointF(8, 22))
        p.drawLine(QPointF(24, 15), QPointF(24, 22))
    elif name == "pen":
        p.drawLine(QPointF(8, 26), QPointF(8, 20))
        p.drawLine(QPointF(8, 20), QPointF(22, 6))
        p.drawLine(QPointF(22, 6), QPointF(26, 10))
        p.drawLine(QPointF(26, 10), QPointF(12, 24))
        p.drawLine(QPointF(12, 24), QPointF(8, 26))
    elif name == "net":
        p.drawEllipse(QRectF(13, 3, 6, 6))
        p.drawEllipse(QRectF(3, 23, 6, 6))
        p.drawEllipse(QRectF(23, 23, 6, 6))
        p.drawLine(QPointF(14, 9), QPointF(7, 23))
        p.drawLine(QPointF(18, 9), QPointF(25, 23))
        p.drawLine(QPointF(9, 26), QPointF(23, 26))
    elif name == "checklist":
        p.drawRect(QRectF(9, 5, 17, 23))
        p.drawLine(QPointF(5, 10), QPointF(7, 12))
        p.drawLine(QPointF(7, 12), QPointF(10, 8))
        p.drawLine(QPointF(5, 18), QPointF(7, 20))
        p.drawLine(QPointF(7, 20), QPointF(10, 16))
        p.drawLine(QPointF(13, 10), QPointF(22, 10))
        p.drawLine(QPointF(13, 18), QPointF(22, 18))
        p.drawLine(QPointF(13, 24), QPointF(20, 24))
    elif name == "outline":
        p.drawLine(QPointF(6, 7), QPointF(26, 7))
        p.drawLine(QPointF(10, 14), QPointF(26, 14))
        p.drawLine(QPointF(10, 21), QPointF(26, 21))
        p.drawLine(QPointF(14, 27), QPointF(26, 27))
        p.drawEllipse(QRectF(4, 5.5, 3, 3))
        p.drawEllipse(QRectF(8, 12.5, 3, 3))
        p.drawEllipse(QRectF(8, 19.5, 3, 3))
    elif name == "snippet":
        p.drawLine(QPointF(12, 8), QPointF(6, 16))
        p.drawLine(QPointF(6, 16), QPointF(12, 24))
        p.drawLine(QPointF(20, 8), QPointF(26, 16))
        p.drawLine(QPointF(26, 16), QPointF(20, 24))
    elif name == "warn":
        p.drawLine(QPointF(16, 5), QPointF(28, 26))
        p.drawLine(QPointF(28, 26), QPointF(4, 26))
        p.drawLine(QPointF(4, 26), QPointF(16, 5))
        p.drawLine(QPointF(16, 12), QPointF(16, 19))
        p.drawEllipse(QRectF(14.8, 21.5, 2.4, 2.4))
    elif name == "errorx":
        p.drawPolygon(QPolygonF([QPointF(10, 4), QPointF(22, 4),
                                 QPointF(28, 10), QPointF(28, 22),
                                 QPointF(22, 28), QPointF(10, 28),
                                 QPointF(4, 22), QPointF(4, 10)]))
        p.drawLine(QPointF(11, 11), QPointF(21, 21))
        p.drawLine(QPointF(21, 11), QPointF(11, 21))
    elif name == "sshkey":
        p.drawRect(QRectF(3, 7, 26, 18))
        p.drawEllipse(QRectF(9, 12, 5, 5))
        p.drawLine(QPointF(14, 14.5), QPointF(23, 14.5))
        p.drawLine(QPointF(20, 14.5), QPointF(20, 17.5))
        p.drawLine(QPointF(23, 14.5), QPointF(23, 17.5))
    elif name == "puzzle":
        p.drawArc(QRectF(6, 6, 20, 20), 30 * 16, 300 * 16)
        p.drawEllipse(QRectF(14, 2, 5, 5))
        p.drawEllipse(QRectF(25, 14, 5, 5))
    elif name == "compass":
        p.drawEllipse(QRectF(5, 5, 22, 22))
        p.drawPolygon(QPolygonF([QPointF(20, 9), QPointF(13, 13),
                                 QPointF(9, 23), QPointF(17, 17)]))
    else:
        from .toolglyphs import draw as _motif      # the tool-tab motifs (row 75)
        if not _motif(name, p, color):
            p.drawEllipse(QRectF(8, 8, 16, 16))
    p.end()
    return QIcon(pm)
