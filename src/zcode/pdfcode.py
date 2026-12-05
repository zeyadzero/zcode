"""PDF as code: write the document in Markdown, export a real PDF.

Rendering is Qt's own engine: QTextDocument renders the Markdown and QPrinter
writes the PDF file. Nothing external is needed and nothing is installed.
"""

from PyQt5.QtCore import QRectF, QSizeF, Qt
from PyQt5.QtGui import QPageSize, QPainter, QTextDocument
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel,
                             QPlainTextEdit, QPushButton, QSplitter,
                             QTextBrowser, QVBoxLayout, QWidget)

from .i18n import set_textT

SAMPLE = """# Report

Written as Markdown, exported as a real PDF.

## Numbers

| item | qty |
|------|-----|
| disks | 4 |
| nodes | 2 |

- first point
- second point

**bold**, *italic*, `code`.
"""


def _pages(n):
    """English and Arabic number agreement for pages."""
    en = "%d %s" % (n, "page" if n == 1 else "pages")
    if n == 1:
        ar = "صفحة واحدة"
    elif n == 2:
        ar = "صفحتان"
    elif 3 <= n <= 10:
        ar = "%d صفحات" % n
    else:
        ar = "%d صفحة" % n
    return en, ar


def _words(n):
    """English and Arabic number agreement for words."""
    en = "%d %s" % (n, "word" if n == 1 else "words")
    if n == 1:
        ar = "كلمة واحدة"
    elif n == 2:
        ar = "كلمتان"
    elif 3 <= n <= 10:
        ar = "%d كلمات" % n
    else:
        ar = "%d كلمة" % n
    return en, ar


class PdfCodePage(QWidget):
    """Markdown in, PDF out, with a live preview."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        hint = QLabel(
            "Write the document in Markdown. Render shows it, Export writes a real "
            "PDF with Qt's own engine, nothing to install. | "
            "اكتب المستند بصيغة Markdown. زر العرض يعرضه، وزر التصدير يكتب PDF حقيقيًا "
            "بمحرك Qt نفسه، بدون تثبيت أي أداة.")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        row.addWidget(QLabel("Page | المقاس"))
        self.size = QComboBox()
        self.size.addItem("A4", QPageSize.A4)
        self.size.addItem("Letter", QPageSize.Letter)
        row.addWidget(self.size)
        self.render_btn = QPushButton("Render | اعرض")
        self.render_btn.clicked.connect(self.render)
        row.addWidget(self.render_btn)
        self.export_btn = QPushButton("Export PDF | تصدير PDF")
        self.export_btn.setObjectName("accent")
        self.export_btn.clicked.connect(lambda: self.export_pdf())
        row.addWidget(self.export_btn)
        row.addStretch(1)
        lay.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.src = QPlainTextEdit(SAMPLE)
        self.src.setPlaceholderText("Markdown here | اكتب Markdown هنا")
        self.view = QTextBrowser()
        split.addWidget(self.src)
        split.addWidget(self.view)
        split.setSizes([420, 520])
        lay.addWidget(split, 1)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        lay.addWidget(self.status)
        self.render()

    def _doc(self):
        d = QTextDocument()
        d.setMarkdown(self.src.toPlainText())
        d.setDefaultFont(self.font())
        # a tight marker column: the default leaves the bullet far from its text
        d.setIndentWidth(16)
        return d

    def render(self):
        self.view.setHtml(self._doc().toHtml())
        en, ar = _words(len(self.src.toPlainText().split()))
        set_textT(self.status, "rendered, %s | جاهز، %s" % (en, ar))

    def export_pdf(self, path=None):
        if not path:
            path, _ = QFileDialog.getSaveFileName(
                self, "PDF | PDF", "document.pdf", "PDF (*.pdf)")
        if not path:
            return None
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(path)
        pr.setPageSize(self.size.currentData())
        # the document lays out in points, so the device has to be a point grid
        # too, or HighResolution draws the text at 1/16 of the page
        pr.setResolution(72)
        # equal margins on every page, with room under the text for the number
        pr.setPageMargins(20, 18, 20, 26, QPrinter.Millimeter)
        doc = self._doc()
        rect = pr.pageRect()
        footer = 18.0
        doc.setPageSize(QSizeF(rect.width(), rect.height() - footer))
        pages = doc.pageCount()
        painter = QPainter()
        painter.begin(pr)
        for i in range(pages):
            if i:
                pr.newPage()
            painter.save()
            painter.translate(0, -i * (rect.height() - footer))
            doc.drawContents(painter, QRectF(0, i * (rect.height() - footer),
                                             rect.width(), rect.height() - footer))
            painter.restore()
            painter.drawText(QRectF(0, rect.height() - footer + 4, rect.width(), footer - 4),
                             Qt.AlignHCenter | Qt.AlignTop, "%d" % (i + 1))
        painter.end()
        en, ar = _pages(pages)
        set_textT(self.status, "saved %s, %s | حُفظ %s، %s" % (path, en, path, ar))
        return path
