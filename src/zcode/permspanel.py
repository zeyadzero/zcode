"""Zeyad's interactive Linux Permissions tool, embedded inside the IDE."""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel

from .preview import WebPreview, HAS_WEBENGINE


class PermsPanel(QWidget):
    """The full interactive chmod/permissions HTML page (recovered from the
    Linux Permissions site shipped earlier) running inside a tool tab."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.web = WebPreview("Linux Permissions | صلاحيات لينكس")
        lay.addWidget(self.web, 1)
        here = os.path.dirname(os.path.abspath(__file__))
        html = os.path.join(here, "web", "linux-permissions.html")
        if not os.path.exists(html):
            # installed layout: /opt/z-code/web/linux-permissions.html
            alt = "/opt/z-code/web/linux-permissions.html"
            html = alt if os.path.exists(alt) else html
        self._html = html
        self._loaded = False

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self._loaded and HAS_WEBENGINE and os.path.exists(self._html):
            self._loaded = True
            self.web.load_file(self._html)
