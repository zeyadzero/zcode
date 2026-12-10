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

    def _do_layout(self, rect, test):
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_height = area.x(), area.y(), 0
        for item in self._items:
            w = item.sizeHint()
            if x + w.width() > area.right() + 1 and line_height > 0:
                x = area.x()
                y = y + line_height + self.spacing()
                line_height = 0
            if not test:
                item.setGeometry(QRect(QPoint(x, y), w))
            x = x + w.width() + self.spacing()
            line_height = max(line_height, w.height())
        return y + line_height - rect.y() + m.bottom()
