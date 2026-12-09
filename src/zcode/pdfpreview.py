"""The printed page, drawn live beside the source.

`PagePreview` lays the note out at the size of the paper the source asks for and
draws it page by page, the way a PDF viewer shows a document: a sheet of paper,
its margins, and the text where it will land. It is not a second reading view -
it is the page that will print.
"""

from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen
from PyQt5.QtWidgets import QSizePolicy, QWidget

from . import pdfdoc


class PagePreview(QWidget):
    """The source as printed pages: paper, margins, and the text on them."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._doc = None
        self._pages = []
        self._setup = pdfdoc.setup_from_frontmatter({})
        self._page_w = 595.0
        self._page_h = 842.0
        self._gap = 14
        self._pad = 10
        self._zoom = 1.0
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        self.setMinimumWidth(220)

    # -- what it shows ----------------------------------------------------
    def set_source(self, text, setup=None):
        """Lay the source out again. Called on every pause in the typing."""
        setup = setup or pdfdoc.setup_from_frontmatter({})
        body = text or ""
        self._setup = setup
        self._page_w, self._page_h = pdfdoc.paper_points(setup["paper"])
        margin = float(setup["margin"]) * 72.0 / 25.4
        self._margin = margin
        doc = pdfdoc.document(body, setup)
        doc.setPageSize(self._content_size())
        self._doc = doc
        self._pages = self._render_pages(doc)
        self._fit_height()
        self.update()

    def _content_size(self):
        w = max(self._page_w - 2 * getattr(self, "_margin", 56.0), 60.0)
        h = max(self._page_h - 2 * getattr(self, "_margin", 56.0), 60.0)
        return QRectF(0, 0, w, h).size()

    def page_count(self):
        return self._doc.pageCount() if self._doc is not None else 0

    def page_size_pt(self):
        return (self._page_w, self._page_h)

    def content_width_pt(self):
        return self._content_size().width()

    def content_height_pt(self):
        return self._content_size().height()

    def _render_pages(self, doc):
        """Each page drawn once into its own image, at the size of the paper.

        The document is drawn into an image rather than straight onto the widget
        because a QTextDocument drawn through a scaled painter put the text at a
        different size than the sheet it was clipped to - the page came out with
        the right paper and the wrong type. An image is drawn where it is put."""
        cw = self._content_size().width()
        ch = self._content_size().height()
        w = int(round(self._page_w))
        h = int(round(self._page_h))
        pages = []
        for i in range(doc.pageCount()):
            img = QImage(w, h, QImage.Format_ARGB32)
            img.fill(QColor("#ffffff"))
            ip = QPainter(img)
            ip.setRenderHint(QPainter.Antialiasing, True)
            ip.setRenderHint(QPainter.TextAntialiasing, True)
            ip.setClipRect(QRectF(self._margin, self._margin, cw, ch))
            ip.translate(self._margin, self._margin - i * ch)
            doc.drawContents(ip)
            ip.end()
            pages.append(img)
        return pages

    def page_image(self, index=0):
        """One page as an image, for anyone who needs to look at it."""
        if 0 <= index < len(self._pages):
            return self._pages[index]
        return None

    def _fit_height(self):
        """Make the widget tall enough for every page, so the pane scrolls
        instead of clipping the bottom of the sheet."""
        pages = self.page_count()
        if not pages:
            return
        s = self._scale()
        total = (self._pad * 2 + pages * self._page_h * s
                 + (pages - 1) * self._gap + 20)
        self.setMinimumHeight(int(total))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit_height()
        # a resize has to redraw the sheet: without this the pane kept the page
        # it painted at its first width
        self.update()

    def set_zoom(self, zoom):
        """Zoom is about reading the page, so it stops where the page is still a
        page: a quarter size at the small end, three times at the large one."""
        self._zoom = max(0.25, min(3.0, float(zoom)))
        self._fit_height()
        self.update()
        return self._zoom

    def zoom(self):
        return self._zoom

    def zoom_in(self):
        return self.set_zoom(round(self._zoom + 0.1, 3))

    def zoom_out(self):
        return self.set_zoom(round(self._zoom - 0.1, 3))

    def page_top(self, number):
        """Where page `number` (1-based) starts, in widget pixels."""
        n = max(1, min(int(number), max(self.page_count(), 1)))
        return self._pad + (n - 1) * (self._page_h * self._scale() + self._gap)

    def goto_page(self, number):
        """The page number the caller asked for, clamped to the pages there are."""
        n = max(1, min(int(number), max(self.page_count(), 1)))
        self._current = n
        return n

    def page_at(self, y):
        """Which page is at the top of the pane when it is scrolled to `y`."""
        n = self.page_count()
        if n < 1:
            return 1
        step = self._page_h * self._scale() + self._gap
        if step <= 0:
            return 1
        # 2px of slack: page_top() and the scroll bar round to whole pixels, so
        # the exact top of page n lands a hair above the boundary and the reader
        # would be told they are still on page n-1 right after jumping there
        return max(1, min(int((max(int(y), 0) - self._pad + 2) // step) + 1, n))

    def current_page(self):
        return getattr(self, "_current", 1)

    def wheelEvent(self, ev):
        """Ctrl and the wheel zooms the page; the wheel alone scrolls, as it
        should in a viewer."""
        if ev.modifiers() & Qt.ControlModifier:
            delta = ev.angleDelta().y()
            if delta > 0:
                self.zoom_in()
            elif delta < 0:
                self.zoom_out()
            ev.accept()
            return
        super().wheelEvent(ev)

    # -- painting ---------------------------------------------------------
    def _scale(self):
        room = max(self.width() - 2 * self._pad, 80)
        return self._zoom * room / self._page_w

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), self.palette().brush(self.backgroundRole()))
        if self._doc is None:
            p.setPen(self.palette().color(self.foregroundRole()))
            p.drawText(self.rect(), Qt.AlignCenter, "…")
            return
        s = self._scale()
        page_w = self._page_w * s
        page_h = self._page_h * s
        x = (self.width() - page_w) / 2.0
        pages = len(self._pages)
        for i, img in enumerate(self._pages):
            y = self._pad + i * (page_h + self._gap)
            sheet = QRectF(x, y, page_w, page_h)
            # the sheet is paper: white, with a hairline, whatever the app theme is
            p.setPen(QPen(QColor("#8a8a8a"), 1))
            p.setBrush(QColor("#ffffff"))
            p.drawRect(sheet)
            p.drawImage(sheet, img)
            p.setPen(QPen(QColor("#c9c9c9"), 1))
            p.drawText(QRectF(x, y + page_h + 2, page_w, 16), Qt.AlignCenter,
                       "%d / %d" % (i + 1, pages))
        # the height was set when the source changed, not here: growing the
        # widget from inside its own paintEvent left the window showing an older
        # painting of the page

    def sizeHint(self):
        return QSize(int(self._page_w * 0.6), int(self._page_h * 0.6))
