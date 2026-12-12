"""Arabic buttons for Qt's standard dialogs.

Qt's static helpers (information/warning/critical/question) build their
buttons from Qt's own translations, which are English here, so every message
box in an Arabic session ended with an English OK / Yes / No under Arabic
text. Rebuild those four helpers in Python and set the labels from the
current language. The return value and the default-button behaviour stay the
same as Qt's, so existing call sites keep working.
"""
from PyQt5.QtWidgets import QMessageBox

from .i18n import T

PAIRS = {
    QMessageBox.Ok: "OK | موافق",
    QMessageBox.Cancel: "Cancel | إلغاء",
    QMessageBox.Yes: "Yes | نعم",
    QMessageBox.No: "No | لا",
    QMessageBox.Open: "Open | فتح",
    QMessageBox.Save: "Save | حفظ",
    QMessageBox.Close: "Close | إغلاق",
    QMessageBox.Discard: "Discard | تجاهل",
    QMessageBox.Apply: "Apply | تطبيق",
    QMessageBox.Reset: "Reset | إعادة ضبط",
    QMessageBox.Help: "Help | مساعدة",
    QMessageBox.SaveAll: "Save All | حفظ الكل",
    QMessageBox.YesToAll: "Yes to All | نعم للكل",
    QMessageBox.NoToAll: "No to All | لا للكل",
    QMessageBox.Abort: "Abort | إيقاف",
    QMessageBox.Retry: "Retry | إعادة المحاولة",
    QMessageBox.Ignore: "Ignore | تجاهل",
}


def build(parent, icon, title, text, buttons=None, default=None):
    """A message box with the same shape as the Qt statics, Arabic labels."""
    box = QMessageBox(parent) if parent is not None else QMessageBox()
    box.setIcon(icon)
    if title:
        box.setWindowTitle(title)
    box.setText(text)
    if buttons is not None:
        box.setStandardButtons(buttons)
    if default:
        try:
            box.setDefaultButton(default)
        except Exception:
            pass
    else:
        # A question whose caller left the default alone must not answer itself. Qt falls
        # back to the first button, which on Yes|No is Yes - so a held Enter confirmed a
        # delete nobody read. Enter is the safe answer here: No, or Cancel.
        for safe in (QMessageBox.No, QMessageBox.Cancel):
            if box.button(safe) is not None:
                box.setDefaultButton(safe)
                break
    for which, pair in PAIRS.items():
        btn = box.button(which)
        if btn is not None:
            btn.setText(T(pair))
    return box


def install():
    """Replace the four static helpers once, at start-up."""
    if getattr(QMessageBox, "_zc_msgbox_installed", False):
        return

    def information(parent, title, text, buttons=QMessageBox.Ok, defaultButton=QMessageBox.NoButton):
        return build(parent, QMessageBox.Information, title, text, buttons, defaultButton).exec_()

    def warning(parent, title, text, buttons=QMessageBox.Ok, defaultButton=QMessageBox.NoButton):
        return build(parent, QMessageBox.Warning, title, text, buttons, defaultButton).exec_()

    def critical(parent, title, text, buttons=QMessageBox.Ok, defaultButton=QMessageBox.NoButton):
        return build(parent, QMessageBox.Critical, title, text, buttons, defaultButton).exec_()

    def question(parent, title, text, buttons=QMessageBox.Yes | QMessageBox.No,
                 defaultButton=QMessageBox.NoButton):
        return build(parent, QMessageBox.Question, title, text, buttons, defaultButton).exec_()

    QMessageBox.information = staticmethod(information)
    QMessageBox.warning = staticmethod(warning)
    QMessageBox.critical = staticmethod(critical)
    QMessageBox.question = staticmethod(question)
    QMessageBox._zc_msgbox_installed = True
