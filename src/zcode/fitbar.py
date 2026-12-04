"""A tab bar that never leaves a tab cut off at the bar's edge.

Qt clips the tab that straddles the right edge when the bar is narrower than
the tabs' natural widths (with scroll buttons the last tab is drawn half
visible). This bar shrinks every tab proportionally instead, so each tab is
drawn whole and its text elides inside its own rect.

The available width is taken from the tab widget that owns the bar, never from
the bar itself: using the bar's own width would feed its size hint back into
its layout and collapse it.
"""
from PyQt5.QtWidgets import QTabBar


class FitTabBar(QTabBar):
    def __init__(self, parent=None, min_width=64):
        super().__init__(parent)
        self._min_width = min_width

    def _available(self):
        p = self.parentWidget()
        w = p.width() if p is not None else self.width()
        return w - 4 if w > 220 else 0

    def tabSizeHint(self, i):
        sup = super().tabSizeHint          # bound before any genexp: zero-arg super breaks inside one
        s = sup(i)
        avail = self._available()
        n = self.count()
        if not n or avail <= 0:
            return s
        vis = [k for k in range(n) if self.isTabVisible(k)]   # hidden tabs take no room
        total = sum(sup(k).width() for k in vis)
        if total <= avail:
            return s
        s.setWidth(max(self._min_width, int(avail * s.width() / total)))
        return s
