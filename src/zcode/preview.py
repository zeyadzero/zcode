"""Embedded web preview: QWebEngineView when available, honest fallback otherwise."""
import os

from PyQt5.QtCore import QUrl, Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolButton

try:
    from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEnginePage
    HAS_WEBENGINE = True
except Exception:
    HAS_WEBENGINE = False

SAFE_SCHEMES = ("http", "https", "file", "data", "about", "blob", "qrc")


if HAS_WEBENGINE:
    class PreviewPage(QWebEnginePage):
        """Links stay inside the preview: target=_blank/window.open load in
        this same view, and schemes the view cannot show (mailto:, custom
        app schemes) are ignored instead of being handed to the desktop."""

        def createWindow(self, _type):
            # a throwaway page whose first navigation is redirected into us
            tmp = QWebEnginePage(self.profile(), self)
            tmp.urlChanged.connect(lambda u, me=self, t=tmp: (
                me.setUrl(u) if u.scheme() in SAFE_SCHEMES and not u.isEmpty() else None))
            return tmp

        def acceptNavigationRequest(self, url, nav_type, is_main):
            return url.scheme() in SAFE_SCHEMES


class WebPreview(QWidget):
    """A browser view for previewing HTML files and embedded tool pages."""

    def __init__(self, title="", parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(8, 3, 8, 3)
        self.label = QLabel(title)
        bar.addWidget(self.label, 1)
        self.reload_btn = QToolButton(text="Reload | إعادة تحميل")
        self.reload_btn.clicked.connect(self.reload)
        bar.addWidget(self.reload_btn)
        lay.addLayout(bar)
        self._url = None
        self.view = None
        self._lay = lay
        # WebEngine is heavy: create it only when the panel is first shown
        if not HAS_WEBENGINE:
            msg = QLabel(
                "Web preview needs the Qt WebEngine component. It comes with the Z Code package, "
                "so it looks like it is missing on this system: reinstall the Z Code package. | "
                "معاينة الويب تتطلب مكوّن Qt WebEngine. يأتي مع حزمة Z Code، "
                "ويبدو ناقصًا على هذا الجهاز: أعد تثبيت حزمة Z Code.")
            msg.setAlignment(Qt.AlignCenter)
            msg.setWordWrap(True)
            # Row 239: with the stretch on the label itself the dock squeezed it to 28 px and
            # cut the sentence in half (it needs 54 at this width). The label keeps its full
            # height and the spare room goes to a stretch below it.
            from PyQt5.QtWidgets import QSizePolicy as _QSP
            msg.setSizePolicy(_QSP.Preferred, _QSP.Minimum)
            lay.addWidget(msg)
            lay.addStretch(1)

    def _ensure_view(self):
        if self.view is None and HAS_WEBENGINE:
            self.view = QWebEngineView()
            self.view.setPage(PreviewPage(self.view))
            self._lay.addWidget(self.view, 1)
            if self._url is not None:
                self.view.setUrl(self._url)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._ensure_view()

    def available(self):
        return HAS_WEBENGINE

    def load_file(self, path):
        if not HAS_WEBENGINE:
            return False
        self._url = QUrl.fromLocalFile(os.path.abspath(path))
        self._ensure_view()
        self.view.setUrl(self._url)
        return True

    def load_url(self, url):
        if not HAS_WEBENGINE:
            return False
        self._url = QUrl(url)
        self._ensure_view()
        self.view.setUrl(self._url)
        return True

    def reload(self):
        if HAS_WEBENGINE and self._url is not None and self.view is not None:
            self.view.setUrl(QUrl())  # bust the cache
            self.view.setUrl(self._url)
