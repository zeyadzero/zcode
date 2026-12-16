"""Confirmations that look like the app, not like Qt's stock box (row 254).

Every destructive question in the app went through QMessageBox.question, which draws the
platform's own box: grey chrome, a question-mark icon, and buttons that belong to no other
window in the program. Zeyad saw it on the drop-column confirmation and called it a screen
from a different program, which is what it is.

This is one dialog with the app's own widgets: the same font and palette, the message, and
two buttons that say what they do. No icon. Enter takes the primary, Esc the secondary.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QBoxLayout)
from PyQt5.QtCore import Qt

import os

from .i18n import T, set_textT
from . import confirm

PRIMARY = "yes | نعم"
SECONDARY = "no | لا"


def _skin(dlg):
    """Give a dialog the app's own sheet.

    The theme is applied per top-level window, so a dialog built here came out in the
    platform's light colours - grey chrome on a dark program, which is the first thing a
    person sees when the app fails to start.
    """
    # row 383: a dialog is a floating surface too. With the window colour alone it sat two
    # levels off the pane beside it - painted, and still invisible. The name gets it the same
    # panel2 fill and one-pixel border the popups have.
    if not dlg.objectName():
        dlg.setObjectName("zcFloatingDialog")
    try:
        from .theme import restyle_window, dark_titlebar
        restyle_window(dlg)
        dark_titlebar(dlg)
    except Exception:
        pass
    # row 380: the save box was opened non-modally and drew no background of its own - the page
    # behind it read straight through the labels. The sheet styles what it names; a window still
    # has to paint its own surface, so give it the theme's window colour and fill it.
    try:
        from .theme import app_palette, DEFAULT_THEME
        pal = dlg.palette()
        pal.setColor(pal.Window, app_palette(DEFAULT_THEME).color(app_palette(DEFAULT_THEME).Window))
        dlg.setPalette(pal)
        dlg.setAutoFillBackground(True)
    except Exception:
        pass
    return dlg


class AskDialog(QDialog):
    def __init__(self, parent, title, body, primary=PRIMARY, secondary=SECONDARY, danger=False):
        QDialog.__init__(self, parent)
        self.setWindowTitle(T(title) if " | " in title else title)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)
        self.body_text_raw = T(body) if " | " in body else body
        self.body = QLabel(self.body_text_raw)
        self.body.setWordWrap(True)
        # markup only when the body actually carries it (ltr() does); plain text must
        # never be parsed as HTML, and AutoText guessed wrong on an Arabic body with a
        # <span> in the middle of it
        _raw = str(self.body_text_raw)
        self.body.setTextFormat(Qt.RichText if any(t in _raw for t in ("<div", "<span", "<b>", "<br"))
                                else Qt.PlainText)
        self.body.setMinimumWidth(360)
        lay.addWidget(self.body, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.primary_btn = QPushButton()
        set_textT(self.primary_btn, primary)
        # Enter is never the destructive answer: the default is the button that stops.
        # danger.ask() re-states this, but the 59 call sites that come through ask() here
        # never did, so a held Enter confirmed the delete nobody read.
        self.primary_btn.setDefault(False)
        if danger:
            # a question that destroys something must not offer a button that looks like
            # the safe one: the theme has a #danger style for exactly this
            self.primary_btn.setObjectName("danger")
        self.primary_btn.clicked.connect(self.accept)
        self.secondary_btn = QPushButton()
        set_textT(self.secondary_btn, secondary)
        self.secondary_btn.setDefault(True)
        self.secondary_btn.clicked.connect(self.reject)
        row.addWidget(self.primary_btn)     # the side is measured in showEvent
        row.addWidget(self.secondary_btn)
        self._stretch = row.addStretch(1)   # the two sit together, not at opposite ends
        lay.addLayout(row)
        self._row = row
        # the affirmative is the first button the eye meets in the language's own
        # direction: rightmost in Arabic. Mirroring the row alone did not do it, because
        # the dialog is built before the language is applied (measured on a frame).
        self._i18n_retranslate(_current_lang())
        # the buttons are the only way out of a destructive question: Esc means no
        self.setSizeGripEnabled(False)
        _skin(self)

    def _i18n_retranslate(self, lang):
        """Mirror the row with the language, then let measurement put the affirmative on
        the side the eye starts from. Mirroring alone was wrong twice: which widget ends up
        rightmost depends on the direction the dialog itself inherits, so the side is
        measured once the dialog is on screen instead of reasoned about."""
        self._row.setDirection(QBoxLayout.RightToLeft if lang == "ar" else QBoxLayout.LeftToRight)
        self._side_fixed = False
        self._i18n_lang = lang

    def _ensure_primary_side(self):
        if getattr(self, "_side_fixed", True):
            return
        self._side_fixed = True
        row = self._row
        for _ in range(2):
            if self.primary_btn.x() >= self.secondary_btn.x():
                return
            row.removeWidget(self.primary_btn)
            row.removeWidget(self.secondary_btn)
            row.removeItem(self._stretch)
            if self._i18n_lang == "ar":
                row.addWidget(self.secondary_btn)
                row.addWidget(self.primary_btn)
            else:
                row.addWidget(self.primary_btn)
                row.addWidget(self.secondary_btn)
            row.addStretch(1)
            self._stretch = row.itemAt(row.count() - 1)
            self.layout().activate()
            self._i18n_lang = "en" if self._i18n_lang == "ar" else "ar"

    def showEvent(self, ev):
        QDialog.showEvent(self, ev)
        self._ensure_primary_side()
        try:
            from .theme import dark_titlebar
            dark_titlebar(self)
        except Exception:
            pass

    def exec_(self):
        ans = _test_answer()
        if ans:
            return self.Accepted if ans in ("yes", "ok", "true", "1") else self.Rejected
        return QDialog.exec_(self)


def _current_lang():
    from .i18n import _CURRENT
    return _CURRENT


# A question is destructive when its own words say so. This is a reading of the question the
# caller wrote, not a guess about intent: the caller keeps control with danger=True/False.
_DESTRUCTIVE_WORDS = (
    "delete", "drop", "remove", "kill", "destroy", "truncate", "uninstall", "prune", "purge",
    "overwrite", "replace", "wipe", "clear", "revoke", "discard", "erase", "format",
    "restore", "rollback",
    "حذف", "مسح", "إفراغ", "إنهاء", "تدمير", "إزالة", "تشيل", "تمسح", "تستبدل", "تفرّغ",
    "استعادة", "تراجع",
)


def looks_destructive(title, body):
    """True when the question's own words are about destroying something."""
    text = ("%s %s" % (title or "", body or "")).lower()
    return any(w in text for w in _DESTRUCTIVE_WORDS)


