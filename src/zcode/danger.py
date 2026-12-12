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
from .i18n import T, isolate   # isolate is re-exported: call sites import it from here


def ask(parent, title, text, note=""):
    """True only when the user pressed أنكمل. Anything else - إلغاء, Escape, closing - is no.

    Drawn by the app's own dialog (row 254): the stock box was the one screen in the program
    that belonged to another program. The default button is still the one that stops.
    """
    from . import confirm
    body = isolate(T(text))
    if note:
        body = body + "<br><br>" + isolate(T(note))
    dlg = confirm.AskDialog(parent, T(title), body,
                            primary="continue | متابعة", secondary="cancel | إلغاء",
                            danger=True)
    dlg.primary_btn.setDefault(False)
    dlg.secondary_btn.setDefault(True)      # Enter must not be the dangerous answer
    dlg.exec_()
    return dlg.result() == dlg.Accepted
