"""Mermaid studio: editor, templates, themes, auto-render, SVG/PNG export.
Renders with mermaid.js from CDN: the first render needs internet (then it's cached).
Honest fallback: without internet or WebEngine the source stays visible with a note."""
import os
import tempfile
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QPlainTextEdit, QLabel, QComboBox, QCheckBox, QFileDialog)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import QTimer
from .preview import WebPreview, HAS_WEBENGINE
from .i18n import T
from .hint import need, say

TEMPLATE = """<!doctype html><html><head><meta charset="utf-8">
<style>body{{background:{bg};display:flex;justify-content:center;padding:24px;margin:0}}
#error{{color:#f66;font-family:monospace;white-space:pre-wrap}}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@8.14.0/dist/mermaid.min.js"></script>
</head>
<body><div id="error"></div><div id="mm"></div>
<script>
// mermaid 8: last version that runs on Qt 5.15 WebEngine (Chromium 87);
// v9/v10 use ES2022 (Object.hasOwn) and ES-module CDN imports are CORS-blocked from file://
mermaid.initialize({{ startOnLoad: false, theme: '{theme}', securityLevel: 'loose' }});
mermaid.mermaidAPI.parseError = function(e) {{
  document.getElementById('error').textContent = String(e);
}};
try {{
  mermaid.mermaidAPI.render('mmgraph', `{code}`, function(svg) {{
    document.getElementById('mm').innerHTML = svg;
  }});
}} catch (e) {{
  document.getElementById('error').textContent = String(e);
}}
</script></body></html>"""

_THEMES = ["dark", "default", "forest", "neutral"]
_BGS = {"dark": "#0D1426", "default": "#ffffff", "forest": "#ffffff", "neutral": "#f4f4f4"}

TEMPLATES = {
    "Flowchart": "graph TD\n  A[Start] --> B{Decision}\n  B -->|yes| C[Run]\n  B -->|no| D[Skip]\n",
    "Sequence": "sequenceDiagram\n  participant U as User\n  participant S as Server\n  U->>S: request\n  S-->>U: response\n",
    "Class": "classDiagram\n  class Animal {\n    +String name\n    +speak()\n  }\n  Animal <|-- Dog\n",
    "ER": "erDiagram\n  USER ||--o{ ORDER : places\n  ORDER ||--|{ ITEM : contains\n",
    "State": "stateDiagram-v2\n  [*] --> Idle\n  Idle --> Running : start\n  Running --> [*] : stop\n",
    "Gantt": "gantt\n  title Plan\n  section Build\n  Code :a1, 2024-01-01, 7d\n  Test :after a1, 3d\n",
    "Pie": "pie title Languages\n  \"Python\" : 45\n  \"JS\" : 30\n  \"Other\" : 25\n",
    "Git graph": "gitGraph\n  commit\n  branch dev\n  commit\n  checkout main\n  merge dev\n",
}


def _esc_js(code):
    return code.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")


class MermaidPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        note = QLabel(
            "Write Mermaid on the left, render on the right. First render needs internet (the mermaid.js "
            "library downloads once, then it's cached). Export saves SVG/PNG from the current render. | "
            "اكتب Mermaid على اليسار والنتيجة على اليمين. أول تحميل يتطلب إنترنت (تُنزَّل المكتبة مرة ثم تُخزَّن). "
            "التصدير يأخذ من آخر رسمة ظاهرة.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Template | قالب:"))
        self.tmpl = QComboBox()
        self.tmpl.addItems(list(TEMPLATES))
        bar.addWidget(self.tmpl)
        load = QPushButton("Load | تحميل")
        load.clicked.connect(self.load_template)
        bar.addWidget(load)
        bar.addSpacing(12)
        bar.addWidget(QLabel("Theme | ستايل:"))
        self.theme = QComboBox()
        self.theme.addItems(_THEMES)
        bar.addWidget(self.theme)
        self.auto = QCheckBox("Auto render | تحديث تلقائي")
        self.auto.setChecked(True)
        bar.addWidget(self.auto)
        bar.addStretch(1)
        lay.addLayout(bar)

        row = QHBoxLayout()
        self.src = QPlainTextEdit()
        self.src.setFont(QFont("Monospace", 10))
        self.src.setPlainText(TEMPLATES["Flowchart"])
        row.addWidget(self.src, 1)
        self.preview = WebPreview("Mermaid")
        row.addWidget(self.preview, 1)
        lay.addLayout(row, 1)

        brow = QHBoxLayout()
        go = QPushButton("Render | رسم")
        go.setObjectName("accent")
        go.clicked.connect(self.render)
        brow.addWidget(go)
        for label, fn in (("Save .mmd | حفظ", self.save_src),
                          ("Export SVG | صدّر SVG", self.export_svg),
                          ("Export PNG | صدّر PNG", self.export_png)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            brow.addWidget(b)
        brow.addStretch(1)
        lay.addLayout(brow)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        self._deb = QTimer(self, singleShot=True, interval=700)
        self._deb.timeout.connect(self.render)
        self.src.textChanged.connect(self._maybe_auto)
        QTimer.singleShot(300, self.render)

    def load_template(self):
        self.src.setPlainText(TEMPLATES[self.tmpl.currentText()])
        self.render()

    def _maybe_auto(self):
        if self.auto.isChecked():
            self._deb.start()

    def _html_path(self, code):
        theme = self.theme.currentText()
        path = os.path.join(tempfile.gettempdir(), "zcode-mermaid.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(TEMPLATE.format(theme=theme, bg=_BGS.get(theme, "#0D1426"),
                                    code=_esc_js(code)))
        return path

    def render(self):
        code = self.src.toPlainText()
        if not need(self, code.strip(),
                    "Write or paste a diagram first. | اكتب أو الصق مخططًا أولًا."):
            return
        path = self._html_path(code)
        if HAS_WEBENGINE:
            self.preview.load_file(path)
            self.status.setText(T("rendered ✓ | تم الرسم ✓"))
        else:
            self.status.setText(
                T("WebEngine missing, no live preview - the .mmd source and Save still work. | "
                "WebEngine غير مثبّت - لا توجد معاينة حية، لكن الحفظ يعمل"))

    def save_src(self):
        f, _ = QFileDialog.getSaveFileName(self, "Save Mermaid source", "diagram.mmd",
                                           "Mermaid (*.mmd *.txt)")
        if f:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(self.src.toPlainText())
            from .savefeedback import saved
            saved(self, f, status=self.status)

    def _grab_svg(self, cb):
        if not (HAS_WEBENGINE and self.preview.view is not None):
            cb("")
            return
        js = "(function(){var e=document.getElementById('mm');"
        js += "var s=e&&e.querySelector('svg');return s?s.outerHTML:'';})()"
        self.preview.view.page().runJavaScript(js, cb)

    def export_svg(self):
        def got(svg):
            if not svg:
                self.status.setText(
                    T("nothing rendered yet - press Render first | لا توجد رسمة بعد - انقر زر رسم أولًا"))
                return
            f, _ = QFileDialog.getSaveFileName(self, "Export SVG", "diagram.svg", "SVG (*.svg)")
            if f:
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(svg)
                from .savefeedback import saved
                saved(self, f, status=self.status)
        self._grab_svg(got)

    def export_png(self):
        def got(svg):
            if not svg:
                self.status.setText(
                    T("nothing rendered yet - press Render first | لا توجد رسمة بعد - انقر زر رسم أولًا"))
                return
            f, _ = QFileDialog.getSaveFileName(self, "Export PNG", "diagram.png", "PNG (*.png)")
            if not f:
                return
            try:
                from PyQt5.QtSvg import QSvgRenderer
                from PyQt5.QtGui import QImage, QPainter
                from PyQt5.QtCore import Qt, QRectF
                r = QSvgRenderer(bytearray(svg, "utf-8"))
                if not r.isValid():
                    self.status.setText(T("SVG parse failed | فشل قراءة SVG"))
                    return
                size = r.defaultSize()
                w = max(size.width(), 400) * 2
                h = max(size.height(), 300) * 2
                img = QImage(w, h, QImage.Format_ARGB32)
                img.fill(Qt.white if self.theme.currentText() != "dark" else Qt.transparent)
                p = QPainter(img)
                r.render(p, QRectF(0, 0, w, h))
                p.end()
                img.save(f)
                from .savefeedback import saved
                saved(self, f, status=self.status)
            except Exception as e:
                self.status.setText(T("PNG export failed | فشل تصدير PNG: ") + str(e))
        self._grab_svg(got)
