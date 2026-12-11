"""Code screenshot | صورة للكود: render a code snippet to a pretty shareable PNG."""
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import (QPixmap, QPainter, QColor, QLinearGradient,
                         QFont, QFontMetrics, QBrush, QPen)
from PyQt5.QtWidgets import QFileDialog, QApplication

PAD = 34
TOP = 52      # window chrome strip
FOOT = 26


MAX_W = 2400            # wider lines wrap instead of being cut
MAX_PIXELS = 60_000_000  # about 240 MB as an image; more lines than this are cut and the card says so
PAGE_H = 1200
LAST_INFO = {"lines": 0, "shown": 0, "width": 0, "height": 0}


def render_code_pixmap(editor, text, lang):
    """Compose a styled card around the editor's real highlighted render of the WHOLE text."""
    ed = type(editor)(None)          # same CodeEditor class: real lexer colors
    ed.apply_mode(editor._mode if hasattr(editor, "_mode") else "dark")
    ed.lang = lang
    ed.set_lexer_for_lang()
    ed.setText(text)
    ed.SendScintilla(ed.SCI_SETMARGINWIDTHN, 1, 0)
    ed.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    ed.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    ed.SendScintilla(ed.SCI_SETVSCROLLBAR, False)
    ed.SendScintilla(ed.SCI_SETHSCROLLBAR, False)
    fm = QFontMetrics(ed.font())
    longest = max((len(l) for l in text.splitlines()), default=10)
    w = min(max(fm.horizontalAdvance("x" * (longest + 8)), 420), MAX_W)
    ed.SendScintilla(ed.SCI_SETENDATLASTLINE, 0)
    widest_token = max((max((len(tok) for tok in l.split()), default=0)
                        for l in text.splitlines()), default=0)
    fits = fm.horizontalAdvance("x" * widest_token) <= (w - 8)
    ed.resize(w, PAGE_H)
    # The wrap mode has to be set AFTER the resize: set before it, the view keeps the old width
    # and the mode is not recomputed (measured 11 Dec -- mode read back as 2, but the 5000-char
    # line still counted as one row). Word wrap cannot break one long token anyway, so a line
    # whose widest token does not fit the card breaks at characters instead of running off it.
    ed.SendScintilla(ed.SCI_SETWRAPMODE, 1 if fits else 2)   # 1 = word, 2 = character
    QApplication.processEvents()
    lh = max(1, int(ed.SendScintilla(ed.SCI_TEXTHEIGHT, 0)))
    total_lines = int(ed.SendScintilla(ed.SCI_GETLINECOUNT))
    vis_total = int(ed.SendScintilla(ed.SCI_VISIBLEFROMDOCLINE, total_lines))   # rows after wrapping
    vis_total = max(vis_total, total_lines)
    max_rows = max(50, MAX_PIXELS // max(w, 1) // lh)
    rows = min(vis_total, max_rows)
    full_h = rows * lh + 24
    per = max(5, int(ed.SendScintilla(ed.SCI_LINESONSCREEN)) - 1)   # whole rows the viewport really shows
    inner = QPixmap(w, full_h)
    inner.fill(Qt.transparent)
    ip = QPainter(inner)
    y = 0
    first = 0
    while first < rows:
        ed.SendScintilla(ed.SCI_SETFIRSTVISIBLELINE, first)
        QApplication.processEvents()
        actual = int(ed.SendScintilla(ed.SCI_GETFIRSTVISIBLELINE))   # the last page cannot scroll past the end
        page = ed.grab()
        take = min(per, rows - first)
        skip = max(0, first - actual)
        take = min(take, per - skip)
        ip.drawPixmap(0, y, page, 0, skip * lh, w, take * lh)
        y += take * lh
        first += max(1, take)
    ip.end()
    LAST_INFO.update(lines=total_lines, shown=min(vis_total, rows), rows=vis_total, width=w, height=full_h)
    ed.deleteLater()

    W, H = inner.width() + PAD * 2, inner.height() + TOP + FOOT + PAD
    pm = QPixmap(W, H)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    bg = QLinearGradient(0, 0, W, H)
    bg.setColorAt(0, QColor("#1B2340"))
    bg.setColorAt(1, QColor("#0B1020"))
    p.setBrush(QBrush(bg))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 0, W, H), 18, 18)
    for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        p.setBrush(QColor(c))
        p.drawEllipse(22 + i * 22, 20, 12, 12)
    p.setPen(QPen(QColor("#8A94B8")))
    f = QFont(ed.font().family(), 10)
    p.setFont(f)
    p.drawText(QRectF(0, 14, W - 24, 30), Qt.AlignRight | Qt.AlignVCenter, lang)
    p.drawPixmap(PAD, TOP, inner)
    p.setPen(QPen(QColor("#5C6784")))
    f2 = QFont(ed.font().family(), 8)
    p.setFont(f2)
    p.drawText(QRectF(0, H - FOOT - 4, W - PAD, FOOT), Qt.AlignRight | Qt.AlignVCenter,
               "Developed by Eng. Zeyad Hossam")
    p.end()
    return pm


def export_code_shot(parent, editor):
    text = editor.selectedText() or editor.text()
    if not text.strip():
        return None
    pm = render_code_pixmap(editor, text, editor.lang)
    path, _ = QFileDialog.getSaveFileName(
        parent, "حفظ صورة الكود | save code image",
        "code.png", "PNG (*.png)")
    if path:
        pm.save(path, "PNG")
    QApplication.clipboard().setPixmap(pm)
    if path:
        from .savefeedback import saved
        from .i18n import T as _T
        saved(parent, path, note=_T("the image is also on the clipboard | الصورة أيضًا في الحافظة"))
    return path or "clipboard"
