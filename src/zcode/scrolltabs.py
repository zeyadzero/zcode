"""Tab widget whose pages live in scroll areas.

Why: a QTabWidget asks for the size of its LARGEST page, so one tall tool
panel made the whole window's minimum size bigger than a laptop screen (the
window manager then hides or disables Maximize). With scroll areas every page
can be squeezed and scrolls instead. The public API keeps handing out the
real page widgets, so existing code (indexOf, setCurrentWidget...) is unchanged.
"""
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QTabWidget, QScrollArea, QFrame


class ScrollTabs(QTabWidget):
    structure_changed = pyqtSignal()   # 3.90.7: a tab was added or removed (tool groups re-apply)

    def __init__(self, parent=None):
        super().__init__(parent)
        from .fitbar import FitTabBar
        # row 378: one row of names that are cut to a single letter identifies nothing ("E…",
        # "P…" with nineteen tools open). A tab now never shrinks below a five-character floor;
        # the tabs that do not fit are hidden and two arrows page through them, which is the
        # paging the editor strip has used since 3.92.x. The full name stays in the tooltip and
        # the wheel still walks the strip. Row 329 asked for no empty labels - this has none.
        # row 398: the 66 px cap cut every name to a letter or two ('fil', 'ti', '() f') - the
        # strip showed less than the letter badges row 378 replaced. Whole names, paging for
        # what does not fit, which is what the editor strip has always done.
        _bar = FitTabBar(self, min_width=44, paging=True)
        self.setTabBar(_bar)
        # row 398: QTabWidget keeps its own elide mode (default ElideRight) whatever the bar
        # is set to, so the label was cut even with the cap gone. Turn it off on the widget.
        from PyQt5.QtCore import Qt as _Qt
        self.setElideMode(_Qt.ElideNone)
        self._pages = {}      # id(scroll) -> page
        self.currentChanged.connect(self._show_page)

    def tabInserted(self, i):
        super().tabInserted(i)
        self.structure_changed.emit()

    def tabRemoved(self, i):
        super().tabRemoved(i)
        self.structure_changed.emit()

    def _wrap(self, page):
        sa = QScrollArea()
        sa.setObjectName("toolScroll")
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa._page = page
        # R49: the page is held out of the widget tree until its tab is first shown.
        # A page that is not parented is not repolished when the theme changes, so a
        # theme switch touches the visible tab instead of all 48 (1 080 ms -> ~50 ms).
        sa._pending = page
        return sa

    def _show_page(self, idx):
        """Parent the page of the tab being shown and let go of the page we left."""
        if idx is None or idx < 0 or idx >= self.count():
            return
        w = super().widget(idx)
        if w is not None:
            pend = getattr(w, "_pending", None)
            if pend is not None:
                w._pending = None
                if pend.parentWidget() is None:
                    w.setWidget(pend)
                    try:   # a page built after a language switch still has raw "EN | AR" labels
                        from .i18n import retranslate_tree
                        retranslate_tree(pend)
                    except Exception:
                        pass
        for i in range(self.count()):
            if i == idx:
                continue
            o = super().widget(i)
            if not isinstance(o, QScrollArea):
                continue
            cur = o.widget()
            if cur is not None and cur is getattr(o, "_page", None):
                o._pending = cur
                o.takeWidget()

    def addTab(self, page, *args):
        i = super().addTab(self._wrap(page), *args)
        if self.currentIndex() == i:
            self._show_page(i)
        return i

    def insertTab(self, index, page, *args):
        i = super().insertTab(index, self._wrap(page), *args)
        if self.currentIndex() == i:
            self._show_page(i)
        return i

    @staticmethod
    def _inner(w):
        # pages can be double-wrapped: mainwindow._scrolled (_zc_inner) inside
        # ScrollTabs._wrap (_page) - unwrap both to reach the real page
        # only our own QScrollArea wrappers carry the hook: a page with its own
        # "_page" attribute (CommandPanel) must not be mistaken for a wrapper
        if isinstance(w, QScrollArea):
            w = getattr(w, "_page", w)
        if isinstance(w, QScrollArea):
            w = getattr(w, "_zc_inner", w)
        return w

    def widget(self, i):
        w = super().widget(i)
        return self._inner(w) if w is not None else None

    def currentWidget(self):
        return self.widget(self.currentIndex())

    @staticmethod
    def _chain(w):
        """The wrapper chain of tab i: every QScrollArea down to the real page."""
        out = []
        for _ in range(12):
            if w is None:
                break
            out.append(w)
            if not isinstance(w, QScrollArea):
                break
            nxt = getattr(w, "_page", None)
            if nxt is None:
                nxt = getattr(w, "_zc_inner", None)
            if nxt is None or nxt is w:
                break
            w = nxt
        return out

    def page_index(self, page):
        """Which tab holds `page`, through any number of wrappers (-1 when it is not there).

        One level of unwrapping was not enough: a page that had been wrapped twice answered
        -1, and the caller's "never lose the tool" fallback then added a second tab for the
        same page - 26 times in smoke_3671_tools_reopen, 58 -> 83 tabs, then a segfault in
        setCurrentIndex (measured 15 Dec 05:07).
        """
        for i in range(self.count()):
            if page in self._chain(super().widget(i)):
                return i
        return -1

    def indexOf(self, page):
        return self.page_index(page)

    def setCurrentWidget(self, page):
        i = self.indexOf(page)
        if i >= 0:
            self.setCurrentIndex(i)

    def removeTab(self, i):
        """3.67.1: hand back the REAL page, fully detached. Pages can sit in two
        scroll wrappers; deleting a wrapper that still owned the page destroyed
        the page the caller had just taken (a crash, or a tool that vanished
        and could not be reopened after being closed from its own window)."""
        w = super().widget(i)
        super().removeTab(i)
        if w is None:
            return
        outer = getattr(w, "_page", None) if isinstance(w, QScrollArea) else None
        try:
            if outer is not None:
                w.takeWidget()                 # outer wrapper lets go of its child
                if isinstance(outer, QScrollArea) and hasattr(outer, "_zc_inner"):
                    outer.takeWidget()         # inner wrapper lets go of the real page
                outer.setParent(None)
        except RuntimeError:
            pass
        w.deleteLater()
        if outer is not None and isinstance(outer, QScrollArea) and outer is not w:
            outer.deleteLater()

    def minimumSizeHint(self):
        from PyQt5.QtCore import QSize
        return QSize(260, 180)


class LooseTabs(QTabWidget):
    """Plain tab widget that does not force the window to its biggest page's size."""
    def __init__(self, parent=None):
        super().__init__(parent)
        from .fitbar import FitTabBar
        self.setTabBar(FitTabBar(self, min_width=70, paging=True))
    def minimumSizeHint(self):
        from PyQt5.QtCore import QSize
        return QSize(200, 130)
