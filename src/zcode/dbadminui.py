"""Server admin dialogs (3.88.0): sessions, users/roles/grants,
backup/restore and routine editing. Qt only; every action goes through
dbstudio against the live connection and is unit-tested there.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
                             QMessageBox, QAbstractItemView, QInputDialog, QFileDialog,
                             QPlainTextEdit, QListWidget, QSplitter, QWidget, QComboBox)
from PyQt5.QtCore import Qt

from . import dbstudio, confirm
from .i18n import items_ar, pick, set_textT
from .i18n import current_lang as _cur_lang
from .i18n import T


# The column names come from the server (SHOW FULL PROCESSLIST, DESCRIBE, ...), so they arrive
# in English. The ones that are interface words get an Arabic half; anything not listed is a
# real column name and stays as it is.
_COL_AR = {
    "Id": "المعرّف", "User": "المستخدم", "Host": "المضيف", "db": "القاعدة",
    "Command": "الأمر", "Time": "الوقت", "State": "الحالة", "Info": "الاستعلام",
    "priv": "الصلاحية", "File": "الملف", "Position": "الموضع", "Type": "النوع",
    "Name": "الاسم", "Engine": "المحرك", "Rows": "الصفوف", "Size": "الحجم",
    "Comment": "التعليق", "Collation": "الترتيب", "Null": "فارغ", "Key": "المفتاح",
    "Default": "الافتراضي", "Extra": "إضافي", "Database": "القاعدة", "Table": "الجدول",
    "Status": "الحالة", "Duration": "المدة", "Query": "الاستعلام", "Progress": "التقدّم",
    # the mysql.user privilege columns: a display name in the interface, and the real column
    # name stays in the header's tooltip so nothing is hidden from whoever needs it
    "priv": "الصلاحيات", "Update_priv": "تعديل", "Insert_priv": "إدخال",
    "Select_priv": "اختيار", "Delete_priv": "حذف", "Create_priv": "إنشاء",
    "Drop_priv": "إسقاط", "Grant_priv": "منح", "Index_priv": "فهرسة",
    "Alter_priv": "تعديل البنية", "Create_view_priv": "إنشاء عرض",
    "Show_view_priv": "عرض التعريفات", "Trigger_priv": "مشغّل",
    "Execute_priv": "تنفيذ", "Super_priv": "إشراف", "File_priv": "ملفات",
    "Process_priv": "العمليات", "Reload_priv": "إعادة تحميل", "Shutdown_priv": "إيقاف الخادم",
}


def _fill(table, cols, rows):
    table.setRowCount(0)
    table.setColumnCount(len(cols))
    labels = []
    for c in cols:
        name = str(c)
        ar = _COL_AR.get(name)
        labels.append("%s | %s" % (name, ar) if ar else name)
    table.setHorizontalHeaderLabels(labels)
    for j, c in enumerate(cols):
        item = table.horizontalHeaderItem(j)
        if item is not None:
            item.setToolTip(str(c))     # the server's own name, never lost
    for r in rows:
        i = table.rowCount()
        table.insertRow(i)
        for j, v in enumerate(r):
            table.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
    # a header that is cut in half ("and" for "Command") is not a header: fit the columns
    from PyQt5.QtWidgets import QHeaderView
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)


def _title(dlg, pair):
    """Window title from an 'EN | AR' pair: shown in the active language now, and the pair is
    kept on the dialog so apply_language can re-pick it when the language changes."""
    dlg._i18n_title = pair
    dlg.setWindowTitle(pick(pair, _cur_lang()))


def _load_note(dlg, msg=None, table=None):
    """Show a failed server read where the rows would be, and keep it on screen.

    Every dialog here reads from a live server. When that read throws, an empty
    grid on its own reads as "the server has no rows", so the failure has to stay
    visible instead of flashing a modal and leaving a blank table behind. One
    helper for all of them, so a new admin dialog inherits the behaviour.
    """
    note = getattr(dlg, "_load_note_widget", None)
    if note is None:
        note = QLabel(dlg)
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignCenter)
        note.setStyleSheet("padding: 18px;")
        note.setVisible(False)
        dlg._load_note_widget = note
        dlg.layout().insertWidget(0, note, 1)
    if msg is None:
        note.setVisible(False)
        if table is not None:
            table.setVisible(True)
        return note
    note.setText(T(msg))
    note.setVisible(True)
    if table is not None:
        table.setVisible(False)
    return note


def export_grid_csv(dlg, table, path=None):
    """Write a grid exactly as it reads on screen (row 183).

    The admin dialogs had no export of their own: dbclient.export covers the query-result
    tabs only. What goes into the file is the cell text, so a dash that means "NULL" stays a
    dash -- the export says what the screen says, it does not invent empty cells.
    """
    import csv as _csv
    if path is None:
        path, _f = QFileDialog.getSaveFileName(dlg, T("صدّر CSV | export CSV"),
                                               "admin.csv", "CSV (*.csv)")
        if not path:
            return 0
    cols = [table.horizontalHeaderItem(j).text() if table.horizontalHeaderItem(j) else ""
            for j in range(table.columnCount())]
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = _csv.writer(fh)
        w.writerow(cols)
        for i in range(table.rowCount()):
            row = []
            for j in range(table.columnCount()):
                it = table.item(i, j)
                row.append("" if it is None else it.text())
            w.writerow(row)
            n += 1
    return n


def add_export_buttons(dlg):
    """Give every grid in an admin dialog its own export button.

    Called from one place (dbclient._admin_dlg) so a dialog written later inherits it instead
    of shipping without an export again.
    """
    tables = dlg.findChildren(QTableWidget)
    if not tables:
        return []
    lay = dlg.layout()
    if lay is None:
        return []
    bar = QHBoxLayout()
    made = []
    # row 371: a dialog can hold more than one grid (users & roles has the users and the grants),
    # and every button said "export this table" - two identical buttons exporting two different
    # tables, so neither said which. Each button now names the grid it writes, from the grid's own
    # accessible name, and falls back to its position only when the dialog gave it none.
    for idx, t in enumerate(tables):
        name = str(t.accessibleName() or "").strip()
        if name:
            label = T("صدّر %s CSV | export %s as CSV" % (name, name))
        elif len(tables) > 1:
            label = T("صدّر الجدول %d CSV | export table %d as CSV" % (idx + 1, idx + 1))
        else:
            label = T("صدّر هذا الجدول CSV | export this table as CSV")
        b = QPushButton(label, dlg)
        b.setObjectName("admin_export_%d" % idx)
        b.setProperty("exports_table", idx)
        b.clicked.connect(lambda _=False, tb=t: _export_and_say(dlg, tb))
        bar.addWidget(b)
        made.append(b)
    bar.addStretch(1)
    lay.addLayout(bar)
    dlg._export_buttons = made
    return made


def _export_and_say(dlg, table):
    n = export_grid_csv(dlg, table)
    if n:
        # the app's own dialog, not the stock box: QMessageBox draws English buttons
        # under Arabic text (row 254's rule, and the audit that checks it)
        confirm.notice(dlg, T("تم | done"),
                       T("اتصدّر %s | %d rows exported" % (rows_ar(n), n)))


class SessionsDialog(QDialog):
    """Live sessions / process list with a kill button."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        # row 390: a parentless dialog gets no sheet (the theme is applied per window), so it
        # painted nothing and the page behind read straight through its rows. _skin gives it the
        # same fill the compare dialog has - that one was the control case that proved it works.
        from .confirm import _skin
        _skin(self)
        self.backend = backend
        self._i18n_title = "sessions - %s | الجلسات - %s" % (backend.kind, backend.kind)
        self.setWindowTitle(pick(self._i18n_title, _cur_lang()))
        self.resize(860, 480)
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        ref = QPushButton("تحديث | refresh")
        ref.clicked.connect(self.reload)
        kill = QPushButton("إنهاء الجلسة المحددة | kill selected")
        kill.setObjectName("danger")
        kill.clicked.connect(self._kill)
        row.addWidget(ref)
        row.addWidget(kill)
        row.addStretch(1)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_sessions(self.backend)
        except Exception as e:
            _load_note(self, str(e), self.table)
            return
        _load_note(self, None, self.table)
        _fill(self.table, cols, rows)
        # 3.92.6: the worker-type column was elided to "background ..." at the default
        # width, so size the columns to their content and cap only the long ones.
        self.table.resizeColumnsToContents()
        for c in range(self.table.columnCount()):
            if self.table.columnWidth(c) > 240:
                self.table.setColumnWidth(c, 240)
        di = cols.index("duration_s") if "duration_s" in cols else -1
        if di >= 0:
            # no query_start on the server means "no duration measured", not zero seconds
            for r in range(self.table.rowCount()):
                cell = self.table.item(r, di)
                if cell is not None and cell.text() == "":
                    cell.setText("\u2014")
        bi = cols.index("backend_type") if "backend_type" in cols else -1
        if bi >= 0:
            for r in range(self.table.rowCount()):
                cell = self.table.item(r, bi)
                if cell is not None:
                    cell.setToolTip(cell.text())

    def _kill(self):
        r = self.table.currentRow()
        if r < 0:
            return
        sid = self.table.item(r, 0).text()
        if not confirm.ask(self, "Kill | إنهاء",
                                "إنهاء الجلسة %s؟ | kill session %s?" % (sid, sid)):
            return
        try:
            dbstudio.kill_session(self.backend, sid)
        except Exception as e:
            confirm.notice(self, "Kill | إنهاء", "%s" % e)
            return
        self.reload()


