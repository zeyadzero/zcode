"""One place that answers "why did nothing happen?".

A click must never be a silent no-op. Panels call need()/say() before an
action whose preconditions are not met, so the user always gets one plain
sentence naming what is missing, in the language they are reading.

Every string passed here is an "EN | AR" pair, translated at call time with
T(), so the message follows the live language switch.
"""
from .i18n import T, set_textT
from . import confirm


_ARMED = "_hint_armed"


def _clear_if_ours(panel):
    lbl = getattr(panel, "status", None)
    mine = getattr(panel, "_hint_text", None)
    if lbl is not None and mine is not None:
        try:
            if getattr(lbl, "_i18n_orig", None) == mine:
                lbl._i18n_orig = ""
                lbl.setText("")
        except RuntimeError:
            pass
    panel._hint_text = None


def _arm(panel):
    """A hint is only true for the state it was raised in: wipe it when the
    selection, a field or a choice changes, or after a few seconds."""
    from PyQt5.QtWidgets import QAbstractItemView, QLineEdit, QComboBox
    from PyQt5.QtCore import QTimer as _QT
    if not getattr(panel, _ARMED, False):
        setattr(panel, _ARMED, True)
        fn = lambda *a: _clear_if_ours(panel)
        for w in panel.findChildren(QAbstractItemView):
            sm = w.selectionModel()
            if sm is not None:
                sm.currentChanged.connect(fn)
                sm.selectionChanged.connect(fn)
        for w in panel.findChildren(QLineEdit):
            w.textChanged.connect(fn)
        for w in panel.findChildren(QComboBox):
            w.currentIndexChanged.connect(fn)
        t = _QT(panel)
        t.setSingleShot(True)
        t.setInterval(8000)
        t.timeout.connect(fn)
        panel._hint_timer = t
    t = getattr(panel, "_hint_timer", None)
    if t is not None:
        t.start()


def say(panel, text):
    """Show `text` (an "EN | AR" pair) wherever this panel reports things."""
    msg = T(text)
    # 1. a panel that already owns a status line helper
    fn = getattr(panel, "_say", None)
    if callable(fn):
        try:
            fn(msg)
            return msg
        except Exception:
            pass
    # 2. a status label
    lbl = getattr(panel, "status", None)
    if lbl is not None and hasattr(lbl, "setText"):
        try:
            set_textT(lbl, text)
            panel._hint_text = text
            _arm(panel)
            return msg
        except Exception:
            try:
                lbl.setText(msg)
                return msg
            except Exception:
                pass
    # 3. an output area
    for name in ("out", "log"):
        w = getattr(panel, name, None)
        if w is not None and hasattr(w, "appendPlainText"):
            try:
                w.appendPlainText(msg)
                return msg
            except Exception:
                pass
    # 4. last resort: a dialog
    from PyQt5.QtWidgets import QMessageBox
    confirm.notice(panel, "Z Code", msg)
    return msg


def need(panel, ok, text):
    """True when the action may go ahead; otherwise say why not and return False."""
    if ok:
        _clear_if_ours(panel)
        return True
    say(panel, text)
    return False
