"""Qt-native code editor: QPlainTextEdit + QSyntaxHighlighter.

Why it exists: QScintilla 2.14.1 has no bidirectional support (SCI_SETBIDIRECTIONAL
is a no-op and SCI_GETBIDIRECTIONAL returns 0 for every value), so an Arabic run
inside a code line is stored correctly and drawn in the wrong order. Qt's own text
engine shapes and orders Arabic, so this editor draws what the buffer holds.

It is an alternative, not a replacement: the Scintilla editor stays where it is and
the choice belongs in the settings, with this one as the default because it is the
one that draws Arabic correctly.

What it carries today: line numbers, syntax highlighting, undo/redo, find, and
opening a large file without hanging. What it does not carry yet is written on the
register row rather than guessed at here.
"""
from PyQt5.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PyQt5.QtGui import (QColor, QFont, QFontDatabase, QPainter, QTextCharFormat,
                         QTextCursor, QTextFormat, QSyntaxHighlighter)
from PyQt5.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

PY_KEYWORDS = (
    "and", "as", "assert", "async", "await", "break", "class", "continue", "def",
    "del", "elif", "else", "except", "finally", "for", "from", "global", "if",
    "import", "in", "is", "lambda", "None", "nonlocal", "not", "or", "pass",
    "raise", "return", "True", "False", "try", "while", "with", "yield", "self",
)

SH_KEYWORDS = (
    "if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while", "case",
    "esac", "function", "return", "export", "local", "echo", "cd", "set", "source",
)


class CodeHighlighter(QSyntaxHighlighter):
    """One pass, cheap rules: comments, strings, numbers, keywords."""

    def __init__(self, document, language="python", dark=True):
        super().__init__(document)
        self.language = language
        kw = PY_KEYWORDS if language == "python" else SH_KEYWORDS
        self.f_kw = QTextCharFormat()
        self.f_kw.setForeground(QColor("#c792ea" if dark else "#7b1fa2"))
        self.f_kw.setFontWeight(QFont.Bold)
        self.f_str = QTextCharFormat()
        self.f_str.setForeground(QColor("#c3e88d" if dark else "#2e7d32"))
        self.f_num = QTextCharFormat()
        self.f_num.setForeground(QColor("#f78c6c" if dark else "#b25000"))
        self.f_com = QTextCharFormat()
        self.f_com.setForeground(QColor("#7f8a9a" if dark else "#607d8b"))
        self.f_com.setFontItalic(True)
        self.rules = [(r"\b(%s)\b" % "|".join(kw), self.f_kw),
                      (r"\b\d+(\.\d+)?\b", self.f_num)]

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            import re
            for m in re.finditer(pattern, text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)
        # strings: single and double quotes, no nesting
        import re
        for m in re.finditer(r"'[^'\n]*'|\"[^\"\n]*\"", text):
            self.setFormat(m.start(), m.end() - m.start(), self.f_str)
        # comments last so they win over the rules above
        i = text.find("#")
        if i >= 0:
            self.setFormat(i, len(text) - i, self.f_com)


class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_line_numbers(event)


