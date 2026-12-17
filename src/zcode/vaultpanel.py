"""The local vault page: master password, then the entries.

Everything here is local. The password is never stored, the file holds only
ciphertext, and the vault locks itself after a few idle minutes.
"""

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QDialog, QDialogButtonBox,
                             QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                             QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from .i18n import T, items_ar, plural_pair, set_textT
from .vaultstore import VaultStore, have_crypto
from . import confirm

def _count_pair(n):
    """'1 entry' / '2 entries', and the Arabic that goes with the number."""
    en = "%d %s" % (n, "entry" if n == 1 else "entries")
    ar = "عنصر واحد" if n == 1 else items_ar(n)  # arabic-lead-ok: composed as "مفتوحة، 3 عناصر"
    return en, ar


IDLE_MINUTES = 5
IDLE_MS = IDLE_MINUTES * 60 * 1000


class EntryDialog(QDialog):
    """Name, value and note for one secret."""

    def __init__(self, parent=None, entry=None):
        super().__init__(parent)
        entry = entry or {}
        self.setWindowTitle(T("Vault entry | عنصر في الخزنة"))
        form = QFormLayout(self)
        self.name = QLineEdit(entry.get("name", ""))
        self.name.setPlaceholderText("e.g. github token | مثال: توكن github")
        self.value = QLineEdit(entry.get("value", ""))
        self.value.setEchoMode(QLineEdit.Password)
        self.value.setPlaceholderText("the secret itself | السر نفسه")
        self.note = QLineEdit(entry.get("note", ""))
        self.note.setPlaceholderText("optional note | ملاحظة اختيارية")
        form.addRow("Name | الاسم", self.name)
        form.addRow("Value | القيمة", self.value)
        form.addRow("Note | ملاحظة", self.note)
        self.err = QLabel("")
        form.addRow(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _ok(self):
        if not self.name.text().strip():
            set_textT(self.err, "the entry needs a name | العنصر يحتاج اسمًا")
            return
        if not self.value.text():
            set_textT(self.err, "the entry needs a value | العنصر يحتاج قيمة")
            return
        self.accept()

    def result_entry(self):
        return {"name": self.name.text().strip(),
                "value": self.value.text(),
                "note": self.note.text().strip()}


class VaultPage(QWidget):
    """One encrypted file, one master password, entries that survive a restart."""

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.store = store or VaultStore()
        self._revealed = set()
        lay = QVBoxLayout(self)

        self.status = QLabel("")
        self.status.setObjectName("hint")
        lay.addWidget(self.status)

        # first run: choose the master password
        self.setup_box = QWidget()
        sb = QVBoxLayout(self.setup_box)
        hint = QLabel(
            "Set a master password. It is never stored: only an encrypted "
            "fingerprint of it is kept. | "
            "عيّن كلمة سر رئيسية. لا تُحفظ أبدًا، ويُحفظ فقط بصمة مشفّرة منها.")
        hint.setWordWrap(True)
        hint.setMinimumWidth(280)
        hint.setMaximumWidth(620)
        sb.addWidget(hint)
        self.new1 = QLineEdit()
        self.new1.setEchoMode(QLineEdit.Password)
        self.new1.setPlaceholderText(
            "master password, at least 8 characters | كلمة السر الرئيسية، 8 أحرف على الأقل")
        self.new2 = QLineEdit()
        self.new2.setEchoMode(QLineEdit.Password)
        self.new2.setPlaceholderText("repeat it | أعد كتابتها")
        sb.addWidget(self.new1)
        sb.addWidget(self.new2)
        mk = QPushButton("Create vault | إنشاء الخزنة")
        mk.setObjectName("accent")
        mk.clicked.connect(self.create_vault)
        sb.addWidget(mk)
        sb.addStretch(1)
        lay.addWidget(self.setup_box)

        # locked: ask for the password
        self.unlock_box = QWidget()
        ub = QHBoxLayout(self.unlock_box)
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        self.pw.setPlaceholderText(T("master password | كلمة السر الرئيسية"))
        self.pw.returnPressed.connect(self.unlock)
        ub.addWidget(self.pw, 1)
        self.unlock_btn = QPushButton(T("Unlock | فتح"))
        self.unlock_btn.setObjectName("accent")
        self.unlock_btn.clicked.connect(self.unlock)
        ub.addWidget(self.unlock_btn)
        lay.addWidget(self.unlock_box)

        # unlocked: the entries
        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Name | الاسم", "Note | ملاحظة", "Value | القيمة"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        # row 401: the column used to size itself from the MASKED text ('••••••••' = 8 dots,
        # 94 px), so the first Reveal put a 102 px value into a 93 px cell with no scrollbar to
        # reach it. The width now comes from the longest REAL value (refresh() sets it), the
        # header stays interactive so a person can drag it, and a horizontal scrollbar is the
        # net for a value longer than the cap.
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
        self.table.horizontalHeader().setMaximumSectionSize(360)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        row = QHBoxLayout()
        for label, fn in (("Add | إضافة", self.add_entry),
                          ("Edit | تعديل", self.edit_entry),
                          ("Delete | حذف", self.delete_entry),
                          ("Reveal | إظهار", self.reveal_entry),
                          ("Copy | نسخ", self.copy_entry),
                          ("Lock | قفل", self.lock)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        # the actions sit above the list so they never fall below the panel
        # when the dock is short or the Arabic text makes the rows taller
        bl.addLayout(row)
        bl.addWidget(self.table, 1)
        # Row 402: a long value (a 952 px private key, a 3000-character RSA key) cannot be read
        # inside a 360 px column, and the horizontal scrollbar moves the table, not the cell.
        # The parent's decision (15 Dec 15:50) was a detail panel under the table: select a row,
        # Reveal, and the whole value is there wrapped in a mono font with Copy beside it.
        self.detail_head = QLabel(T("Value | القيمة"))
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        _mono = QFont("monospace")
        _mono.setStyleHint(QFont.Monospace)
        self.detail.setFont(_mono)
        self.detail.setMinimumHeight(84)
        self.detail.setObjectName("vaultDetail")
        drow = QHBoxLayout()
        drow.addWidget(self.detail_head)
        drow.addStretch(1)
        self.detail_copy = QPushButton(T("Copy | نسخ"))
        self.detail_copy.clicked.connect(self.copy_entry)
        drow.addWidget(self.detail_copy)
        bl.addLayout(drow)
        bl.addWidget(self.detail, 1)
        self.table.itemSelectionChanged.connect(self._show_detail)
        lay.addWidget(self.body, 1)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._idle_lock)
        self._refresh()

    # -- state ---------------------------------------------------------
    def _refresh(self):
        exists = self.store.exists()
        locked = self.store.locked()
        self.setup_box.setVisible(not exists)
        self.unlock_box.setVisible(exists and locked)
        self.body.setVisible(exists and not locked)
        # the selection has to survive the rebuild: Reveal calls _refresh, and a lost
        # selection left the detail panel empty right after the value was revealed
        try:
            _keep = self._selected()
        except Exception:
            _keep = None
        self.table.setRowCount(0)
        if exists and not locked:
            for e in self.store.entries:
                i = self.table.rowCount()
                self.table.insertRow(i)
                name_cell = QTableWidgetItem(e.get("name", ""))
                name_cell.setToolTip(e.get("name", ""))
                note_cell = QTableWidgetItem(e.get("note", ""))
                note_cell.setToolTip(e.get("note", ""))
                self.table.setItem(i, 0, name_cell)
                self.table.setItem(i, 1, note_cell)
                shown = (e.get("value", "") if e.get("name") in self._revealed
                         else "\u2022" * 8)
                cell = QTableWidgetItem(shown)
                cell.setToolTip(e.get("value", "") if e.get("name") in self._revealed else "")
                self.table.setItem(i, 2, cell)
            # row 401: the Value column is as wide as the longest REAL value, never the mask
            _fm = self.table.fontMetrics()
            _longest = 0
            for _e in self.store.entries:
                _longest = max(_longest, _fm.horizontalAdvance(str(_e.get("value", ""))))
            if _longest:
                self.table.setColumnWidth(2, min(360, _longest + 24))
            if _keep:
                for _r in range(self.table.rowCount()):
                    _it = self.table.item(_r, 0)
                    if _it is not None and _it.text() == _keep:
                        self.table.selectRow(_r)
                        break
            self._show_detail()
            en, ar = _count_pair(len(self.store.entries))
            set_textT(self.status, "unlocked, %s | مفتوحة، %s" % (en, ar))
            self._touch()
        elif not exists:
            set_textT(self.status,
                      "no vault yet, set a master password | لا خزنة بعد، عيّن كلمة سر رئيسية")
        else:
            set_textT(self.status,
                      "locked, unlock with the master password | مقفلة، افتحها بكلمة السر")

    def _touch(self):
        if self.store.locked():
            self.timer.stop()
        else:
            self.timer.start(IDLE_MS)

    def _idle_lock(self):
        if not self.store.locked():
            self.lock(idle=True)

    def mousePressEvent(self, ev):
        self._touch()
        super().mousePressEvent(ev)

    def keyPressEvent(self, ev):
        self._touch()
        super().keyPressEvent(ev)

    # -- opening -------------------------------------------------------
    def create_vault(self):
        a, b = self.new1.text(), self.new2.text()
        if a != b:
            set_textT(self.status,
                      "the two passwords do not match | كلمتا السر غير متطابقتين")
            return
        if len(a) < 8:
            set_textT(self.status,
                      "the master password needs at least 8 characters | كلمة السر تحتاج 8 أحرف على الأقل")
            return
        if not have_crypto():
            set_textT(self.status,
                      "the cryptography module is missing, install python3-cryptography | وحدة cryptography غير مثبتة، ثبّت python3-cryptography")
            return
        if not self.store.create(a):
            why = self.store.last_error
            set_textT(self.status, "could not create the vault: %s | تعذّر إنشاء الخزنة: %s" % (why, why))
            return
        self.new1.clear()
        self.new2.clear()
        self._refresh()

    def unlock(self):
        if not have_crypto():
            set_textT(self.status,
                      "the cryptography module is missing, install python3-cryptography | وحدة cryptography غير مثبتة، ثبّت python3-cryptography")
            return
        pw = self.pw.text()
        if not pw:
            set_textT(self.status, "type the master password | اكتب كلمة السر")
            return
        if self.store.unlock(pw):
            self.pw.clear()
            self._refresh()
        else:
            why = self.store.last_error
            if why == "wrong password":
                set_textT(self.status,
                          "wrong password, the vault stays locked | كلمة السر غلط، الخزنة تظل مقفلة")
            else:
                set_textT(self.status,
                          "could not open the vault: %s | تعذّر فتح الخزنة: %s" % (why, why))
            self.pw.selectAll()

    def lock(self, idle=False):
        self.store.lock()
        self._revealed.clear()
        self._refresh()
        if idle:
            en_m, ar_m = plural_pair(IDLE_MINUTES, "minute")
            set_textT(self.status,
                      "locked after %s without use | قُفلت بعد %s بدون استخدام"
                      % (en_m, ar_m))

    # -- entries -------------------------------------------------------
    def _selected(self):
        r = self.table.currentRow()
        if r < 0:
            set_textT(self.status, "pick an entry first | اختر عنصرًا أولًا")
            return None
        it = self.table.item(r, 0)
        return it.text() if it else None

    def add_entry(self):
        if self.store.locked():
            return
        self._touch()
        d = EntryDialog(self)
        if d.exec_() != QDialog.Accepted:
            return
        e = d.result_entry()
        if self.store.add(e["name"], e["value"], e["note"]):
            self._refresh()
            en, ar = _count_pair(len(self.store.entries))
            set_textT(self.status, "saved '%s', %s | حُفظ '%s'، %s"
                      % (e["name"], en, e["name"], ar))
        else:
            why = self.store.last_error
            set_textT(self.status, "could not save: %s | تعذّر الحفظ: %s" % (why, why))

    def edit_entry(self):
        name = self._selected()
        if not name:
            return
        self._touch()
        cur = self.store.get(name)
        if cur is None:
            return
        d = EntryDialog(self, cur)
        if d.exec_() != QDialog.Accepted:
            return
        e = d.result_entry()
        if self.store.update(name, e["name"], e["value"], e["note"]):
            self._revealed.discard(name)
            self._refresh()
            set_textT(self.status, "updated '%s' | حُدّث '%s'" % (e["name"], e["name"]))
        else:
            why = self.store.last_error
            set_textT(self.status, "could not save: %s | تعذّر الحفظ: %s" % (why, why))

    def delete_entry(self):
        name = self._selected()
        if not name:
            return
        self._touch()
        r = confirm.ask(
            self, "Z Code",
            T("Delete '%s' from the vault? | أحذف '%s' من الخزنة؟" % (name, name)))
        if not r:
            return
        if self.store.remove(name):
            self._revealed.discard(name)
            self._refresh()
            set_textT(self.status, "deleted '%s' | حُذف '%s'" % (name, name))
        else:
            why = self.store.last_error
            set_textT(self.status, "could not delete: %s | تعذّر الحذف: %s" % (why, why))

    def _show_detail(self):
        """Row 402: the whole value of the selected entry, once it has been revealed."""
        try:
            name = self._selected()
        except Exception:
            name = None
        if not name:
            self.detail.setPlainText("")
            return
        if name not in self._revealed:
            self.detail.setPlainText(T("press Reveal to read the whole value | اضغط إظهار لقراءة القيمة كاملة"))
            return
        cur = self.store.get(name) or {}
        self.detail.setPlainText(str(cur.get("value", "")))

    def reveal_entry(self):
        name = self._selected()
        if not name:
            return
        self._touch()
        if name in self._revealed:
            self._revealed.discard(name)
        else:
            self._revealed.add(name)
        self._refresh()

    def copy_entry(self):
        name = self._selected()
        if not name:
            return
        self._touch()
        cur = self.store.get(name) or {}
        QApplication.clipboard().setText(cur.get("value", ""))
        set_textT(self.status,
                  "copied the value of '%s' to the clipboard | نُسخت قيمة '%s' إلى الحافظة"
                  % (name, name))
