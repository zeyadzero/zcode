"""Table designer dialogs (3.87.0): create a table (columns, PK, FKs) and
edit an existing one (add/drop column, rename, create/drop index), per SQL
engine, on the live connection through dbstudio. Qt only; logic is in
dbstudio and unit-tested against real servers there.
"""
import os
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QLineEdit, QComboBox, QCheckBox, QPushButton, QTableWidget,
                             QTableWidgetItem, QMessageBox, QTabWidget, QWidget,
                             QAbstractItemView, QInputDialog)
from PyQt5.QtCore import Qt

from . import dbstudio, dbmigrate, ddlundo, confirm
from .i18n import T, pick, rows_ar, set_textT

COMMON_TYPES = {
    "SQLite": ["INTEGER", "REAL", "TEXT", "BLOB"],
    "MySQL": ["INT", "BIGINT", "DOUBLE", "DECIMAL(10,2)", "VARCHAR(200)", "TEXT",
              "DATETIME", "DATE", "TIMESTAMP", "BOOLEAN"],
    "PostgreSQL": ["integer", "bigint", "numeric", "double precision", "text",
                   "varchar(200)", "boolean", "timestamp", "date", "uuid", "jsonb"],
    "SQL Server": ["int", "bigint", "float", "decimal(10,2)", "nvarchar(200)",
                   "nvarchar(max)", "datetime2", "date", "bit"],
}


