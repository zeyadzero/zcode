"""Path completion for every path-like text field in Z Code (folder / file / key fields).

Type a path (absolute, ~/, ./ or ../) and a dropdown lists what is inside the folder you have typed so far;
folders end in "/" and keep completing as you go deeper. Tab completes the common prefix (or the single match)
without moving focus; Up/Down + Enter pick. Fields are detected automatically (see looks_like_path_field)."""
import os
import re

from PyQt5.QtCore import QEvent, QObject, Qt, QStringListModel, QTimer, QPoint
from PyQt5.QtWidgets import QApplication, QCompleter, QLineEdit

PATH_HINT_RE = re.compile(r"(folder|director|\bdir\b|\bpath\b|file|\.pem|\.pub|\bkey\b|مجلد|مجلد|ملف|مسار|مكان)", re.I)
_SKIP_RE = re.compile(r"(url|http|https|host|user|name|query|search|filter|regex|branch|password|passphrase|email|image|"
                      r"namespace|port|token|command|cmd)", re.I)


def list_entries(text, dirs_only=False, limit=200):
    """Candidates for the typed path text -> list of full strings (keeping the user's ~ / relative style)."""
    if not text or not (text[0] in "/~." or text.startswith("./") or text.startswith("../")):
        return []
    if text == "~":
        text = "~/"
    head, sep, tail = text.rpartition("/")
    if not sep:
        return []
    shown_dir = head + "/"
    real_dir = os.path.expanduser(shown_dir) or "/"
    try:
        ents = list(os.scandir(real_dir))
    except OSError:
        return []
    out_d, out_f = [], []
    low = tail.lower()
    for e in ents:
        n = e.name
        if n.startswith(".") and not tail.startswith("."):
            continue
        if low and not n.lower().startswith(low):
            continue
        try:
            is_dir = e.is_dir()
        except OSError:
            is_dir = False
        if dirs_only and not is_dir:
            continue
        (out_d if is_dir else out_f).append(shown_dir + n + ("/" if is_dir else ""))
    out_d.sort(key=str.lower)
    out_f.sort(key=str.lower)
    return (out_d + out_f)[:limit]


def common_prefix(items):
    return os.path.commonprefix(items) if items else ""


class _PathSug:
    """One path entry, shaped the way CompletionPopup reads a suggestion."""
    kind = "path"

    def __init__(self, entry):
        self.text = entry
        self.label = entry
        self.is_dir = entry.endswith("/")


class _PathHost(QObject):
    """What CompletionPopup asks of its editor: a style() and accept_suggestion()."""

    def __init__(self, owner):
        super().__init__(owner.edit)
        self.owner = owner

    def style(self):
        return self.owner.edit.style()

    def accept_suggestion(self, s):
        self.owner._take(s.text)

    def setFocus(self):
        self.owner.edit.setFocus()


class PathCompleter(QObject):
    def __init__(self, edit, dirs_only=False):
        super().__init__(edit)
        self.edit, self.dirs_only = edit, dirs_only
        # 3.92.x: the same dropdown the editor uses, not a bare QCompleter popup. Inside the
        # panels the suggestions looked and read differently from the editor's, and a popup
        # with no direction of its own scrambled the Arabic names in a path.
        from .popup import CompletionPopup
        self.host = _PathHost(self)
        self.popup = CompletionPopup(edit)   # parent must be the widget; the popup asks .editor
        self.popup.editor = self.host
        self.popup.hide()
        self._items = []
        edit.textEdited.connect(self._update)
        edit.installEventFilter(self)
        edit.setProperty("_zc_pathcomp", True)
        self._update(edit.text())

    def _update(self, text):
        self._items = list_entries(text, self.dirs_only)
        self.popup.set_suggestions([_PathSug(e) for e in self._items])
        if self._items and self.edit.isVisible():
            # the dropdown follows the field's direction, so an Arabic name in a path is
            # not reversed inside the suggestion
            self.popup.setLayoutDirection(self.edit.layoutDirection())
            self.popup.show_at(self.edit.mapToGlobal(QPoint(0, self.edit.height() + 2)))
        else:
            self.popup.hide_popup()

    def _take(self, text):
        self.edit.setText(text)
        self.edit.setCursorPosition(len(text))
        if text.endswith("/"):
            QTimer.singleShot(0, self._deeper)
        else:
            self.popup.hide_popup()

    def _activated(self, text):
        self.edit.setText(text)
        self.edit.setCursorPosition(len(text))
        if text.endswith("/"):          # folders keep completing deeper
            QTimer.singleShot(0, self._deeper)

    def _deeper(self):
        self._update(self.edit.text())

    def eventFilter(self, obj, ev):
        if obj is self.edit and ev.type() == QEvent.FocusOut:
            self.popup.hide_popup()
            return False
        if obj is self.edit and ev.type() == QEvent.KeyPress and self.popup.isVisible():
            k = ev.key()
            if k in (Qt.Key_Escape,):
                self.popup.hide_popup()
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self.popup.accept_current()
                return True
            if k == Qt.Key_Down:
                self.popup.move_selection(+1)
                return True
            if k == Qt.Key_Up:
                self.popup.move_selection(-1)
                return True
        if obj is self.edit and ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Tab \
                and not (ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier)):
            items = list_entries(self.edit.text(), self.dirs_only)
            if items:
                cp = common_prefix(items) if len(items) > 1 else items[0]
                cur = self.edit.text()
                if len(cp) > len(cur):
                    self.edit.setText(cp)
                    self.edit.setCursorPosition(len(cp))
                    if cp.endswith("/"):
                        QTimer.singleShot(0, self._deeper)
                    elif len(items) > 1:
                        self._update(cp)
                elif len(items) > 1:
                    self._update(cur)
                return True
        return False


def attach(edit, dirs_only=False):
    if edit.property("_zc_pathcomp"):
        return None
    return PathCompleter(edit, dirs_only)


def looks_like_path_field(edit):
    if edit.echoMode() != QLineEdit.Normal or edit.isReadOnly():
        return False
    t = edit.text().strip()
    if t[:1] in ("/", "~") or t.startswith("./") or t.startswith("../"):
        return True
    ph = (edit.placeholderText() or "") + " " + (edit.accessibleName() or "") + " " + (edit.toolTip() or "")
    if not PATH_HINT_RE.search(ph):
        return False
    return not _SKIP_RE.search(ph.replace("file", "").replace("folder", "")) or bool(
        re.search(r"(folder|file|path|dir|مجلد|مجلد|ملف|مسار)", ph, re.I))


class _AutoAttach(QObject):
    """App-wide: the first time a path-like QLineEdit gets focus, give it path completion."""
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.FocusIn and isinstance(obj, QLineEdit) and not obj.property("_zc_pathcomp"):
            try:
                if looks_like_path_field(obj):
                    ph = (obj.placeholderText() or "").lower()
                    attach(obj, dirs_only=bool(re.search(r"(folder|director|\bdir\b|مجلد|مجلد)", ph)) and "file" not in ph)
            except Exception:
                pass
        return False


_auto = None


def install_auto(app=None):
    global _auto
    app = app or QApplication.instance()
    if app is not None and _auto is None:
        _auto = _AutoAttach(app)
        app.installEventFilter(_auto)
