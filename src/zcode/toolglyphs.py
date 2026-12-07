"""Own drawn motifs for the tool tabs (row 75): no downloaded logos, no reused
placeholder. Same 32x32 grid and pen as icons.py, so a tab icon and a toolbar
icon look like one family. Every motif here is drawn from primitives."""
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QColor, QPainterPath, QPolygonF


def _pen(p, color, w=2.4):
    from PyQt5.QtGui import QPen
    pen = QPen(QColor(color))
    pen.setWidthF(w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)


def _poly(p, pts, fill=None):
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    if fill:
        p.setBrush(QColor(fill)); p.setPen(Qt.NoPen)
        p.drawPolygon(poly)
        p.setBrush(Qt.NoBrush)
    else:
        p.drawPolygon(poly)


def _gear(p, cx, cy, r, teeth=6):
    import math
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        p.drawLine(QPointF(cx + r * math.cos(a), cy + r * math.sin(a)),
                   QPointF(cx + (r + 3.2) * math.cos(a), cy + (r + 3.2) * math.sin(a)))
    p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))


MOTIFS = ("docker", "compose", "k8s", "iac", "logs", "package", "webserver", "api",
          "browser", "grid", "linechart", "bars", "ml", "ai", "diff2", "hexdot",
          "braces", "keyvalue", "key", "counter", "explain", "token", "digest",
          "graph", "erd", "arch", "vagrant", "trace", "pdf", "note", "remote", "folder",
          "hammer", "chevron", "terminal_linux", "netlab", "words")