class UsersDialog(QDialog):
    """Users / roles list + grants, with create / grant / revoke / password / drop."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "users & roles - %s | المستخدمون والأدوار - %s" % (backend.kind, backend.kind))
        self.resize(900, 500)
        lay = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        self.table = QTableWidget(0, 0)
        self.table.setAccessibleName(T("المستخدمون | users"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.itemSelectionChanged.connect(self._grants)
        split.addWidget(self.table)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(4, 0, 0, 0)
        rl.addWidget(QLabel("الصلاحيات | grants:"))
        self.grants = QTableWidget(0, 0)
        self.grants.setAccessibleName(T("الصلاحيات | grants"))
        self.grants.setEditTriggers(QAbstractItemView.NoEditTriggers)
        rl.addWidget(self.grants, 1)
        split.addWidget(right)
        split.setSizes([480, 420])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        for label, fn in (("تحديث | refresh", self.reload),
                          ("+ مستخدم | new user", self._create),
                          ("امنح | grant", self._grant),
                          ("اسحب صلاحية | revoke", self._revoke),
                          ("غيّر كلمة المرور | set password", self._passwd),
                          ("حذف | drop", self._drop)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_users(self.backend)
        except Exception as e:
            _load_note(self, str(e), self.table)
            return
        _load_note(self, None, self.table)
        self._ucols = cols
        _fill(self.table, cols, rows)

    def _sel_user(self):
        r = self.table.currentRow()
        if r < 0:
            return None
        name = self.table.item(r, 0).text()
        if self.backend.kind == "MySQL" and self.table.columnCount() > 1:
            host = self.table.item(r, 1).text()
            return "%s@%s" % (name, host)
        return name

    def _grants(self):
        u = self._sel_user()
        if not u:
            return
        try:
            cols, rows = dbstudio.user_grants(self.backend, u)
            _fill(self.grants, cols, rows)
        except Exception as e:
            _fill(self.grants, ["error"], [(str(e),)])

    def _create(self):
        d = QDialog(self)
        d.setWindowTitle(T("مستخدم جديد | new user"))
        f = QFormLayout(d)
        name = QLineEdit()
        host = QLineEdit("%")
        pw = QLineEdit()
        pw.setEchoMode(QLineEdit.Password)
        roles = QLineEdit()
        f.addRow("الاسم | name", name)
        if self.backend.kind == "MySQL":
            f.addRow("host", host)
        f.addRow("كلمة المرور | password", pw)
        if self.backend.kind == "MongoDB":
            roles.setPlaceholderText("read, readWrite, dbAdmin ...")
            f.addRow("الأدوار | roles (CSV)", roles)
        btns = QHBoxLayout()
        ok = QPushButton("إنشاء | create")
        ok.setObjectName("accent")
        ok.clicked.connect(d.accept)
        btns.addStretch(1)
        btns.addWidget(ok)
        f.addRow(btns)
        if not d.exec_() or not name.text().strip():
            return
        try:
            dbstudio.create_user(self.backend, name.text().strip(), pw.text(),
                                 host=host.text().strip() or None,
                                 roles=[r.strip() for r in roles.text().split(",") if r.strip()] or None)
        except Exception as e:
            confirm.notice(self, "Create user | إنشاء مستخدم", "%s" % e)
            return
        self.reload()

    def _grant_revoke(self, grant=True):
        u = self._sel_user()
        if not u:
            return
        d = QDialog(self)
        d.setWindowTitle(T("امنح | grant") if grant else T("سحب | revoke"))
        f = QFormLayout(d)
        privs = QLineEdit("SELECT")
        db = QLineEdit("*")
        table = QLineEdit("*")
        if self.backend.kind == "MongoDB":
            privs.setText("read")
            privs.setPlaceholderText("read, readWrite, dbAdmin ...")
            f.addRow("الأدوار | roles (CSV)", privs)
        elif self.backend.kind == "Redis":
            privs.setText("~* +@read")
            privs.setPlaceholderText("~pattern +@category ...")
            f.addRow("قواعد ACL | ACL rules", privs)
        else:
            f.addRow("الصلاحيات | privileges (CSV)", privs)
            f.addRow("قاعدة | database", db)
            f.addRow("جدول | table", table)
        btns = QHBoxLayout()
        ok = QPushButton("تطبيق | apply")
        ok.setObjectName("accent")
        ok.clicked.connect(d.accept)
        btns.addStretch(1)
        btns.addWidget(ok)
        f.addRow(btns)
        if not d.exec_() or not privs.text().strip():
            return
        try:
            fn = dbstudio.grant_privs if grant else dbstudio.revoke_privs
            fn(self.backend, u, privs.text().strip(), db.text().strip() or "*", table.text().strip() or "*")
        except Exception as e:
            confirm.notice(self, "Grant/Revoke", "%s" % e)
            return
        self._grants()

    def _grant(self):
        self._grant_revoke(True)

    def _revoke(self):
        self._grant_revoke(False)

    def _passwd(self):
        u = self._sel_user()
        if not u:
            return
        pw, ok = QInputDialog.getText(self, "كلمة المرور جديد | new password",
                                      T("كلمة المرور %s الجديد | new password for %s:" % (u, u)),
                                      QLineEdit.Password)
        if not ok or not pw:
            return
        try:
            dbstudio.set_password(self.backend, u, pw)
        except Exception as e:
            confirm.notice(self, "Password | كلمة المرور", "%s" % e)
            return
        confirm.notice(self, "Password | كلمة المرور", "✓ تم التغيير | changed")

    def _drop(self):
        u = self._sel_user()
        if not u:
            return
        if not confirm.ask(self, "Drop | حذف",
                                "حذف المستخدم %s؟ | drop user %s?" % (u, u)):
            return
        try:
            dbstudio.drop_user(self.backend, u)
        except Exception as e:
            confirm.notice(self, "Drop | حذف", "%s" % e)
            return
        self.reload()


class BackupDialog(QDialog):
    """Logical backup of the whole database (or chosen tables) to one file."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "backup - %s | نسخ احتياطي - %s" % (backend.kind, backend.kind))
        self.resize(560, 440)
        lay = QVBoxLayout(self)
        kind = backend.kind
        self.is_sql = kind in ("SQLite", "MySQL", "PostgreSQL", "SQL Server")
        lay.addWidget(QLabel("نسخة منطقية (schema + بيانات) في ملف واحد | logical backup (schema + data) to one file"))
        self.tables = QListWidget()
        self.tables.setSelectionMode(QAbstractItemView.MultiSelection)
        if self.is_sql:
            try:
                for t in backend.list_tables():
                    self.tables.addItem(t)
            except Exception as e:
                # a backup dialog that lists no tables looks like an empty database
                _load_note(self, str(e), self.tables)
            lay.addWidget(QLabel("اختر جداول (بلا اختيار = الكل) | pick tables (none = all):"))
            lay.addWidget(self.tables, 1)
        form = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("ملف الناتج | output file (.sql / .jsonl)")
        browse = QPushButton("…")
        browse.clicked.connect(self._browse)
        form.addWidget(self.path, 1)
        form.addWidget(browse)
        lay.addLayout(form)
        row = QHBoxLayout()
        go = QPushButton("بدء النسخ | run backup")
        go.setObjectName("accent")
        go.clicked.connect(self._run)
        row.addStretch(1)
        row.addWidget(go)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _browse(self):
        ext = ".sql" if self.is_sql else ".jsonl"
        p, _ = QFileDialog.getSaveFileName(self, "Backup | نسخ احتياطي",
                                           "backup%s" % ext, "Backup (*%s)" % ext)
        if p:
            self.path.setText(p)

    def _run(self):
        p = self.path.text().strip()
        if not p:
            return
        tables = [i.text() for i in self.tables.selectedItems()] or None
        try:
            objs, rows = dbstudio.backup_database(
                self.backend, p, tables=tables,
                progress=lambda t: self.status.setText("… %s" % t))
        except Exception as e:
            confirm.notice(self, "Backup | نسخ احتياطي", "%s" % e)
            return
        self.status.setText(T("✓ تم نسخ %s، %s | backed up %d objects, %d rows/keys → %s"
                            % (items_ar(objs), rows_ar(rows), objs, rows, p)))
        from .savefeedback import saved
        saved(self, p, note=T("%d objects, %d rows/keys | العناصر: %d، الصفوف/المفاتيح: %d" % (objs, rows, objs, rows)))


