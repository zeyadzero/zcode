"""The markdown vault page: a folder of notes, the note you are editing, and
the links, tags and outline that go with it."""

import os

from PyQt5.QtCore import QPoint, QSize, Qt, QTimer, pyqtSignal
import math

from PyQt5.QtGui import QBrush, QColor, QKeySequence, QPainter, QPen, QTextCursor
from PyQt5.QtWidgets import (QDialog, QFileDialog, QGraphicsEllipseItem, QGridLayout,
                             QGraphicsScene, QGraphicsTextItem, QGraphicsView,
                             QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QTextEdit,
                             QFrame, QHeaderView, QKeySequenceEdit, QScrollArea, QTextBrowser,
                             QShortcut,
                             QPushButton, QSplitter, QTabWidget, QTableWidget,
                             QTableWidgetItem, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

from .flowlayout import FlowLayout
from .i18n import T, cols_ar, fill as _fill, lines_ar, pages_ar, set_textT
from .localhistory import HistoryStore
from .mdvault import Vault, split_frontmatter
from . import ztrash


def _ar_count(n, one, two, few, many):
    """An Arabic count that never puts the digit at the front of the sentence:
    'إضافة واحدة', 'إضافتان', '3 إضافات', '11 إضافة'. A line that starts with a
    digit is laid out left to right, and the number jumps to the far left."""
    n = int(n)
    if n == 1:
        return one
    if n == 2:
        return two
    if 3 <= n % 100 <= 10 or n == 0:
        return ("%d %s" % (n, few)).strip()
    return ("%d %s" % (n, many)).strip()


def _count(n):
    """'3 notes in the library' with the Arabic count that matches the number."""
    if n == 0:
        return "0 notes in the library | لا ملاحظات في المكتبة"
    if n == 1:
        return "1 note in the library | ملاحظة واحدة في المكتبة"
    if n == 2:
        return "2 notes in the library | ملاحظتان في المكتبة"
    if 3 <= n <= 10:
        return "%d notes in the library | عدد الملاحظات في المكتبة: %d" % (n, n)
    return "%d notes in the library | عدد الملاحظات في المكتبة: %d" % (n, n)


class _PageTree(QTreeWidget):
    """The library's tree: dropping one page on another re-parents it (row 40).

    Qt's own item move is not used. A page's parent lives in its frontmatter, so
    the drop is reported, the page writes the parent, and the tree is rebuilt from
    disk - the tree on screen never claims something the files do not say.
    """

    page_dropped = pyqtSignal(str, str)

    def dropEvent(self, e):
        src = self.currentItem()
        dst = self.itemAt(e.pos())
        a = src.data(0, Qt.UserRole) if src is not None else None
        b = dst.data(0, Qt.UserRole) if dst is not None else None
        e.accept()
        if a and b and a != b:
            self.page_dropped.emit(a, b)


from .textdir import (first_strong_direction,  # noqa: F401  (re-exported)
                       apply_block_directions as _apply_block_directions)


class _NoteEditor(QTextEdit):
    """The notes source editor (row 227, his decision 13 Dec 12:37: this widget
    only). A QTextEdit, not a QPlainTextEdit, because a plain editor lays the
    whole document out in one direction: a line whose own block format says
    right-to-left is stored but never painted. This one lays out per block, so
    the format the note carries is the format on the screen.

    It asks for a modest height, so the whole page fits the dock without a
    scrollbar the first time it is opened. Ctrl+click on a [[link]] asks the page
    to open the note it points at."""

    link_clicked = pyqtSignal(str)
    slash_requested = pyqtSignal(int)   # caret position the menu inserts at
    block_move_requested = pyqtSignal(int)   # -1 up, +1 down: move the block
    block_drag_requested = pyqtSignal(int, int)   # drag a block onto another block
    block_indent_requested = pyqtSignal(int)      # +1 nest the block, -1 take a level off
    fold_requested = pyqtSignal()                 # Ctrl+.: fold or unfold the bullet under the caret
    columns_requested = pyqtSignal()              # Ctrl+Shift+C: the block under the caret and the next ones side by side
    block_convert_requested = pyqtSignal(str)     # the block under the caret changes kind

    HANDLE_W = 14   # the strip on the left edge where a block is grabbed by hand

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # source, not rich text: the markdown is what he reads and edits
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.WidgetWidth)
        self.setTabChangesFocus(False)
        self._setting_directions = False
        self._handle_block = None
        self._drag_from = None
        self.set_ltr_source()
        self.viewport().setMouseTracking(True)   # the handle follows the mouse, not a press
        self._i18n_prose = True   # row 73: the note is prose; i18n must not force it LTR
        self.textChanged.connect(self.apply_block_directions)

    def apply_block_directions(self):
        """Every block takes the direction its own text carries (rows 227, 73).

        The implementation lives in textdir, so the notes editor and every other
        text widget that holds prose are the same rule and not two.
        """
        _apply_block_directions(self)

    def set_ltr_source(self):
        """The editor shows source, always left to right - Zeyad's decision, 10 Dec 03:29.

        "The editor is LTR always, and no per-line direction detection. The editor
        shows source: Markdown, code, commands. `![shape](assets/shape.png)` has to
        appear in the order it was written, because whoever writes code wants to see
        the brackets and the paths where they are. Every code editor does this. If a
        line flipped according to its content, one Arabic word would flip the whole
        path and that is worse than the original problem. RTL belongs in the preview
        and the interface, not the editor."

        The base direction comes from the document's own text option, not from the
        widget's layout direction, because that is what the text layout reads.
        """
        self.setLayoutDirection(Qt.LeftToRight)
        # His decision 13 Dec 13:11: the document's own direction follows the
        # interface language. It no longer decides the content - every block
        # carries its own direction (textdir) - so what it still decides is the
        # placeholder and the empty block before the first character, and in an
        # Arabic window those belong on the right.
        from .i18n import current_lang
        opt = self.document().defaultTextOption()
        opt.setTextDirection(Qt.RightToLeft if current_lang() == "ar" else Qt.LeftToRight)
        self.document().setDefaultTextOption(opt)

    def keyPressEvent(self, e):
        # "/" at the start of a line opens the block menu (row 40 / R37a). The
        # markdown for a heading, a to-do or a fence is not something to remember.
        # Ctrl+Shift+Up/Down moves the block under the caret (row 40 / R37a):
        # the markdown stays markdown, the block just changes place.
        if (e.modifiers() & Qt.ControlModifier and e.modifiers() & Qt.ShiftModifier
                and e.key() in (Qt.Key_Up, Qt.Key_Down)):
            self.block_move_requested.emit(-1 if e.key() == Qt.Key_Up else 1)
            return
        # Ctrl+] nests the block under the caret, Ctrl+[ takes a level off (row 223 /
        # R37b): a nested block is two spaces deeper in the markdown, nothing else.
        if e.modifiers() & Qt.ControlModifier and e.key() in (Qt.Key_BracketRight, Qt.Key_BracketLeft):
            self.block_indent_requested.emit(1 if e.key() == Qt.Key_BracketRight else -1)
            return
        # Ctrl+. folds or unfolds the bullet under the caret (row 223, toggles). A
        # toggle is a bullet that owns the lines indented under it - no new syntax in
        # the note, only the closed state, which lives in .zcode/ beside the library.
        if e.modifiers() & Qt.ControlModifier and e.key() == Qt.Key_Period:
            self.fold_requested.emit()
            return
        # Ctrl+Shift+C puts the block under the caret, and the blocks the selection
        # covers, side by side (row 223, columns). The markdown is untouched: the row
        # is kept in .zcode/ beside the library, so the file still reads as blocks.
        if (e.modifiers() & Qt.ControlModifier and e.modifiers() & Qt.ShiftModifier
                and e.key() == Qt.Key_C):
            self.columns_requested.emit()
            return
        # a block changes kind without being retyped: Ctrl+1/2/3 headings,
        # Ctrl+Shift+0 back to a paragraph, and three more for quote, to-do, bullet
        _mods = e.modifiers()
        if _mods & Qt.ControlModifier and e.key() in (Qt.Key_1, Qt.Key_2, Qt.Key_3) \
                and not (_mods & Qt.ShiftModifier):
            self.block_convert_requested.emit({Qt.Key_1: "heading1", Qt.Key_2: "heading2",
                                               Qt.Key_3: "heading3"}[e.key()])
            return
        if _mods & Qt.ControlModifier and _mods & Qt.ShiftModifier:
            _kind = {Qt.Key_0: "paragraph", Qt.Key_Q: "quote", Qt.Key_T: "todo", Qt.Key_B: "bullet"}.get(e.key())
            if _kind:
                self.block_convert_requested.emit(_kind)
                return
            return
        if e.text() == "/" and self._at_line_start():
            self.slash_requested.emit(self.textCursor().position())
            return
        super().keyPressEvent(e)

    def setPlaceholderText(self, text):
        """Keep the hint ourselves: Qt draws its own placeholder from the left.

        Measured 13 Dec 13:11: with the widget and the document both right-to-left
        the caret sits on the right and Qt still paints the hint against the left
        edge, so in an Arabic window the hint was the one line pointing the wrong
        way. The text is stored here and painted in paintEvent, aligned with the
        document's direction.
        """
        self._ph = text or ""
        super().setPlaceholderText("")

    def _paint_placeholder(self, qp):
        ph = getattr(self, "_ph", "")
        if not ph or self.document().toPlainText():
            return
        col = self.palette().placeholderText().color() if hasattr(self.palette(), "placeholderText") \
            else self.palette().color(self.foregroundRole())
        qp.setPen(col)
        r = self.viewport().rect().adjusted(4, 2, -4, -2)
        rtl = self.document().defaultTextOption().textDirection() == Qt.RightToLeft
        qp.drawText(r, (Qt.AlignRight if rtl else Qt.AlignLeft) | Qt.AlignTop, ph)

    def _block_geometry(self, block):
        """Where a block is drawn: its top in viewport coordinates, and its height.

        QTextEdit has no firstVisibleBlock or blockBoundingGeometry. The line a
        block starts on is what its first cursor rect gives, and the height the
        block really occupies (wrapped lines included) comes from the document
        layout, which does not move when the view scrolls.
        """
        top = self.cursorRect(QTextCursor(block)).top()
        try:
            h = self.document().documentLayout().blockBoundingRect(block).height()
        except Exception:
            h = float(self.fontMetrics().height())
        return top, h

    def paintEvent(self, e):
        super().paintEvent(e)
        # a nested block has to be seen, not only stored: one vertical guide per
        # nesting level, drawn in the left margin of every indented block. Without
        # this the markdown carries the nesting and the screen shows nothing.
        from . import pages as _pages
        qp = QPainter(self.viewport())
        step = self.fontMetrics().horizontalAdvance("  ")
        block = self.cursorForPosition(QPoint(0, 0)).block()
        vh = self.viewport().height()
        while block.isValid():
            top, bh = self._block_geometry(block)
            if top > vh:
                break
            depth = _pages.block_depth(block.text())
            if depth:
                qp.setPen(QPen(QColor(120, 150, 180, 170), 1))
                h = max(2.0, bh - 2.0)
                for lvl in range(depth):
                    x = 4 + lvl * step
                    qp.drawLine(int(x), int(top) + 2, int(x), int(top + h))
            block = block.next()
        qp.end()
        qp = QPainter(self.viewport())
        self._paint_placeholder(qp)
        qp.end()
        if self._handle_block is not None and self._handle_block.isValid():
            top, _bh = self._block_geometry(self._handle_block)
            qp = QPainter(self.viewport())
            qp.setPen(QPen(QColor(150, 150, 150, 140)))
            qp.drawText(2, int(top) + self.fontMetrics().ascent(), "\u28ff")
            qp.end()

    def _at_line_start(self):
        cur = self.textCursor()
        before = self.toPlainText()[cur.block().position():cur.position()]
        return before.strip() == ""

    def _block_at(self, pos):
        """The block under a viewport point, for the handle and the drop target."""
        return self.cursorForPosition(pos).block()

    def mouseMoveEvent(self, e):
        # the handle follows the block under the mouse, so the thing you can grab
        # is the thing you are pointing at
        b = self._block_at(e.pos())
        if b is not self._handle_block:
            self._handle_block = b
            self.viewport().update()
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.x() < self.HANDLE_W:
            self._drag_from = self.cursorForPosition(e.pos()).position()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_from is not None and e.button() == Qt.LeftButton:
            src, self._drag_from = self._drag_from, None
            self.block_drag_requested.emit(src, self.cursorForPosition(e.pos()).position())
            return
        if e.modifiers() & Qt.ControlModifier:
            text = self.toPlainText()
            pos = self.cursorForPosition(e.pos()).position()
            start = text.rfind("[[", 0, pos)
            end = text.find("]]", pos)
            if start != -1 and end != -1 and "\n" not in text[start:end]:
                name = text[start + 2:end].split("|")[0].split("#")[0].strip()
                if name:
                    self.link_clicked.emit(name)
                    return
        super().mouseReleaseEvent(e)

    def sizeHint(self):
        s = super().sizeHint()
        s.setHeight(190)
        return s


    def centerCursor(self):
        """Put the caret's line in the middle of the view (row 387).

        QTextEdit has no centerCursor - that method belongs to QPlainTextEdit -
        so the notes search jumped the caret and then died on this call with an
        AttributeError, and the status line under it never ran. The editor is a
        QTextEdit on purpose (per-block layout, row 227), so the method is added
        here instead of swapping the widget: move the vertical scrollbar by the
        caret's distance from the middle of the viewport, then make sure the
        caret itself is inside it."""
        cur = self.textCursor()
        bar = self.verticalScrollBar()
        view = self.viewport()
        rect = self.cursorRect(cur)
        bar.setValue(bar.value() + rect.top() - view.height() // 2)
        self.ensureCursorVisible()

class _SideTabs(QTabWidget):
    """The links/tags/outline strip, kept short for the same reason."""

    def sizeHint(self):
        s = super().sizeHint()
        s.setHeight(130)
        return s


def _dialog_buttons():
    """The two button labels a dialog shows, in the language the app is in now.

    QInputDialog's own buttons come from Qt's translations, which this app does
    not install: in an Arabic session they read "OK" and "Cancel". Naming them
    here keeps one language on the screen.
    """
    return T("OK | موافق"), T("Cancel | إلغاء")


def _ask(parent, title, label, text=""):
    """Ask for one line of text, with the buttons in the app's language."""
    dlg = QInputDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setLabelText(label)
    dlg.setTextValue(text)
    ok_text, cancel_text = _dialog_buttons()
    dlg.setOkButtonText(ok_text)
    dlg.setCancelButtonText(cancel_text)
    if dlg.exec_() != QDialog.Accepted:
        return "", False
    return dlg.textValue(), True


def _pick(parent, title, label, items):
    """Pick one of `items`, with the buttons in the app's language."""
    dlg = QInputDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setLabelText(label)
    dlg.setComboBoxItems(list(items))
    dlg.setComboBoxEditable(False)
    ok_text, cancel_text = _dialog_buttons()
    dlg.setOkButtonText(ok_text)
    dlg.setCancelButtonText(cancel_text)
    if dlg.exec_() != QDialog.Accepted:
        return "", False
    return dlg.textValue(), True


class _GraphDialog(QDialog):
    """The vault as a map: one circle per note, one line per link between notes,
    and a red stub for a link that points at a note that does not exist.
    Click a circle to open that note."""

    def __init__(self, vault, open_note, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("notes graph | خريطة الملاحظات"))
        self.resize(760, 620)
        self.vault, self.open_note = vault, open_note
        lay = QVBoxLayout(self)
        self.counts = QLabel("")
        self.counts.setObjectName("hint")
        lay.addWidget(self.counts)
        self.view = QGraphicsView()
        self.view.setBackgroundBrush(self.palette().brush(self.backgroundRole()))
        self.view.setRenderHints(QPainter.Antialiasing)
        self.scene = QGraphicsScene(self)
        self.view.setScene(self.scene)
        lay.addWidget(self.view, 1)
        self.build()

    def build(self):
        self.scene.clear()
        notes = self.vault.notes()
        n = len(notes)
        if not n:
            self.counts.setText(T("no notes to draw | لا توجد ملاحظات لرسمها"))
            return
        R = max(150.0, 26.0 * n)
        pos, edges, missing, misses = {}, 0, 0, []
        for i, rel in enumerate(notes):
            a = 2 * math.pi * i / n
            pos[rel] = (R * math.cos(a), R * math.sin(a))
        pen = QPen(QColor("#5a6472")); pen.setWidth(1)
        for rel in notes:
            for name, _alias in self.vault.links(rel):
                dst = self.vault.resolve(name, current=rel)
                if dst and dst != rel and dst in pos:
                    self.scene.addLine(pos[rel][0], pos[rel][1], pos[dst][0], pos[dst][1], pen)
                    edges += 1
                elif not dst:
                    misses.append((pos[rel], name))
                    missing += 1
        for rel, (x, y) in pos.items():
            r = 34 if self.vault.backlinks(rel) else 26
            it = QGraphicsEllipseItem(x - r, y - r, 2 * r, 2 * r)
            it.setBrush(QBrush(QColor("#2f6f4f")))
            it.setPen(QPen(QColor("#8fd6b0")))
            it.setToolTip(rel)
            it.setFlag(QGraphicsEllipseItem.ItemIsSelectable, True)
            it.setData(0, rel)
            self.scene.addItem(it)
            label = QGraphicsTextItem(rel[:-3] if rel.lower().endswith(".md") else rel)
            # the label colour has to follow the theme: it was a fixed near-white
            # (#e8eef5), which on the light canvas measured 1.1:1 - the names were
            # drawn but unreadable, and no test could see it
            label.setDefaultTextColor(self.palette().color(self.foregroundRole()))
            label.setPos(x - label.boundingRect().width() / 2, y + r + 2)
            self.scene.addItem(label)
        # a link that points at nothing is what this view exists to show, so the
        # marker is drawn after the nodes and outside the circle: at (x+18, y+18)
        # it sat under a 26-34 px node and was invisible in every frame
        for (x, y), name in misses:
            mr = 7
            tip = QGraphicsEllipseItem(x + 34, y - mr, mr * 2, mr * 2)
            tip.setPen(QPen(QColor("#d9534f"), 2))
            tip.setBrush(QBrush(QColor("#d9534f")))
            tip.setToolTip(T("missing note: %s | ملاحظة غير موجودة: %s" % (name, name)))
            self.scene.addItem(tip)
            mlab = QGraphicsTextItem(name)
            mlab.setDefaultTextColor(QColor("#d9534f"))
            mlab.setPos(x + 50, y - 12)
            self.scene.addItem(mlab)
        self.scene.selectionChanged.connect(self._picked)
        self.counts.setText(T("%d notes, %d links, %d missing | الملاحظات: %d، الروابط: %d، المفقود: %d"
                              % (n, edges, missing, n, edges, missing)))

    def _picked(self):
        for it in self.scene.selectedItems():
            rel = it.data(0)
            if rel:
                self.open_note(rel)
                self.accept()
                return


def _note_document(text):
    """The note as a laid-out document: Markdown in, Qt's renderer out."""
    from PyQt5.QtGui import QTextDocument
    d = QTextDocument()
    d.setMarkdown(text)
    d.setIndentWidth(16)
    return d


def _write_note_html(text, dest):
    html = _note_document(text).toHtml()
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write('<!doctype html>\n<html><head><meta charset="utf-8">'
                 '<title>%s</title></head><body>\n' % os.path.basename(dest))
        fh.write(html)
        fh.write("\n</body></html>\n")


def _write_note_pdf(text, dest):
    """The note as a PDF: the source carries its own page setup in the
    frontmatter (paper, margin, font, direction), so the same file that is edited
    here is the file that prints the page."""
    from . import pdfdoc
    from .mdvault import parse_properties, split_frontmatter
    head, body = split_frontmatter(text)
    # parse_properties takes the whole note and splits it itself; handing it the
    # already-split block loses the leading '---' and returns nothing
    meta = parse_properties(text) if head else {}
    setup = pdfdoc.setup_from_frontmatter(meta)
    return pdfdoc.export_pdf(body, dest, setup)


# Row 410 (16 Dec 19:15): the library the user opened is remembered in ~/.zcode, the same
# place the rest of the program's settings live. Nothing is ever written inside the library
# itself - the .md files are the user's.
LIBRARY_SETTINGS = "pages_library.json"


def _library_file():
    try:
        from . import userfile as _uf
        return _uf.userfile(LIBRARY_SETTINGS)
    except Exception:
        return os.path.expanduser(os.path.join("~", ".zcode", LIBRARY_SETTINGS))


def saved_library():
    """The library this machine opened last, or '' when there is none."""
    try:
        import json
        with open(_library_file(), encoding="utf-8") as f:
            return (json.load(f) or {}).get("root") or ""
    except Exception:
        return ""


def save_library(path):
    """Remember `path` as the library to open next time."""
    try:
        import json
        p = _library_file()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"root": path or ""}, f)
        return True
    except Exception:
        return False