def draw(name, p, color):
    """True when this module drew the motif, False when it does not know the name."""
    if name not in MOTIFS:
        return False
    _pen(p, color)
    if name == "docker":                       # container: rounded box, bars, keel line
        p.drawRoundedRect(QRectF(5, 12, 22, 11), 2, 2)
        for x in (9, 14, 19, 24):
            p.drawLine(QPointF(x, 12), QPointF(x, 17))
        p.drawLine(QPointF(8, 27), QPointF(24, 27))
    elif name == "compose":                    # three stacked services
        for i, y in enumerate((5, 13, 21)):
            p.drawRoundedRect(QRectF(6 + i, y, 20 - 2 * i, 7), 1.5, 1.5)
    elif name == "k8s":                        # helm wheel
        import math
        p.drawEllipse(QRectF(9, 9, 14, 14))
        for i in range(7):
            a = 2 * math.pi * i / 7
            p.drawLine(QPointF(16 + 7 * math.cos(a), 16 + 7 * math.sin(a)),
                       QPointF(16 + 12 * math.cos(a), 16 + 12 * math.sin(a)))
    elif name == "iac":                        # document + gear
        p.drawRect(QRectF(4, 5, 14, 22))
        p.drawLine(QPointF(8, 11), QPointF(14, 11))
        p.drawLine(QPointF(8, 16), QPointF(14, 16))
        _gear(p, 23, 21, 4.2)
    elif name == "logs":                       # lines with a caret
        for i, y in enumerate((8, 14, 20, 26)):
            p.drawLine(QPointF(9, y), QPointF(27, y))
        p.drawLine(QPointF(4, 8), QPointF(6, 10))
        p.drawLine(QPointF(6, 10), QPointF(4, 12))
    elif name == "package":                    # parcel with tape
        p.drawRect(QRectF(5, 8, 22, 18))
        p.drawLine(QPointF(5, 14), QPointF(27, 14))
        p.drawLine(QPointF(16, 8), QPointF(16, 14))
        p.drawLine(QPointF(12, 8), QPointF(16, 4))
        p.drawLine(QPointF(16, 4), QPointF(20, 8))
    elif name == "webserver":                  # server + globe
        p.drawRect(QRectF(3, 6, 13, 20))
        p.drawLine(QPointF(3, 12), QPointF(16, 12))
        p.drawLine(QPointF(3, 19), QPointF(16, 19))
        p.drawEllipse(QRectF(19, 9, 12, 12))
        p.drawLine(QPointF(19, 15), QPointF(31, 15))
        p.drawArc(QRectF(22, 9, 6, 12), 90 * 16, 180 * 16)
    elif name == "api":                        # { }
        p.drawLine(QPointF(12, 6), QPointF(8, 6))
        p.drawLine(QPointF(8, 6), QPointF(8, 26))
        p.drawLine(QPointF(8, 26), QPointF(12, 26))
        p.drawLine(QPointF(20, 6), QPointF(24, 6))
        p.drawLine(QPointF(24, 6), QPointF(24, 26))
        p.drawLine(QPointF(24, 26), QPointF(20, 26))
        p.drawLine(QPointF(14, 16), QPointF(18, 16))
    elif name == "browser":                    # window with three dots
        p.drawRect(QRectF(4, 6, 24, 20))
        p.drawLine(QPointF(4, 12), QPointF(28, 12))
        for x in (8, 12, 16):
            p.drawPoint(QPointF(x, 9))
    elif name == "grid":                       # data table
        p.drawRect(QRectF(4, 7, 24, 18))
        for x in (12, 20):
            p.drawLine(QPointF(x, 7), QPointF(x, 25))
        for y in (13, 19):
            p.drawLine(QPointF(4, y), QPointF(28, y))
    elif name == "linechart":                  # axes + polyline
        p.drawLine(QPointF(6, 5), QPointF(6, 26))
        p.drawLine(QPointF(6, 26), QPointF(28, 26))
        p.drawPolyline(QPolygonF([QPointF(9, 21), QPointF(14, 15), QPointF(19, 19), QPointF(26, 9)]))
    elif name == "bars":                       # three bars
        for x, h in ((8, 10), (15, 16), (22, 21)):
            p.drawLine(QPointF(x, 26), QPointF(x, 26 - h))
        p.drawLine(QPointF(5, 26), QPointF(28, 26))
    elif name == "ml":                         # three nodes and edges
        p.drawEllipse(QRectF(5, 13, 7, 7))
        p.drawEllipse(QRectF(21, 4, 7, 7))
        p.drawEllipse(QRectF(21, 21, 7, 7))
        p.drawLine(QPointF(12, 16), QPointF(21, 8))
        p.drawLine(QPointF(12, 17), QPointF(21, 24))
    elif name == "ai":                         # sparkle
        p.drawPolygon(QPolygonF([QPointF(15, 4), QPointF(18, 13), QPointF(27, 16),
                                 QPointF(18, 19), QPointF(15, 28), QPointF(12, 19),
                                 QPointF(3, 16), QPointF(12, 13)]))
        p.drawPoint(QPointF(26, 6))
    elif name == "diff2":                      # two panes with a sign each
        p.drawRect(QRectF(4, 6, 10, 20))
        p.drawRect(QRectF(18, 6, 10, 20))
        p.drawLine(QPointF(7, 12), QPointF(11, 12))
        p.drawLine(QPointF(9, 10), QPointF(9, 14))
        p.drawLine(QPointF(21, 12), QPointF(25, 12))
    elif name == "hexdot":                     # .NET hexagon
        import math
        pts = []
        for i in range(6):
            a = 2 * math.pi * i / 6 - math.pi / 2
            pts.append((16 + 11 * math.cos(a), 16 + 11 * math.sin(a)))
        _poly(p, pts)
        p.drawPoint(QPointF(16, 16))
    elif name == "braces":                     # JSON <-> YAML
        p.drawLine(QPointF(11, 7), QPointF(7, 7))
        p.drawLine(QPointF(7, 7), QPointF(7, 25))
        p.drawLine(QPointF(7, 25), QPointF(11, 25))
        for y in (10, 16, 22):
            p.drawLine(QPointF(21, y), QPointF(26, y))
    elif name == "keyvalue":                   # .env
        p.drawLine(QPointF(5, 10), QPointF(12, 10))
        p.drawLine(QPointF(16, 8), QPointF(16, 12))
        p.drawLine(QPointF(19, 10), QPointF(27, 10))
        p.drawLine(QPointF(5, 20), QPointF(10, 20))
        p.drawLine(QPointF(14, 18), QPointF(14, 22))
        p.drawLine(QPointF(17, 20), QPointF(27, 20))
    elif name == "key":                        # crypto: key
        p.drawEllipse(QRectF(5, 11, 10, 10))
        p.drawLine(QPointF(15, 16), QPointF(28, 16))
        p.drawLine(QPointF(23, 16), QPointF(23, 21))
        p.drawLine(QPointF(27, 16), QPointF(27, 20))
    elif name == "counter":                    # odometer: three windows
        p.drawRoundedRect(QRectF(4, 10, 24, 12), 2, 2)
        for x in (11, 16, 21):
            p.drawLine(QPointF(x, 10), QPointF(x, 22))
    elif name == "explain":                    # prompt + magnifier
        p.drawLine(QPointF(4, 8), QPointF(8, 11))
        p.drawLine(QPointF(8, 11), QPointF(4, 14))
        p.drawLine(QPointF(4, 26), QPointF(14, 26))
        p.drawEllipse(QRectF(15, 4, 13, 13))
        p.drawLine(QPointF(26, 15), QPointF(29, 19))
    elif name == "token":                      # JWT: a tag with a hole
        _poly(p, [(7, 6), (25, 6), (25, 26), (7, 26), (4, 16)])
        p.drawEllipse(QRectF(9, 13, 6, 6))
    elif name == "digest":                     # document folded into lines
        p.drawRect(QRectF(4, 5, 15, 22))
        for y in (11, 16, 21):
            p.drawLine(QPointF(7, y), QPointF(16, y))
        p.drawLine(QPointF(21, 16), QPointF(29, 16))
        p.drawLine(QPointF(26, 13), QPointF(29, 16))
        p.drawLine(QPointF(26, 19), QPointF(29, 16))
    elif name == "graph":                      # JSON graph: nodes and edges
        p.drawRoundedRect(QRectF(4, 4, 9, 7), 1.5, 1.5)
        p.drawRoundedRect(QRectF(19, 13, 9, 7), 1.5, 1.5)
        p.drawRoundedRect(QRectF(4, 22, 9, 7), 1.5, 1.5)
        p.drawLine(QPointF(13, 8), QPointF(19, 15))
        p.drawLine(QPointF(13, 25), QPointF(19, 18))
    elif name == "erd":                        # two tables with a relation
        p.drawRect(QRectF(3, 5, 12, 10))
        p.drawRect(QRectF(17, 18, 12, 10))
        p.drawLine(QPointF(3, 9), QPointF(15, 9))
        p.drawLine(QPointF(17, 22), QPointF(29, 22))
        p.drawLine(QPointF(15, 10), QPointF(17, 22))
    elif name == "arch":                       # module tree
        p.drawRoundedRect(QRectF(10, 3, 12, 8), 1.5, 1.5)
        p.drawRoundedRect(QRectF(2, 21, 12, 8), 1.5, 1.5)
        p.drawRoundedRect(QRectF(18, 21, 12, 8), 1.5, 1.5)
        p.drawLine(QPointF(16, 11), QPointF(16, 16))
        p.drawLine(QPointF(8, 21), QPointF(8, 16))
        p.drawLine(QPointF(24, 21), QPointF(24, 16))
        p.drawLine(QPointF(8, 16), QPointF(24, 16))
    elif name == "vagrant":                    # box with an up arrow
        p.drawRect(QRectF(5, 12, 22, 15))
        p.drawLine(QPointF(5, 12), QPointF(16, 5))
        p.drawLine(QPointF(27, 12), QPointF(16, 5))
        p.drawLine(QPointF(16, 25), QPointF(16, 16))
        p.drawLine(QPointF(13, 19), QPointF(16, 16))
        p.drawLine(QPointF(19, 19), QPointF(16, 16))
    elif name == "trace":                      # terminal + arrow out
        p.drawRect(QRectF(3, 6, 17, 14))
        p.drawLine(QPointF(6, 10), QPointF(9, 13))
        p.drawLine(QPointF(9, 13), QPointF(6, 16))
        p.drawLine(QPointF(11, 16), QPointF(17, 16))
        p.drawLine(QPointF(13, 24), QPointF(28, 24))
        p.drawLine(QPointF(24, 20), QPointF(28, 24))
        p.drawLine(QPointF(24, 28), QPointF(28, 24))
    elif name == "pdf":                        # page with a folded corner
        p.drawPolygon(QPolygonF([QPointF(7, 4), QPointF(20, 4), QPointF(26, 10),
                                 QPointF(26, 28), QPointF(7, 28)]))
        p.drawLine(QPointF(20, 4), QPointF(20, 10))
        p.drawLine(QPointF(20, 10), QPointF(26, 10))
        p.drawLine(QPointF(10, 18), QPointF(23, 18))
        p.drawLine(QPointF(10, 23), QPointF(20, 23))
    elif name == "note":                       # note page with a pen line
        p.drawRect(QRectF(6, 5, 20, 22))
        for y in (11, 16, 21):
            p.drawLine(QPointF(10, y), QPointF(22, y))
        p.drawLine(QPointF(10, 26), QPointF(18, 26))
    elif name == "remote":                     # screen with a link
        p.drawRect(QRectF(3, 5, 20, 14))
        p.drawLine(QPointF(9, 24), QPointF(17, 24))
        p.drawLine(QPointF(13, 19), QPointF(13, 24))
        p.drawEllipse(QRectF(19, 19, 5, 5))
        p.drawEllipse(QRectF(26, 19, 5, 5))
        p.drawLine(QPointF(23, 21), QPointF(27, 21))
    elif name == "hammer":                     # docker build
        p.drawLine(QPointF(8, 24), QPointF(18, 14))
        p.drawLine(QPointF(14, 10), QPointF(24, 6))
        p.drawLine(QPointF(24, 6), QPointF(27, 11))
        p.drawLine(QPointF(27, 11), QPointF(19, 16))
        p.drawLine(QPointF(6, 26), QPointF(10, 22))
    elif name == "chevron":                    # command builder
        p.drawLine(QPointF(11, 8), QPointF(20, 16))
        p.drawLine(QPointF(20, 16), QPointF(11, 24))
        p.drawLine(QPointF(24, 24), QPointF(28, 24))
    elif name == "terminal_linux":             # linux: terminal with a prompt and a bar
        p.drawRect(QRectF(3, 6, 26, 20))
        p.drawLine(QPointF(7, 12), QPointF(10, 15))
        p.drawLine(QPointF(10, 15), QPointF(7, 18))
        p.drawLine(QPointF(13, 18), QPointF(19, 18))
        p.drawLine(QPointF(3, 21), QPointF(29, 21))
    elif name == "netlab":                     # lab: two nodes with a link and a beaker
        p.drawEllipse(QRectF(4, 6, 8, 8))
        p.drawEllipse(QRectF(4, 19, 8, 8))
        p.drawLine(QPointF(12, 10), QPointF(18, 10))
        p.drawLine(QPointF(12, 23), QPointF(18, 23))
        p.drawLine(QPointF(18, 6), QPointF(18, 27))
        p.drawLine(QPointF(18, 16), QPointF(26, 16))
    elif name == "words":                      # word count: lines and a tally
        for y in (8, 13, 18):
            p.drawLine(QPointF(4, y), QPointF(19, y))
        p.drawLine(QPointF(4, 23), QPointF(13, 23))
        p.drawLine(QPointF(22, 8), QPointF(22, 24))
        p.drawLine(QPointF(26, 8), QPointF(26, 24))
        p.drawLine(QPointF(20, 24), QPointF(28, 24))
    elif name == "folder":                     # workspace
        p.drawPolygon(QPolygonF([QPointF(4, 26), QPointF(4, 8), QPointF(13, 8),
                                 QPointF(16, 12), QPointF(28, 12), QPointF(28, 26)]))
    return True