class RestoreDialog(QDialog):
    """Restore a file written by BackupDialog."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "restore - %s | استعادة - %s" % (backend.kind, backend.kind))
        self.resize(560, 220)
        lay = QVBoxLayout(self)
        warn = QLabel()
        # one "EN | AR" pair, not two lines: pick() splits on the pipe, so a two-line label
        # stayed Arabic in English mode and could never follow a language change
        set_textT(warn, "restore DROPS same-named objects and replaces them with the file contents | "
                        "⚠ الاستعادة تحذف الجداول/المفاتيح الموجودة بنفس الاسم وتضع محتوى الملف بدلًا منها")
        warn.setWordWrap(True)
        lay.addWidget(warn)
        form = QHBoxLayout()
        self.path = QLineEdit()
        browse = QPushButton("…")
        browse.clicked.connect(self._browse)
        form.addWidget(self.path, 1)
        form.addWidget(browse)
        lay.addLayout(form)
        row = QHBoxLayout()
        go = QPushButton("بدء الاستعادة | run restore")
        go.setObjectName("danger")
        go.clicked.connect(self._run)
        row.addStretch(1)
        row.addWidget(go)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Restore | استعادة", "",
                                           "Backup (*.sql *.jsonl);;All (*)")
        if p:
            self.path.setText(p)

    def _run(self):
        p = self.path.text().strip()
        if not p:
            return
        if not confirm.ask(self, "Restore | استعادة",
                                "هل أنت متأكد؟ سيُستبدل المحتوى الحالي | sure? current contents will be replaced"):
            return
        try:
            n = dbstudio.restore_database(self.backend, p,
                                          progress=lambda t: self.status.setText("… %s" % t))
        except Exception as e:
            confirm.notice(self, "Restore | استعادة", "%s" % e)
            return
        self.status.setText(T("✓ تم تنفيذ %s | restored %d statements/objects" % (items_ar(n), n)))


class RoutineEditDialog(QDialog):
    """Edit one routine's CREATE text and apply it to the server."""

    def __init__(self, backend, name, rtype, definition, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.name = name
        self.rtype = rtype
        self.old_sql = definition
        self.setWindowTitle("%s %s | %s" % (rtype, name, backend.kind))
        self.resize(760, 520)
        lay = QVBoxLayout(self)
        self.sql = QPlainTextEdit(definition)
        from PyQt5.QtGui import QFont
        f = QFont("monospace")
        f.setStyleHint(QFont.TypeWriter)
        self.sql.setFont(f)
        lay.addWidget(self.sql, 1)
        row = QHBoxLayout()
        applyb = QPushButton("تطبيق على الخادم | apply to server")
        applyb.setObjectName("accent")
        applyb.clicked.connect(self._apply)
        drop = QPushButton("حذف الإجراء | drop routine")
        drop.setObjectName("danger")
        drop.clicked.connect(self._drop)
        close = QPushButton("إغلاق | close")
        close.clicked.connect(self.reject)
        row.addWidget(applyb)
        row.addWidget(drop)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _apply(self):
        try:
            dbstudio.routine_apply(self.backend, self.name, self.rtype,
                                   self.sql.toPlainText(), old_sql=self.old_sql)
        except Exception as e:
            confirm.notice(self, "Apply | تطبيق",
                                "%s\n(the old definition was restored) | (تمت استعادة التعريف القديم)" % e)
            return
        set_textT(self.status, "✓ saved on the server | ✓ تم الحفظ على الخادم")
        self.old_sql = self.sql.toPlainText()

    def _drop(self):
        if not confirm.ask(self, "Drop | حذف",
                                "حذف %s؟ | drop %s?" % (self.name, self.name)):
            return
        try:
            dbstudio.routine_drop(self.backend, self.name, self.rtype)
        except Exception as e:
            confirm.notice(self, "Drop | حذف", "%s" % e)
            return
        self.accept()


class RoutinesDialog(QDialog):
    """List procedures / functions of the connection; open the editor."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "routines - %s | الإجراءات والدوال - %s" % (backend.kind, backend.kind))
        self.resize(700, 440)
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.doubleClicked.connect(lambda *_: self._edit())
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        ref = QPushButton("تحديث | refresh")
        ref.clicked.connect(self.reload)
        edit = QPushButton("تعديل | edit")
        edit.setObjectName("accent")
        edit.clicked.connect(self._edit)
        newp = QPushButton("+ إجراء | procedure")
        newp.clicked.connect(lambda: self._new("PROCEDURE"))
        newf = QPushButton("+ دالة | function")
        newf.clicked.connect(lambda: self._new("FUNCTION"))
        row.addWidget(ref)
        row.addWidget(edit)
        row.addWidget(newp)
        row.addWidget(newf)
        row.addStretch(1)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_routines_full(self.backend)
        except Exception as e:
            _load_note(self, str(e), self.table)
            return
        _load_note(self, None, self.table)
        _fill(self.table, cols, rows)
        # the server's own column names (proname / case / lanname) are not
        # something a user should have to read; name them the way a studio does
        heads = {"proname": "name | الاسم", "case": "type | النوع",
                 "lanname": "language | اللغة"}
        for c in range(self.table.columnCount()):
            h = self.table.horizontalHeaderItem(c)
            if h is not None and h.text() in heads:
                h.setText(heads[h.text()])

    def _sel(self):
        r = self.table.currentRow()
        if r < 0:
            return None, None
        return self.table.item(r, 0).text(), (self.table.item(r, 1).text() or "PROCEDURE").upper()

    def _edit(self):
        name, rtype = self._sel()
        if not name:
            return
        try:
            definition = dbstudio.routine_definition(self.backend, name, rtype)
        except Exception as e:
            confirm.notice(self, "Routines | الإجراءات", "%s" % e)
            return
        d = RoutineEditDialog(self.backend, name, rtype, definition, self)
        d.exec_()
        self.reload()

    def _new(self, rtype):
        kind = self.backend.kind
        if kind == "MySQL":
            tpl = ("CREATE %s my_%s()\n"
                   % (rtype, "proc" if rtype == "PROCEDURE" else "func")) + (
                   "BEGIN\n  SELECT 1;\nEND" if rtype == "PROCEDURE" else
                   "RETURNS INT DETERMINISTIC\nBEGIN\n  RETURN 1;\nEND")
        elif kind == "PostgreSQL":
            tpl = ("CREATE OR REPLACE FUNCTION my_func() RETURNS integer\n"
                   "LANGUAGE plpgsql AS $$\nBEGIN\n  RETURN 1;\nEND;\n$$;")
        else:
            tpl = "-- CREATE %s ..." % rtype
        name, ok = QInputDialog.getText(self, "الاسم | name", "اسم الإجراء/الدالة | routine name:")
        if not ok or not name.strip():
            return
        d = RoutineEditDialog(self.backend, name.strip(), rtype, tpl, self)
        d.exec_()
        self.reload()


# ======================================================================
# 3.89.0: views / events / sequences / types dialogs + generic SQL object
# editor (reused by views, triggers and events).
# ======================================================================

class SqlObjectEditDialog(QDialog):
    """Edit one CREATE statement (view / trigger / event) and apply it."""

    def __init__(self, backend, title, name, definition, apply_fn, drop_fn, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.name = name
        self.old_sql = definition
        self._apply_fn = apply_fn
        self._drop_fn = drop_fn
        self.setWindowTitle(title)
        self.resize(760, 500)
        lay = QVBoxLayout(self)
        self.sql = QPlainTextEdit(definition)
        from PyQt5.QtGui import QFont
        f = QFont("monospace")
        f.setStyleHint(QFont.TypeWriter)
        self.sql.setFont(f)
        lay.addWidget(self.sql, 1)
        row = QHBoxLayout()
        applyb = QPushButton("تطبيق على الخادم | apply to server")
        applyb.setObjectName("accent")
        applyb.clicked.connect(self._apply)
        drop = QPushButton("حذف | drop")
        drop.setObjectName("danger")
        drop.clicked.connect(self._drop)
        close = QPushButton("إغلاق | close")
        close.clicked.connect(self.reject)
        row.addWidget(applyb)
        row.addWidget(drop)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _apply(self):
        try:
            self._apply_fn(self.sql.toPlainText(), old_sql=self.old_sql)
        except Exception as e:
            confirm.notice(self, "Apply | تطبيق",
                                "%s\n(the old definition was restored) | (تمت استعادة التعريف القديم)" % e)
            return
        set_textT(self.status, "✓ saved on the server | ✓ تم الحفظ على الخادم")
        self.old_sql = self.sql.toPlainText()

    def _drop(self):
        if not confirm.ask(self, "Drop | حذف",
                                "حذف %s؟ | drop %s?" % (self.name, self.name)):
            return
        try:
            self._drop_fn()
        except Exception as e:
            confirm.notice(self, "Drop | حذف", "%s" % e)
            return
        self.accept()


class ViewsDialog(QDialog):
    """List views of the connection; edit / new / drop."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        from .confirm import _skin          # row 390: same fill as the compare dialog
        _skin(self)
        self.backend = backend
        _title(self, "views - %s | العروض - %s" % (backend.kind, backend.kind))
        self.resize(700, 440)
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.doubleClicked.connect(lambda *_: self._edit())
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        for label, fn in (("تحديث | refresh", self.reload),
                          ("تعديل | edit", self._edit),
                          ("+ view جديد | new view", self._new),
                          ("حذف | drop", self._drop)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_views(self.backend)
        except Exception as e:
            _load_note(self, str(e), self.table)
            return
        _load_note(self, None, self.table)
        _fill(self.table, [cols[0]], [(r[0],) for r in rows])

    def _sel(self):
        r = self.table.currentRow()
        return self.table.item(r, 0).text() if r >= 0 else None

    def _edit(self):
        name = self._sel()
        if not name:
            return
        try:
            definition = dbstudio.view_definition(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Views", "%s" % e)
            return
        b = self.backend
        d = SqlObjectEditDialog(
            b, "view %s | %s" % (name, b.kind), name, definition,
            lambda sql, old_sql=None: dbstudio.view_apply(b, name, sql, old_sql=old_sql),
            lambda: dbstudio.view_drop(b, name), self)
        d.exec_()
        self.reload()

    def _new(self):
        name, ok = QInputDialog.getText(self, "view جديد | new view", "الاسم | name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        b = self.backend
        tpl = "CREATE VIEW %s AS\nSELECT " % name
        d = SqlObjectEditDialog(
            b, "view جديد | new view - %s" % b.kind, name, tpl,
            lambda sql, old_sql=None: dbstudio.view_apply(b, name, sql, old_sql=old_sql),
            lambda: dbstudio.view_drop(b, name), self)
        d.exec_()
        self.reload()

    def _drop(self):
        name = self._sel()
        if not name:
            return
        if not confirm.ask(self, "Drop | حذف",
                                "حذف العرض %s؟ | drop view %s?" % (name, name)):
            return
        try:
            dbstudio.view_drop(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Views", "%s" % e)
            return
        self.reload()


class EventsDialog(QDialog):
    """MariaDB/MySQL scheduled events: list, enable/disable, edit, new, drop."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "events - %s | الأحداث المجدولة - %s" % (backend.kind, backend.kind))
        self.resize(800, 440)
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.doubleClicked.connect(lambda *_: self._edit())
        # 3.92.6: on a server with no scheduled events (anything but MariaDB/MySQL)
        # the dialog used to open as an empty grid with dead buttons. The shared
        # _load_note puts the reason where the rows would be and keeps it there.
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self._act_btns = []
        for label, fn in (("تحديث | refresh", self.reload),
                          ("تعديل | edit", self._edit),
                          ("فعّل/عطّل | enable/disable", self._toggle),
                          ("+ حدث | new event", self._new),
                          ("حذف | drop", self._drop)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self._act_btns.append(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_events(self.backend)
        except Exception as e:
            msg = str(e)
            _load_note(self, msg, self.table)
            if "MariaDB/MySQL" in msg:
                for b in self._act_btns:
                    b.setEnabled(False)
            return
        _load_note(self, None, self.table)
        _fill(self.table, cols, rows)
        # the server's column names are long enough to elide in this width;
        # name them the way the dialog talks about events
        heads = {"EVENT_NAME": "event | الحدث", "STATUS": "status | الحالة",
                 "EVENT_TYPE": "type | النوع", "INTERVAL_VALUE": "every | كل",
                 "INTERVAL_FIELD": "unit | الوحدة", "LAST_EXECUTED": "last run | آخر تشغيل"}
        for c in range(self.table.columnCount()):
            h = self.table.horizontalHeaderItem(c)
            if h is not None and h.text().upper() in heads:
                h.setText(heads[h.text().upper()])

    def _sel(self):
        r = self.table.currentRow()
        if r < 0:
            return None, None
        return self.table.item(r, 0).text(), self.table.item(r, 1).text()

    def _edit(self):
        name, _st = self._sel()
        if not name:
            return
        try:
            definition = dbstudio.event_definition(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Events", "%s" % e)
            return
        b = self.backend
        d = SqlObjectEditDialog(
            b, "event %s" % name, name, definition,
            lambda sql, old_sql=None: dbstudio.event_apply(b, name, sql, old_sql=old_sql),
            lambda: dbstudio.event_drop(b, name), self)
        d.exec_()
        self.reload()

    def _toggle(self):
        name, st = self._sel()
        if not name:
            return
        try:
            dbstudio.event_set_status(self.backend, name, enable=(st != "ENABLED"))
        except Exception as e:
            confirm.notice(self, "Events", "%s" % e)
            return
        self.reload()

    def _new(self):
        name, ok = QInputDialog.getText(self, "حدث جديد | new event", "الاسم | name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        b = self.backend
        tpl = "CREATE EVENT %s\nON SCHEDULE EVERY 1 HOUR\nDO\n  -- %s" % (
            name, pick("your SQL here | SQL هنا"))
        d = SqlObjectEditDialog(
            b, "حدث جديد | new event", name, tpl,
            lambda sql, old_sql=None: dbstudio.event_apply(b, name, sql, old_sql=old_sql),
            lambda: dbstudio.event_drop(b, name), self)
        d.exec_()
        self.reload()

    def _drop(self):
        name, _st = self._sel()
        if not name:
            return
        if not confirm.ask(self, "Drop | حذف",
                                "حذف الحدث %s؟ | drop event %s?" % (name, name)):
            return
        try:
            dbstudio.event_drop(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Events", "%s" % e)
            return
        self.reload()


class SequencesTypesDialog(QDialog):
    """PostgreSQL sequences and custom (enum/composite) types, one dialog."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        _title(self, "sequences & types - PostgreSQL | التسلسلات والأنواع - PostgreSQL")
        self.resize(820, 460)
        lay = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        left = QWidget(); ll = QVBoxLayout(left); ll.setContentsMargins(0, 0, 4, 0)
        ll.addWidget(QLabel("sequences: | التسلسلات:"))
        self.seqs = QTableWidget(0, 0)
        self.seqs.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.seqs.setSelectionBehavior(QAbstractItemView.SelectRows)
        ll.addWidget(self.seqs, 1)
        sr = QHBoxLayout()
        for label, fn in (("+ جديد | new", self._new_seq),
                          ("restart… | إعادة البداية…", self._restart),
                          ("nextval", self._nextval),
                          ("حذف | drop", self._drop_seq)):
            b = QPushButton(label); b.clicked.connect(fn); sr.addWidget(b)
        ll.addLayout(sr)
        right = QWidget(); rl = QVBoxLayout(right); rl.setContentsMargins(4, 0, 0, 0)
        rl.addWidget(QLabel("الأنواع المخصصة | custom types:"))
        self.types = QTableWidget(0, 0)
        self.types.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.types.setSelectionBehavior(QAbstractItemView.SelectRows)
        rl.addWidget(self.types, 1)
        tr = QHBoxLayout()
        for label, fn in (("+ enum جديد | new enum", self._new_enum),
                          ("حذف | drop", self._drop_type)):
            b = QPushButton(label); b.clicked.connect(fn); tr.addWidget(b)
        rl.addLayout(tr)
        split.addWidget(left); split.addWidget(right)
        split.setSizes([430, 390])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        ref = QPushButton("تحديث | refresh"); ref.clicked.connect(self.reload)
        row.addStretch(1); row.addWidget(ref)
        lay.addLayout(row)
        self.reload()

    def reload(self):
        try:
            cols, rows = dbstudio.list_sequences(self.backend)
            _fill(self.seqs, cols, rows)
            cols, rows = dbstudio.list_types(self.backend)
            _fill(self.types, cols, rows)
        except Exception as e:
            _load_note(self, str(e), self.seqs)
            return
        _load_note(self, None, self.seqs)

    def _sel_seq(self):
        r = self.seqs.currentRow()
        return self.seqs.item(r, 0).text() if r >= 0 else None

    def _sel_type(self):
        r = self.types.currentRow()
        return self.types.item(r, 0).text() if r >= 0 else None

    def _new_seq(self):
        name, ok = QInputDialog.getText(self, "sequence جديد | new sequence", "الاسم | name:")
        if not ok or not name.strip():
            return
        start, ok = QInputDialog.getInt(self, "start", "يبدأ من | start with:", 1, -2**60, 2**60)
        if not ok:
            return
        inc, ok = QInputDialog.getInt(self, "increment", "الزيادة | increment by:", 1, -2**60, 2**60)
        if not ok or inc == 0:
            return
        try:
            dbstudio.create_sequence(self.backend, name.strip(), start, inc)
        except Exception as e:
            confirm.notice(self, "Sequences", "%s" % e)
            return
        self.reload()

    def _restart(self):
        name = self._sel_seq()
        if not name:
            return
        v, ok = QInputDialog.getInt(self, "restart", "قيمة البداية الجديدة | restart with:", 1, -2**60, 2**60)
        if not ok:
            return
        try:
            dbstudio.sequence_restart(self.backend, name, v)
        except Exception as e:
            confirm.notice(self, "Sequences", "%s" % e)
            return
        self.reload()

    def _nextval(self):
        name = self._sel_seq()
        if not name:
            return
        try:
            v = dbstudio.sequence_value(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Sequences", "%s" % e)
            return
        confirm.notice(self, "nextval", "nextval('%s') = %s" % (name, v))

    def _drop_seq(self):
        name = self._sel_seq()
        if not name:
            return
        if not confirm.ask(self, "Drop | حذف", "حذف %s؟ | drop %s?" % (name, name)):
            return
        try:
            dbstudio.drop_sequence(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Sequences", "%s" % e)
            return
        self.reload()

    def _new_enum(self):
        name, ok = QInputDialog.getText(self, "enum جديد | new enum type", "الاسم | name:")
        if not ok or not name.strip():
            return
        labels, ok = QInputDialog.getText(self, "القيم | labels",
                                          "القيم مفصولة بفواصل | labels, comma-separated:")
        if not ok or not labels.strip():
            return
        try:
            dbstudio.create_enum_type(self.backend, name.strip(),
                                      [l.strip() for l in labels.split(",") if l.strip()])
        except Exception as e:
            confirm.notice(self, "Types", "%s" % e)
            return
        self.reload()

    def _drop_type(self):
        name = self._sel_type()
        if not name:
            return
        if not confirm.ask(self, "Drop | حذف",
                                "حذف النوع %s؟ (إن وُجدت جداول تستخدمه سيرفض الخادم ذلك) | drop type %s?" % (name, name)):
            return
        try:
            dbstudio.drop_type(self.backend, name)
        except Exception as e:
            confirm.notice(self, "Types", "%s" % e)
            return
        self.reload()
