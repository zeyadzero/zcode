"""One place that answers "why did nothing happen?".

A click must never be a silent no-op. Panels call need()/say() before an
action whose preconditions are not met, so the user always gets one plain
sentence naming what is missing, in the language they are reading.

Every string passed here is an "EN | AR" pair, translated at call time with
T(), so the message follows the live language switch.
"""
from .i18n import T, set_textT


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
    QMessageBox.information(panel, "Z Code", msg)
    return msg


def need(panel, ok, text):
    """True when the action may go ahead; otherwise say why not and return False."""
    if ok:
        return True
    say(panel, text)
    return False
