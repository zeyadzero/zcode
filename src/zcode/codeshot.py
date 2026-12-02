"""Code screenshot | صورة للكود: render a code snippet to a pretty shareable PNG."""
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import (QPixmap, QPainter, QColor, QLinearGradient,
                         QFont, QFontMetrics, QBrush, QPen)
from PyQt5.QtWidgets import QFileDialog, QApplication

PAD = 34
TOP = 52      # window chrome strip
FOOT = 26


def render_code_pixmap(editor, text, lang):
    """Compose a styled card around the editor's real highlighted render."""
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
    w = min(max(fm.horizontalAdvance("x" * (longest + 8)), 420), 1000)
    lines = text.count("\n") + 1
    h = min(lines * int(fm.lineSpacing() * 1.0) + 90, 1600)
    ed.resize(w, h)
    inner = ed.grab()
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
               "Develop By Zeyad Hossam")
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
    return path or "clipboard"
