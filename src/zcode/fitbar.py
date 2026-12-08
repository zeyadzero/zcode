"""Tab bars that never leave a tab cut off at the bar's edge.

Two modes:

paging=True   every tab keeps its natural width. The tabs that do not fit are
              hidden and two small arrows at the right end page through them, so
              what you see is always a whole tab with its whole label.
paging=False  every visible tab is shrunk proportionally to fit the bar. Used
              where an outer control already pages the set (the group strip).

A tab hidden by someone else (the group strip hides the tools of the other
groups) is left alone: the bar only ever re-shows tabs it hid itself.

The available width is taken from the tab widget that owns the bar, never from
the bar itself: the bar's own width would feed its size hint back into the
layout and collapse it.
"""
from PyQt5.QtCore import QSize, Qt, QTimer
from PyQt5.QtWidgets import QTabBar, QToolButton


class FitTabBar(QTabBar):
    def __init__(self, parent=None, min_width=64, paging=False, measure="parent"):
        super().__init__(parent)
        self._min_width = min_width
        self._paging = paging
        self._measure = measure
        self._offset = 0
        self._mine = set()        # tabs this bar hid, so it may show them again
        self.allow = None         # owner's predicate: may this tab be shown at all? (row 213)
        self._fitting = False
        if paging:
            # 3.92.x: our own arrows page exactly one tab per click and stay put at either
            # end; Qt's scroll buttons move by a few pixels and can leave the current tab
            # off screen, so the paging bars use ours.
            self.setUsesScrollButtons(False)
            # A tab never shrinks below its own label. Qt's default (expanding on, elide on)
            # squeezes every tab when the strip runs out of room and cuts the label to
            # "Se... Li... We..."; with both off the tab keeps its natural width, the tabs
            # that do not fit are hidden by refit() and the arrows carry them.
            self.setExpanding(False)
            self.setElideMode(Qt.ElideNone)
        # the strip itself keeps the current tab in view: a tab widget built with this bar
        # directly (the tool and bottom strips) never connected currentChanged to reveal.
        _p = self.parentWidget()
        if _p is not None and hasattr(_p, "currentChanged"):
            try:
                _p.currentChanged.connect(self.reveal)
            except Exception:
                pass
        self._prev = self._arrow("\u2039", -1, "Previous tabs | التابات السابقة")
        self._next = self._arrow("\u203a", +1, "Next tabs | التابات التالية")

    def _arrow(self, text, step, tip):
        b = QToolButton(self)
        b.setText(text)
        b.setObjectName("tabPage")
        b.setAutoRaise(True)
        b.setFocusPolicy(Qt.NoFocus)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedSize(18, 18)
        b.setToolTip(tip)
        b.clicked.connect(lambda: self.page(step))
        b.hide()
        return b

    def _available(self):
        # Where the room is measured. A QTabBar shrinks to its tabs, so a bar
        # that may use the whole row (the editor tabs) has to measure the
        # parent, or it pages away tabs that would have fitted. A bar sitting
        # in a row beside other widgets (the tool group strip) has to measure
        # itself, because the row is wider than the space the bar really gets.
        if self._paging and self._measure == "self" and self.width() > 0:
            w = self.width()
        else:
            p = self.parentWidget()
            w = p.width() if p is not None else self.width()
            if w <= 0:
                w = self.width()
        return w - 4 if w > 200 else 0

    def minimumSizeHint(self):
        return QSize(120, super().minimumSizeHint().height())

    def tabSizeHint(self, i):
        sup = super().tabSizeHint
        s = sup(i)
        if self._paging:
            if s.width() < self._min_width:
                s.setWidth(self._min_width)   # readable, never a three-letter stub
            return s
        avail = self._available()
        n = self.count()
        if not n or avail <= 0:
            return s
        vis = [k for k in range(n) if self.isTabVisible(k)]
        total = sum(sup(k).width() for k in vis)
        if total <= avail:
            return s
        s.setWidth(max(self._min_width, int(avail * s.width() / total)))
        return s

    # ------------------------------------------------------------- paging
    def _pool(self):
        """Tabs that may be shown, with their natural widths. A tab this bar hid itself is
        still part of the pool, otherwise the paging window collapses to the one tab that is
        left on screen and the next arrow has nowhere to go."""
        sup = super().tabSizeHint
        # The same floor tabSizeHint applies, or the window is measured with widths the
        # tabs do not actually get and the last tab is clipped under the arrow.
        return [(i, max(self._min_width, sup(i).width())) for i in range(self.count())
                if (self.isTabVisible(i) or i in self._mine) and (self.allow is None or self.allow(i))]

    def _window(self):
        """(start, end) slice of the visible pool that fits, from the offset."""
        pool = self._pool()
        avail = self._available()
        if not pool or avail <= 0:
            return 0, len(pool)
        total = sum(w for _i, w in pool)
        if total <= avail:
            return 0, len(pool)
        budget = avail - 80        # room for the two arrows, so the last tab is never under them
        start = max(0, min(self._offset, len(pool) - 1))
        used, end = 0, start
        while end < len(pool) and used + pool[end][1] <= budget:
            used += pool[end][1]
            end += 1
        if end == start:
            end = start + 1
        # Fill the room on the left of the offset as well. Without this a strip parked on
        # its last tab showed that one tab and an empty bar, which reads as a broken strip.
        if end >= len(pool):
            while start > 0 and used + pool[start - 1][1] <= budget:
                start -= 1
                used += pool[start][1]
        return start, end

    def refit(self):
        if not self._paging or self._fitting:
            return
        # 3.92.x: whatever this bar hid itself has to come back first, even when Qt's own
        # scroll buttons are on. They were left hidden for good otherwise, which is how a
        # page at the end of a strip (a bottom-strip tab, a tool group) could go missing
        # with no arrow and no menu entry to reach it.
        if self.usesScrollButtons():
            self._prev.setVisible(False)
            self._next.setVisible(False)
            return
        if self._mine:                     # undo our own hiding before measuring again
            self._fitting = True
            try:
                for i in sorted(self._mine):
                    # row 213: only undo our own hiding for tabs the owner still allows.
                    # Re-showing a tab the group filter has hidden is what left all twelve
                    # tools on the strip while the group bar said Remote.
                    if self.allow is None or self.allow(i):
                        self.setTabVisible(i, True)
                self._mine.clear()
            finally:
                self._fitting = False
        if self._available() <= 0:
            # before the first layout pass the bar has no width yet; hiding tabs on that
            # measurement hid every tab in the strip and left nothing to click.
            return
        self._fitting = True
        try:
            start, end = self._window()
            pool = [i for i, _w in self._pool()]
            cur = self.currentIndex()
            # Snap to the current tab only when it CHANGED (a click, a keyboard move, the
            # Hub opening a tool). Snapping on every refit undid the arrow paging: the strip
            # jumped back to the tab it was on and the arrows looked dead.
            if cur != getattr(self, "_last_cur", -1) and cur in pool and cur not in pool[start:end]:
                self._offset = pool.index(cur)
                start, end = self._window()
            self._last_cur = cur
            keep = set(pool[start:end])
            for i in pool:
                if i not in keep:
                    self.setTabVisible(i, False)
                    self._mine.add(i)
            self._place_arrows(start, end, len(pool))
        finally:
            self._fitting = False

    def _rtl(self):
        return self.layoutDirection() == Qt.RightToLeft

    def _place_arrows(self, start, end, total):
        over = start > 0 or end < total
        self._prev.setVisible(over and start > 0)
        self._next.setVisible(over and end < total)
        y = max(0, (self.height() - 18) // 2)
        if self._rtl():
            # tabs run right to left: the arrows sit at the left end, and the
            # leftmost one pages on to the tabs that are further left
            self._prev.setText("\u203a")
            self._next.setText("\u2039")
            self._next.move(4, y)
            self._prev.move(26, y)
        else:
            self._prev.setText("\u2039")
            self._next.setText("\u203a")
            x = max(0, self.width() - 46)
            self._prev.move(x, y)
            self._next.move(x + 22, y)
        self._prev.raise_()
        self._next.raise_()

    def page(self, step):
        """One tab per click. At either end the offset stays where it is."""
        start, end = self._window()
        pool = self._pool()
        if not pool:
            return
        if step > 0:
            if end >= len(pool):
                return                      # already showing the last tab
            self._offset = min(start + 1, len(pool) - 1)
        else:
            if start <= 0:
                return                      # already showing the first tab
            self._offset = max(0, start - 1)
        self.refit()

    def reveal(self, i):
        if not self._paging or i < 0:
            return
        if i in self._mine:                # a tab this bar hid must be shown on demand
            self.refit()
        self._last_cur = -1                # force the snap for an explicit reveal
        pool = [k for k, _w in self._pool()]
        start, end = self._window()
        if i in pool and i not in pool[start:end]:
            self._offset = pool.index(i)
            self.refit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refit()

    def tabInserted(self, i):
        super().tabInserted(i)
        if self._paging:
            # the full label on hover, so a tab that sits at the edge of the strip still
            # says what it is. Only when nothing more useful was set already.
            t = self.tabText(i)
            if t and not self.tabToolTip(i):
                self.setTabToolTip(i, t)
            QTimer.singleShot(0, self.refit)

    def tabRemoved(self, i):
        super().tabRemoved(i)
        if self._paging:
            QTimer.singleShot(0, self.refit)


def fit_tabs(tw, min_width=64):
    """Give a QTabWidget a paging bar: whole tabs only, arrows for the rest."""
    bar = FitTabBar(tw, min_width=min_width, paging=True)
    tw.setTabBar(bar)
    bar.setExpanding(False)
    bar.setElideMode(Qt.ElideNone)
    bar.setUsesScrollButtons(False)
    tw.currentChanged.connect(bar.reveal)
    return bar
