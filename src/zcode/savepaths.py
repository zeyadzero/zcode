# -*- coding: utf-8 -*-
"""Where a save dialog starts, for every save and export in the app (row 379).

A save dialog was handed a bare file name ("document.pdf"), and Qt resolves a relative name
against the process's working directory. So the folder offered depended on how the app was
launched: started from a shell in /home/zandbox it offered that, started from a menu it offered
whatever the launcher set, and the app's own home in the file tree beside it said something else.
The user then navigates from scratch every time.

This patches QFileDialog.getSaveFileName once, at startup, so every call site gets the rule without
being touched - including the ones written later:

  * the dialog starts in the folder last used for that kind of save (keyed by the dialog caption,
    so "PDF | PDF" and "CSV" keep their own places);
  * with nothing remembered it starts in Documents, else the user's home;
  * never in the process's current directory.
"""
import os

from PyQt5.QtCore import QSettings

_KEY = "save_folder/%s"


def _home_dir():
    home = os.path.expanduser("~")
    for name in ("Documents", "المستندات"):
        d = os.path.join(home, name)
        if os.path.isdir(d):
            return d
    return home


def _settings():
    return QSettings("Zeyad", "Z Code")


def last_folder(kind):
    try:
        v = str(_settings().value(_KEY % (kind or "file"), "") or "")
    except Exception:
        v = ""
    return v if v and os.path.isdir(v) else ""


def remember(kind, path):
    d = os.path.dirname(os.path.abspath(path)) if path else ""
    if d and os.path.isdir(d):
        try:
            _settings().setValue(_KEY % (kind or "file"), d)
        except Exception:
            pass


def start_dir(kind, directory=""):
    """The folder a save dialog should open in: remembered, else Documents/home - never the CWD."""
    if directory and os.path.isabs(directory):
        d = directory
    else:
        name = os.path.basename(directory or "")
        d = os.path.join(last_folder(kind) or _home_dir(), name) if name else (last_folder(kind) or _home_dir())
    if not os.path.isdir(os.path.dirname(d) if os.path.splitext(d)[1] else d):
        d = last_folder(kind) or _home_dir()
    return d


def install():
    """Patch QFileDialog.getSaveFileName once. Idempotent."""
    from PyQt5.QtWidgets import QFileDialog
    if getattr(QFileDialog, "_zc_save_folder", False):
        return False
    real = QFileDialog.getSaveFileName

    def get_save_file_name(parent=None, caption="", directory="", filter="", *a, **k):
        kind = caption or "file"
        path, chosen_filter = real(parent, caption, start_dir(kind, directory), filter, *a, **k)
        if path:
            remember(kind, path)
        return path, chosen_filter

    QFileDialog.getSaveFileName = staticmethod(get_save_file_name)
    QFileDialog._zc_save_folder = True
    return True
