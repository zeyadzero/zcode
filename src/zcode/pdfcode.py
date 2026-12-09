"""PDF as code: write the document in Markdown, export a real PDF.

Rendering is Qt's own engine: QTextDocument renders the Markdown and QPrinter
writes the PDF file. Nothing external is needed and nothing is installed.
"""

from PyQt5.QtCore import QRectF, QSizeF, Qt
from PyQt5.QtGui import QPageSize, QPainter, QTextDocument
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel,
                             QPlainTextEdit, QPushButton, QSplitter, QListWidget,
                             QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from .i18n import T, set_textT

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
        ar = "%d صفحات" % n  # arabic-lead-ok: composed as "جاهز، 3 صفحات"
    else:
        ar = "%d صفحة" % n  # arabic-lead-ok: composed after a word
    return en, ar


def _words(n):
    """English and Arabic number agreement for words."""
    en = "%d %s" % (n, "word" if n == 1 else "words")
    if n == 1:
        ar = "كلمة واحدة"
    elif n == 2:
        ar = "كلمتان"
    elif 3 <= n <= 10:
        ar = "%d كلمات" % n  # arabic-lead-ok: composed as "جاهز، 3 كلمات"
    else:
        ar = "%d كلمة" % n  # arabic-lead-ok: composed after a word
    return en, ar


class _PdfWritePage(QWidget):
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
        from .savefeedback import saved
        saved(self, path, status=self.status, note=T("%s | تم الحفظ، %s" % (en, ar)))
        return path


class PdfReadPage(QWidget):
    """Read an existing PDF as code: its own objects, page by page, plus the text
    layer read back through each font's ToUnicode map."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.doc = None
        lay = QVBoxLayout(self)
        hint = QLabel(
            "Open a PDF and read it the way the file is written: its objects, its pages, "
            "and the text it draws. Nothing is uploaded and nothing is rendered. | "
            "افتح ملف PDF واقرأه كما هو مكتوب: كائناته وصفحاته والنص الذي يرسمه. "
            "لا يُرسل الملف إلى أي مكان ولا يُعرض كصفحة.")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        self.open_btn = QPushButton("Open PDF | افتح PDF")
        self.open_btn.setObjectName("accent")
        self.open_btn.clicked.connect(self.open_file)
        row.addWidget(self.open_btn)
        self.copy_btn = QPushButton("Copy | نسخ")
        self.copy_btn.clicked.connect(self.copy_text)
        row.addWidget(self.copy_btn)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        row.addWidget(self.status, 1)
        lay.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.tree = QListWidget()
        self.tree.setMinimumWidth(220)
        self.tree.currentRowChanged.connect(self.show_item)
        split.addWidget(self.tree)
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        from PyQt5.QtGui import QFont
        f = QFont("DejaVu Sans Mono")
        f.setStyleHint(QFont.Monospace)
        self.code.setFont(f)
        split.addWidget(self.code)
        split.setSizes([240, 700])
        lay.addWidget(split, 1)

    def open_file(self, path=None):
        from .pdfread import parse_pdf
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "PDF | PDF", "", "PDF (*.pdf)")
        if not path:
            return
        try:
            self.doc = parse_pdf(path)
        except Exception as e:
            self.status.setText("-- %s" % e)
            return
        self.tree.clear()
        for i in range(len(self.doc.pages)):
            self.tree.addItem(T("page %d | صفحة %d" % (i + 1, i + 1)))
        for i, o in enumerate(self.doc.objects):
            self.tree.addItem("object %d 0  (%s)" % (o.num, o.kind))
        self.tree.setCurrentRow(0)
        set_textT(self.status, "%d pages, %d objects, PDF %s | الصفحات: %d، الكائنات: %d، إصدار PDF %s"
                  % (len(self.doc.pages), len(self.doc.objects), self.doc.version,
                     len(self.doc.pages), len(self.doc.objects), self.doc.version))

    def show_item(self, row):
        if self.doc is None or row < 0:
            return
        pages = len(self.doc.pages)
        if row < pages:
            text = self.doc.page_text(row).replace("\t", " ")
            while "  " in text:
                text = text.replace("  ", " ")
            self.code.setPlainText(text or T("-- لا نص مرسوم في هذه الصفحة | -- this page draws no text"))
            return
        idx = row - pages
        if 0 <= idx < len(self.doc.objects):
            self.code.setPlainText(self.doc.object_text(idx))

    def copy_text(self):
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(self.code.toPlainText())


class PdfCodePage(QWidget):
    """The PDF tool: write one from Markdown, or read an existing one as code."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.write = _PdfWritePage()
        self.read = PdfReadPage()
        self.tabs.addTab(self.write, "write | كتابة")
        self.tabs.addTab(self.read, "read | قراءة")
        lay.addWidget(self.tabs)
