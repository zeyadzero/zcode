"""Theme-tinted Z mark for the toolbar (the brand icon stays the fixed
approved gradient; this small mark follows the active theme)."""
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QPixmap, QPainter
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QLabel

from .theme import THEMES, DEFAULT_THEME


def _mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red() + (b.red() - a.red()) * t),
                  int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t)).name()


VB = (150, 285, 780, 465)   # artwork box with brackets
VB_Z = (252, 288, 550, 452)  # Z alone (toolbar)


def mark_svg(c1, c2, br, brackets=False):
    mid = _mix(c1, c2, 0.4)
    vb = VB if brackets else VB_Z
    bk = (('<g fill="none" stroke="%s" stroke-width="46" stroke-linecap="round" stroke-linejoin="round">'
           '<path d="M238 440L172 525L238 610"/><path d="M832 440L898 525L832 610"/></g>') % br) if brackets else ""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d">' % vb + bk +
            '<path d="M385 300H795L728 395H318Z" fill="%s"/>'
            '<path d="M728 395L795 300L470 735H262Z" fill="%s"/>'
            '<path d="M525 612H772L702 735H470Z" fill="%s"/></svg>' % (c1, mid, c2))


def theme_colors(theme):
    t = THEMES.get(theme, THEMES[DEFAULT_THEME])
    return t["accent"], t.get("number", t["accent_dim"]), t.get("dim", t["accent_dim"])


def mark_pixmap(theme, height=26, dpr=1.0, brackets=False):
    c1, c2, br = theme_colors(theme)
    h = int(round(height * dpr))
    vb = VB if brackets else VB_Z
    w = int(round(h * vb[2] / vb[3]))
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    QSvgRenderer(mark_svg(c1, c2, br, brackets).encode()).render(p, QRectF(0, 0, w, h))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


class BrandMark(QLabel):
    """Toolbar brand: just the Z, redrawn for the active theme and screen dpi."""

    def __init__(self, theme=DEFAULT_THEME, size=28, parent=None):
        super().__init__(parent)
        self.setObjectName("brand")
        self._theme = theme
        self._size = size
        self.setToolTip("Z Code")
        self._render()

    def _dpr(self):
        w = self.window().windowHandle() if self.window() else None
        return (w.devicePixelRatio() if w else 0) or self.devicePixelRatioF() or 1.0

    def _render(self):
        self.setPixmap(mark_pixmap(self._theme, self._size, self._dpr(), False))

    def set_theme(self, theme):
        self._theme = theme
        self._render()

    def refresh_theme(self):
        from .theme import current
        self._theme = current()
        self._render()
