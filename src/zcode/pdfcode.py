"""PDF as code: write the document in Markdown, export a real PDF.

Rendering is Qt's own engine: QTextDocument renders the Markdown and QPrinter
writes the PDF file. Nothing external is needed and nothing is installed.
"""

import os
import re

from PyQt5.QtCore import QRectF, QSizeF, Qt, QUrl
from PyQt5.QtGui import QColor, QImage, QPageSize, QPainter, QTextDocument
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QListWidget,
                             QTabWidget, QTextBrowser, QVBoxLayout, QWidget, QAbstractItemView)

from .i18n import T, pages_ar, set_textT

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
    ar = "صفحة واحدة" if n == 1 else pages_ar(n)  # arabic-lead-ok: composed as "جاهز، 3 صفحات"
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
        row.addWidget(QLabel("Header | الهيدر"))
        self.header_edit = QLineEdit()
        self.header_edit.setPlaceholderText("running header, empty for none | هيدر يتكرر، اتركه فارغًا عند عدم وجوده")
        row.addWidget(self.header_edit, 1)
        self.render_btn = QPushButton("Render | رسم")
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

    BREAK = re.compile(r"(?m)^\s*(?:\\pagebreak|<!--\s*pagebreak\s*-->)\s*$")

    def _docs(self):
        """One document per chunk. A line that is only \\pagebreak or <!-- pagebreak -->
        starts a new page, so the writer decides where the page ends instead of the engine."""
        chunks = [c for c in self.BREAK.split(self.src.toPlainText())]
        docs = []
        for chunk in chunks:
            d = QTextDocument()
            d.setDefaultFont(self.font())
            # a tight marker column: the default leaves the bullet far from its text
            d.setIndentWidth(16)
            # images in the markdown are file paths relative to the document's folder
            base = os.path.dirname(os.path.abspath(self._base or ".")) + "/"
            d.setBaseUrl(QUrl.fromLocalFile(base))
            # setMarkdown drops ![](...) entirely (measured: no <img> in the document's HTML), so
            # each image is inlined as a data URI before parsing. Inlining, not a path, is what
            # makes the PDF self-contained: delete the picture afterwards and it still shows.
            chunk = self._inline_images(chunk, base)
            d.setMarkdown(chunk)
            docs.append(d)
        return docs or [QTextDocument()]

    _img_width = 480

    def _inline_images(self, chunk, base):
        """Turn every ![](file) into an <img> with a data URI and a relative width.

        A picture at its own pixel width overflows the page and is cut off at the margin, so
        the tag carries width:100% and the document scales it to the text column.
        """
        def one(m):
            rel = m.group(1).strip()
            path = rel if os.path.isabs(rel) else os.path.join(base, rel)
            if not os.path.isfile(path):
                return m.group(0)
            ext = os.path.splitext(path)[1].lower()
            mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                    ".gif": "image/gif", ".bmp": "image/bmp", ".svg": "image/svg+xml"}.get(ext, "image/png")
            try:
                import base64
                data = base64.b64encode(open(path, "rb").read()).decode("ascii")
            except Exception:
                return m.group(0)
            # an explicit pixel width, from the page the caller is about to print to: a
            # percentage is not honoured by the document's image layout, and an image wider
            # than the page is dropped from the page instead of being scaled
            return '<img src="data:%s;base64,%s" width="%d" />' % (mime, data, self._img_width)
        return re.sub(r"!\[[^\]]*\]\(([^)\s]+)\)", one, chunk)

    def _doc(self):
        return self._docs()[0]

    _base = None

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
        rect = pr.pageRect()
        # the image is sized to the text column of the page actually being printed
        self._img_width = int(rect.width()) - 4
        docs = self._docs()
        footer = 18.0
        head = 16.0 if self.header_edit.text().strip() else 0.0
        body = rect.height() - footer - head
        pages_total = 0
        for d in docs:
            d.setPageSize(QSizeF(rect.width(), body))
            pages_total += d.pageCount()
        painter = QPainter()
        painter.begin(pr)
        page_no = 0
        for d in docs:
            n = d.pageCount()
            for i in range(n):
                if page_no:
                    pr.newPage()
                painter.save()
                painter.translate(0, head - i * body)
                d.drawContents(painter, QRectF(0, i * body, rect.width(), body))
                painter.restore()
                # a running header and a page number, both in the document's own font but
                # smaller and grey, so they read as furniture and not as text
                small = painter.font()
                small.setPointSizeF(max(7.0, small.pointSizeF() - 3))
                painter.save()
                painter.setFont(small)
                painter.setPen(QColor(110, 110, 110))
                head_text = self.header_edit.text().strip()
                if head_text:
                    painter.drawText(QRectF(0, 0, rect.width(), head - 2),
                                     Qt.AlignLeft | Qt.AlignVCenter, head_text)
                painter.drawText(QRectF(0, rect.height() - footer + 4, rect.width(), footer - 4),
                                 Qt.AlignHCenter | Qt.AlignTop, "%d" % (page_no + 1))
                painter.restore()
                page_no += 1
        painter.end()
        pages = pages_total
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
        # Row 28: the reader could open and copy and nothing else. Saving the text out, jumping to
        # a page by number and searching across the pages are the three things a reader is for.
        self.save_btn = QPushButton("Save text | احفظ النص")
        self.save_btn.clicked.connect(self.save_text)
        row.addWidget(self.save_btn)
        self.goto = QSpinBox()
        self.goto.setMinimum(1)
        self.goto.setMaximum(9999)
        self.goto.setToolTip(T("انتقل لصفحة | go to page"))
        row.addWidget(self.goto)
        self.goto_btn = QPushButton("Go | اذهب")
        self.goto_btn.clicked.connect(self.goto_page)
        row.addWidget(self.goto_btn)
        self.find = QLineEdit()
        self.find.setPlaceholderText(T("ابحث في ملف PDF | search the PDF"))
        self.find.returnPressed.connect(self.find_text)
        row.addWidget(self.find, 1)
        self.find_btn = QPushButton("Find | بحث")
        self.find_btn.clicked.connect(self.find_text)
        row.addWidget(self.find_btn)
        lay.addLayout(row)
        # Owner, 21 Dec 19:10: the status line shared the button row, so in a narrow panel it was
        # clipped mid-word ("الصفحات: 1، الكائ") with no ellipsis to say anything was missing.
        # A clipped word is worse than a missing line: the reader cannot tell it is incomplete.
        # It gets its own line now, wraps, and never sits in a row that can squeeze it.
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(self.status.fontMetrics().height() + 2)
        lay.addWidget(self.status)
        split = QSplitter(Qt.Horizontal)
        self.tree = QListWidget()
        self.tree.setMinimumWidth(220)
        # Owner, 21 Dec 19:10: the last visible row was cut through the middle of its text.
        # The list now snaps its height to a whole number of rows, so it either shows a row
        # completely or not at all, and the scrollbar says there is more.
        self.tree.setVerticalScrollMode(QAbstractItemView.ScrollPerItem)
        self.tree.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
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

    def _snap_tree(self):
        """Show a whole number of rows: no row is ever cut through its text."""
        rh = self.tree.sizeHintForRow(0)
        if rh <= 0:
            return
        frame = 2 * self.tree.frameWidth()
        avail = self.tree.height() - frame
        if avail <= 0:
            return
        rows = max(1, avail // rh)
        want = rows * rh + frame
        if abs(want - self.tree.height()) > 1:
            self.tree.setFixedHeight(want)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._snap_tree()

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
        self._snap_tree()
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

    def save_text(self):
        """Write the text of every page to a file (row 28)."""
        if self.doc is None:
            set_textT(self.status, "افتح ملفًا أولًا | open a file first")
            return None
        path, _ = QFileDialog.getSaveFileName(self, T("حفظ النص | save text"), "pdf-text.txt",
                                              "Text (*.txt);;All files (*)")
        if not path:
            return None
        parts = []
        for i in range(len(self.doc.pages)):
            text = self.doc.page_text(i).replace("\t", " ")
            while "  " in text:
                text = text.replace("  ", " ")
            parts.append("--- page %d ---\n%s" % (i + 1, text.strip()))
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n\n".join(parts) + "\n")
        except Exception as e:
            set_textT(self.status, "فشل الحفظ: %s | save failed: %s" % (e, e))
            return None
        from .savefeedback import saved
        saved(self, path, note=T("نص %s | the text of %d pages"
                                 % (pages_ar(len(parts)), len(parts))))
        return path

    def goto_page(self):
        """Select page N in the tree (row 28)."""
        if self.doc is None:
            set_textT(self.status, "افتح ملفًا أولًا | open a file first")
            return None
        n = int(self.goto.value())
        pages = len(self.doc.pages)
        if not 1 <= n <= pages:
            set_textT(self.status, "الصفحة خارج المدى (1-%d) | page out of range (1-%d)" % (pages, pages))
            return None
        self.tree.setCurrentRow(n - 1)
        return n - 1

    def find_text(self):
        """Search every page's drawn text and jump to the first hit (row 28)."""
        if self.doc is None:
            set_textT(self.status, "افتح ملفًا أولًا | open a file first")
            return []
        needle = self.find.text().strip()
        if not needle:
            return []
        hits = []
        for i in range(len(self.doc.pages)):
            text = self.doc.page_text(i).replace("\t", " ")
            if needle.lower() in text.lower():
                hits.append(i + 1)
        if not hits:
            set_textT(self.status, "غير موجود في أي صفحة | not found on any page")
            return []
        set_textT(self.status, "موجود في صفحة: %s | found on page(s): %s"
                  % (", ".join(str(h) for h in hits), ", ".join(str(h) for h in hits)))
        self.tree.setCurrentRow(hits[0] - 1)
        return hits


class PdfCodePage(QWidget):
    """The PDF tool: write one from Markdown, or read an existing one as code."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.write = _PdfWritePage()
        self.read = PdfReadPage()
        self.tabs.addTab(self.write, T("write | كتابة"))
        self.tabs.addTab(self.read, T("read | قراءة"))
        lay.addWidget(self.tabs)
