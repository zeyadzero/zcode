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
from PyQt5.QtCore import QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtWidgets import (QTabBar, QToolButton, QWidget, QGridLayout, QHBoxLayout,
                             QLabel)


class FitTabBar(QTabBar):
    def __init__(self, parent=None, min_width=64, paging=False, measure="parent",
                 cap_width=None, elide=False):
        super().__init__(parent)
        self._min_width = min_width
        # row 378: a strip that shrinks its labels to a readable floor (five characters) and
        # pages only what still does not fit. cap_width is that floor's width: a tab wider than
        # it is cut to it and its label elided, so eleven readable labels show where six whole
        # names did. elide=True keeps the label visible up to the cap instead of hiding it.
        self._cap_width = cap_width
        self._elide = elide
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
            self.setElideMode(Qt.ElideRight if elide else Qt.ElideNone)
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
        # row 399: the arrows are drawn on the strip, so their width comes out of the room
        # before the tabs are distributed - otherwise a tab sits under an arrow.
        return (w - 4 - 44) if (w > 200 and self._paging) else 0

    def minimumSizeHint(self):
        return QSize(120, super().minimumSizeHint().height())

    def tabSizeHint(self, i):
        sup = super().tabSizeHint
        s = sup(i)
        if self._paging:
            if s.width() < self._min_width:
                s.setWidth(self._min_width)   # readable, never a three-letter stub
            elif self._cap_width and s.width() > self._cap_width:
                s.setWidth(self._cap_width)   # shrink to the floor, the rest pages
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
        def _w(i):
            w = max(self._min_width, sup(i).width())
            return min(w, self._cap_width) if self._cap_width else w
        return [(i, _w(i)) for i in range(self.count())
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
        # row 399: QTabWidget lays the bar out at its size hint, so an inner strip showed the
        # bar (and its arrows) in the middle of the strip with dead space beside it. The bar
        # spans the strip; the room it measures is then the room it really has.
        _p = self.parentWidget()
        if _p is not None and _p.width() > 0 and self.width() != _p.width():
            self.setGeometry(0, self.y(), _p.width(), self.height())
        # 3.92.x: whatever this bar hid itself has to come back first, even when Qt's own
        # scroll buttons are on. They were left hidden for good otherwise, which is how a
        # page at the end of a strip (a bottom-strip tab, a tool group) could go missing
        # with no arrow and no menu entry to reach it.
        # row 399: the decision is the measurement below, never this flag. QTabWidget
        # re-applies usesScrollButtons=True to the bar after setTabBar, and the early return
        # that used to sit here then left every label to be squeezed into a fragment ('Sa'
        # for 'Saved', 'MQ' for 'Kafka/MQ') with no arrow to reach the rest. Turn Qt's own
        # buttons off here instead of trusting the flag to stay off.
        if self.usesScrollButtons():
            self.setUsesScrollButtons(False)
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
        # row 399: an arrow that cannot move is dimmed, not left looking alive - a button that
        # does nothing reads as a frozen app.
        self._can_prev = bool(start > 0)
        self._can_next = bool(end < total)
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
        # row 213: a tool opened from the Hub must be visible even when the strip is too
        # narrow to page it in (five tools read as hidden after open_tool, 17 Dec 10:12).
        # The tab the user just asked for is never the one that stays hidden.
        if not self.isTabVisible(i) and (self.allow is None or self.allow(i)):
            self._fitting = True
            try:
                self.setTabVisible(i, True)
                self._mine.discard(i)
            finally:
                self._fitting = False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refit()

    def _arrow_rects(self):
        return (QRect(2, 0, 20, self.height()),
                QRect(max(0, self.width() - 22), 0, 20, self.height()))

    def paintEvent(self, e):
        """The arrows are painted by the bar itself (row 399).

        The QToolButton arrows are invisible in a grab() of an inner strip however visible
        they report themselves, so a chevron is drawn on each edge whenever tabs are paged
        away - painted by the bar, it lands in every frame by construction.
        """
        super().paintEvent(e)
        if not self._paging or not self._mine:
            return
        from PyQt5.QtGui import QPainter, QColor, QPen
        p = QPainter(self)
        try:   # Qt swallows an exception in paintEvent: the widget just stays blank and every
               # counter says the paint ran (row 399 - a NameError here cost an hour of
               # 'the code runs, the frame is empty'). Print it instead.
            import sys as _sys, traceback as _tb
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(QPen(QColor("#d8dee9")))
            f = p.font()
            f.setPointSizeF(max(9.0, f.pointSizeF() + 3))
            p.setFont(f)
            l, r = self._arrow_rects()
            p.setPen(QPen(QColor("#d8dee9" if getattr(self, "_can_prev", True) else "#5a616b")))
            p.drawText(l, Qt.AlignCenter, "\u2039")
            p.setPen(QPen(QColor("#d8dee9" if getattr(self, "_can_next", True) else "#5a616b")))
            p.drawText(r, Qt.AlignCenter, "\u203a")
        except Exception:
            _tb.print_exc(file=_sys.stderr)
        finally:
            p.end()

    def mousePressEvent(self, e):
        if self._paging and self._mine:
            l, r = self._arrow_rects()
            if l.contains(e.pos()):
                if getattr(self, "_can_prev", True):
                    self.page(-1)
                return
            if r.contains(e.pos()):
                if getattr(self, "_can_next", True):
                    self.page(+1)
                return
        super().mousePressEvent(e)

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
    """Give a QTabWidget a paging bar: whole tabs only, arrows for the rest.

    measure="self" (row 399): the room is the bar's own width. Measuring the parent made
    an inner strip believe it had the room of the widest page inside it, so it paged
    nothing and Qt squeezed the labels into fragments ('Sa' for 'Saved', 'MQ' for
    'Kafka/MQ').
    """
    bar = FitTabBar(tw, min_width=min_width, paging=True)
    tw.setTabBar(bar)
    bar.setExpanding(False)
    bar.setElideMode(Qt.ElideNone)
    bar.setUsesScrollButtons(False)
    # QTabWidget keeps its own flag and re-applies it to the bar (row 399): with it on,
    # FitTabBar.refit() steps aside for Qt's buttons and nothing is paged.
    tw.setUsesScrollButtons(False)
    # row 399: a bar that hides tabs shrinks its own size hint, and the strip then shrinks
    # with it - the strip went 330 -> 64 -> 215 while paging, so the room it measured was
    # never the room it had. Expanding keeps the bar as wide as the strip that holds it.
    from PyQt5.QtWidgets import QSizePolicy as _QSP
    # row 399: break the feedback loop at the container, not at the bar. The bar's own width
    # follows the paging decision, so measuring it (or letting it set the strip's width) made
    # the strip collapse 330 -> 64 -> 215 while paging. The room is the container's width; the
    # bar expands into it; the container itself may shrink to whatever the layout gives it,
    # even though its widest page would ask for more (the 917/968/896 px pages of row 389).
    bar.setSizePolicy(_QSP.Ignored, bar.sizePolicy().verticalPolicy())
    tw.setMinimumWidth(0)
    tw.setSizePolicy(_QSP.Ignored, tw.sizePolicy().verticalPolicy())
    tw.currentChanged.connect(bar.reveal)
    return bar


class FitLabelsTabBar(QTabBar):
    """Every tab on one row: no arrows, and no name cut in the middle.

    A tab's name has three sizes: the full one, a short one from short_provider,
    and none at all (icon only, with the full name in the tooltip). refit()
    measures the strip and picks the widest size that still fits every tab, so
    nothing hides behind a scroll arrow and no label is clipped mid-word. The
    wheel walks the tabs, which is the scrolling the user asked for.
    """

    def __init__(self, parent=None, pad=22, min_tab=26):
        super().__init__(parent)
        self.setExpanding(False)
        self.setElideMode(Qt.ElideNone)
        self.setUsesScrollButtons(False)
        self.setDrawBase(False)
        # take the whole row: a bar that shrinks to its tabs measures itself short
        # and then picks a smaller name size than it has room for
        from PyQt5.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(160)
        self.pad, self.min_tab = pad, min_tab
        self.full_provider = None      # callable(i) -> full label, or None to use the tab's own
        self.short_provider = None     # callable(i, full) -> short label
        self._full = {}
        self._mode = None
        self._busy = False
        self._base_font = None         # the strip's own font, restored out of tiny mode

    # -- the full label is kept per tab even while the bar shows a shorter one
    def tabInserted(self, i):
        super().tabInserted(i)
        self._full = {(k + 1 if k >= i else k): v for k, v in self._full.items()}
        self._full[i] = self.tabText(i)
        QTimer.singleShot(0, self.refit)

    def tabRemoved(self, i):
        super().tabRemoved(i)
        self._full.pop(i, None)
        self._full = {(k - 1 if k > i else k): v for k, v in self._full.items()}
        QTimer.singleShot(0, self.refit)

    def moveTab(self, from_, to):
        """A move is not a remove plus an insert: Qt reorders the tabs and tells nobody, so
        the full-label map stayed keyed to the old positions and refit() then painted the
        label of whatever used to sit at that index onto the page that arrived (row 59,
        measured 12 Dec 09:03: tab 20 held WebServers and read "Packages | الحزم")."""
        super().moveTab(from_, to)
        if from_ == to or not self._full:
            return
        new = {}
        for k, v in self._full.items():
            if k == from_:
                new[to] = v
            elif from_ < to and from_ < k <= to:
                new[k - 1] = v
            elif to < from_ and to <= k < from_:
                new[k + 1] = v
            else:
                new[k] = v
        self._full = new

    def setTabText(self, i, text):
        super().setTabText(i, text)
        # remember the last label that was not written by this bar's own fitting, whatever it
        # is: a pair at creation, then the picked side once the language walk translates the
        # tab. Storing only the pair meant refit() painted the untranslated pair back over the
        # translated label (row 59, measured 12 Dec 09:03). The short and icon states refit
        # writes go through here with _busy set, and those must not become the full label.
        if not self._busy:
            self._full[i] = text

    def full_text(self, i):
        if self.full_provider is not None:
            return self.full_provider(i)
        t = self._full.get(i) or self.tabText(i)
        # never paint both halves: whoever stored this label may have stored the pair (the
        # tool strip is built before the language walk runs), and the bar is the last place
        # that can turn it into one language (row 59, measured 12 Dec 09:03)
        if " | " in t:
            from .i18n import current_lang, pick
            return pick(t, current_lang())
        return t

    def mode(self):
        return self._mode

    def minimumSizeHint(self):
        return QSize(80, super().minimumSizeHint().height())

    def sizeHint(self):
        # A QTabWidget sizes its bar to the bar's own sizeHint, so a bar that only
        # reports its tabs gets a narrow strip and then picks a smaller name size
        # than the row has room for. Ask for the row's width instead.
        p = self.parentWidget()
        w = p.width() if p is not None else 400
        return QSize(max(100, w), super().sizeHint().height())

    def refit(self):
        n = self.count()
        if n == 0 or self.width() <= 0:
            return
        avail = self.width() - 2
        fm = self.fontMetrics()
        # only the tabs on the strip take room; the rest belong to other groups
        idx = [i for i in range(n) if self.isTabVisible(i)]
        if not idx:
            return
        icons = any(not self.tabIcon(i).isNull() for i in idx)
        ip = 20 if icons else 0
        def tot(texts, pad):
            return sum(max(self.min_tab, fm.horizontalAdvance(t.replace("&", "")) + pad + ip)
                       for t in texts)
        full = [self.full_text(i) for i in idx]
        short = [self.short_provider(i, f) if self.short_provider else f for i, f in zip(idx, full)]
        if self._base_font is None:
            self._base_font = self.font()
        # tiny: the short name at two points smaller, which is what lets twelve
        # groups sit on one row in a narrow dock instead of hiding behind an arrow
        tiny_font = self.font()
        tiny_font.setPointSizeF(max(6.0, tiny_font.pointSizeF() - 2))
        fm_tiny = QFontMetrics(tiny_font)
        tiny = sum(max(22, fm_tiny.horizontalAdvance(t.replace("&", "")) + 12 + ip) for t in short)
        mode = "full"
        if tot(full, self.pad) > avail:
            if tot(short, 16) <= avail:
                mode = "short"
            elif tiny <= avail:
                mode = "tiny"
            elif True:
                # Row 329 (Zeyad, 15 Dec 03:55): an empty label is not an option. A tab that
                # has no room for its short name gets that name elided with an ellipsis, and
                # the full name stays in the tooltip. Icon-only tabs were the old fallback,
                # and a strip of bare icons does not tell anyone what the tools are called.
                mode = "elide"
            elif icons:
                mode = "icon"
            else:
                # no icon to fall back on: keep the short name whole and let the
                # wheel walk the strip. A blank tab is worse than an arrow.
                mode = "scroll"
        self._busy = True
        try:
            _room = max(22, avail // max(1, len(idx)) - self.pad - ip)
            txts = {}
            if mode == "elide":
                for _k, _i in enumerate(idx):
                    txts[_i] = fm.elidedText(short[_k], Qt.ElideRight, _room) or short[_k]
                # Two long names elide to the same visible text ("E…" twice), and then the strip
                # shows two tabs nobody can tell apart (row 59). The colliding ones get more room
                # until they differ or until each shows its whole short name; the full name stays
                # in the tooltip either way.
                for _step in range(8):
                    _seen = {}
                    for _i, t in txts.items():
                        _seen.setdefault(t, []).append(_i)
                    _clash = [_i for t, ks in _seen.items() if len(ks) > 1 for _i in ks]
                    if not _clash:
                        break
                    for _i in _clash:
                        _k = list(idx).index(_i)
                        txts[_i] = (fm.elidedText(short[_k], Qt.ElideRight, _room + 7 * (_step + 1))
                                    or short[_k])
            for k, i in enumerate(idx):
                if mode == "elide":
                    txt = txts.get(i, short[k])
                elif mode == "full":
                    txt = full[k]
                else:
                    txt = short[k]
                if self.tabText(i) != txt:
                    self.setTabText(i, txt)
                if self.tabToolTip(i) != full[k]:
                    self.setTabToolTip(i, full[k])
        finally:
            self._busy = False
        if mode != self._mode:
            self._mode = mode
            self.setFont(tiny_font if mode == "tiny" else self._base_font)
            pad = {"icon": "3px 4px", "tiny": "3px 5px", "short": "7px 8px",
                   "scroll": "7px 8px", "elide": "7px 6px"}.get(mode, "7px 10px")
            name = self.objectName()
            sel = ("QTabBar#%s::tab { padding: %s; } QTabBar#%s::tab:selected { padding: %s; font-weight: normal; }"
                   % (name, pad, name, pad)) if name else \
                  ("QTabBar::tab { padding: %s; } QTabBar::tab:selected { padding: %s; font-weight: normal; }"
                   % (pad, pad))
            self.setStyleSheet(sel)
            self.updateGeometry()
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if d:
            j = self.currentIndex() + (1 if d < 0 else -1)
            if 0 <= j < self.count():
                self.setCurrentIndex(j)
        e.accept()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refit()
        # the widget's own width is only the new one once the resize is through
        QTimer.singleShot(0, self.refit)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.refit)


class _TabLabel(QLabel):
    """A tab label that draws its text exactly as given.

    A QToolButton reads '&' as a mnemonic: "Servers & IaC" came out as "Servers _IaC" with the
    ampersand eaten, and "&&" came out as two ampersands (row 388, main 08:35). A label draws
    the string it is handed, so the group name shows the way it is written.
    """

    clicked = pyqtSignal()

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self._on = False
        self.setAttribute(Qt.WA_Hover, True)

    def setChecked(self, on):
        self._on = bool(on)
        self.setProperty("on", "1" if on else "0")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def isChecked(self):
        return self._on

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class FitWrapBar(QWidget):
    """The group strip on one row when the names fit, on two when they do not.

    Row 388 (main, 08:28): eliding is the defect and hiding is worse - a name cut to "Co..."
    or a group behind an arrow is a group the user cannot find. So the strip wraps: it picks
    the widest name that still fits in at most two rows (the full name, else the short one),
    and every group stays on screen with a whole word. The full name is always in the tooltip.
    """

    currentChanged = pyqtSignal(int)

    def __init__(self, parent=None, pad=22, min_tab=26, max_rows=2):
        super().__init__(parent)
        self.pad, self.min_tab, self.max_rows = pad, min_tab, max_rows
        self.full_provider = None
        self.short_provider = None
        self._labels = []
        self._tips = []
        self._hidden = set()
        self._cur = -1
        self._mode = None
        self._buttons = []
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(2)
        self._base_font = None
        # tight padding: the twelve group names have to sit on two rows in a 496 px dock, and
        # the default button padding is what pushes them onto a third row (row 388)
        self.setStyleSheet("QLabel#toolGroup { padding: 2px 6px; color: #d8dee9; }"
                           " QLabel#toolGroup[on=\"1\"] { color: #e8b04b; font-weight: bold; }")

    # ---- the QTabBar surface ToolGroups uses -------------------------------------
    def count(self):
        return len(self._buttons)

    def addTab(self, text):
        i = len(self._buttons)
        b = _TabLabel(text, self)
        b.setObjectName("toolGroup")
        b.setFocusPolicy(Qt.NoFocus)
        b.setAlignment(Qt.AlignCenter)
        b.clicked.connect(lambda k=i: self.setCurrentIndex(k))
        self._buttons.append(b)
        self._labels.append(text)
        self._tips.append("")
        if self._cur < 0:
            # a QTabBar selects its first tab as it is added, and ToolGroups reads
            # currentIndex() to know which group is showing: with -1 the group looked empty
            # and every open_tool() read as a failure (smoke_3907, row 213, 17 Dec 10:12)
            self._cur = i
            b.setChecked(True)
        self._relayout()
        return i

    def removeTab(self, i):
        if not (0 <= i < len(self._buttons)):
            return
        b = self._buttons.pop(i)
        b.setParent(None)
        b.deleteLater()
        del self._labels[i]
        del self._tips[i]
        if self._cur >= len(self._buttons):
            self._cur = len(self._buttons) - 1
        self._relayout()

    def tabText(self, i):
        return self._labels[i] if 0 <= i < len(self._labels) else ""

    def setTabText(self, i, t):
        if 0 <= i < len(self._labels):
            self._labels[i] = t
            self._relayout()

    def tabToolTip(self, i):
        return self._tips[i] if 0 <= i < len(self._tips) else ""

    def setTabToolTip(self, i, t):
        if 0 <= i < len(self._tips):
            self._tips[i] = t
            self._buttons[i].setToolTip(t)

    def setTabVisible(self, i, on):
        if not (0 <= i < len(self._buttons)):
            return
        if on:
            self._hidden.discard(i)
        else:
            self._hidden.add(i)
        self._relayout()

    def isTabVisible(self, i):
        return 0 <= i < len(self._buttons) and i not in self._hidden

    def currentIndex(self):
        return self._cur

    def setCurrentIndex(self, i):
        if not (0 <= i < len(self._buttons)) or i == self._cur:
            return
        self._cur = i
        for k, b in enumerate(self._buttons):
            b.setChecked(k == i)
        self.currentChanged.emit(i)

    def full_text(self, i):
        if self.full_provider is not None:
            return self.full_provider(i)
        t = self.tabText(i)
        if " | " in t:
            from .i18n import current_lang, pick
            return pick(t, current_lang())
        return t

    def mode(self):
        return self._mode

    def refit(self):
        self._relayout()

    def tabAt(self, pos):
        for i, b in enumerate(self._buttons):
            if b.isVisible() and b.geometry().contains(pos):
                return i
        return -1

    def tabRect(self, i):
        if 0 <= i < len(self._buttons):
            return self._buttons[i].geometry()
        return QRect()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if d:
            j = self._cur + (1 if d < 0 else -1)
            if 0 <= j < len(self._buttons):
                self.setCurrentIndex(j)

    # QTabBar options ToolGroups sets; the wrapper has no use for them
    def setExpanding(self, *_a, **_k):
        pass

    def setUsesScrollButtons(self, *_a, **_k):
        pass

    def setElideMode(self, *_a, **_k):
        pass

    def setDrawBase(self, *_a, **_k):
        pass

    # ---- the two-row layout ------------------------------------------------------
    def _texts(self, mode):
        out = []
        for i in range(len(self._buttons)):
            if mode == "full":
                out.append(self.full_text(i))
            else:
                f = self.full_text(i)
                out.append(self.short_provider(i, f) if self.short_provider else f)
        return out

    def _rows_for(self, texts, avail):
        fm = self.fontMetrics()
        rows, used = 1, 0
        for t in texts:
            w = fm.horizontalAdvance(t.replace("&", "")) + self.pad
            w = max(w, self.min_tab)
            if used == 0:
                used = w
            elif used + w + 2 <= avail:
                used += w + 2
            else:
                rows += 1
                used = w
        return rows

    def _relayout(self):
        avail = max(80, self.width() - 4)
        for mode in ("full", "short"):
            texts = self._texts(mode)
            for i, b in enumerate(self._buttons):
                # the labels arrive with '&' escaped as '&&' because they were written for a
                # QTabBar, which reads it as a mnemonic. A QToolButton does not, so the escape
                # showed on screen as "Servers && IaC" (main, 08:35). Unescape for display;
                # the model keeps its escaped form.
                # the labels are stored with '&' escaped as '&&' for a QTabBar. A QToolButton
                # draws both ampersands ("Servers && IaC" reached the screen - main, 08:35),
                # so the display text carries one. The model keeps its escaped form.
                b.setText((texts[i] if i < len(texts) else self.tabText(i)).replace("&&", "&"))
                b.setToolTip((self._tips[i] or self.full_text(i)).replace("&&", "&"))
            widths = [max(self.min_tab, b.sizeHint().width()) for b in self._buttons]
            rows, used = 1, 0
            for w in widths:
                if not used:
                    used = w
                elif used + w + 2 <= avail:
                    used += w + 2
                else:
                    rows += 1
                    used = w
            self._mode = mode
            if rows <= self.max_rows:
                break
        # the button's own sizeHint is the width its style needs for the whole label: a width
        # this code computes itself came out short and the widget elided the name (row 388).
        while self._grid.count():
            self._grid.takeAt(0)
        rows, used, groups = [], 0, []
        for b, w in zip(self._buttons, widths):
            if used and used + w + 2 > avail:
                groups.append(rows)
                rows, used = [], 0
            b.setFixedWidth(w)
            b.setVisible(self._buttons.index(b) not in self._hidden)
            rows.append(b)
            used += w + 2
        groups.append(rows)
        for r, bs in enumerate(groups):
            holder = QWidget(self)
            h = QHBoxLayout(holder)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(2)
            for b in bs:
                b.setParent(holder)
                h.addWidget(b)
            h.addStretch(1)
            self._grid.addWidget(holder, r, 0)
        self.updateGeometry()

    def sizeHint(self):
        return QSize(max(120, self.width()), max(26, self.height()))