class QtCodeEditor(QPlainTextEdit):
    """A code editor that draws Arabic the way the buffer holds it."""

    def __init__(self, parent=None, language="python"):
        super().__init__(parent)
        self.language = language
        self._ln = LineNumberArea(self)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self.blockCountChanged.connect(lambda _n: self._update_ln_width())
        self.updateRequest.connect(self._on_update_request)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.highlighter = CodeHighlighter(self.document(), language)
        # row -> what changed there. 1-based, the same numbering the margin prints
        self._git_marks = {"added": set(), "modified": set(), "deleted": set()}
        self._lint_marks = []
        self._ws_visible = False
        self._bp_meta = {}
        self._lsp_gen = 0
        self._lsp_popup = None
        # the same two hooks mainwindow wires on the old editor
        self.lint_request = None
        self.lsp_hover = None
        self._lint_timer = QTimer(self)
        self._lint_timer.setSingleShot(True)
        self._lint_timer.setInterval(400)
        self._lint_timer.timeout.connect(self._emit_lint)
        self.textChanged.connect(self._lint_timer.start)
        self.textChanged.connect(self._bump_lsp)
        self._update_ln_width()
        self._highlight_current_line()

    # ---- line numbers -------------------------------------------------
    def line_number_area_width(self):
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 8 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_ln_width(self):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _on_update_request(self, rect, dy):
        if dy:
            self._ln.scroll(0, dy)
        else:
            self._ln.update(0, rect.y(), self._ln.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_ln_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._ln.setGeometry(QRect(cr.left(), cr.top(),
                                   self.line_number_area_width(), cr.height()))

    def paint_line_numbers(self, event):
        painter = QPainter(self._ln)
        painter.fillRect(event.rect(), QColor("#11151b") if self._dark() else QColor("#f2f4f7"))
        painter.setPen(QColor("#6b7684") if self._dark() else QColor("#7a8593"))
        block = self.firstVisibleBlock()
        number = block.blockNumber() + 1
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(0, top, self._ln.width() - 5, self.fontMetrics().height(),
                                 Qt.AlignRight, str(number))
                if (number - 1) in self._bp_meta:
                    painter.fillRect(self._ln.width() - 7, top + 2, 5, 5, QColor(self.BP_COLOR))
                kind = self._mark_for_row(number)
                if kind:
                    painter.fillRect(0, top, 3, max(2, self.fontMetrics().height()),
                                     QColor(self.GIT_COLORS[kind]))
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            number += 1

    def _dark(self):
        return self.palette().base().color().lightness() < 128

    # ---- the contract mainwindow.py asks every editor for ----------------
    GIT_COLORS = {"added": "#2ea043", "modified": "#d29922", "deleted": "#f85149"}

    def toggle_wrap(self):
        """Turn soft wrap on or off and say which way it went."""
        on = self.lineWrapMode() == QPlainTextEdit.NoWrap
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth if on else QPlainTextEdit.NoWrap)
        self.wrapped = on
        return on

    def set_git_marks(self, added=(), modified=(), deleted=()):
        """Mark rows in the margin.  The rows are 1-based line numbers."""
        self._git_marks = {"added": set(added), "modified": set(modified), "deleted": set(deleted)}
        self._ln.update()

    def git_mark_rows(self):
        return {k: sorted(v) for k, v in self._git_marks.items()}

    def apply_prefs(self):
        """Take the editor's font size from the app's own prefs, and say what it used."""
        size = 11
        try:
            from .editor import PREFS as _P
            size = int(_P.get("size", 11))
        except Exception:
            pass
        f = self.font()
        f.setPointSize(max(6, size))
        self.setFont(f)
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self._update_ln_width()
        self._ln.update()
        return size

    BP_COLOR = "#ffa726"

    def _bump_lsp(self):
        """Any edit makes the answers already in flight stale."""
        self._lsp_gen += 1
        if self._lsp_popup is not None:
            self._lsp_popup.hide()
            self._lsp_popup.clear()

    def lsp_count(self):
        return 0 if self._lsp_popup is None else self._lsp_popup.count()

    def merge_lsp(self, gen, line, index, items):
        """Merge language-server completions into the popup; ignore a stale generation
        or a caret that has moved.  Same contract as the old editor."""
        if gen != self._lsp_gen or not items:
            return False
        cur = self.textCursor()
        if (cur.blockNumber(), cur.positionInBlock()) != (line, index):
            return False
        word = ""
        tb = cur.block().text()[:index]
        i = len(tb)
        while i > 0 and (tb[i - 1].isalnum() or tb[i - 1] in "_$"):
            i -= 1
        word = tb[i:]
        from PyQt5.QtWidgets import QListWidget
        if self._lsp_popup is None:
            self._lsp_popup = QListWidget(self.viewport())
            self._lsp_popup.setObjectName("lspPopup")
        pop = self._lsp_popup
        pop.clear()
        seen = set()
        for it in items:
            lab = str(it.get("label", "")).strip()
            ins = str(it.get("insert", lab)).strip()
            if not lab:
                continue
            if word and not (ins.lower().startswith(word.lower()) or lab.lower().startswith(word.lower())):
                continue
            if lab in seen:
                continue
            seen.add(lab)
            tail = ("  " + str(it.get("detail"))[:40]) if it.get("detail") else ""
            pop.addItem(lab + tail)
            if pop.count() >= 60:
                break
        if pop.count() == 0:
            pop.hide()
            return False
        r = self.cursorRect()
        pop.move(r.left(), r.bottom())
        pop.setFixedWidth(320)
        pop.setFixedHeight(min(160, 18 * pop.count() + 4))
        pop.show()
        return True

    def set_breakpoint_meta(self, line, condition="", log_message=""):
        """Condition and log message for the breakpoint on this 0-based line."""
        meta = {}
        if (condition or "").strip():
            meta["condition"] = condition.strip()
        if (log_message or "").strip():
            meta["logMessage"] = log_message.strip()
        if meta:
            self._bp_meta[line] = meta
        else:
            self._bp_meta.pop(line, None)
        self._ln.update()
        return meta

    def breakpoint_meta(self):
        return dict(self._bp_meta)

    def edit_breakpoint(self, parent=None):
        """Build the condition dialog for the cursor line; apply it when it is accepted."""
        from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLineEdit, QVBoxLayout
        line = self.textCursor().blockNumber()
        cur = self._bp_meta.get(line, {})
        dlg = QDialog(parent or self)
        try:
            from .i18n import T as _T
            dlg.setWindowTitle(_T("Breakpoint | نقطة توقف"))
            cond.setPlaceholderText(_T("Condition: stop only when it is true | الشرط: قف بس لما يتحقق"))
            logm.setPlaceholderText(_T("Log message | رسالة التسجيل"))
        except Exception:
            dlg.setWindowTitle("Breakpoint")
        lay = QVBoxLayout(dlg)
        cond = QLineEdit(cur.get("condition", ""))
        logm = QLineEdit(cur.get("logMessage", ""))
        lay.addWidget(cond)
        lay.addWidget(logm)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(dlg.accept)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        dlg.condition_edit = cond
        dlg.log_edit = logm
        dlg.accepted_meta = lambda: self.set_breakpoint_meta(line, cond.text(), logm.text())
        return dlg

    def _mark_for_row(self, number):
        for kind in ("added", "modified", "deleted"):
            if number in self._git_marks[kind]:
                return kind
        return None

    LINT_COLOR = "#f85149"

    def _apply_selections(self):
        """The current-line band and the lint rows share one list: setExtraSelections
        replaces it whole, so writing one without the other erases it."""
        sels = []
        cur = QTextEdit.ExtraSelection()
        cur.format.setBackground(QColor(255, 255, 255, 12) if self._dark()
                                 else QColor(31, 111, 235, 24))
        cur.format.setProperty(QTextFormat.FullWidthSelection, True)
        cur.cursor = self.textCursor()
        cur.cursor.clearSelection()
        sels.append(cur)
        for line0, col0, length in self._lint_marks:
            block = self.document().findBlockByNumber(line0)
            if not block.isValid():
                continue
            c = QTextCursor(block)
            c.setPosition(block.position() + col0)
            c.setPosition(block.position() + col0 + max(1, length), QTextCursor.KeepAnchor)
            sel = QTextEdit.ExtraSelection()
            sel.cursor = c
            # a tint, not an underline: the syntax highlighter's formats win over an
            # underline here (measured 0 pixels on 20 Dec), a background survives it
            tint = QColor(self.LINT_COLOR)
            tint.setAlpha(60)
            sel.format.setBackground(tint)
            sels.append(sel)
        self.setExtraSelections(sels)

    def _highlight_current_line(self):
        self._apply_selections()

    def set_lint_marks(self, rows):
        """rows: [(line0, col0, length)] — the shape mainwindow already passes."""
        self._lint_marks = [tuple(r) for r in rows]
        self._apply_selections()
        return len(self._lint_marks)

    def lint_mark_rows(self):
        return list(self._lint_marks)

    def event(self, ev):
        """A tooltip request is where mainwindow asks for an LSP hover."""
        if ev.type() == QEvent.ToolTip and callable(getattr(self, "lsp_hover", None)):
            self.lsp_hover(self)
        return super().event(ev)

    WS_COLOR = "#ff5fd7"

    def set_whitespace_visible(self, on):
        """Draw a dot where a space is.  Returns the state it took."""
        self._ws_visible = bool(on)
        self.viewport().update()
        return self._ws_visible

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if not getattr(self, "_ws_visible", False):
            return
        painter = QPainter(self.viewport())
        painter.setPen(QColor(self.WS_COLOR))
        block = self.firstVisibleBlock()
        offset = self.contentOffset()
        r = self.fontMetrics().height() // 2
        while block.isValid():
            geo = self.blockBoundingGeometry(block).translated(offset)
            if geo.top() > ev.rect().bottom():
                break
            layout = block.layout()
            if layout is not None:
                text = block.text()
                for i, ch in enumerate(text):
                    if ch != " ":
                        continue
                    line = layout.lineForTextPosition(i)
                    if not line.isValid():
                        continue
                    x, y = line.cursorToX(i)
                    painter.fillRect(int(geo.left() + x) - 1, int(geo.top() + y + r) - 1, 2, 2,
                                     QColor(self.WS_COLOR))
            block = block.next()
        painter.end()

    def _emit_lint(self):
        """Ask whoever is listening for lint, the way the old editor did."""
        if callable(self.lint_request):
            self.lint_request(self)

    def set_lexer_for_lang(self):
        """mainwindow calls this with no argument; the language is already on the widget."""
        self.set_language(self.language)
        return self.language


    # ---- small helpers the panels use --------------------------------
    def current_line_number(self):
        return self.textCursor().blockNumber() + 1

    def find(self, text, case_insensitive=True):
        """Select the next occurrence from the cursor; wrap to the top once."""
        from PyQt5.QtGui import QTextDocument
        flags = QTextDocument.FindFlags()
        if not case_insensitive:
            flags = QTextDocument.FindCaseSensitively
        ok = self.find_text(text, flags)
        if not ok:
            cur = self.textCursor()
            cur.movePosition(QTextCursor.Start)
            self.setTextCursor(cur)
            ok = self.find_text(text, flags)
        return ok

    def find_text(self, text, flags):
        return super().find(text, flags)

    def set_language(self, language):
        self.language = language
        self.highlighter = CodeHighlighter(self.document(), language)