def ask(parent, title, body, primary=PRIMARY, secondary=SECONDARY, danger=None):
    """True when the operator confirms. Same call shape as QMessageBox.question.

    danger=None means "read it off the question's own words": a delete/drop/remove question
    wears the danger style and a plain "continue?" does not. A caller that knows better
    passes True or False.
    """
    _stub = _test_stub("question")
    if _stub is not None:
        from PyQt5.QtWidgets import QMessageBox
        return _stub(parent, title, body) == QMessageBox.Yes
    if danger is None:
        danger = looks_destructive(title, body)
    d = AskDialog(parent, title, body, primary, secondary, danger=danger)
    return d.exec_() == QDialog.Accepted

OK_WORD = "OK | موافق"


class NoticeDialog(QDialog):
    """A message with one way out, drawn by the app instead of the platform.

    QMessageBox.warning/information/critical draw the same foreign chrome as the question
    box did: grey, an icon, and a button that belongs to no other window here. This is the
    same layout as the question, with one button. It never returns anything a caller acts
    on - every call site in the tree ignores the answer - so the return is the dialog.
    """

    def __init__(self, parent, title, body, ok=OK_WORD):
        QDialog.__init__(self, parent)
        self.setWindowTitle(T(title) if " | " in title else title)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)
        self.body_text_raw = T(body) if " | " in body else body
        self.body = QLabel(self.body_text_raw)
        self.body.setWordWrap(True)
        # markup only when the body actually carries it (ltr() does); plain text must
        # never be parsed as HTML, and AutoText guessed wrong on an Arabic body with a
        # <span> in the middle of it
        _raw = str(self.body_text_raw)
        self.body.setTextFormat(Qt.RichText if any(t in _raw for t in ("<div", "<span", "<b>", "<br"))
                                else Qt.PlainText)
        self.body.setMinimumWidth(360)
        lay.addWidget(self.body, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.ok_btn = QPushButton()
        set_textT(self.ok_btn, ok)
        self.ok_btn.setDefault(True)
        self.ok_btn.clicked.connect(self.accept)
        row.addStretch(1)
        row.addWidget(self.ok_btn)
        lay.addLayout(row)
        self.setSizeGripEnabled(False)
        _skin(self)

    def showEvent(self, ev):
        QDialog.showEvent(self, ev)
        try:
            from .theme import dark_titlebar
            dark_titlebar(self)
        except Exception:
            pass

    def exec_(self):
        if _test_answer():
            return self.Accepted
        return QDialog.exec_(self)


def notice(parent, title, body, ok=OK_WORD):
    """Show a message in the app's own dialog and wait for it to be read."""
    _stub = _test_stub("warning") or _test_stub("information") or _test_stub("critical")
    if _stub is not None:
        return _stub(parent, title, body)
    dlg = NoticeDialog(parent, title, body, ok)
    dlg.exec_()
    return dlg

def ltr(text):
    """A Latin value shown inside an Arabic paragraph, kept in reading order.

    Arabic runs right to left, so a path like /home/zeyad/out/report.pdf is laid out with
    its leading "/" jumping to the end. An explicit left-to-right span keeps it readable;
    the characters are invisible and a copy out of the dialog is still the plain value.
    """
    import html as _html
    # a block element, not a span: Qt's rich text honours dir= on a block and ignores it on
    # a span, and the path then had its leading "/" thrown to the end of the line (measured)
    return ('<div dir="ltr" style="unicode-bidi:embed">%s</div>' % _html.escape(str(text)))

def _test_answer():
    """ZCODE_DIALOG_ANSWER=yes|no|ok answers a dialog without showing it.

    A test that reaches a real modal waits forever, and a run that waits forever is an
    unknown, not a red. This lets a test drive a path that ends in a confirmation; it is
    the only way in, and an empty value means the dialog behaves exactly as it does for a
    person.
    """
    v = (os.environ.get("ZCODE_DIALOG_ANSWER") or "").strip().lower()
    if v:
        return v
    if (os.environ.get("QT_QPA_PLATFORM") or "").strip().lower() == "offscreen":
        # an offscreen run has no screen to show a dialog on and nothing to click it, so
        # waiting is never right: answer the safe way - and say it out loud, because a test
        # that expected its own stub to be asked must not read this as a pass
        import sys as _sys
        _sys.stderr.write("confirm: dialog auto-answered 'no' (offscreen run, "
                          "set ZCODE_DIALOG_ANSWER to choose)\n")
        return "no"
    return None

class ActionNoticeDialog(NoticeDialog):
    """A message that offers actions, and a way out that is the default.

    Used where a save has just happened: open the folder, open the file, undo - and close.
    Enter closes: the other buttons open a file manager or put files back, and a key press
    must never be the thing that does that. Esc closes too, and the dialog is opened
    non-modally so a save never freezes the window it came from.
    """

    def __init__(self, parent, title, body, actions, close=OK_WORD):
        NoticeDialog.__init__(self, parent, title, body, close)
        lay = self.layout()
        row = lay.itemAt(lay.count() - 1).layout()
        self.action_buttons = []
        for pair, call in actions:
            b = QPushButton()
            set_textT(b, pair)
            b.clicked.connect(lambda _c=False, fn=call: (self.accept(), fn()))
            self.action_buttons.append(b)
            row.insertWidget(row.count() - 2, b)   # to the left of the close button
        self.close_btn = self.ok_btn
        self.close_btn.setDefault(True)
        self.setSizeGripEnabled(False)

class TextNoticeDialog(NoticeDialog):
    """A message with a block of text that can be read and scrolled - an error, a log tail.

    The crash box used to hand the same text to the stock box, where it was cut at 1800
    characters with no way to see the rest and no way to select it. Here the text sits in a
    read-only, selectable, scrollable field, and the one button closes.
    """

    def __init__(self, parent, title, text, footer="", ok=OK_WORD):
        NoticeDialog.__init__(self, parent, title, footer or " ", ok)
        from PyQt5.QtWidgets import QPlainTextEdit
        from PyQt5.QtGui import QFontDatabase
        edit = QPlainTextEdit()
        edit.setReadOnly(True)
        edit.setPlainText(text)
        edit.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        edit.setMinimumSize(640, 320)
        lay = self.layout()
        lay.insertWidget(1, edit)
        self.text_edit = edit

def _test_stub(kind):
    """The Qt static a test replaced, or None in the app.

    Tests stub QMessageBox.question/warning to answer without a human. Those stubs used to
    be reached because the app called the statics; now the app draws its own dialog, so a
    test that stubs them would silently talk to nobody (and one did: it waited on a real
    modal). When the static has been replaced by Python code, ask()/notice() honour it.
    msgbox.install() also replaces the statics at start-up, so its own marker means "the app,
    not a test" and routing is off.
    """
    try:
        from PyQt5.QtWidgets import QMessageBox
    except Exception:
        return None
    if getattr(QMessageBox, "_zc_msgbox_installed", False):
        return None
    fn = getattr(QMessageBox, kind, None)
    if fn is None:
        return None
    if type(fn).__name__ in ("builtin_function_or_method", "method_descriptor", "cython_function_or_method"):
        return None
    return fn