class VaultPage(QWidget):
    """Open a folder as a vault and work on its notes."""

    def __init__(self, parent=None, root=None):
        super().__init__(parent)
        self.vault = Vault(root or "")
        self.hist = HistoryStore()
        self.current = None
        # the page paints its own ground (QWidget#vaultPage in the theme sheet);
        # without WA_StyledBackground a plain QWidget draws nothing there and the
        # gaps behind the toolbar showed through as unpainted black
        self.setObjectName("vaultPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        hint = QLabel(
            "Open a folder as a notes library: its .md files are the notes. Double-click a note to edit it, Ctrl+S saves, and the strip under the editor shows what links to it, its tags and its outline. | افتح مجلدًا كمكتبة ملاحظات: كل ملف .md بداخله ملاحظة. انقر نقرًا مزدوجًا على ملاحظة لتعديلها، و Ctrl+S يحفظ، والشريط أسفل المحرر يعرض ما يشير إليها ووسومها ومخططها.")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        hint_bar = QFrame()
        hint_bar.setObjectName("pageBar")
        hb = QVBoxLayout(hint_bar)
        hb.setContentsMargins(6, 4, 6, 4)
        hb.addWidget(hint)
        lay.addWidget(hint_bar)
        # 410: say why the page is empty instead of showing an empty page with no reason
        self.missing_note = QLabel("")
        self.missing_note.setObjectName("hint")
        self.missing_note.setWordWrap(True)
        self.missing_note.hide()
        lay.addWidget(self.missing_note)
        # a bar of buttons folds onto a second line rather than running off the
        # window edge: at 1250 px the last button was cut to a sliver
        row = FlowLayout()
        self.open_btn = QPushButton("Open library | افتح مكتبة ملاحظات")
        self.open_btn.clicked.connect(self.pick_root)
        row.addWidget(self.open_btn)
        self.import_btn = QPushButton("استورد PDF | import PDF")
        self.import_btn.setToolTip("حوّل ملف PDF لمستند مصدري تقدر تعدّله كود، مرة واحدة | "
                                   "bring a PDF in as source you can edit as code, once")
        self.import_btn.clicked.connect(self.import_pdf_note)
        row.addWidget(self.import_btn)
        self.md_import_btn = QPushButton("استورد Markdown | import .md")
        self.md_import_btn.setToolTip("حوّل ملف Markdown لصفحة في المكتبة، مرة واحدة | "
                                      "bring a Markdown file in as a page of this library, once")
        self.md_import_btn.clicked.connect(self.import_markdown_note)
        row.addWidget(self.md_import_btn)
        self.new_btn = QPushButton("New note | ملاحظة جديدة")
        self.new_btn.clicked.connect(self.new_note)
        row.addWidget(self.new_btn)
        self.save_btn = QPushButton("Save | حفظ")
        self.save_btn.clicked.connect(self.save)
        row.addWidget(self.save_btn)
        self.follow_btn = QPushButton("Follow link | اتبع الرابط")
        self.follow_btn.clicked.connect(self.follow_link)
        row.addWidget(self.follow_btn)
        self.graph_btn = QPushButton("Graph | الخريطة")
        self.graph_btn.clicked.connect(self.show_graph)
        row.addWidget(self.graph_btn)
        # row 39 / R35e: the day's note is one press away, and pressing it twice
        # opens the same note instead of making a second one.
        self.daily_btn = QPushButton("Daily note | ملاحظة اليوم")
        self.daily_btn.setToolTip("افتح ملاحظة اليوم، وإن لم تكن موجودة فأنشئها | open today's note, creating it if it is not there yet")
        self.daily_btn.clicked.connect(self.open_daily)
        row.addWidget(self.daily_btn)
        self.tpl_btn = QPushButton("New from template | من قالب")
        self.tpl_btn.setToolTip("اعمل ملاحظة جديدة من قالب في مجلد templates | "
                                "create a note from a file in templates/")
        self.tpl_btn.clicked.connect(self.new_from_template)
        row.addWidget(self.tpl_btn)
        self.page_btn = QPushButton("New page | صفحة جديدة")
        self.page_btn.setToolTip("صفحة جديدة تحت الصفحة المفتوحة | a new page under the page that is open")
        self.page_btn.clicked.connect(self.new_page)
        row.addWidget(self.page_btn)
        # the actions that change or take a note away live on their own row, with the
        # status line beside them: in the app's dock the one row of buttons was wider
        # than the panel and pushed the last three off the left edge, and the status at
        # the bottom of the page was clipped below the dock
        act = FlowLayout()
        self.tpl_menu_btn = QPushButton("Templates | القوالب")
        self.tpl_menu_btn.setToolTip("احفظ هذه الملاحظة كقالب، أو افتح قالبًا لتعديله | keep this note as a template, or open a template to edit")
        self.tpl_menu_btn.clicked.connect(self._templates_menu)
        act.addWidget(self.tpl_menu_btn)
        self.page_btn_view = QPushButton("عرض الصفحة | page view")
        self.page_btn_view.setCheckable(True)
        self.page_btn_view.setToolTip("اعرض الورقة التي ستُطبع بجانب المصدر، وهي تتحدّث أثناء الكتابة | "
                                      "the page that will print, beside the source, live as you type")
        self.page_btn_view.clicked.connect(self.toggle_page_view)
        act.addWidget(self.page_btn_view)
        # row 227: the source drawn line by line is one press away, not only
        # reachable from code. The button lives on this row beside page view
        # because both are about looking at the note rather than changing it.
        self.src_btn = QPushButton("المصدر سطر سطر | source")
        self.src_btn.setToolTip("افتح المصدر مرسومًا سطرًا سطرًا، كل سطر باتجاهه، مع شريط بحث | "
                                "the source drawn line by line, each line at its own direction, with a find bar")
        self.src_btn.clicked.connect(self.open_source_view)
        act.addWidget(self.src_btn)
        # which page the pane is showing, so scrolling does not leave the reader
        # guessing where they are in the document
        self.page_lbl = QLabel("")
        self.page_lbl.setObjectName("hint")
        act.addWidget(self.page_lbl)
        # print the page that is on screen without leaving it: the same document
        # the pane draws, through the same exporter the export button uses
        self.page_save_btn = QPushButton("احفظ PDF | save PDF")
        self.page_save_btn.setToolTip("احفظ الورقة المعروضة كـPDF بنفس إعداد الصفحة | "
                                      "save the page you are looking at as a PDF, same page setup")
        self.page_save_btn.clicked.connect(self.page_save_pdf)
        act.addWidget(self.page_save_btn)
        self.canvas_btn = QPushButton("كانفاس | board")
        self.canvas_btn.setToolTip("افتح لوحة كانفاس لهذه المكتبة — كروت وأسهم تُحفظ في ملف .canvas | "
                                   "open a board for this library: cards and arrows in a .canvas file")
        self.canvas_btn.clicked.connect(self.open_canvas)
        act.addWidget(self.canvas_btn)
        self.snap_btn = QPushButton("نسخة محفوظة | snapshot")
        self.snap_btn.setToolTip("خُذ نسخة من نص الملاحظة الآن، أو استرجع نسخة قديمة | "
                                 "keep the note's text as it is now, or put an older one back")
        self.snap_btn.clicked.connect(self._snapshot_menu)
        act.addWidget(self.snap_btn)
        self.palette_btn = QPushButton("لوحة الأوامر | commands")
        self.palette_btn.setToolTip("كل أوامر اللوحة في صندوق واحد للكتابة | "
                                    "every command this panel has, in one box you type into")
        self.palette_btn.clicked.connect(self.open_palette)
        act.addWidget(self.palette_btn)
        self.star_btn = QPushButton("★ المرجعية | bookmark")
        self.star_btn.setToolTip("علّم هذه الملاحظة، وتبقى العلامة معها في القائمة | "
                                 "star this note, and the star stays beside it in the list")
        self.star_btn.clicked.connect(self.toggle_bookmark)
        act.addWidget(self.star_btn)
        self.keys_btn = QPushButton("الاختصارات | shortcuts")
        self.keys_btn.setToolTip("اعرض كل مفتاح اختصار في اللوحة | show every key this panel answers to")
        self.keys_btn.clicked.connect(self.show_shortcuts)
        act.addWidget(self.keys_btn)
        self.props_btn = QPushButton("خصائص | properties")
        self.props_btn.setToolTip("عدّل خصائص الملاحظة (الهيدر) من جدول بدل ما تكتبها بإيدك | "
                                  "edit the note's properties from a table instead of typing the header")
        self.props_btn.clicked.connect(self.edit_properties)
        act.addWidget(self.props_btn)
        self.cols_btn = QPushButton("أعمدة | columns")
        self.cols_btn.setToolTip("ضع البلوك الذي تحت المؤشر والذي بعده جنبًا إلى جنب في المعاينة — الملف نفسه لا يتغيّر | "
                                 "put the block under the caret and the ones after it side by side in the preview - the file itself is untouched")
        self.cols_btn.clicked.connect(self.toggle_columns)
        act.addWidget(self.cols_btn)
        self.prev_btn = QPushButton("معاينة | preview")
        self.prev_btn.setToolTip("اعرض الملاحظة كما تُعرض الصفحة، بما فيها الصور والمحتوى المضمَّن | "
                                 "see the note as the page it describes, with what it embeds")
        self.prev_btn.clicked.connect(self.toggle_preview)
        act.addWidget(self.prev_btn)
        self.hist_btn = QPushButton("السجل | history")
        self.hist_btn.setToolTip("اعرض النسخ المحفوظة من هذه الملاحظة سابقًا وارجع إلى إحداها | see the copies of this note saved before, and go back to one")
        self.hist_btn.clicked.connect(self.note_history)
        act.addWidget(self.hist_btn)
        self.rename_btn = QPushButton("إعادة تسمية | rename")
        self.rename_btn.setToolTip("غيّر اسم الملاحظة وحدّث كل الروابط التي تشير إليها | rename the note and repoint every link that names it")
        self.rename_btn.clicked.connect(self.rename_note)
        act.addWidget(self.rename_btn)
        # Row 208: a rename only ever changed the name inside the same folder. Moving the note to
        # another folder is the same vault operation, so it gets its own button and the same
        # link-repointing path.
        self.move_btn = QPushButton(T("نقل | move"))
        self.move_btn.setToolTip(T("انقل الملاحظة إلى مجلد آخر وحدّث الروابط | move the note to another folder and repoint the links"))
        self.move_btn.clicked.connect(self.move_note)
        act.addWidget(self.move_btn)
        self.export_btn = QPushButton("تصدير | export")
        self.export_btn.setToolTip("احفظ الملاحظة في مكان تاني | save the note somewhere else")
        self.export_btn.clicked.connect(self.export_note)
        act.addWidget(self.export_btn)
        self.bundle_btn = QPushButton("حزمة | bundle")
        self.bundle_btn.setToolTip("صدّر الصفحة والملفات التي تشير إليها في ملف zip واحد | "
                                   "export the page and the files it points at as one zip")
        self.bundle_btn.clicked.connect(self.export_bundle)
        act.addWidget(self.bundle_btn)
        self.delete_btn = QPushButton("حذف | delete")
        self.delete_btn.setToolTip("انقل الملاحظة إلى سلة المهملات، ويمكن استعادتها | "
                                   "move the note to the trash; it can be put back")
        self.delete_btn.clicked.connect(self.delete_note)
        act.addWidget(self.delete_btn)
        self.undo_btn = QPushButton("رجّع آخر حذف | undo delete")
        self.undo_btn.setToolTip("رجّع آخر حذف من السلة لمكانه | put the newest trash batch back")
        self.undo_btn.clicked.connect(self.undo_delete)
        act.addWidget(self.undo_btn)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setMinimumHeight(18)
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        self.root_lbl = QLabel("")
        self.root_lbl.setObjectName("hint")
        row.addWidget(self.root_lbl)
        bar1 = QFrame()
        bar1.setObjectName("pageBar")
        bar1.setLayout(row)
        lay.addWidget(bar1)
        bar2 = QFrame()
        bar2.setObjectName("pageBar")
        bar2.setLayout(act)
        lay.addWidget(bar2)
        # the status has a line of its own, full width: a long reason and a count
        # sentence do not fit in the space left over beside fourteen buttons
        bar3 = QFrame()
        bar3.setObjectName("pageBar")
        sb = QVBoxLayout(bar3)
        sb.setContentsMargins(6, 2, 6, 2)
        sb.addWidget(self.status)
        lay.addWidget(bar3)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        self.search = QLineEdit()
        self.search.setPlaceholderText("search notes | ابحث في الملاحظات")
        self.search.textChanged.connect(self.fill_tree)
        ll.addWidget(self.search)
        self.tree = _PageTree()
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)
        self.tree.setDragDropMode(self.tree.DragDrop)
        self.tree.page_dropped.connect(self._reparent)
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(150)
        self.tree.itemDoubleClicked.connect(self._open_item)
        ll.addWidget(self.tree, 1)
        self.hits_lbl = QLabel("")
        self.hits_lbl.setObjectName("hint")
        self.hits_lbl.hide()
        ll.addWidget(self.hits_lbl)
        self.hits = QListWidget()
        self.hits.setMinimumHeight(90)
        self.hits.itemActivated.connect(self._open_hit)
        self.hits.itemClicked.connect(self._open_hit)
        self.hits.hide()
        ll.addWidget(self.hits, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rsplit = QSplitter(Qt.Vertical)
        self.editor = _NoteEditor()
        self.editor.setPlaceholderText("pick a note | اختر ملاحظة")
        self.editor.link_clicked.connect(self._open_link_name)
        self.editor.slash_requested.connect(self._slash_menu)
        self.editor.block_move_requested.connect(self.move_block)
        self.editor.block_indent_requested.connect(self.indent_block)
        self.editor.fold_requested.connect(self.toggle_fold)
        self.editor.columns_requested.connect(self.toggle_columns)
        self.editor.block_convert_requested.connect(self.convert_block)
        self.editor.block_drag_requested.connect(self.drag_block)
        # the source and the page it prints, side by side: the preview on the
        # right is the sheet of paper, not another reading view
        self.docsplit = QSplitter(Qt.Horizontal)
        self.docsplit.addWidget(self.editor)
        # a database page opens as its table, not as the markdown that points at it
        self.dbview = None
        from .pdfpreview import PagePreview
        self.pageview = PagePreview()
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidget(self.pageview)
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QScrollArea.NoFrame)
        # the page is scaled to the width of the pane, so it never needs to
        # scroll sideways; a horizontal scrollbar here only ever hid the margin
        self.page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.page_scroll.hide()
        self.docsplit.addWidget(self.page_scroll)
        self.docsplit.setStretchFactor(0, 1)
        self.docsplit.setStretchFactor(1, 1)
        self.docsplit.setSizes([520, 460])
        self._page_timer = QTimer(self)
        self._page_timer.setSingleShot(True)
        self._page_timer.setInterval(250)
        self._page_timer.timeout.connect(self.refresh_page_view)
        self._page_scroll_timer = QTimer(self)
        self._page_scroll_timer.setSingleShot(True)
        self._page_scroll_timer.setInterval(120)
        self._page_scroll_timer.timeout.connect(self._page_scrolled)
        self.editor.textChanged.connect(self._page_typed)
        rsplit.addWidget(self.docsplit)
        self.side = _SideTabs()
        self.side.setMinimumHeight(110)
        self.backlinks = QListWidget()
        self.side.addTab(self.backlinks, T("Backlinks | الروابط الخلفية"))
        self.tags = QListWidget()
        self.side.addTab(self.tags, T("Tags | الوسوم"))
        self.outline = QListWidget()
        self.side.addTab(self.outline, T("Outline | مخطط الرموز"))
        rsplit.addWidget(self.side)
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)
        self.preview.setMinimumHeight(180)
        self.preview.hide()
        # the preview follows the box as it is typed, not only after a save: the
        # same 250 ms the page view uses, so a fast typist is not re-rendering the
        # whole note on every key
        self._prev_timer = QTimer(self)
        self._prev_timer.setSingleShot(True)
        self._prev_timer.setInterval(250)
        self._prev_timer.timeout.connect(self.render_preview)
        self.editor.textChanged.connect(self._preview_typed)
        # a flag, not isVisible(): a pane in a window that is not on screen yet is
        # not "visible", and the save path has to know whether the person is
        # looking at the preview or not
        self._preview_on = False
        rsplit.addWidget(self.preview)
        rsplit.setStretchFactor(0, 1)
        rsplit.setSizes([400, 170])
        rl.addWidget(rsplit)
        self.rsplit = rsplit
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        split.setSizes([180, 720])
        lay.addWidget(split, 1)
        self._install_shortcuts()
        self.refresh()
        if not root:
            self._open_saved_library()

    def _open_saved_library(self):
        """Open the remembered library, or say why it cannot be opened (row 410)."""
        saved = saved_library()
        if not saved:
            return
        if os.path.isdir(saved):
            self.set_root(saved, remember=False)
            return
        self.missing_note.setText(
            T("المكتبة المحفوظة غير موجودة | the saved library is missing") + ": " + saved)
        self.missing_note.show()

    # every action this panel offers answers to a key too; the key is written on
    # the button that does the same thing, so it can be found without a manual
    SHORTCUTS = (
        ("Ctrl+S", "save", "save_btn"),
        ("Ctrl+N", "new_note", "new_btn"),
        ("Ctrl+Shift+N", "new_page", "page_btn"),
        ("Ctrl+E", "export_note", "export_btn"),
        ("Ctrl+Shift+P", "toggle_preview", "prev_btn"),
        ("Ctrl+Shift+C", "toggle_columns", "cols_btn"),
        ("Ctrl+Shift+R", "rename_note", "rename_btn"),
        ("Ctrl+Shift+Backspace", "delete_note", "delete_btn"),
        ("Ctrl+F", "focus_search", "search"),
        ("Ctrl+D", "open_daily", None),
        ("Ctrl+=", "page_zoom_in", "page_btn_view"),
        ("Ctrl+-", "page_zoom_out", "page_btn_view"),
        ("Ctrl+G", "page_goto", "page_btn_view"),
        ("Ctrl+P", "open_palette", "palette_btn"),
        ("Ctrl+B", "toggle_bookmark", "star_btn"),
        ("Ctrl+Shift+S", "take_snapshot", "snap_btn"),
    )

    # the page-view keys have no button of their own, so they are named here
    # instead of borrowing the pane's own button text three times over
    SHORTCUT_LABELS = {
        "page_zoom_in": "zoom in | تكبير الصفحة",
        "page_zoom_out": "zoom out | تصغير الصفحة",
        "page_goto": "go to page | روح لصفحة",
    }

    def keys_path(self):
        return os.path.join(os.path.expanduser("~"), ".config", "zcode", "shortcuts.json")

    def _install_shortcuts(self):
        """Attach one QShortcut per action and print the key on the button it
        duplicates. Without this the panel's actions were mouse-only."""
        from . import keys as _keys
        self._shortcuts = []
        rows, self._key_problems = _keys.merge(self.SHORTCUTS, _keys.load(self.keys_path()))
        for seq, name, btn_attr in rows:
            sc = QShortcut(QKeySequence(seq), self)
            sc.setObjectName("vault_shortcut_" + name)
            # only while the cursor is inside this page: the app has its own
            # Ctrl+F and Ctrl+S elsewhere, and a page-wide grab would take them
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(getattr(self, name))
            self._shortcuts.append(sc)
            w = getattr(self, btn_attr, None) if btn_attr else None
            if w is not None:
                tip = w.toolTip()
                if not tip:
                    w.setToolTip("%s" % seq)
                elif seq not in tip:
                    w.setToolTip("%s  ·  %s" % (tip, seq))

    def _page_typed(self):
        """A keystroke in the source: redraw the page once the typing pauses."""
        if self.page_scroll.isVisible():
            self._page_timer.start()

    def _page_scrolled_soon(self, _v=0):
        self._page_scroll_timer.start()

    def _page_scrolled(self):
        """Say which page the reader is looking at, and keep it on the label."""
        n = self.pageview.page_count()
        if n < 1:
            self.page_lbl.setText("")
            return 1
        y = self.page_scroll.verticalScrollBar().value()
        here = self.pageview.page_at(y)
        self.page_lbl.setText(T("page %d of %d | صفحة %d من %d" % (here, n, here, n)))
        return here

    def page_setup(self):
        """The page setup the open source asks for, read from its frontmatter."""
        from . import pdfdoc
        from .mdvault import parse_properties, split_frontmatter
        text = self.editor.toPlainText()
        head, body = split_frontmatter(text)
        meta = parse_properties(text) if head else {}
        return pdfdoc.setup_from_frontmatter(meta), body

    def refresh_page_view(self):
        """Draw the page again from what is in the editor right now."""
        setup, body = self.page_setup()
        self.pageview.set_source(body, setup)
        self._page_scrolled()
        return self.pageview.page_count()

    def toggle_page_view(self, on=None):
        """Show the printed page beside the source, or put it away."""
        on = self.page_scroll.isVisible() if on is None else bool(on)
        if on:
            # one preview at a time: the reading view and the page view answer
            # different questions and two panes of the same note is noise
            if self._preview_on:
                self.toggle_preview()
            self.page_scroll.show()
            self.page_scroll.verticalScrollBar().valueChanged.connect(self._page_scrolled_soon)
            n = self.refresh_page_view()
            setup, _b = self.page_setup()
            set_textT(self.status,
                      "the page as it will print: %s, %d page(s) - it redraws as you type | "
                      "الورقة زي ما هتتطبع: %s، %s — وبتتحدّث وأنت بتكتب"
                      % (setup["paper"], n, setup["paper"], pages_ar(n)))
        else:
            self.page_scroll.hide()
            self.page_lbl.setText("")
            set_textT(self.status, "page view closed | أُغلق عرض الصفحة")
        self.page_btn_view.setChecked(self.page_scroll.isVisible())
        return self.page_scroll.isVisible()

    def shortcut_rows_named(self):
        """(label, action name, key) — the list the editor edits, with the action
        name kept so a changed key can be saved against the right action."""
        out = []
        for seq, name, btn_attr in self.SHORTCUTS:
            if name in self.SHORTCUT_LABELS:
                out.append((T(self.SHORTCUT_LABELS[name]), name, seq))
                continue
            w = getattr(self, btn_attr, None) if btn_attr else None
            if w is None:
                continue
            label = w.placeholderText() if isinstance(w, QLineEdit) else w.text()
            out.append((T(label), name, seq))
        return out

    def shortcut_rows(self):
        """The key list as it is shown to a person: the action in the language on
        screen, and the key. Both come from the live buttons, so the list cannot
        drift from what the panel does."""
        src = {"save": self.save_btn, "new_note": self.new_btn,
               "new_page": self.page_btn, "export_note": self.export_btn,
               "toggle_preview": self.prev_btn, "rename_note": self.rename_btn,
               "delete_note": self.delete_btn, "focus_search": self.search,
               "open_daily": self.daily_btn}
        rows = []
        for seq, name, btn_attr in self.SHORTCUTS:
            if name in self.SHORTCUT_LABELS:
                rows.append((T(self.SHORTCUT_LABELS[name]), seq))
                continue
            w = getattr(self, btn_attr, None) if btn_attr else None
            if w is None:
                w = src.get(name)
            if w is None:
                continue
            # a search box has no text of its own; its words live in the placeholder
            label = w.placeholderText() if isinstance(w, QLineEdit) else w.text()
            # the button carries both languages; the dialog is built after the
            # startup language pass, so it has to pick a side here or show both
            rows.append((T(label), seq))
        return rows

    def show_shortcuts(self):
        """A list of the keys, so they can be found without hovering."""
        dlg = QDialog(self)
        dlg.setObjectName("vault_shortcuts_dialog")
        dlg.setWindowTitle(T("Keyboard shortcuts | اختصارات لوحة المفاتيح"))
        lay = QVBoxLayout(dlg)
        grid = QGridLayout()
        edits = []
        for r, (label, action, seq) in enumerate(self.shortcut_rows_named()):
            grid.addWidget(QLabel(label), r, 0)
            ed = QKeySequenceEdit(QKeySequence(seq))
            ed.setObjectName("vault_key_" + action)
            grid.addWidget(ed, r, 1)
            edits.append((action, seq, ed))
        lay.addLayout(grid)
        note = QLabel(T("press the key you want in a box, then Save | اضغط المفتاح الذي تريده في الخانة ثم احفظ"))
        note.setObjectName("hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        rowb = QHBoxLayout()
        ok = QPushButton(T("Save | حفظ"))
        rowb.addWidget(ok)
        back = QPushButton(T("Back to the shipped keys | رجّع الأصلي"))
        rowb.addWidget(back)
        close = QPushButton(T("Close | إغلاق"))
        close.clicked.connect(dlg.accept)
        rowb.addWidget(close)
        lay.addLayout(rowb)

        def do_save():
            from . import keys as _keys
            over = {}
            for action, was, ed in edits:
                now = ed.keySequence().toString()
                if now and now != was:
                    over[action] = now
            # a key another action already answers to is not saved at all, so the
            # next start does not refuse the same change again in silence
            _rows, _probs = _keys.merge(self.SHORTCUTS, over)
            for _name, _other, _key in _probs:
                over.pop(_name, None)
            _keys.save(self.keys_path(), over)
            self._install_shortcuts()
            if self._key_problems:
                bad = " · ".join("%s=%s" % (n, k) for n, _o, k in self._key_problems)
                set_textT(self.status, "some keys were kept as they were (already taken): %s | "
                                       "مفاتيح فضلت زي ما هي لأنها كانت محجوزة: %s" % (bad, bad))
            else:
                set_textT(self.status, "keys saved | تم حفظ المفاتيح")
            dlg.accept()

        def do_reset():
            from . import keys as _keys
            _keys.save(self.keys_path(), {})
            self._install_shortcuts()
            for action, was, ed in edits:
                ed.setKeySequence(QKeySequence(was))
            set_textT(self.status, "keys back to the shipped ones | المفاتيح رجعت زي الأصل")

        ok.clicked.connect(do_save)
        back.clicked.connect(do_reset)
        dlg.resize(520, 420)
        dlg.exec_()

    def edit_properties(self):
        """The note's frontmatter as a small table: key on one side, value on the other.

        Nothing is written until OK, and the body is left exactly as it was."""
        from .mdvault import parse_properties, set_properties
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return None
        text = self.editor.toPlainText()
        props = parse_properties(text)
        dlg = QDialog(self)
        dlg.setObjectName("vault_props_dialog")
        dlg.setWindowTitle(T("Note properties | خصائص الملاحظة"))
        lay = QVBoxLayout(dlg)
        table = QTableWidget(0, 2)
        table.setHorizontalHeaderLabels([T("key | المفتاح"), T("value | القيمة")])
        # in Arabic the key column belongs on the right, and the header has to move
        # with it: a header that says «المفتاح» over the value column is a lie
        from .i18n import current_lang
        if current_lang() == "ar":
            table.setLayoutDirection(Qt.RightToLeft)
        # the value side takes the rest of the box, so the table is not a narrow
        # strip with a dead band beside it
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for k, v in props.items():
            r = table.rowCount()
            table.insertRow(r)
            table.setItem(r, 0, QTableWidgetItem(str(k)))
            if isinstance(v, list):
                v = ", ".join(str(x) for x in v)
            elif isinstance(v, bool):
                v = "true" if v else "false"
            table.setItem(r, 1, QTableWidgetItem(str(v)))
        lay.addWidget(table)
        rowb = QHBoxLayout()
        add = QPushButton(T("add a property | ضيف خاصية"))
        add.clicked.connect(lambda: (table.insertRow(table.rowCount()),
                                     table.setItem(table.rowCount() - 1, 0, QTableWidgetItem("")),
                                     table.setItem(table.rowCount() - 1, 1, QTableWidgetItem(""))))
        rowb.addWidget(add)
        rm = QPushButton(T("remove | إزالة"))
        rm.clicked.connect(lambda: table.removeRow(table.currentRow()) if table.currentRow() >= 0 else None)
        rowb.addWidget(rm)
        lay.addLayout(rowb)
        okb = QHBoxLayout()
        ok = QPushButton(T("Save | حفظ"))
        ok.clicked.connect(dlg.accept)
        okb.addWidget(ok)
        no = QPushButton(T("Cancel | إلغاء"))
        no.clicked.connect(dlg.reject)
        okb.addWidget(no)
        lay.addLayout(okb)
        dlg.resize(520, 340)
        if dlg.exec_() != QDialog.Accepted:
            return None
        new = {}
        for r in range(table.rowCount()):
            kk = table.item(r, 0).text().strip() if table.item(r, 0) else ""
            vv = table.item(r, 1).text() if table.item(r, 1) else ""
            if not kk:
                continue
            was = props.get(kk)
            if vv == "":
                new[kk] = None if kk in props else ""
            elif isinstance(was, list):
                # the box shows a list as "a, b"; writing it back as text would
                # quietly turn the note's tags into one string
                new[kk] = [x.strip() for x in vv.split(",") if x.strip()]
            elif isinstance(was, bool):
                new[kk] = vv.strip().lower() == "true"
            else:
                new[kk] = vv
        self.editor.setPlainText(set_properties(text, new))
        self.save()
        set_textT(self.status, "properties saved | تم حفظ الخصائص")
        return new

    def page_zoom_in(self):
        """Bigger page, for reading it on the screen."""
        if not self.page_scroll.isVisible():
            self.toggle_page_view(True)
        z = self.pageview.zoom_in()
        set_textT(self.status, "page zoom %d%% | تكبير الصفحة %d٪" % (round(z * 100), round(z * 100)))
        return z

    def page_zoom_out(self):
        """Smaller page, for seeing the whole sheet."""
        if not self.page_scroll.isVisible():
            self.toggle_page_view(True)
        z = self.pageview.zoom_out()
        set_textT(self.status, "page zoom %d%% | تكبير الصفحة %d٪" % (round(z * 100), round(z * 100)))
        return z

    def page_goto(self):
        """Jump to a page by its number, the way a viewer does."""
        if not self.page_scroll.isVisible():
            self.toggle_page_view(True)
        n = self.pageview.page_count()
        if n < 1:
            set_textT(self.status, "no page to go to yet | لا توجد صفحة للانتقال إليها بعد")
            return 0
        want, ok = QInputDialog.getInt(
            self, "Z Code",
            T("page number (1 to %d) | رقم الصفحة (من 1 إلى %d)" % (n, n)),
            self.pageview.current_page(), 1, n, 1)
        if not ok:
            return self.pageview.current_page()
        got = self.pageview.goto_page(want)
        self.page_scroll.verticalScrollBar().setValue(int(self.pageview.page_top(got)))
        set_textT(self.status, "page %d of %d | صفحة %d من %d" % (got, n, got, n))
        return got

    def load_extensions(self):
        """Load the library's extensions and put their commands in the palette."""
        from . import extapi
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return [], []
        commands, problems = extapi.load(self.vault, status=self.status,
                                         current=lambda: self.current)
        self.extensions = commands
        self.extension_problems = problems
        if problems:
            # the sentence starts with a verb, never with the number: a line whose
            # first strong character is a digit is laid out left to right and the
            # number lands at the far left. The reason is a line of its own so the
            # Latin error text is not threaded through the Arabic sentence.
            en = "%d extension(s) loaded, %d did not: %s"
            ar = "نجحت %s، وفشلت %s" % (
                _ar_count(len(commands), "إضافة واحدة", "إضافتان", "إضافات", "إضافة"),
                _ar_count(len(problems), "واحدة", "اثنتان", "", ""))
            set_textT(self.status, (en + " | " + ar + "\n" + "السبب: %s")
                      % (len(commands), len(problems), problems[0][1], problems[0][1]))
        else:
            set_textT(self.status, "%d extension command(s) ready | أوامر الإضافات الجاهزة: %d"
                      % (len(commands), len(commands)))
        return commands, problems

    def extension_rows(self):
        """The extension commands as palette rows."""
        rows = []
        for c in getattr(self, "extensions", []):
            # an extension names its command however it likes; a name written as a
            # pair ("ar | en") is shown in the language the panel is in, like every
            # other label in it, instead of both at once
            rows.append((T(c["name"]), c.get("keys", ""), self._extension_runner(c)))
        return rows

    def _extension_runner(self, command):
        from . import extapi

        def run():
            problem = extapi.run_command(command)
            if problem:
                set_textT(self.status, "extension failed: %s | فشلت الإضافة: %s"
                          % (problem, problem))
            return problem
        return run

    def open_canvas(self, path=None):
        """The library's board, in a window of its own."""
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return None
        from .canvasview import CanvasDialog
        target = path or os.path.join(self.vault.root, "board.canvas")
        dlg = CanvasDialog(target, self)
        dlg.show()
        self.canvas_dialog = dlg
        set_textT(self.status, "board: %s | اللوحة: %s" % (target, target))
        return dlg

    def take_snapshot(self):
        """Keep the open note's text as it is now."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return ""
        # the editor holds the newest text, the file may be a save behind
        if self.editor.toPlainText() != self.vault.read(self.current):
            self.vault.write(self.current, self.editor.toPlainText())
        path = self.vault.snapshot(self.current)
        set_textT(self.status, "snapshot of %s: %s | نسخة من %s: %s"
                  % (self.current, os.path.basename(path),
                     self.current, os.path.basename(path)))
        return path

    def restore_snapshot(self, path=None):
        """Put a snapshot back, newest first when no path is given."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return ""
        if path is None:
            rows = self.vault.snapshots(self.current)
            if not rows:
                set_textT(self.status, "no snapshot for this note yet | لا توجد نسخة محفوظة لهذه الملاحظة بعد")
                return ""
            path = rows[0]
        keep = self.vault.restore_snapshot(self.current, path)
        self.editor.setPlainText(self.vault.read(self.current))
        self.side_refresh()
        set_textT(self.status, "restored %s, the text it replaced is kept as %s | "
                  "استُرجعت %s، والنص الذي أُزيل محفوظ في %s"
                  % (os.path.basename(path), os.path.basename(keep),
                     os.path.basename(path), os.path.basename(keep)))
        return path

    def _snapshot_menu(self):
        """Two things a person does with a snapshot, in one menu."""
        m = self._build_snapshot_menu()
        m.exec_(self.snap_btn.mapToGlobal(self.snap_btn.rect().bottomLeft()))
        return m

    def _build_snapshot_menu(self):
        """Row 162: built here, shown by _snapshot_menu, so a rig can press the real actions."""
        from PyQt5.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction(T("take a snapshot now | خُذ نسخة الآن"), self.take_snapshot)
        rows = self.vault.snapshots(self.current) if self.current else []
        if rows:
            m.addAction(T("put the newest one back | رجّع أحدث نسخة"),
                        lambda: self.restore_snapshot(rows[0]))
            if len(rows) > 1:
                m.addAction(T("put the one before it back | استرجع السابقة"),
                            lambda: self.restore_snapshot(rows[1]))
        return m

    def palette_commands(self):
        """Every action the panel offers, with the key that runs it.

        Built from the live buttons so the palette cannot offer something the
        panel has dropped, and so it speaks the language the panel is in."""
        rows = [
            (T("Save | حفظ"), "Ctrl+S", self.save),
            (T("New note | ملاحظة جديدة"), "Ctrl+N", self.new_note),
            (T("New page | صفحة جديدة"), "Ctrl+Shift+N", self.new_page),
            (T("Export | تصدير"), "Ctrl+E", self.export_note),
            (T("Preview | معاينة"), "Ctrl+Shift+P", self.toggle_preview),
            (T("Rename | إعادة تسمية"), "Ctrl+Shift+R", self.rename_note),
            (T("Delete | حذف"), "Ctrl+Shift+Backspace", self.delete_note),
            (T("Search notes | ابحث في الملاحظات"), "Ctrl+F", self.focus_search),
            (T("Daily note | ملاحظة اليوم"), "Ctrl+D", self.open_daily),
            (T("Page view | عرض الصفحة"), "", lambda: self.toggle_page_view()),
            (T("Zoom in | تكبير الصفحة"), "Ctrl+=", self.page_zoom_in),
            (T("Zoom out | تصغير الصفحة"), "Ctrl+-", self.page_zoom_out),
            (T("Go to page | روح لصفحة"), "Ctrl+G", self.page_goto),
            (T("Save the page as PDF | احفظ الصفحة PDF"), "", self.page_save_pdf),
            (T("Bookmark | المرجعية"), "", self.toggle_bookmark),
            (T("Open the board | افتح اللوحة"), "", self.open_canvas),
            (T("Reload extensions | حدّث الإضافات"), "", self.load_extensions),
            (T("Take a snapshot | خد نسخة"), "", self.take_snapshot),
            (T("Restore the newest snapshot | رجّع أحدث نسخة"), "", self.restore_snapshot),
            (T("Shortcuts | الاختصارات"), "", self.show_shortcuts),
            (T("Graph | الخريطة"), "", self.show_graph),
            (T("Import PDF | استورد PDF"), "", self.import_pdf_note),
        ]
        rows += self.extension_rows()
        return [r for r in rows if callable(r[2])]

    def open_palette(self):
        """One box for every command; the command runs after the box closes."""
        from .commandpalette import CommandPalette
        dlg = CommandPalette(self.palette_commands(), self)
        dlg.exec_()
        if dlg.chosen:
            dlg.chosen[2]()
            return dlg.chosen[0]
        return None

    def toggle_bookmark(self):
        """Star or unstar the note that is open, and redraw the list so the star
        shows where the note is, not only on a button."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return None
        on = self.vault.toggle_bookmark(self.current)
        self.fill_tree()
        set_textT(self.status,
                  ("starred %s | علّمت %s" % (self.current, self.current)) if on
                  else ("unstarred %s | شلت علامة %s" % (self.current, self.current)))
        return on

    def page_save_pdf(self):
        """Pick where the PDF goes, then print the page the pane is showing."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return ""
        stem = os.path.splitext(os.path.basename(self.current))[0]
        start = os.path.join(os.path.expanduser("~"), stem + ".pdf")
        dest, _f = QFileDialog.getSaveFileName(
            self, T("save the page as PDF | احفظ الصفحة PDF"), start, "PDF (*.pdf)")
        if not dest:
            return ""
        return self.page_save_pdf_to(dest)

    def page_save_pdf_to(self, dest):
        """Print the open note to `dest` as PDF and say where it went."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return ""
        if not dest.lower().endswith(".pdf"):
            dest += ".pdf"
        try:
            info = _write_note_pdf(self.editor.toPlainText(), dest)
        except OSError as e:
            set_textT(self.status, "could not write %s: %s | تعذّرت الكتابة إلى %s: %s"
                      % (dest, e, dest, e))
            return ""
        if not os.path.exists(dest) or not info.get("bytes"):
            set_textT(self.status, "nothing was written to %s | لم يُكتب شيء في %s"
                      % (dest, dest))
            return ""
        from .savefeedback import saved
        saved(self, dest, status=self.status,
              note=T("%s, %d page(s) | %s، %s"
                     % (info.get("paper", "A4"), self.pageview.page_count(),
                        info.get("paper", "A4"), pages_ar(self.pageview.page_count()))),
              what=T("the page as PDF | تم حفظ الصفحة PDF"))
        return dest

    def focus_search(self):
        """Put the cursor in the note search box and select what is there."""
        self.search.setFocus(Qt.ShortcutFocusReason)
        self.search.selectAll()

    def retranslate(self):
        """Re-apply this page's own words after a language switch: the folder
        label, the count line and the note list all carry live text."""
        self.open_btn.setText(T("Open library | افتح مكتبة ملاحظات"))
        self.new_btn.setText(T("New note | ملاحظة جديدة"))
        self.save_btn.setText(T("Save | حفظ"))
        self.follow_btn.setText(T("Follow link | اتبع الرابط"))
        self.graph_btn.setText(T("Graph | الخريطة"))
        self.daily_btn.setText(T("Daily note | ملاحظة اليوم"))
        self.tpl_btn.setText(T("New from template | من قالب"))
        self.page_btn.setText(T("New page | صفحة جديدة"))
        self.page_save_btn.setText(T("احفظ PDF | save PDF"))
        self.star_btn.setText(T("★ المرجعية | bookmark"))
        self.palette_btn.setText(T("لوحة الأوامر | commands"))
        self.snap_btn.setText(T("نسخة محفوظة | snapshot"))
        self.canvas_btn.setText(T("كانفاس | board"))
        self.rename_btn.setText(T("إعادة تسمية | rename"))
        self.export_btn.setText(T("تصدير | export"))
        self.delete_btn.setText(T("حذف | delete"))
        self.undo_btn.setText(T("رجّع آخر حذف | undo delete"))
        self.search.setPlaceholderText(T("search notes | ابحث في الملاحظات"))
        self.editor.setPlaceholderText(T("pick a note | اختر ملاحظة"))
        for i, pair in enumerate(("Backlinks | الروابط الخلفية", "Tags | الوسوم",
                                  "Outline | مخطط الرموز")):
            self.side.setTabText(i, T(pair))
        self.refresh()
        if self.current:
            set_textT(self.status, "editing %s | تعديل %s" % (self.current, self.current))

    # -- vault ---------------------------------------------------------
    def pick_root(self):
        d = QFileDialog.getExistingDirectory(self, "Z Code", os.path.expanduser("~"))
        if d:
            self.set_root(d)

    def set_root(self, d, remember=True):
        self.vault = Vault(d)
        self.current = None
        self.editor.clear()
        self.missing_note.hide()
        if remember:
            save_library(d)
        self.refresh()

    def refresh(self):
        # the label names the library, not its path: "/tmp/notes-library" or
        # "/home/someone/Documents/Notes" is the machine talking, and the name is what
        # the person recognises. The full path stays in the tooltip for anyone who
        # needs it (owner, 11:14: a master frame showed a /tmp path that read as a
        # test folder rather than a product).
        _root = self.vault.root or ""
        self.root_lbl.setText(os.path.basename(_root.rstrip(os.sep)) or
                              T("no library open | لا توجد مكتبة مفتوحة"))
        self.root_lbl.setToolTip(_root)
        self.fill_tree()
        if self.vault.exists():
            n = len(self.vault.notes())
            set_textT(self.status, _count(n))
        else:
            set_textT(self.status, "open a folder to start | افتح مجلدًا للبدء")

    def fill_tree(self):
        q = self.search.text().strip()
        self.tree.clear()
        self.hits.clear()
        notes = self.vault.notes() if self.vault.exists() else []
        if q:
            found = self.vault.search(q) if self.vault.exists() else []
            notes = sorted({h[0] for h in found})
            self.hits_lbl.setText(
                T("%d hit(s) inside %d note(s) | النتائج: %d داخل %d ملاحظة"
                  % (len(found), len(notes), len(found), len(notes))))
            self.hits_lbl.show()
            self.hits.show()
            for rel, line, text in found[:400]:
                it = QListWidgetItem("%s \u00b7 %s \u00b7 %s"
                                     % (rel, T("line %d | سطر %d" % (line, line)), text))
                it.setData(Qt.UserRole, (rel, line))
                it.setToolTip("%s:%d\n%s" % (self.vault.path_of(rel), line, text))
                self.hits.addItem(it)
        else:
            self.hits_lbl.hide()
            self.hits.hide()
        # The list shows a name, not a path: a path fragment in a narrow list cannot
        # tell you which day you are looking at, and daily notes are the first thing
        # to put a hundred entries here. Two notes with the same name keep their
        # folder beside the name so they stay tellable apart.
        _names = [self.vault.name_of(r) for r in notes]
        _dup = {n for n in set(_names) if _names.count(n) > 1}
        # The library draws the page tree, not a flat list (row 40 / R37a): a page
        # whose frontmatter names a parent is drawn under it. A search result stays
        # flat, because the point of a search is to see the hits.
        from . import pages as _pages

        _title_of = {p["rel"]: p["title"] for p in _pages.scan(self.vault.root)} \
            if self.vault.exists() else {}

        def _item(rel, label=None):
            # the star rides in front of the name, so a bookmarked note is findable
            # in the list itself and not only on the button
            text = label or self._list_label(rel, _dup, _title_of)
            if self.vault.exists() and self.vault.is_bookmarked(rel) and not text.startswith("★ "):
                text = "★ " + text
            it = QTreeWidgetItem([text])
            it.setToolTip(0, rel)
            it.setData(0, Qt.UserRole, rel)
            return it

        def _add(parent_item, nodes):
            for n in nodes:
                rel = n["page"]["rel"]
                if rel not in notes:
                    continue
                it = _item(rel, n["page"].get("_label"))
                if parent_item is None:
                    self.tree.addTopLevelItem(it)
                else:
                    parent_item.addChild(it)
                _add(it, n["children"])

        if q or not self.vault.exists():
            for rel in notes:
                self.tree.addTopLevelItem(_item(rel))
        else:
            nodes = _pages.tree(_pages.scan(self.vault.root))
            # The label is the page's own title, and only a title two pages share
            # gets its folder beside it, so the tree reads as page names.
            rows = _pages.flat(nodes)
            titles = [p["title"] for _d, p in rows]
            for _d, p in rows:
                p["_label"] = p["title"]
                if titles.count(p["title"]) > 1:
                    folder = os.path.dirname(p["rel"])
                    if folder:
                        p["_label"] = "%s (%s)" % (p["title"], folder)
            _add(None, nodes)

    def _reparent(self, src, dst):
        """Move a page under another after a drop, or say why it cannot move."""
        from . import pages as _pages
        try:
            changed = _pages.set_parent(self.vault, src, dst)
        except ValueError:
            set_textT(self.status, "a page cannot go under itself | الصفحة ماتقدرش تروح تحت نفسها")
            return False
        if changed:
            self.refresh()
            set_textT(self.status, "moved %s under %s | نقلت %s تحت %s" % (src, dst, src, dst))
        return changed

    def _templates_menu(self):
        """The two things a person does with a template, in one menu.

        The menu is built when it is opened, not when the panel is built, so it
        carries the language the app is in at that moment.
        """
        menu = self._build_templates_menu()
        chosen = menu.exec_(self.tpl_menu_btn.mapToGlobal(self.tpl_menu_btn.rect().bottomLeft()))
        menu.deleteLater()
        if chosen is None:
            return
        if chosen.data() == "keep":
            self.save_as_template()
        elif chosen.data() == "edit":
            self.edit_template()

    def _build_templates_menu(self):
        """Row 162: the template menu, built apart from the click that shows it. Each action
        carries its own name so the handler does not depend on which object it got back."""
        menu = QMenu(self)
        keep = menu.addAction(T("Keep this note as a template | احفظ هذه الملاحظة كقالب"))
        keep.setData("keep")
        edit = menu.addAction(T("Edit a template | عدّل قالب"))
        edit.setData("edit")
        return menu

    def open_source_view(self):
        """The note's source drawn line by line, each line at its own direction.

        Row 227: the editor records a line's direction and paints it left-aligned
        anyway (measured), so this window is where an Arabic line starts at the
        right edge. Ctrl+F finds inside it."""
        from .srcdir import SourceViewDialog
        dlg = SourceViewDialog(self.editor.toPlainText(), self)
        from .theme import qss, set_root_qss
        set_root_qss(dlg, qss())
        dlg.exec_()
        return dlg

    def toggle_preview(self):
        """The note as the page it describes, with the notes and images it embeds."""
        if self._preview_on:
            self._preview_on = False
            self.preview.hide()
            set_textT(self.status, "preview closed | تم إغلاق المعاينة")
            return
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        self.render_preview()
        self._preview_on = True
        self.preview.show()
        # the pane is the third widget in the splitter: without giving it a share
        # it sits below the window edge, drawn but never seen
        sizes = self.rsplit.sizes()
        if len(sizes) >= 3 and sizes[2] < 120:
            total = max(sum(sizes), 600)
            self.rsplit.setSizes([int(total * 0.55), int(total * 0.20), int(total * 0.25)])
        set_textT(self.status, "preview of %s | معاينة %s" % (self.current, self.current))

    def _preview_typed(self):
        """A keystroke in the editor re-draws the preview, once the typing stops."""
        if self._preview_on and self.current:
            self._prev_timer.start()

    def render_preview(self):
        """Draw the open note in the preview pane, from the text in the box."""
        from . import notepreview
        from . import theme as _theme
        if not self.current:
            return
        try:
            text = self.editor.toPlainText()
        except Exception:
            text = None
        # the table's column order follows the language on screen: an Arabic note
        # reads from the right, so its first column has to be the right one
        from .i18n import current_lang
        rtl = current_lang() == "ar"
        body = notepreview.render(self.vault, self.current, text=text, rtl=rtl)
        dark = _theme.is_dark(_theme.current())
        # the widget paints its own viewport, and Qt does not take that colour
        # from the document's body rule: without this the text was light grey on
        # a white pane in a dark app
        fg, bg = ("#d4d4d4", "#1e1e1e") if dark else ("#24292f", "#ffffff")
        self.preview.setStyleSheet("QTextBrowser{background:%s;color:%s}" % (bg, fg))
        self.preview.setHtml("<style>%s</style>%s" % (notepreview.stylesheet(dark), body))

    def note_history(self):
        """The saved copies of the open note, with view, diff and restore."""
        from .historypanel import HistoryDialog
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        path = self.vault.path_of(self.current)
        if not self.hist.entries(path):
            set_textT(self.status, "no earlier copies of %s yet | لا توجد نسخ سابقة من %s بعد"
                      % (self.current, self.current))
            return
        HistoryDialog(self.window(), path, self.hist).exec_()

    def save_as_template(self):
        """Keep the open note's body as a template, so the next one starts from it.

        The body only: a template's own frontmatter is not copied into a note, so
        keeping it would store a title nobody sees. An existing template is not
        replaced without a yes.
        """
        from . import pages as _pages
        from .i18n import ask_yes_no
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        if not self.vault.exists():
            set_textT(self.status, "open a vault first | افتح خزنة الأول")
            return
        _, body = split_frontmatter(self.vault.read(self.current))
        name, ok = _ask(self, T("Keep as a template | احفظ كقالب"),
                        T("Template name | اسم القالب"), self.vault.name_of(self.current))
        name = (name or "").strip()
        if not ok or not name:
            return
        rel = "%s/%s.md" % (self.vault.TEMPLATE_DIR, _pages._slug(name))
        if os.path.exists(self.vault.path_of(rel)) and not ask_yes_no(
                self, T("Replace template | استبدال القالب"),
                T("%s is already there. Replace it? | %s موجود بالفعل. أستبدله؟" % (rel, rel))):
            return
        os.makedirs(os.path.dirname(self.vault.path_of(rel)), exist_ok=True)
        self.vault.write(rel, body)
        set_textT(self.status, "kept %s as a template | حفظت %s كقالب" % (rel, rel))

    def edit_template(self):
        """Open a template in the editor, so a template is written where a note is."""
        names = self.vault.templates()
        if not names:
            set_textT(self.status, "no templates in templates/ | لا توجد قوالب في مجلد templates")
            return
        name, ok = _pick(self, T("Edit a template | عدّل قالب"), T("Template | القالب"), names)
        if not ok or not name:
            return
        self.open_note("%s/%s.md" % (self.vault.TEMPLATE_DIR, name))

    def new_page(self):
        """A new page under the open page, with its parent in the frontmatter (row 40)."""
        from . import pages as _pages
        if not self.vault.exists():
            set_textT(self.status, "open a vault first | افتح خزنة الأول")
            return
        title, ok = _ask(self, T("New page | صفحة جديدة"),
                         T("Page title | عنوان الصفحة"))
        if not ok or not (title or "").strip():
            return
        tpl = ""
        names = self.vault.templates()
        if names:
            # a page and a note copy a template the same way, so the templates
            # offered here are the vault's own, not a second list that can drift
            blank = T("Blank page | صفحة فاضية")
            pick, ok2 = _pick(self, T("New page | صفحة جديدة"),
                              T("Start from | تبدأ من"), [blank] + names)
            if not ok2:
                return
            tpl = "" if pick == blank else pick
        parent = self.current or ""
        rel = _pages.new_page(self.vault, title, parent, template=tpl)
        self.refresh()
        self.open_note(rel)
        if parent:
            set_textT(self.status, "made %s under %s | عملت %s تحت %s" % (rel, parent, rel, parent))
        else:
            set_textT(self.status, "made %s | عملت %s" % (rel, rel))

    def new_from_template(self):
        """Create a note from a template in templates/ (row 39 / R35e)."""
        if not self.vault.exists():
            set_textT(self.status, "open a vault first | افتح خزنة الأول")
            return
        names = self.vault.templates()
        if not names:
            set_textT(self.status, "no templates in templates/ | لا توجد قوالب في مجلد templates")
            return
        name, ok = _pick(self, T("Pick a template | اختر قالب"),
                         T("Template | القالب"), names)
        if not ok or not name:
            return
        title, ok2 = _ask(self, T("New note | ملاحظة جديدة"),
                          T("Note name | اسم الملاحظة"))
        title = (title or "").strip()
        if not ok2 or not title:
            return
        rel = title if title.lower().endswith(".md") else title + ".md"
        try:
            self.vault.new_from_template(name, rel)
        except FileExistsError:
            set_textT(self.status, "a note with that name is already there | توجد ملاحظة بهذا الاسم")
            return
        self.refresh()
        self.open_note(rel)
        set_textT(self.status, "made %s from the %s template | عملت %s من قالب %s"
                  % (rel, name, rel, name))

    def _list_label(self, rel, dup=(), titles=None):
        """What the note list shows: the page's own title, else the file name.

        The folder is added only when two notes would otherwise read the same.
        """
        name = (titles or {}).get(rel) or self.vault.name_of(rel)
        if name in dup:
            folder = os.path.dirname(rel)
            if folder:
                return "%s (%s)" % (name, folder)
        return name

    def _open_item(self, item, _col=0):
        rel = item.data(0, Qt.UserRole)
        if rel:
            self.open_note(rel)


    # ---- toggles (row 223) -------------------------------------------------
    def _fold_lines(self):
        return self.editor.toPlainText().split("\n")

    def _apply_folds(self):
        """Hide the lines under every closed toggle, and show everything else.

        Measured on this editor: QTextBlock.setVisible(False) really takes the line
        out of the layout (ink rows dropped 54 -> 43 when one line of four was
        hidden), so folding is a view fact and not a repaint trick."""
        from . import pages as _pages, vaultfolds
        if not self.current:
            return
        closed = vaultfolds.closed_for(vaultfolds.load(self.vault.root), self.current)
        lines = self._fold_lines()
        doc = self.editor.document()
        n = doc.blockCount()
        hidden = 0
        for i in range(min(len(lines), n)):
            blk = doc.findBlockByNumber(i)
            if not _pages.is_bullet(lines[i]):
                continue
            span = _pages.toggle_span(lines, i)
            if span is None:
                continue
            shut = _pages.fold_key(lines[i]) in closed
            for j in range(span[0], min(span[1], n)):
                b = doc.findBlockByNumber(j)
                if b is not None:
                    b.setVisible(not shut)
                    if shut:
                        hidden += 1
        self.editor.viewport().update()
        return hidden

    def toggle_fold(self):
        from . import pages as _pages, vaultfolds
        if not self.current:
            set_textT(self.status, "open a note first | افتح ملاحظة الأول")
            return
        text = self.editor.toPlainText()
        idx = text[:self.editor.textCursor().position()].count("\n")
        lines = text.split("\n")
        if idx >= len(lines):
            return
        line = lines[idx]
        if not _pages.is_bullet(line):
            set_textT(self.status, "fold needs the caret on a bullet | الطي بيحتاج المؤشر على بند")
            return
        span = _pages.toggle_span(lines, idx)
        if span is None or span[1] <= span[0]:
            set_textT(self.status, "this bullet has nothing under it | هذا البند لا يحتوي على شيء")
            return
        key = _pages.fold_key(line)
        data = vaultfolds.load(self.vault.root)
        shut = key in vaultfolds.closed_for(data, self.current)
        vaultfolds.set_closed(data, self.current, key, not shut)
        vaultfolds.save(self.vault.root, data)
        n = self._apply_folds()
        if not shut:
            # a number is formatted into both sides before the language is picked: fill()
            # wraps its values in LRE/PDF, which %d cannot take
            set_textT(self.status, "folded %d line(s) | تم طي %s" % (n, lines_ar(n)))
        else:
            set_textT(self.status, "opened | اتفك")

    def toggle_columns(self):
        """Put the blocks under the caret side by side, or take the row off again.

        Same key adds and removes, like a toggle. How many columns: the blocks the
        selection covers when there is a selection, otherwise this block and the one
        after it - so one press always does something visible and the count is said
        on the status line rather than guessed at."""
        from . import pages as _pages, vaultcols
        if not self.current:
            set_textT(self.status, "open a note first | افتح ملاحظة الأول")
            return
        text = self.editor.toPlainText()
        cur = self.editor.textCursor()
        idx = text[:cur.position()].count("\n")
        lines = text.split("\n")
        if idx >= len(lines):
            return
        here = _pages.block_at(lines, idx)
        if here is None:
            set_textT(self.status, "columns need the caret on a block | الأعمدة بتحتاج المؤشر على بلوك")
            return
        start = here[0]
        anchor = _pages.fold_key(lines[start])
        data = vaultcols.load(self.vault.root)
        rows = vaultcols.groups_for(data, self.current)
        if any(g.get("at") == anchor for g in rows):
            vaultcols.drop_group(data, self.current, anchor)
            vaultcols.save(self.vault.root, data)
            if self._preview_on:
                self.render_preview()
            set_textT(self.status, "the columns were taken off | أُزيلت الأعمدة")
            return
        bl = _pages.blocks(lines)
        chosen = 0
        if cur.hasSelection():
            a = text[:cur.selectionStart()].count("\n")
            b = text[:cur.selectionEnd()].count("\n")
            chosen = sum(1 for (s, _e) in bl if a <= s <= b)
        if chosen < 2:
            k = [i for i, (s, _e) in enumerate(bl) if s == start]
            chosen = 2 if k and k[0] + 1 < len(bl) else 0
        if chosen < 2:
            set_textT(self.status, "a column needs a block beside it | العمود يحتاج بلوكًا بجانبه")
            return
        # four is where a row stops being readable on this pane; the rest is a page
        chosen = min(chosen, 4)
        if _pages.column_span(lines, start, chosen) is None:
            set_textT(self.status, "not enough blocks for %d columns | لا توجد بلوكات كافية لـ%s"
                      % (chosen, cols_ar(chosen)))
            return
        vaultcols.set_group(data, self.current, anchor, chosen)
        vaultcols.save(self.vault.root, data)
        if not self._preview_on:
            self.toggle_preview()
        else:
            self.render_preview()
        # the number is formatted into both sides before the language is picked
        set_textT(self.status, "%d columns | %s" % (chosen, cols_ar(chosen)))

    def open_note(self, rel):
        self.current = rel
        from . import pagesdb as _pagesdb
        if _pagesdb.is_database(self.vault, rel):
            if self.dbview is None:
                self.dbview = _pagesdb.DatabaseView(self.vault, rel)
                self.docsplit.insertWidget(0, self.dbview)
            self.dbview.vault = self.vault
            self.dbview.rel = rel
            self.dbview.refresh()
            self.dbview.show()
            self.editor.hide()
            set_textT(self.status, "database %s | داتابيز %s" % (rel, rel))
            return
        if self.dbview is not None:
            self.dbview.hide()
        self.editor.show()
        self.editor.setPlainText(self.vault.read(rel))
        self._apply_folds()
        self.side_refresh()
        set_textT(self.status, "editing %s | تعديل %s" % (rel, rel))

    def _slash_menu(self, pos):
        """The block menu: pick a block, insert its markdown at the caret."""
        menu = self._build_slash_menu()
        chosen = menu.exec_(self.editor.mapToGlobal(self.editor.cursorRect().bottomRight()))
        menu.deleteLater()
        if chosen is None:
            return
        self.insert_block(chosen.data(), pos)

    def _build_slash_menu(self):
        """Row 162: the block menu, built apart from the click that shows it."""
        from . import pages as _pages
        menu = QMenu(self)
        for name, label, _text, _caret in _pages.SLASH:
            act = menu.addAction(T(label))
            act.setData(name)
        return menu

    def insert_block(self, name, pos=None):
        """Insert one block's markdown at `pos` and leave the caret where it belongs."""
        from . import pages as _pages
        md, caret = _pages.block_text(name)
        if md is None:
            return None
        cur = self.editor.textCursor()
        at = cur.position() if pos is None else pos
        cur.setPosition(at)
        cur.insertText(md)
        if caret is not None:
            cur.setPosition(at + caret)
        self.editor.setTextCursor(cur)
        return md

    def indent_block(self, direction):
        """Nest or un-nest the block under the caret (row 223 / R37b)."""
        from . import pages as _pages
        text = self.editor.toPlainText()
        cur = self.editor.textCursor()
        got = (_pages.indent_block if direction > 0 else _pages.outdent_block)(text, cur.position())
        if got is None:
            set_textT(self.status, "nothing to nest here | لا يوجد شيء للتعشيق هنا")
            return False
        new, newpos = got
        cur.beginEditBlock()
        cur.select(QTextCursor.Document)
        cur.insertText(new)
        cur.endEditBlock()
        cur.clearSelection()
        cur.setPosition(newpos)
        self.editor.setTextCursor(cur)
        set_textT(self.status, "block nested one level | البلوك اتعشّق مستوى"
                  if direction > 0 else "block lifted one level | البلوك طلع مستوى")
        return True

    def convert_block(self, kind):
        """Turn the block under the caret into another kind, words kept."""
        from . import pages as _pages
        text = self.editor.toPlainText()
        cur = self.editor.textCursor()
        got = _pages.convert_block(text, cur.position(), kind)
        if got is None:
            set_textT(self.status, "nothing to convert here | لا يوجد شيء للتحويل هنا")
            return False
        new, newpos = got
        cur.beginEditBlock()
        cur.select(QTextCursor.Document)
        cur.insertText(new)
        cur.endEditBlock()
        cur.clearSelection()
        cur.setPosition(newpos)
        self.editor.setTextCursor(cur)
        _en = {"heading1": "heading 1", "heading2": "heading 2", "heading3": "heading 3",
               "paragraph": "a paragraph", "quote": "a quote", "todo": "a to-do", "bullet": "a bullet"}
        _ar = {"heading1": "عنوان ١", "heading2": "عنوان ٢", "heading3": "عنوان ٣",
               "paragraph": "فقرة", "quote": "اقتباس", "todo": "مهمة", "bullet": "نقطة"}
        set_textT(self.status, "block is now %s | أصبح البلوك %s"
                  % (_en.get(kind, kind), _ar.get(kind, kind)))
        return True

    def move_block(self, direction):
        """Move the block under the caret one place up or down (row 40 / R37a)."""
        from . import pages as _pages
        text = self.editor.toPlainText()
        cur = self.editor.textCursor()
        got = _pages.move_block(text, cur.position(), direction)
        if got is None:
            set_textT(self.status, "nothing to move past | لا يوجد بلوك آخر في هذا الاتجاه")
            return False
        new, newpos = got
        cur.beginEditBlock()
        cur.select(QTextCursor.Document)
        cur.insertText(new)
        cur.endEditBlock()
        cur.clearSelection()
        cur.setPosition(newpos)
        self.editor.setTextCursor(cur)
        set_textT(self.status, "block moved up | انتقل البلوك للأعلى" if direction < 0
                  else "block moved down | انتقل البلوك للأسفل")
        return True

    def drag_block(self, src, target):
        """A block dragged by hand onto another block (row 40 / R37a)."""
        from . import pages as _pages
        text = self.editor.toPlainText()
        got = _pages.move_block_to(text, src, target)
        if got is None:
            set_textT(self.status, "the block did not move | البلوك مامشيش")
            return False
        new, newpos = got
        cur = self.editor.textCursor()
        cur.beginEditBlock()
        cur.select(QTextCursor.Document)
        cur.insertText(new)
        cur.endEditBlock()
        cur.clearSelection()
        cur.setPosition(newpos)
        self.editor.setTextCursor(cur)
        set_textT(self.status, "block moved by hand | انتقل البلوك بالسحب")
        return True

    def open_daily(self):
        """Today's note: open it, or create it the first time (row 39 / R35e)."""
        if not self.vault.exists():
            set_textT(self.status, "open a vault first | افتح خزنة الأول")
            return
        rel, created = self.vault.daily_note()
        self.refresh()
        if self.current == rel:
            # Pressing it again while the note is open must not reload it from disk:
            # that would throw away whatever was typed since the last save.
            set_textT(self.status, "today's note is already open | ملاحظة اليوم مفتوحة بالفعل")
            return
        self.open_note(rel)
        if created:
            set_textT(self.status, "created today's note: %s | أُنشئت ملاحظة اليوم: %s" % (rel, rel))

    def _open_hit(self, item):
        """Jump to the note and the line the search matched."""
        rel, line = item.data(Qt.UserRole)
        self.open_note(rel)
        if line:
            cur = self.editor.textCursor()
            blk = self.editor.document().findBlockByNumber(max(0, line - 1))
            if blk.isValid():
                cur.setPosition(blk.position())
                self.editor.setTextCursor(cur)
                self.editor.centerCursor()
        set_textT(self.status, "%s \u00b7 %s | %s" % (rel, "line %d" % line, "سطر %d" % line))

    def _open_link_name(self, name):
        """Open the note a clicked [[link]] points at."""
        rel = self.vault.resolve(name, current=self.current)
        if not rel:
            set_textT(self.status, "no note named %s | لا توجد ملاحظة بهذا الاسم" % name)
            return
        self.open_note(rel)

    def show_graph(self):
        """Draw the whole library as a map and open whichever note is clicked."""
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return
        d = _GraphDialog(self.vault, self.open_note, self)
        d.exec_()

    def side_refresh(self):
        self.backlinks.clear()
        self.tags.clear()
        self.outline.clear()
        if not self.current:
            return
        for rel in self.vault.backlinks(self.current):
            self.backlinks.addItem(QListWidgetItem(rel))
        for tag in self.vault.tags(self.current):
            self.tags.addItem(QListWidgetItem("#" + tag))
        for level, title in self.vault.outline(self.current):
            self.outline.addItem(QListWidgetItem("  " * (level - 1) + title))

    def save(self):
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return False
        text = self.editor.toPlainText()
        try:
            on_disk = self.vault.read(self.current)
        except OSError:
            on_disk = ""
        if on_disk and on_disk != text:
            # keep the version that is about to be replaced, so a note has the
            # same history the code editor has
            self.hist.snapshot(self.vault.path_of(self.current), on_disk)
        self.vault.write(self.current, text)
        if self._preview_on:
            self.render_preview()
        self.side_refresh()
        set_textT(self.status, "saved %s | تم حفظ %s" % (self.current, self.current))
        return True

    def new_note(self):
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return
        name, ok = _ask(self, T("New note | ملاحظة جديدة"), T("note name | اسم الملاحظة"))
        if not ok or not name.strip():
            return
        rel = name.strip()
        if not rel.lower().endswith(".md"):
            rel += ".md"
        try:
            self.vault.create(rel, "# %s\n" % os.path.basename(rel)[:-3])
        except FileExistsError:
            set_textT(self.status, "%s already exists | %s موجودة بالفعل" % rel)
            return
        self.fill_tree()
        self.open_note(rel)

    def follow_link(self):
        if not self.current:
            return
        text = self.editor.toPlainText()
        pos = self.editor.textCursor().position()
        start = text.rfind("[[", 0, pos)
        end = text.find("]]", pos)
        if start == -1 or end == -1:
            set_textT(self.status, "put the cursor inside a [[link]] | ضع المؤشر داخل [[رابط]]")
            return
        name = text[start + 2:end].split("|")[0].split("#")[0].strip()
        rel = self.vault.resolve(name, current=self.current)
        if not rel:
            set_textT(self.status, "no note named %s | لا توجد ملاحظة بهذا الاسم" % name)
            return
        self.open_note(rel)

    # -- rename / export / delete with a trash behind it (row 208) ----------
    def rename_note(self):
        """Rename the open note; Vault.rename repoints every [[link]] that named it."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        old = self.current
        base = os.path.basename(old)
        if base.lower().endswith(".md"):
            base = base[:-3]
        name, ok = QInputDialog.getText(self, "Z Code",
                                        T("new name for %s | الاسم الجديد لـ %s" % (old, old)),
                                        text=base)
        if not ok or not name.strip():
            return
        new = name.strip()
        if os.sep in new or (os.altsep and os.altsep in new):
            set_textT(self.status, "a name, not a path | اسم فقط، وليس مسارًا")
            return
        if not new.lower().endswith(".md"):
            new += ".md"
        folder = os.path.dirname(old)
        newrel = os.path.join(folder, new) if folder else new
        if newrel == old:
            return
        # the rename moves the file on disk, so anything typed and not saved goes first
        try:
            if self.editor.toPlainText() != self.vault.read(old):
                self.save()
            changed = self.vault.rename(old, newrel)
        except FileExistsError:
            set_textT(self.status, "%s already exists | %s موجودة بالفعل" % (newrel, newrel))
            return
        except OSError as e:
            set_textT(self.status, "could not rename: %s | تعذّر تغيير الاسم: %s" % (e, e))
            return
        self.fill_tree()
        self.open_note(newrel)
        set_textT(self.status,
                  "renamed to %s - links repointed in %d note(s) | تم تغيير الاسم إلى %s — وحُدّثت الروابط في %d ملاحظة"
                  % (newrel, len(changed), newrel, len(changed)))

    def move_note(self, target_dir=None):
        """Move the open note to another folder inside the vault (row 208)."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return None
        old = self.current
        if target_dir is None:
            target_dir = QFileDialog.getExistingDirectory(self, T("انقل إلى مجلد | move to folder"),
                                                           self.vault.root)
            if not target_dir:
                return None
        root = os.path.abspath(self.vault.root)
        target = os.path.abspath(target_dir)
        if not target.startswith(root + os.sep) and target != root:
            set_textT(self.status, "المجلد بره المكتبة | that folder is outside the vault")
            return None
        rel_dir = os.path.relpath(target, root)
        newrel = os.path.basename(old) if rel_dir == "." else os.path.join(rel_dir, os.path.basename(old))
        if newrel == old:
            return None
        try:
            if self.editor.toPlainText() != self.vault.read(old):
                self.save()
            changed = self.vault.rename(old, newrel)
        except FileExistsError:
            set_textT(self.status, "%s already exists | %s موجودة بالفعل" % (newrel, newrel))
            return None
        except OSError as e:
            set_textT(self.status, "could not move: %s | تعذّر النقل: %s" % (e, e))
            return None
        self.fill_tree()
        self.open_note(newrel)
        set_textT(self.status,
                  "moved to %s - links repointed in %d note(s) | نُقلت إلى %s — وحُدّثت الروابط في %d ملاحظة"
                  % (newrel, len(changed), newrel, len(changed)))
        return newrel

    def export_note(self):
        """Write the note to a file the user picks, and end in saved() like every
        other save in Z Code: the full path on the status line plus open file /
        open folder."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        rel = self.current
        start = os.path.join(os.path.expanduser("~"), os.path.basename(rel))
        dest, _f = QFileDialog.getSaveFileName(
            self, T("Export note | تصدير ملاحظة"), start,
            "Markdown (*.md);;Text (*.txt);;HTML (*.html);;PDF (*.pdf);;All files (*)")
        if not dest:
            return
        self.export_note_to(dest)

    def export_note_to(self, dest):
        """Write the note to `dest`, choosing the format from the extension.

        A .pdf is rendered by Qt's own engine from the note's Markdown (the same
        QTextDocument that draws the PDF-as-code page), a .html is that same
        document's HTML with a charset header, and anything else is the editor
        text exactly as it stands."""
        text = self.editor.toPlainText()
        try:
            ext = os.path.splitext(dest)[1].lower()
            if ext == ".pdf":
                _write_note_pdf(text, dest)
            elif ext == ".html" or ext == ".htm":
                _write_note_html(text, dest)
            else:
                with open(dest, "w", encoding="utf-8") as fh:
                    fh.write(text)
        except OSError as e:
            set_textT(self.status, "could not write %s: %s | تعذّرت الكتابة إلى %s: %s"
                      % (dest, e, dest, e))
            return
        from .savefeedback import saved
        saved(self, dest, status=self.status,
              what=T("exported the note from the editor | الملاحظة اتصدّرت من المحرر"))

    def export_bundle(self):
        """Row 223 (R37g): the page and its files as one zip, so it opens the same elsewhere."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        start = os.path.join(os.path.expanduser("~"),
                             os.path.splitext(os.path.basename(self.current))[0] + ".zip")
        dest, _f = QFileDialog.getSaveFileName(
            self, T("Export bundle | تصدير حزمة"), start, "Zip (*.zip)")
        if dest:
            self.export_bundle_to(dest)

    def export_bundle_to(self, dest):
        """The export without the dialog, so it can be driven and tested."""
        from . import pages as _pages
        try:
            dest, members, missing = _pages.export_bundle(self.vault, self.current, dest)
        except (OSError, ValueError) as e:
            set_textT(self.status, _fill("could not write %s: %s | تعذّرت الكتابة إلى %s: %s", dest, e))
            return ""
        from .savefeedback import saved
        note = "" if not missing else _fill(" (%s link(s) point at nothing) | (%s رابط يشير إلى شيء غير موجود)", len(missing))
        saved(self, dest, status=self.status,
              what=T("exported the page and its files | صُدّرت الصفحة والملفات التي تشير إليها") + note)
        return dest

    def import_markdown_note(self):
        """Row 223 (R37g): a .md file from anywhere becomes a page of this library.

        The title comes from the file itself, the body is kept as it stands, and
        the page opens straight away so the user sees what landed."""
        from . import pages as _pages
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return
        src, _f = QFileDialog.getOpenFileName(
            self, T("Import Markdown | استورد Markdown"),
            os.path.expanduser("~"), "Markdown (*.md *.markdown);;All files (*)")
        if not src:
            return
        self.import_markdown_file(src)

    def import_markdown_file(self, src):
        """The import without the dialog, so it can be driven and tested."""
        from . import pages as _pages
        try:
            rel = _pages.import_markdown(self.vault, src, self.current or "")
        except (OSError, ValueError) as e:
            set_textT(self.status, _fill("could not import %s: %s | تعذّر استيراد %s: %s", src, e))
            return ""
        self.refresh()
        self.open_note(rel)
        # the file name can be Arabic, and pick() reads an Arabic half as the Arabic
        # side: the language is chosen first, then the user's own names go in
        set_textT(self.status, _fill("imported %s as %s | استوردت %s كصفحة %s",
                                     os.path.basename(src), rel))
        return rel

    def import_pdf_note(self):
        """Bring an existing PDF in as a source file, once. From then on it is a
        note like any other: edited as code here, printed from here."""
        if not self.vault.exists():
            set_textT(self.status, "open a library first | افتح مكتبة أولًا")
            return
        path, _f = QFileDialog.getOpenFileName(
            self, T("Import a PDF | استورد PDF"),
            os.path.join(os.path.expanduser("~")), "PDF (*.pdf)")
        if not path:
            return
        from . import pdfdoc
        text, report = pdfdoc.import_pdf(path)
        if not text:
            set_textT(self.status, report.get("reason") or
                      T("nothing was read from that PDF | لم يُقرأ شيء من ملف PDF"))
            return
        stem = os.path.splitext(os.path.basename(path))[0]
        rel, n = stem + ".md", 2
        while os.path.exists(self.vault.path_of(rel)):
            rel = "%s-%d.md" % (stem, n)
            n += 1
        self.vault.create(rel, text)
        self.fill_tree()
        self.open_note(rel)
        set_textT(self.status,
                  "read %d page(s) and %d characters into %s - the text and the page breaks "
                  "came across; columns, fonts, images and exact positions did not | "
                  "قُرئت %s و%d حرف في %s — النص وفواصل الصفحات حُفظت، "
                  "والأعمدة والخطوط والصور والمواضع لم تُحفظ"
                  % (report["pages"], report["chars"], rel, pages_ar(report["pages"]), report["chars"], rel))

    def delete_note(self):
        """Move the note into the app trash (not os.remove), so it can be put back."""
        if not self.current:
            set_textT(self.status, "pick a note first | اختر ملاحظة أولًا")
            return
        from .i18n import ask_yes_no
        rel = self.current
        p = self.vault.path_of(rel)
        if not ask_yes_no(self, T("Delete note | حذف الملاحظة"),
                          T("Move this note to the trash?\n%s\n\nIt can be brought back with «undo delete». | هل تريد نقل هذه الملاحظة إلى سلة المهملات؟\n%s\n\nيمكن استعادتها بـ«تراجع عن الحذف»." % (p, p))):
            return
        # Row 412: the trash takes the note as it stands on disk, so anything typed and not
        # saved was gone for good - "undo delete" brought back the version before the typing.
        # The delete writes the editor first, the way rename already did.
        try:
            if self.editor.toPlainText() != self.vault.read(rel):
                self.save()
        except OSError:
            pass
        bdir = self.vault.delete(rel)
        if not bdir:
            set_textT(self.status, "could not move %s to the trash | تعذّر نقل %s إلى السلة"
                      % (rel, rel))
            return
        self.current = None
        self.editor.clear()
        self.side_refresh()
        self.fill_tree()
        set_textT(self.status,
                  "moved to the trash: %s — bring it back with undo delete | "
                  "نُقلت إلى السلة: %s — رجّعها بـ «رجّع آخر حذف»" % (rel, rel))

    def undo_delete(self):
        """Put the newest trash batch back. Same trash as the file tree, so a delete
        from either place can be undone from here."""
        from .i18n import ask_yes_no
        bdir, man = ztrash.newest()
        if not bdir:
            set_textT(self.status, "the trash is empty | السلة فاضية")
            return
        paths = "\n".join(str(i.get("path") or "") for i in man.get("items") or [])
        if not ask_yes_no(self, T("Undo delete | تراجع عن الحذف"),
                          T("These go back where they came from:\n%s\n\nNothing at those "
                            "paths is overwritten. | هذه العناصر تعود إلى مواضعها:\n%s\n\nولا يُستبدل أي "
                            "شيء موجود في تلك المسارات." % (paths, paths))):
            return
        n = ztrash.restore(bdir, man)
        self.fill_tree()
        set_textT(self.status, "brought back %d file(s) | الملفات التي أُعيدت إلى مكانها: %d" % (n, n))
