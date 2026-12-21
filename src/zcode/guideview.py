"""In-app user guide: the bundled guide PDF's pages, drawn at build time,
shown as a scrollable, zoomable stack of page images inside Z Code."""
import os

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap, QImageReader
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolButton,
                             QScrollArea, QFrame, QSizePolicy)


class GuideViewer(QWidget):
    """Pages of one bundled guide (ar / en) inside a plain Qt widget, so it
    needs no web engine and no plugin. Page images load on demand around the
    visible area and are dropped again when far away."""

    KEEP = 4          # pages kept above and below the visible one

    def __init__(self, gdir, title, rtl=False, parent=None):
        super().__init__(parent)
        self.gdir = gdir
        self.title = title
        self.pages = sorted(f for f in os.listdir(gdir) if f.endswith(".jpg"))
        self.zoom = 1.0
        self._pix = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(8, 4, 8, 4)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight:bold")
        bar.addWidget(self.title_lbl, 1)
        self.pos_lbl = QLabel("")
        bar.addWidget(self.pos_lbl)
        for text, slot in (("-", lambda: self.set_zoom(self.zoom - 0.2)),
                           ("+", lambda: self.set_zoom(self.zoom + 0.2)),
                           ("100%", lambda: self.set_zoom(1.0))):
            b = QToolButton(text=text)
            b.clicked.connect(slot)
            bar.addWidget(b)
        lay.addLayout(bar)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        lay.addWidget(line)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(10, 10, 10, 20)
        self.body_lay.setSpacing(12)
        self.dims = []
        for f in self.pages:
            sz = QImageReader(os.path.join(gdir, f)).size()
            self.dims.append((max(1, sz.width()), max(1, sz.height())))
        self.labels = []
        for i in range(len(self.pages)):
            lb = QLabel()
            lb.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            lb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            lb.setMinimumHeight(60)
            self.body_lay.addWidget(lb)
            self.labels.append(lb)
        self.body_lay.addStretch(1)
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)
        if rtl:
            self.setLayoutDirection(Qt.RightToLeft)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._fill)
        self.scroll.verticalScrollBar().valueChanged.connect(self._later)
        self._heights()
        self._fill()

    def resizeEvent(self, ev):
        """Pages are laid out for the width they will be drawn at.

        They were filled once, before the dock had a width, so the page kept the size it was
        first scaled to and sat small in the corner of a much wider label - which reads as an
        empty page (owner, 21 Dec 12:22). Every width change refills.
        """
        super().resizeEvent(ev)
        self._heights()
        self._later()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._heights()
        self._later()
        # the dock's width is final only after the first layout pass, so the fill is asked for
        # once more when the event loop turns
        QTimer.singleShot(0, self._fill_once)

    def _fill_once(self):
        self._heights()
        self._fill()

    # ---------- page loading ----------
    def _later(self, *_):
        self._timer.start()

    def _page_width(self):
        w = self.scroll.viewport().width() - 24
        return max(240, int(w * self.zoom))

    def _heights(self):
        """Give every page its real height before it is loaded, so the scroll
        position stays correct while pages arrive."""
        w = self._page_width()
        for i, lb in enumerate(self.labels):
            pw, ph = self.dims[i]
            lb.setFixedHeight(max(60, int(ph * w / pw)))

    def _visible_index(self):
        """Index of the page at the top of the viewport."""
        y = self.scroll.verticalScrollBar().value()
        h = self.scroll.viewport().height()
        for i, lb in enumerate(self.labels):
            if lb.y() + lb.height() >= y - h * 2:
                return i
        return 0

    def _fill(self):
        if not self.pages:
            return
        w = self._page_width()
        cur = self._visible_index()
        lo = max(0, cur - self.KEEP)
        hi = min(len(self.pages) - 1, cur + self.KEEP)
        for i in range(lo, hi + 1):
            if i in self._pix and self._pix[i].width() != w:
                self._pix.pop(i)          # the width changed: the cached page is the old size
            if i not in self._pix:
                pm = QPixmap(os.path.join(self.gdir, self.pages[i]))
                if not pm.isNull():
                    self._pix[i] = pm.scaledToWidth(w, Qt.SmoothTransformation)
                self.labels[i].setPixmap(self._pix.get(i, QPixmap()))
        for i in list(self._pix):
            if i < lo - self.KEEP or i > hi + self.KEEP:
                self._pix.pop(i, None)
                self.labels[i].clear()
        self.pos_lbl.setText("%d / %d" % (cur + 1, len(self.pages)))

    def set_zoom(self, z):
        cur = self._visible_index()
        self.zoom = max(0.4, min(3.0, z))
        w = self._page_width()
        for i in list(self._pix):
            pm = QPixmap(os.path.join(self.gdir, self.pages[i]))
            if not pm.isNull():
                self._pix[i] = pm.scaledToWidth(w, Qt.SmoothTransformation)
                self.labels[i].setPixmap(self._pix[i])
        self._heights()
        # stay on the page the reader was looking at (layout must run first,
        # otherwise the label positions are still the old ones)
        self.body_lay.activate()
        self.body.adjustSize()
        self.scroll.verticalScrollBar().setValue(self.labels[cur].y())
        self._later()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._heights()
        self._later()
