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
from PyQt5.QtWidgets import QMessageBox

from .i18n import T, isolate   # isolate is re-exported: call sites import it from here


def ask(parent, title, text, note=""):
    """True only when the user pressed أنكمل. Anything else - إلغاء, Escape, closing - is no."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Warning)
    box.setWindowTitle(T(title))
    box.setText(isolate(T(text)))
    if note:
        box.setInformativeText(T(note))
    go = box.addButton(T("continue | متابعة"), QMessageBox.AcceptRole)
    stop = box.addButton(T("cancel | إلغاء"), QMessageBox.RejectRole)
    box.setDefaultButton(stop)
    box.setEscapeButton(stop)
    box.exec_()
    return box.clickedButton() is go