class UndoLogDialog(QDialog):
    """The destructive-command log as a screen, not a JSON file on disk (row 13).

    Until now the way back existed but could only be found by reading
    ~/.zcode/db_ddl_undo.json. A record an operator cannot see is a record he will not
    trust, and picking the newest one blindly is not the same as choosing the one that
    went wrong, so every pending record is listed and the chosen one is the one that runs.
    """

    def __init__(self, backend, conn, parent=None):
        QDialog.__init__(self, parent)
        self.backend = backend
        self.conn = conn
        self._i18n_title = "destructive-command log | سجل الأوامر الهدّامة"
        self.setWindowTitle(T(self._i18n_title))
        lay = QVBoxLayout(self)
        head = QLabel()
        set_textT(head, "every destructive change that still has a way back, newest first | "
                        "كل أمر هدّام لا يزال له طريق للرجوع، الأحدث الأول")
        lay.addWidget(head)
        self.tbl = QTableWidget(0, 4)
        # the header labels are handed over as EN | AR pairs, not resolved here: T()
        # would freeze whichever language was current when the dialog was built, and the
        # language pass can only re-pick a pair it can still see (found in a frame)
        self.tbl.setHorizontalHeaderLabels([T("time · record | الوقت · رقم القيد"), T("table | الجدول"),
                                            T("what | الأمر"), T("undo brings back | التراجع بيرجّع")])
        # the last column takes the spare width instead of leaving a dead strip beside a
        # table crowded on one side (read off the frame)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(self.tbl, 1)
        row = QHBoxLayout()
        self.restore_btn = QPushButton()
        set_textT(self.restore_btn, "bring the selected one back | رجّع المختار")
        self.restore_btn.clicked.connect(self._restore_selected)
        # side by side, the primary on the right and close straight to its left, like
        # every other window in the app: the stretch comes last, not between them
        row.addWidget(self.restore_btn)
        self.close_btn = QPushButton()
        set_textT(self.close_btn, "close | إغلاق")
        self.close_btn.clicked.connect(self.accept)
        row.addWidget(self.close_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.resize(760, 340)
        self._fill()

    def _i18n_retranslate(self, lang):
        """Cells are not widgets: the language pass cannot reach them, so the table is
        refilled when the language changes (a frame caught it showing English cells
        under Arabic headers)."""
        self._fill()

    def records(self):
        try:
            return ddlundo.pending(self.conn)
        except Exception:
            return []

    def _fill(self):
        recs = self.records()
        self.tbl.setRowCount(0)
        for r in recs:
            i = self.tbl.rowCount()
            self.tbl.insertRow(i)
            # the time alone cannot tell two drops in the same second apart, and the
            # order on screen is the whole point, so the record's own id rides along
            stamp = "%s · #%s" % (str(r.get("at", ""))[11:23], str(r.get("uid", ""))[:4])
            cells = [stamp, r.get("table", ""), T(r.get("what") or ""),
                     T(r.get("note", ""))[:80]]
            for c, val in enumerate(cells):
                self.tbl.setItem(i, c, QTableWidgetItem(str(val)))
        side = Qt.AlignRight if self.tbl.layoutDirection() == Qt.RightToLeft else Qt.AlignLeft
        for c in range(self.tbl.columnCount()):
            it = self.tbl.horizontalHeaderItem(c)
            if it is not None:
                it.setTextAlignment(int(side | Qt.AlignVCenter))
        self.restore_btn.setEnabled(bool(recs))
        if not recs:
            self.tbl.insertRow(0)
            self.tbl.setItem(0, 0, QTableWidgetItem(T("nothing is waiting for a way back | "
                                                      "لا يوجد أمر بانتظار الرجوع")))
            self.tbl.setSpan(0, 0, 1, 4)

    def selected_record(self):
        i = self.tbl.currentRow()
        recs = self.records()
        if i < 0 or i >= len(recs):
            return None
        return recs[i]

    def _restore_selected(self):
        rec = self.selected_record()
        if os.environ.get("DDLUNDO_MUTATION") == "log-newest":
            # the red run: restore whatever is newest instead of what was picked
            recs = self.records()
            rec = recs[0] if recs else None
        if rec is None:
            confirm.notice(self, T("undo | تراجع"),
                                    T("pick a row first | اختار صف الأول"))
            return False
        note_pair = rec.get("note", "") or ""
        n_ar, n_en = pick(note_pair, "ar"), pick(note_pair, "en")
        if rec.get("restores") == "structure+data":
            msg = T("this puts %s back with its values (%s) | هذا يعيد %s بقيمه (%s)"
                    % (rec.get("table", ""), n_en, rec.get("table", ""), n_ar))
        else:
            msg = T("this puts back the shape only, and the rows stay gone (%s) | "
                    "هذا يعيد الشكل فقط، والصفوف لن ترجع (%s)" % (n_en, n_ar))
        if not confirm.ask(self, "undo | تراجع", msg):
            return False
        try:
            dbmigrate.run_migration(self.backend, rec.get("undo") or [])
        except Exception as e:
            confirm.notice(self, T("undo | تراجع"), "%s" % e)
            return False
        ddlundo.mark_undone(rec)
        self._fill()
        return True


class NewTableDialog(QDialog):
    """Design a brand-new table: name, columns (name/type/not-null/default),
    a primary key set and foreign keys."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.created = None
        self._i18n_title = "جدول جديد | new table"
        self.setWindowTitle(T(self._i18n_title))
        self.resize(720, 520)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.tname = QLineEdit("new_table")
        _l = QLabel(); set_textT(_l, "اسم الجدول | table name"); form.addRow(_l, self.tname)
        lay.addLayout(form)
        _c = QLabel(); set_textT(_c, "الأعمدة (علّم PK على المفتاح) | columns (tick PK for the primary key):")
        lay.addWidget(_c)
        self.cols = QTableWidget(0, 5)
        self.cols.setHorizontalHeaderLabels(["PK", T("name | الاسم"), T("type | النوع"), T("NOT NULL | غير فارغ"), T("DEFAULT | الافتراضي")])
        self.cols.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.cols, 1)
        row = QHBoxLayout()
        add = QPushButton("+ عمود | column")
        rm = QPushButton("إزالة المحدد | remove selected")
        add.clicked.connect(lambda: self._add_col())
        rm.clicked.connect(lambda: self.cols.removeRow(self.cols.currentRow()) if self.cols.currentRow() >= 0 else None)
        row.addWidget(add)
        row.addWidget(rm)
        row.addStretch(1)
        lay.addLayout(row)
        _f = QLabel(); set_textT(_f, "مفاتيح أجنبية | foreign keys: column -> ref table . ref column")
        lay.addWidget(_f)
        self.fks = QTableWidget(0, 3)
        self.fks.setHorizontalHeaderLabels([T("column | العمود"), T("ref table | الجدول المرجعي"), T("ref column | العمود المرجعي")])
        self.fks.setMaximumHeight(110)
        lay.addWidget(self.fks)
        frow = QHBoxLayout()
        fadd = QPushButton("+ FK")
        frm = QPushButton("- FK")
        fadd.clicked.connect(lambda: self._add_fk())
        frm.clicked.connect(lambda: self.fks.removeRow(self.fks.currentRow()) if self.fks.currentRow() >= 0 else None)
        frow.addWidget(fadd)
        frow.addWidget(frm)
        frow.addStretch(1)
        lay.addLayout(frow)
        btns = QHBoxLayout()
        ok = QPushButton("إنشاء | create")
        cancel = QPushButton("إلغاء | cancel")
        ok.clicked.connect(self._create)
        cancel.clicked.connect(self.reject)
        btns.addStretch(1)
        btns.addWidget(ok)
        btns.addWidget(cancel)
        lay.addLayout(btns)
        types = COMMON_TYPES.get(backend.kind, COMMON_TYPES["SQLite"])
        for _ in range(3):
            self._add_col(types)

    def _add_col(self, types=None):
        r = self.cols.rowCount()
        self.cols.insertRow(r)
        pk = QTableWidgetItem("")
        pk.setCheckState(Qt.Unchecked)
        self.cols.setItem(r, 0, pk)
        self.cols.setItem(r, 1, QTableWidgetItem("col%d" % (r + 1)))
        cb = QComboBox()
        cb.setEditable(True)
        cb.addItems(types or COMMON_TYPES.get(self.backend.kind, COMMON_TYPES["SQLite"]))
        self.cols.setCellWidget(r, 2, cb)
        nn = QTableWidgetItem("")
        nn.setCheckState(Qt.Unchecked)
        self.cols.setItem(r, 3, nn)
        self.cols.setItem(r, 4, QTableWidgetItem(""))

    def _add_fk(self):
        r = self.fks.rowCount()
        self.fks.insertRow(r)
        for c in range(3):
            self.fks.setItem(r, c, QTableWidgetItem(""))

    def spec(self):
        columns, pk, fks = [], [], []
        for r in range(self.cols.rowCount()):
            name = (self.cols.item(r, 1).text() if self.cols.item(r, 1) else "").strip()
            if not name:
                continue
            cb = self.cols.cellWidget(r, 2)
            typ = cb.currentText().strip() or "TEXT"
            nn = self.cols.item(r, 3).checkState() == Qt.Checked
            default = (self.cols.item(r, 4).text() or "").strip() or None
            columns.append((name, typ, nn, default))
            if self.cols.item(r, 0).checkState() == Qt.Checked:
                pk.append(name)
        for r in range(self.fks.rowCount()):
            vals = [(self.fks.item(r, c).text() if self.fks.item(r, c) else "").strip() for c in range(3)]
            if all(vals):
                fks.append(tuple(vals))
        return self.tname.text().strip(), columns, pk, fks

    def _create(self):
        name, columns, pk, fks = self.spec()
        if not name or not columns:
            confirm.notice(self, "new table | جدول جديد",
                                "يلزم اسم وعمود واحد على الأقل | a name and at least one column")
            return
        try:
            sql = dbstudio.create_table_design(self.backend, name, columns, pk=pk, fks=fks)
        except Exception as e:
            confirm.notice(self, "failed | فشل", "%s" % e)
            return
        self.created = (name, sql)
        self.accept()


class EditTableDialog(QDialog):
    """Edit an existing table: columns tab (add / drop / rename table) and an
    indexes tab (create / drop)."""

    def __init__(self, backend, table, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.table = table
        self._i18n_title = "تصميم %s | design %s" % (table, table)
        self.setWindowTitle(T(self._i18n_title))
        self.dropped = False
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        # ---- columns ----
        cw = QWidget()
        cl = QVBoxLayout(cw)
        self.cols = QTableWidget(0, 4)
        self.cols.setHorizontalHeaderLabels([T("name | الاسم"), T("type | النوع"), T("NOT NULL | غير فارغ"), "PK"])
        self.cols.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cols.horizontalHeader().setStretchLastSection(True)
        cl.addWidget(self.cols, 1)
        row = QHBoxLayout()
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText(T("اسم العمود | column name"))
        self.new_type = QComboBox()
        self.new_type.setEditable(True)
        self.new_type.addItems(COMMON_TYPES.get(backend.kind, COMMON_TYPES["SQLite"]))
        self.new_nn = QCheckBox("NOT NULL")
        self.new_default = QLineEdit()
        self.new_default.setPlaceholderText(T("DEFAULT (optional) | DEFAULT (اختياري)"))
        addb = QPushButton("إضافة عمود | add column")
        dropb = QPushButton("حذف العمود المحدد | drop selected")
        ren = QPushButton("إعادة تسمية الجدول | rename table")
        addb.clicked.connect(self._add_col)
        dropb.clicked.connect(self._drop_col)
        ren.clicked.connect(self._rename)
        row.addWidget(self.new_name)
        row.addWidget(self.new_type)
        row.addWidget(self.new_nn)
        row.addWidget(self.new_default)
        row.addWidget(addb)
        row.addWidget(dropb)
        row.addWidget(ren)
        cl.addLayout(row)
        row2 = QHBoxLayout()
        self.col_type = QComboBox()
        self.col_type.setEditable(True)
        self.col_type.addItems(COMMON_TYPES.get(backend.kind, COMMON_TYPES["SQLite"]))
        self.col_type.setMinimumWidth(130)
        self.col_default = QLineEdit()
        self.col_default.setPlaceholderText(T("DEFAULT جديد | new DEFAULT"))
        self.col_default.setMinimumWidth(110)
        ttype = QPushButton("تغيير النوع | change type")
        tdef = QPushButton("تغيير الافتراضي | change default")
        tnn = QPushButton("تبديل NOT NULL | toggle NOT NULL")
        tren = QPushButton("إعادة تسمية العمود | rename column")
        ttype.clicked.connect(lambda: self._alter_col("type"))
        tdef.clicked.connect(lambda: self._alter_col("default"))
        tnn.clicked.connect(lambda: self._alter_col("notnull"))
        tren.clicked.connect(lambda: self._alter_col("rename"))
        for w in (self.col_type, ttype, self.col_default, tdef, tnn, tren):
            row2.addWidget(w)
        cl.addLayout(row2)
        row3 = QHBoxLayout()
        self.trunc = QPushButton("تفريغ الجدول | truncate table")
        self.dropt = QPushButton("حذف الجدول | drop table")
        self.trunc.clicked.connect(self._truncate)
        self.dropt.clicked.connect(self._drop_table)
        row3.addStretch(1)
        row3.addWidget(self.trunc)
        row3.addWidget(self.dropt)
        cl.addLayout(row3)
        tabs.addTab(cw, T("الأعمدة | columns"))
        # ---- indexes ----
        iw = QWidget()
        il = QVBoxLayout(iw)
        self.idxs = QTableWidget(0, 2)
        self.idxs.setHorizontalHeaderLabels([T("index | الفهرس"), T("definition | التعريف")])
        self.idxs.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.idxs.horizontalHeader().setStretchLastSection(True)
        il.addWidget(self.idxs, 1)
        irow = QHBoxLayout()
        self.idx_name = QLineEdit()
        self.idx_name.setPlaceholderText(T("اسم الفهرس | index name"))
        self.idx_cols = QLineEdit()
        self.idx_cols.setPlaceholderText(T("أعمدة مفصولة بفواصل | columns, comma separated"))
        self.idx_unique = QCheckBox("UNIQUE")
        self.idx_expr = QCheckBox("تعبير | expression")
        self.idx_method = QLineEdit()
        self.idx_method.setPlaceholderText(T("method (btree/hash/gin) | الطريقة (btree/hash/gin)"))
        self.idx_where = QLineEdit()
        self.idx_where.setPlaceholderText(T("WHERE (partial index) | WHERE (فهرس جزئي)"))
        icreate = QPushButton("إنشاء فهرس | create index")
        idrop = QPushButton("حذف المحدد | drop selected")
        icreate.clicked.connect(self._create_idx)
        idrop.clicked.connect(self._drop_idx)
        for w in (self.idx_name, self.idx_cols, self.idx_unique, self.idx_expr, self.idx_method, self.idx_where, icreate, idrop):
            irow.addWidget(w)
        il.addLayout(irow)
        tabs.addTab(iw, T("الفهارس | indexes"))
        # ---- constraints (3.90.0) ----
        kw = QWidget()
        kl = QVBoxLayout(kw)
        self.cons = QTableWidget(0, 4)
        self.cons.setHorizontalHeaderLabels([T("name | الاسم"), T("type | النوع"), T("columns | الأعمدة"), T("definition | التعريف")])
        self.cons.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cons.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.cons.horizontalHeader().setStretchLastSection(True)
        kl.addWidget(self.cons, 1)
        krow = QHBoxLayout()
        self.con_type = QComboBox()
        self.con_type.addItems(["UNIQUE", "CHECK", "FOREIGN KEY", "PRIMARY KEY"])
        self.con_name = QLineEdit()
        self.con_name.setPlaceholderText(T("اسم القيد | constraint name"))
        self.con_cols = QLineEdit()
        self.con_cols.setPlaceholderText(T("أعمدة | columns (a, b)"))
        self.con_expr = QLineEdit()
        self.con_expr.setPlaceholderText("CHECK: age >= 18")
        krow.addWidget(self.con_type)
        krow.addWidget(self.con_name)
        krow.addWidget(self.con_cols)
        krow.addWidget(self.con_expr)
        kl.addLayout(krow)
        krow2 = QHBoxLayout()
        self.con_ref = QLineEdit()
        self.con_ref.setPlaceholderText(T("FK: جدول مرجعي | referenced table"))
        self.con_refcols = QLineEdit()
        self.con_refcols.setPlaceholderText(T("FK: أعمدة مرجعية | referenced columns"))
        self.con_del = QComboBox()
        self.con_del.addItems(["", "CASCADE", "SET NULL", "RESTRICT", "NO ACTION"])
        self.con_del.setToolTip("ON DELETE")
        kadd = QPushButton("إضافة قيد | add constraint")
        kdrop = QPushButton("حذف المحدد | drop selected")
        kval = QPushButton("VALIDATE (PG)")
        kadd.clicked.connect(self._add_con)
        kdrop.clicked.connect(self._drop_con)
        kval.clicked.connect(self._validate_con)
        for w in (self.con_ref, self.con_refcols, self.con_del, kadd, kdrop, kval):
            krow2.addWidget(w)
        kl.addLayout(krow2)
        tabs.addTab(kw, T("القيود | constraints"))
        row = QHBoxLayout()
        self.undo_btn = QPushButton()
        set_textT(self.undo_btn, "رجّع آخر أمر هدّام | undo the last destructive change")
        self.undo_btn.clicked.connect(self._undo_last)
        row.addWidget(self.undo_btn, 1)
        self.log_btn = QPushButton()
        set_textT(self.log_btn, "destructive-command log | سجل الأوامر الهدّامة")
        self.log_btn.clicked.connect(self._open_log)
        row.addWidget(self.log_btn, 1)
        self.redo_btn = QPushButton()
        set_textT(self.redo_btn, "make the undone change again | كرّر الأمر الذي تم التراجع عنه")
        self.redo_btn.clicked.connect(self._redo_last)
        row.addWidget(self.redo_btn, 1)
        close = QPushButton("إغلاق | close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self._reload()
        self._refresh_undo_btn()

    def _refresh_undo_btn(self):
        """The button exists only when there is a record to run (row 13)."""
        try:
            recs = ddlundo.pending(self._conn_name())
        except Exception:
            recs = []
        btn = getattr(self, "undo_btn", None)
        if btn is None:
            return
        btn.setEnabled(bool(recs))
        rb = getattr(self, "redo_btn", None)
        if rb is not None:
            try:
                undone = ddlundo.redoable(self._conn_name())
            except Exception:
                undone = []
            rb.setEnabled(bool(undone))
            if undone:
                rb.setToolTip("%s · %s" % (undone[0].get("what", ""), undone[0].get("at", "")))
        if recs:
            r = recs[0]
            what = r.get("what") or ""
            btn.setToolTip("%s · %s · %s" % (what, r.get("at", ""), r.get("restores", "")))

    def _open_log(self):
        """The log as a screen: see what is waiting, then pick which one goes back."""
        d = UndoLogDialog(self.backend, self._conn_name(), self)
        d.exec_()
        self._reload()
        self._refresh_undo_btn()

    def _undo_last(self):
        """Run the newest record's undo statements, and say what it will restore first."""
        recs = ddlundo.pending(self._conn_name())
        if not recs:
            confirm.notice(self, T("undo | تراجع"),
                                    T("no destructive change is waiting for an undo | "
                                      "لا يوجد أمر هدّام بانتظار الرجوع"))
            return
        rec = recs[0]
        note_pair = rec.get("note", "") or ""
        n_ar, n_en = pick(note_pair, "ar"), pick(note_pair, "en")
        table = rec.get("table", "")
        if rec.get("restores") == "structure+data":
            msg_en = "this puts %s back with its values (%s)" % (table, n_en)
            msg_ar = "هذا يعيد %s بقيمه (%s)" % (table, n_ar)
        else:
            msg_en = "this puts back the shape only, and the column comes back empty (%s)" % (n_en,)
            msg_ar = "هذا يعيد الشكل فقط، والعمود سيرجع فارغًا (%s)" % (n_ar,)
        msg = T(msg_en + " | " + msg_ar)
        if not confirm.ask(self, "undo | تراجع", msg):
            return
        try:
            dbmigrate.run_migration(self.backend, rec.get("undo") or [])
        except Exception as e:
            confirm.notice(self, T("undo | تراجع"), "%s" % e)
            return
        ddlundo.mark_undone(rec)
        self._reload()
        self._refresh_undo_btn()

    def _redo_last(self):
        """Make the last undone change again — destructive, so it says what goes first."""
        recs = [] if os.environ.get("DDLUNDO_MUTATION") == "no-redo" else ddlundo.redoable(self._conn_name())
        if not recs:
            confirm.notice(self, T("redo | إعادة"),
                                    T("nothing has been undone, so there is nothing to make again | "
                                      "لم يتم التراجع عن أي أمر، فلا يوجد ما يتكرر"))
            return
        rec = recs[0]
        # `what` is itself an EN | AR pair, so each side is resolved before it goes into
        # the sentence: pasting the pair in gave one line with both languages in it
        what_ar, what_en = pick(rec.get("what", ""), "ar"), pick(rec.get("what", ""), "en")
        table = rec.get("table", "")
        msg_en = ("make it again? this runs the same statement a second time, and after it the "
                  "way back is offered again: %s on %s" % (what_en, table))
        msg_ar = ("تكرّره؟ هذا ينفّذ نفس الأمر مرة أخرى، وبعدها يمكنك إرجاعه مرة أخرى بالتراجع: %s على %s"
                  % (what_ar, table))
        msg = T(msg_en + " | " + msg_ar)
        if not confirm.ask(self, "redo | إعادة", msg):
            return
        try:
            dbmigrate.run_migration(self.backend, rec.get("statements") or [])
        except Exception as e:
            confirm.notice(self, T("redo | إعادة"), "%s" % e)
            return
        ddlundo.mark_redone(rec)
        self._reload()
        self._refresh_undo_btn()

    def _reload(self):
        self.cols.setRowCount(0)
        try:
            columns = list(self.backend.list_columns(self.table))
        except Exception:
            # after a drop table the table is gone and asking for its columns raises.
            # The drop itself worked, so the designer shows an empty list instead of
            # turning a success into an error box (found by audit_n_ddl_undo)
            self.idxs.setRowCount(0)
            try:
                self._reload_cons()
            except Exception:
                pass
            return
        for name, typ, nn, pk in columns:
            r = self.cols.rowCount()
            self.cols.insertRow(r)
            self.cols.setItem(r, 0, QTableWidgetItem(name))
            self.cols.setItem(r, 1, QTableWidgetItem(str(typ)))
            self.cols.setItem(r, 2, QTableWidgetItem("✓" if nn else ""))
            self.cols.setItem(r, 3, QTableWidgetItem("PK" if pk else ""))
        self._reload_cons()
        self.idxs.setRowCount(0)
        try:
            for row in self.backend.list_indexes(self.table):
                r = self.idxs.rowCount()
                self.idxs.insertRow(r)
                self.idxs.setItem(r, 0, QTableWidgetItem(str(row[0])))
                self.idxs.setItem(r, 1, QTableWidgetItem(str(row[1])[:120]))
        except Exception:
            pass

    def _conn_name(self):
        """The connection this designer is working on, for the undo record's key."""
        cfg = getattr(self.backend, "cfg", None) or getattr(self.backend, "conn_cfg", None) or {}
        try:
            return cfg.get("name") or getattr(self.backend, "name", "") or ""
        except Exception:
            return ""

    def _apply(self, statements, what="تغيير | change", undo=None, restores=None, note=""):
        """Show the statements, then run them only if the operator applies.

        A destructive change arrives with its way back (`undo`) and the record is
        written BEFORE the statements run, so a crash after the change still leaves
        the way back on disk (row 13).
        """
        if undo is not None:
            try:
                ddlundo.record(self._conn_name(), self.table, what, statements,
                               undo, restores or "structure", note)
            except Exception as e:
                confirm.notice(self, "سجل التراجع | undo record",
                                    "تعذّرت كتابة سجل التراجع، فلن أُنفّذ الأمر: %s | "
                                    "could not write the undo record, so the change is stopped: %s" % (e, e))
                return False
        try:
            if not dbmigrate.preview_migration(self.backend, statements, self,
                                               title="معاينة %s | preview %s" % (what, what)):
                return False
        except Exception as e:
            confirm.notice(self, "فشل | failed", "%s" % e)
            return False
        self._reload()
        try:
            self._refresh_undo_btn()
        except Exception:
            pass
        return True

    def _add_col(self):
        name = self.new_name.text().strip()
        if not name:
            return
        try:
            st = dbmigrate.sql_add_column(self.backend.kind, self.table, name,
                                          self.new_type.currentText().strip(),
                                          self.new_nn.isChecked(),
                                          self.new_default.text().strip() or None)
        except Exception as e:
            confirm.notice(self, "add column | إضافة عمود", "%s" % e)
            return
        if self._apply(st, "إضافة عمود | add column"):
            self.new_name.clear()

    def _alter_col(self, which):
        r = self.cols.currentRow()
        if r < 0:
            confirm.notice(self, "العمود | column",
                                    "اختر عمودًا من القائمة أولًا | select a column first")
            return
        name = self.cols.item(r, 0).text()
        try:
            if which == "rename":
                new, ok = QInputDialog.getText(self, "إعادة تسمية العمود | rename column",
                                               "الاسم الجديد | new name:", text=name)
                if not ok or not new.strip() or new.strip() == name:
                    return
                st = dbmigrate.sql_rename_column(self.backend.kind, self.table, name, new.strip())
                self._apply(st, "إعادة تسمية العمود | rename column")
            elif which == "type":
                st = dbmigrate.sql_alter_column(self.backend, self.table, name,
                                                new_type=self.col_type.currentText().strip())
                self._apply(st, "تغيير النوع | change type")
            elif which == "default":
                st = dbmigrate.sql_alter_column(self.backend, self.table, name,
                                                default=self.col_default.text().strip())
                self._apply(st, "تغيير الافتراضي | change default")
            elif which == "notnull":
                meta = dbmigrate.column_meta(self.backend, self.table, name)
                st = dbmigrate.sql_alter_column(self.backend, self.table, name,
                                                not_null=not meta["not_null"])
                self._apply(st, "تغيير NOT NULL | change NOT NULL")
        except Exception as e:
            confirm.notice(self, "فشل | failed", "%s" % e)

    def _truncate(self):
        try:
            st = dbmigrate.sql_truncate(self.backend.kind, self.table)
        except Exception as e:
            confirm.notice(self, "truncate | تفريغ", "%s" % e)
            return
        try:
            undo, restores, note = ddlundo.capture_truncate(self.backend, self.table)
        except Exception as e:
            undo, restores, note = [], "structure", "%s" % e
        _n = note if " | " in note else note + " | " + note
        n_ar, n_en = pick(_n, "ar"), pick(_n, "en")
        if restores == "structure+data":
            body_en = "empty %s? Undo puts the rows back: %s" % (self.table, n_en)
            body_ar = "تفريغ %s؟ التراجع يعيد الصفوف: %s" % (self.table, n_ar)
        else:
            # promising the rows back and then not delivering them is worse than never
            # offering: past the capture limit the question says so in the same words
            body_en = ("empty %s? Undo will NOT bring the rows back, because the table holds more "
                       "than %d rows." % (self.table, ddlundo.DATA_LIMIT))
            body_ar = ("تفريغ %s؟ التراجع لن يعيد الصفوف، لأن الجدول يحتوي على أكثر من %s."
                       % (self.table, rows_ar(ddlundo.DATA_LIMIT)))
        body = T(body_en + " | " + body_ar)
        if not confirm.ask(self, "truncate | تفريغ", body):
            return
        if self._apply(st, "تفريغ الجدول | truncate table", undo=undo, restores=restores, note=note):
            confirm.notice(self, "تم | done",
                                    "تم تفريغ %s | %s is empty now" % (self.table, self.table))

    def _drop_table(self):
        try:
            st = dbmigrate.sql_drop_table(self.backend.kind, self.table)
        except Exception as e:
            confirm.notice(self, "drop table | حذف الجدول", "%s" % e)
            return
        extra_note = ""
        try:
            undo, restores, note = ddlundo.capture_truncate(self.backend, self.table)
            create = ddlundo.capture_create_table(self.backend, self.table)
            extras, extra_note = ([], "التراجع لا يعيد الفهارس والقيود | the way back does not restore indexes or constraints")
            if os.environ.get("DDLUNDO_MUTATION") != "no-extras":
                extras, extra_note = ddlundo.capture_table_extras(self.backend, self.table)
            # order matters on the way back: the table, then its rows, then the things
            # that hang off it, because a constraint cannot be added to a table that is
            # not there yet and an index cannot be built before the rows are in
            undo = create + undo + extras
        except Exception as e:
            undo, restores, note = [], "structure", "%s" % e
        _n = note if " | " in note else note + " | " + note
        _x = extra_note if " | " in extra_note else extra_note + " | " + extra_note
        n_ar, n_en = pick(_n, "ar"), pick(_n, "en")
        x_ar, x_en = pick(_x, "ar"), pick(_x, "en")
        if restores == "structure+data":
            body_en = ("drop table %s? Undo rebuilds it, puts the rows back and rebuilds what hung "
                       "off it: %s, %s" % (self.table, n_en, x_en))
            body_ar = ("امسح الجدول %s؟ التراجع هيبنيه تاني ويرجّع الصفوف والفهارس والقيود: %s، %s"
                       % (self.table, n_ar, x_ar))
        else:
            body_en = ("drop table %s? Undo rebuilds the table, its indexes and its constraints, but "
                       "NOT its rows, because the table holds more than %d rows. %s"
                       % (self.table, ddlundo.DATA_LIMIT, x_en))
            body_ar = ("امسح الجدول %s؟ التراجع سيبني الجدول وفهارسه وقيوده فقط، ولن يُعيد الصفوف "
                       "لأن الجدول يحتوي على أكثر من %s. %s"
                       % (self.table, rows_ar(ddlundo.DATA_LIMIT), x_ar))
        body = T(body_en + " | " + body_ar)
        if not confirm.ask(self, "drop table | حذف الجدول", body):
            return
        if self._apply(st, "حذف الجدول | drop table", undo=undo, restores=restores, note=note):
            self.dropped = True
            self.accept()

    def _drop_col(self):
        r = self.cols.currentRow()
        if r < 0:
            return
        name = self.cols.item(r, 0).text()
        try:
            st = dbmigrate.sql_drop_column(self.backend.kind, self.table, name)
        except Exception as e:
            confirm.notice(self, "drop column | مسح عمود", "%s" % e)
            return
        try:
            undo, restores, note = ddlundo.capture_drop_column(self.backend, self.table, name)
        except Exception as e:
            undo, restores, note = [], "structure", "%s" % e
        # say plainly what the way back is worth before anything is dropped. Each side
        # is formatted on its own and handed over as one finished pair, so the question
        # reads in one language only (the rule row 253 produced)
        note_pair = note if " | " in note else note + " | " + note
        n_ar, n_en = pick(note_pair, "ar"), pick(note_pair, "en")
        if restores == "structure+data":
            body_en = ("column %s will be dropped. Undo brings back its type and its values: %s"
                       % (name, n_en))
            body_ar = ("العمود %s سيُزال، والتراجع يعيده بنوعه وقيمه: %s" % (name, n_ar))
        else:
            body_en = ("column %s will be dropped. Undo restores the shape only: the column comes "
                       "back empty and its data does not come back: %s" % (name, n_en))
            body_ar = ("العمود %s سيُزال. التراجع سيعيد الشكل فقط — العمود سيرجع فارغًا، "
                       "والبيانات لن ترجع: %s" % (name, n_ar))
        body = T(body_en + " | " + body_ar)
        if not confirm.ask(self, "drop column | مسح عمود", body):
            return
        self._apply(st, "مسح عمود | drop column", undo=undo, restores=restores, note=note)

    def _rename(self):
        new, ok = QInputDialog.getText(self, "rename table | إعادة تسمية الجدول",
                                       "الاسم الجديد | new name:", text=self.table)
        if not ok or not new.strip() or new.strip() == self.table:
            return
        try:
            st = dbmigrate.sql_rename_table(self.backend.kind, self.table, new.strip())
        except Exception as e:
            confirm.notice(self, "rename | إعادة تسمية", "%s" % e)
            return
        if not self._apply(st, "إعادة تسمية الجدول | rename table"):
            return
        self.table = new.strip()
        self._i18n_title = "تصميم %s | design %s" % (self.table, self.table)
        self.setWindowTitle(T(self._i18n_title))
        self._reload()

    def _create_idx(self):
        name = self.idx_name.text().strip()
        cols = [c.strip() for c in self.idx_cols.text().split(",") if c.strip()]
        if not name or not cols:
            return
        try:
            st = dbmigrate.sql_create_index(self.backend, self.table, name, cols,
                                            unique=self.idx_unique.isChecked(),
                                            method=self.idx_method.text().strip() or None,
                                            where=self.idx_where.text().strip() or None,
                                            raw=self.idx_expr.isChecked())
        except Exception as e:
            confirm.notice(self, "create index | إنشاء فهرس", "%s" % e)
            return
        if self._apply(st, "إنشاء فهرس | create index"):
            self.idx_name.clear()
            self.idx_cols.clear()

    def _drop_idx(self):
        r = self.idxs.currentRow()
        if r < 0:
            return
        name = self.idxs.item(r, 0).text()
        try:
            st = dbmigrate.sql_drop_index(self.backend.kind, self.table, name)
        except Exception as e:
            confirm.notice(self, "drop index | حذف الفهرس", "%s" % e)
            return
        try:
            undo, restores, note = ddlundo.capture_drop_index(self.backend, self.table, name)
        except Exception as e:
            undo, restores, note = [], "structure", "%s" % e
        self._apply(st, "حذف الفهرس | drop index", undo=undo, restores=restores, note=note)

    def _reload_cons(self):
        self.cons.setRowCount(0)
        try:
            rows = dbstudio.list_constraints(self.backend, self.table)
        except Exception:
            rows = []
        for name, typ, cols, defi in rows:
            r = self.cons.rowCount()
            self.cons.insertRow(r)
            for c, v in enumerate((name, typ, cols, str(defi)[:160])):
                self.cons.setItem(r, c, QTableWidgetItem(str(v)))

    def _add_con(self):
        typ = self.con_type.currentText()
        cols = [c.strip() for c in self.con_cols.text().split(",") if c.strip()]
        refc = [c.strip() for c in self.con_refcols.text().split(",") if c.strip()]
        try:
            st = dbmigrate.sql_add_constraint(self.backend, self.table, typ,
                                              name=self.con_name.text().strip() or None, columns=cols,
                                              expr=self.con_expr.text(), ref_table=self.con_ref.text().strip() or None,
                                              ref_cols=refc, on_delete=self.con_del.currentText() or None)
        except Exception as e:
            confirm.notice(self, "add constraint | إضافة قيد", "%s" % e)
            return
        if self._apply(st, "إضافة قيد | add constraint"):
            for w in (self.con_name, self.con_cols, self.con_expr, self.con_ref, self.con_refcols):
                w.clear()

    def _drop_con(self):
        r = self.cons.currentRow()
        if r < 0:
            return
        name, typ = self.cons.item(r, 0).text(), self.cons.item(r, 1).text()
        try:
            st = dbmigrate.sql_drop_constraint(self.backend.kind, self.table, name, typ)
        except Exception as e:
            confirm.notice(self, "drop constraint | مسح قيد", "%s" % e)
            return
        try:
            undo, restores, note = ddlundo.capture_drop_constraint(self.backend, self.table, name, typ)
        except Exception as e:
            undo, restores, note = [], "structure", "%s" % e
        _n = note if " | " in note else note + " | " + note
        body = T(("drop constraint %s? Undo puts the definition back: %s" % (name, pick(_n, "en"))) + " | " +
                 ("امسح القيد %s؟ التراجع يعيد تعريفه: %s" % (name, pick(_n, "ar"))))
        if not confirm.ask(self, "drop constraint | مسح قيد", body):
            return
        self._apply(st, "مسح قيد | drop constraint", undo=undo, restores=restores, note=note)

    def _validate_con(self):
        r = self.cons.currentRow()
        if r < 0:
            return
        try:
            dbstudio.validate_constraint(self.backend, self.table, self.cons.item(r, 0).text())
        except Exception as e:
            confirm.notice(self, "validate | تحقق", "%s" % e)
            return
        confirm.notice(self, "validate | تحقق", "OK")
