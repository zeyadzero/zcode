# -*- coding: utf-8 -*-
"""One post-save behaviour for every place in Z Code that writes a file.

Before this module, 34 save / export / download points each invented their own
ending: five said nothing at all, one said "saved" with no location, ten showed
only the file name, and none of them offered to open what had just been written.

`saved(parent, path, status=None)` is now the one ending:
  * the status widget (if the panel has one) shows the FULL path;
  * a non-modal box names the path and offers two actions - open the containing
    folder (the default button) and open the file itself;
  * on a system with no file manager the folder button is not offered at all and
    the box says so instead of leaving a dead button.

Nothing here blocks: the box is opened with .open(), never .exec_(), so a save
never freezes the window and never traps a test.
"""
import os
import shutil
import sys

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QMessageBox, QPushButton

from .i18n import T
from . import confirm

_OPEN = []          # keep each box alive until it is closed
_FILE_MANAGERS = ("xdg-open", "gio", "nautilus", "dolphin", "thunar", "nemo", "pcmanfm", "caja")


def _ltr(s):
    """A file path shown inside an Arabic paragraph.

    Arabic runs right to left, so a Latin path is laid out as one left-to-right
    run inside it and the leading "/" of an absolute path jumps to the end
    ("home/zeyad/out/result.xlsx/"). Wrapping the path in an explicit
    left-to-right embedding keeps it in reading order; the characters are
    invisible, so a copy out of the box is still the plain path.
    """
    return "\u202a%s\u202c" % s


def has_file_manager():
    """False only where we can tell there is nothing to open a folder with."""
    if sys.platform.startswith("win") or sys.platform == "darwin":
        return True
    return any(shutil.which(x) for x in _FILE_MANAGERS)


def _no_fm(parent, path):
    # the pair is picked first and the path goes in after: formatting a pair with a value
    # that itself contains Arabic makes both sides look Arabic, and T() then hands back the
    # whole bilingual string (seen on a frame with an Arabic file name)
    _msg = T("This system has no file manager to open a folder with. The path is:\n%s"
             " | لا يوجد على هذا النظام مدير ملفات لفتح المجلد. المسار:\n%s")
    confirm.notice(parent, T("no file manager | لا يوجد مدير ملفات"), _msg % confirm.ltr(path))


def _reveal(parent, path):
    p = os.path.abspath(path)
    target = p if os.path.isdir(p) else (os.path.dirname(p) or p)
    if not has_file_manager():
        _no_fm(parent, target)
        return False
    if QDesktopServices.openUrl(QUrl.fromLocalFile(target)):
        return True
    _no_fm(parent, target)
    return False


def _open(parent, path):
    p = os.path.abspath(path)
    if os.path.isdir(p):
        return _reveal(parent, p)
    if QDesktopServices.openUrl(QUrl.fromLocalFile(p)):
        return True
    _no_fm(parent, p)
    return False


def saved(parent, path, status=None, note="", what="", on_undo=None, undo_label=""):
    """Say where the file went, and offer to open the folder or the file.

    path   : the file that was just written (or the folder, for a download)
    status : a QLabel / QLineEdit to carry the full path, when the panel has one
    note   : an extra line (a deploy hint, a page count, a warning)
    on_undo: a callable that undoes what just happened; adds a button for it. The
             callable does its own confirm - putting files back is destructive too.
    """
    if not path:
        return None
    p = os.path.abspath(path)
    if what:
        # a caller that is not a plain save (a project created, a snapshot taken) says
        # what happened instead of borrowing the word "saved"
        text = "%s: %s" % (what, _ltr(p))
    else:
        text = T("saved: %s | تم الحفظ: %s" % (_ltr(p), _ltr(p)))
    if status is not None:
        try:
            if isinstance(status, (QLabel, QLineEdit)):
                status.setText(text)
                status.setToolTip(p)
            else:
                status.setText(text)
        except Exception:
            pass

    box = QMessageBox(parent)
    box.setWindowTitle(what or T("saved | تم الحفظ"))
    box.setText(text)
    extra = [note] if note else []
    if not has_file_manager():
        extra.append(T("no file manager on this system - the path above is what you have"
                       " | لا يوجد مدير ملفات على هذا النظام، والمسار أعلاه هو المتاح"))
    if extra:
        box.setInformativeText("\n".join(extra))
    box.setIcon(QMessageBox.Information)

    folder = None
    if has_file_manager():
        folder = QPushButton(T("افتح المجلد | open folder"))
        box.addButton(folder, QMessageBox.ActionRole)
    undo = None
    if on_undo is not None:
        undo = QPushButton(T(undo_label or "تراجع | undo"))
        box.addButton(undo, QMessageBox.ActionRole)

    fileb = None
    if os.path.isfile(p):
        # a folder has no file to open - "open folder" already takes you there
        fileb = QPushButton(T("افتح ملف | open file"))
        box.addButton(fileb, QMessageBox.ActionRole)
    close = QPushButton(T("إغلاق | close"))
    box.addButton(close, QMessageBox.RejectRole)
    box.setDefaultButton(folder if folder is not None else close)
    if folder is not None:
        folder.clicked.connect(lambda _c=False: _reveal(parent, p))
    if fileb is not None:
        fileb.clicked.connect(lambda _c=False: _open(parent, p))
    if undo is not None:
        def _run_undo(_c=False):
            box.accept()          # close the box first, the undo asks its own question
            on_undo()
        undo.clicked.connect(_run_undo)

    def _drop(_r=0, b=box):
        try:
            _OPEN.remove(b)
        except ValueError:
            pass
    box.finished.connect(_drop)
    _OPEN.append(box)
    box.open()
    return box


def open_count():
    """How many boxes are currently on screen (used by the tests)."""
    return len(_OPEN)
