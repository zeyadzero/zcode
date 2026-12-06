# -*- coding: utf-8 -*-
"""One question for anything that cannot be undone.

Qt's standard Yes/No buttons are drawn in English even when the rest of the
window is Arabic, because no Arabic translation of them is loaded. So every
destructive question in Z Code asks through here instead: two buttons of our
own, أنكمل and إلغاء, with إلغاء as the default and Escape doing the same.

    from .danger import ask
    if not ask(self, "delete | حذف", "It cannot be undone. Continue? | لا رجوع. أنكمل؟"):
        return
"""
import re

from PyQt5.QtWidgets import QMessageBox

from .i18n import T

# a path, a URL, a command or any other Latin run inside an Arabic sentence.
# The leading slash has to be inside the match: left outside, it stays a neutral
# between Arabic and Latin and lands at the far right of the run.
_LTR = re.compile(r"/?[A-Za-z0-9][A-Za-z0-9_./:@%?&=+#~\\-]*")


def isolate(text):
    """Keep every Latin run in its own left-to-right island.

    Arabic reads right to left, so an absolute path inside an Arabic sentence is
    laid out as one left-to-right run and its leading slash jumps to the far end:
    "home/zeyad/envtest/.env/" instead of "/home/zeyad/envtest/.env". An LRM
    (U+200E) on each side of the run is invisible and gives the shaper an explicit
    left-to-right neighbour, so the run keeps its own order.
    """
    if not re.search(r"[\u0600-\u06ff]", text):
        return text
    # LRM, not LRI/PDI: this Qt build drops the isolate marks and lays the run out
    # as if they were not there, while it honours LRM.
    return _LTR.sub(lambda m: "\u200e" + m.group(0) + "\u200e", text)


def ask(parent, title, text, note=""):
    """True only when the user pressed أنكمل. Anything else - إلغاء, Escape, closing - is no."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Warning)
    box.setWindowTitle(T(title))
    box.setText(isolate(T(text)))
    if note:
        box.setInformativeText(T(note))
    go = box.addButton(T("continue | أنكمل"), QMessageBox.AcceptRole)
    stop = box.addButton(T("cancel | إلغاء"), QMessageBox.RejectRole)
    box.setDefaultButton(stop)
    box.setEscapeButton(stop)
    box.exec_()
    return box.clickedButton() is go
