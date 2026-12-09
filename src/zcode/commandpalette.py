"""The command palette: everything the notes panel can do, behind one box.

The list is built from the panel's own actions each time it opens, so a command
that is not on the panel cannot be found here, and the words are the words the
panel shows in the language the app is in right now.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QVBoxLayout)

from .i18n import T


def rank(query, text):
    """How well `text` answers `query`, or None when it does not.

    A substring match ranks by where it starts; a match whose letters appear in
    order (Ctrl+E for "cte") ranks behind it, so typing the first letters of the
    words still finds the command. 0 when the query is empty: everything matches.
    """
    q = (query or "").strip().lower()
    if not q:
        return 0
    t = (text or "").lower()
    pos = t.find(q)
    if pos >= 0:
        return pos
    i = 0
    for ch in t:
        if i < len(q) and ch == q[i]:
            i += 1
    return 1000 + (len(t) - len(q)) if i == len(q) else None


class CommandPalette(QDialog):
    """Type a few letters, arrow to the command, Enter to run it.

    `commands` is a list of (label, keys, callable). The dialog does not run the
    callable itself: it remembers the one that was picked and closes, so the panel
    runs it after the box is gone and no action fires underneath an open modal.
    """

    def __init__(self, commands, parent=None):
        QDialog.__init__(self, parent)
        self.setObjectName("command_palette")
        self.setWindowTitle(T("Commands | الأوامر"))
        self.commands = list(commands)
        self.chosen = None
        lay = QVBoxLayout(self)
        self.box = QLineEdit()
        self.box.setObjectName("command_query")
        self.box.setPlaceholderText(T("type a command | اكتب أمر"))
        self.box.textChanged.connect(self.refill)
        lay.addWidget(self.box)
        self.list = QListWidget()
        self.list.setObjectName("command_list")
        self.list.itemActivated.connect(lambda _it: self.run_picked())
        lay.addWidget(self.list, 1)
        self.hint = QLabel(T("Enter runs it, Esc closes | Enter يشغّله، Esc يقفل"))
        self.hint.setObjectName("hint")
        lay.addWidget(self.hint)
        self.box.returnPressed.connect(self.run_picked)
        self.box.installEventFilter(self)
        self.refill("")
        self.box.setFocus(Qt.OtherFocusReason)
        # a dialog is its own window: it takes the sheet in force or it opens in the
        # platform's default light look in the middle of a dark app
        try:
            from .theme import restyle_window
            restyle_window(self)
        except Exception:
            pass

    # -- the list ------------------------------------------------------
    def refill(self, query=None):
        """Show the commands that answer what has been typed, best first."""
        if query is None:
            query = self.box.text()
        rows = []
        for label, keys, fn in self.commands:
            r = rank(query, label)
            if r is None and keys:
                r = rank(query, keys)
            if r is not None:
                rows.append((r, label, keys, fn))
        rows.sort(key=lambda row: (row[0], row[1].lower()))
        self.list.clear()
        for _r, label, keys, fn in rows:
            it = QListWidgetItem("%s%s" % (label, ("    " + keys) if keys else ""))
            it.setData(Qt.UserRole, label)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.box.setFocus(Qt.OtherFocusReason)
        return self.list.count()

    def picked(self):
        """The command under the cursor, or None when the list is empty."""
        it = self.list.currentItem()
        if it is None:
            return None
        label = it.data(Qt.UserRole)
        for row in self.commands:
            if row[0] == label:
                return row
        return None

    def run_picked(self):
        """Remember the picked command and close; the panel runs it."""
        row = self.picked()
        if row is None:
            return None
        self.chosen = row
        self.accept()
        return row

    # -- keys ----------------------------------------------------------
    def eventFilter(self, obj, event):
        """Up and Down move in the list while the cursor stays in the box."""
        if obj is self.box and event.type() == event.KeyPress:
            key = event.key()
            n = self.list.count()
            if key in (Qt.Key_Down, Qt.Key_Up) and n:
                row = self.list.currentRow()
                step = 1 if key == Qt.Key_Down else -1
                self.list.setCurrentRow(max(0, min(n - 1, row + step)))
                return True
        return QDialog.eventFilter(self, obj, event)
