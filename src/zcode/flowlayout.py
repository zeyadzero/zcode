"""A layout that wraps its children onto a second line instead of pushing them out.

Row 241: the plugins page put three buttons and a path in one QHBoxLayout. That row
computes its width from its children and never asks whether it fits, so at the panel's
real width the last button ("Create a sample") was drawn 135 px past the edge of the
pane -- measured: right edge 668 in a 533 px panel. A row that never reflows is the
defect, not the size of the window.

FlowLayout puts each child where it fits and starts a new line when it does not, so
the row is exactly as wide as the pane and as tall as it needs to be.
"""
from PyQt5.QtCore import QRect, QSize, QPoint, Qt
from PyQt5.QtWidgets import QLayout, QSizePolicy


class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, spacing=6):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)

    def __del__(self):
        while self.count():
            self.takeAt(0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), test=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _lines(self, width):
        """Split the items into lines that fit `width`: [[(item, w), ...], ...]."""
        m = self.contentsMargins()
        avail = width - m.left() - m.right()
        lines, line, used = [], [], 0
        for item in self._items:
            w = item.sizeHint()
            need = w.width() if not line else w.width() + self.spacing()
            if line and used + need > avail:
                lines.append(line)
                line, used = [(item, w)], w.width()
            else:
                line.append((item, w))
                used += need
        if line:
            lines.append(line)
        return lines, avail

    def _do_layout(self, rect, test):
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        lines, avail = self._lines(rect.width())
        y = area.y()
        for line in lines:
            used = sum(w.width() for _i, w in line) + self.spacing() * (len(line) - 1)
            spare = max(0, avail - used)
            # a field that asked to expand (the search box) takes the room left on its line,
            # so the row still fills a wide window and only wraps when it has to
            growers = [it for it, _w in line
                       if it.widget() is not None
                       and it.widget().sizePolicy().horizontalPolicy() == QSizePolicy.Expanding]
            share = spare // len(growers) if growers else 0
            x = area.x()
            for it, w in line:
                ww = w.width() + (share if it.widget() in growers else 0)
                if not test:
                    it.setGeometry(QRect(QPoint(x, y), QSize(ww, w.height())))
                x = x + ww + self.spacing()
            y = y + max(w.height() for _i, w in line) + self.spacing()
        return y - rect.y() - self.spacing() + m.bottom()
