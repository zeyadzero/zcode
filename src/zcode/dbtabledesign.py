"""Table designer dialogs (3.87.0): create a table (columns, PK, FKs) and
edit an existing one (add/drop column, rename, create/drop index), per SQL
engine, on the live connection through dbstudio. Qt only; logic is in
dbstudio and unit-tested against real servers there.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QLineEdit, QComboBox, QCheckBox, QPushButton, QTableWidget,
                             QTableWidgetItem, QMessageBox, QTabWidget, QWidget,
                             QAbstractItemView, QInputDialog)
from PyQt5.QtCore import Qt

from . import dbstudio

COMMON_TYPES = {
    "SQLite": ["INTEGER", "REAL", "TEXT", "BLOB"],
    "MySQL": ["INT", "BIGINT", "DOUBLE", "DECIMAL(10,2)", "VARCHAR(200)", "TEXT",
              "DATETIME", "DATE", "TIMESTAMP", "BOOLEAN"],
    "PostgreSQL": ["integer", "bigint", "numeric", "double precision", "text",
                   "varchar(200)", "boolean", "timestamp", "date", "uuid", "jsonb"],
    "SQL Server": ["int", "bigint", "float", "decimal(10,2)", "nvarchar(200)",
                   "nvarchar(max)", "datetime2", "date", "bit"],
}


class NewTableDialog(QDialog):
    """Design a brand-new table: name, columns (name/type/not-null/default),
    a primary key set and foreign keys."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.created = None
        self.setWindowTitle("جدول جديد | new table")
        self.resize(720, 520)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.tname = QLineEdit("new_table")
        form.addRow("اسم الجدول | table name", self.tname)
        lay.addLayout(form)
        lay.addWidget(QLabel("الأعمدة (علّم PK على المفتاح) | columns (tick PK for the primary key):"))
        self.cols = QTableWidget(0, 5)
        self.cols.setHorizontalHeaderLabels(["PK", "name", "type", "NOT NULL", "DEFAULT"])
        self.cols.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.cols, 1)
        row = QHBoxLayout()
        add = QPushButton("+ عمود | column")
        rm = QPushButton("- حذف المحدد | remove selected")
        add.clicked.connect(lambda: self._add_col())
        rm.clicked.connect(lambda: self.cols.removeRow(self.cols.currentRow()) if self.cols.currentRow() >= 0 else None)
        row.addWidget(add)
        row.addWidget(rm)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(QLabel("مفاتيح أجنبية | foreign keys: column -> ref table . ref column"))
        self.fks = QTableWidget(0, 3)
        self.fks.setHorizontalHeaderLabels(["column", "ref table", "ref column"])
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
            QMessageBox.warning(self, "new table | جدول جديد",
                                "يلزم اسم وعمود واحد على الأقل | a name and at least one column")
            return
        try:
            sql = dbstudio.create_table_design(self.backend, name, columns, pk=pk, fks=fks)
        except Exception as e:
            QMessageBox.warning(self, "failed | فشل", "%s" % e)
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
        self.setWindowTitle("تصميم %s | design %s" % (table, table))
        self.resize(680, 520)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        # ---- columns ----
        cw = QWidget()
        cl = QVBoxLayout(cw)
        self.cols = QTableWidget(0, 4)
        self.cols.setHorizontalHeaderLabels(["name", "type", "NOT NULL", "PK"])
        self.cols.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cols.horizontalHeader().setStretchLastSection(True)
        cl.addWidget(self.cols, 1)
        row = QHBoxLayout()
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("اسم العمود | column name")
        self.new_type = QComboBox()
        self.new_type.setEditable(True)
        self.new_type.addItems(COMMON_TYPES.get(backend.kind, COMMON_TYPES["SQLite"]))
        self.new_nn = QCheckBox("NOT NULL")
        self.new_default = QLineEdit()
        self.new_default.setPlaceholderText("DEFAULT (optional) | DEFAULT (اختياري)")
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
        tabs.addTab(cw, "الأعمدة | columns")
        # ---- indexes ----
        iw = QWidget()
        il = QVBoxLayout(iw)
        self.idxs = QTableWidget(0, 2)
        self.idxs.setHorizontalHeaderLabels(["index", "definition"])
        self.idxs.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.idxs.horizontalHeader().setStretchLastSection(True)
        il.addWidget(self.idxs, 1)
        irow = QHBoxLayout()
        self.idx_name = QLineEdit()
        self.idx_name.setPlaceholderText("اسم الفهرس | index name")
        self.idx_cols = QLineEdit()
        self.idx_cols.setPlaceholderText("أعمدة مفصولة بفواصل | columns, comma separated")
        self.idx_unique = QCheckBox("UNIQUE")
        self.idx_expr = QCheckBox("تعبير | expression")
        self.idx_method = QLineEdit()
        self.idx_method.setPlaceholderText("method (btree/hash/gin)")
        self.idx_where = QLineEdit()
        self.idx_where.setPlaceholderText("WHERE (partial index) | WHERE (فهرس جزئي)")
        icreate = QPushButton("إنشاء فهرس | create index")
        idrop = QPushButton("حذف المحدد | drop selected")
        icreate.clicked.connect(self._create_idx)
        idrop.clicked.connect(self._drop_idx)
        for w in (self.idx_name, self.idx_cols, self.idx_unique, self.idx_expr, self.idx_method, self.idx_where, icreate, idrop):
            irow.addWidget(w)
        il.addLayout(irow)
        tabs.addTab(iw, "الفهارس | indexes")
        # ---- constraints (3.90.0) ----
        kw = QWidget()
        kl = QVBoxLayout(kw)
        self.cons = QTableWidget(0, 4)
        self.cons.setHorizontalHeaderLabels(["name", "type", "columns", "definition"])
        self.cons.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cons.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.cons.horizontalHeader().setStretchLastSection(True)
        kl.addWidget(self.cons, 1)
        krow = QHBoxLayout()
        self.con_type = QComboBox()
        self.con_type.addItems(["UNIQUE", "CHECK", "FOREIGN KEY", "PRIMARY KEY"])
        self.con_name = QLineEdit()
        self.con_name.setPlaceholderText("اسم القيد | constraint name")
        self.con_cols = QLineEdit()
        self.con_cols.setPlaceholderText("أعمدة | columns (a, b)")
        self.con_expr = QLineEdit()
        self.con_expr.setPlaceholderText("CHECK: age >= 18")
        krow.addWidget(self.con_type)
        krow.addWidget(self.con_name)
        krow.addWidget(self.con_cols)
        krow.addWidget(self.con_expr)
        kl.addLayout(krow)
        krow2 = QHBoxLayout()
        self.con_ref = QLineEdit()
        self.con_ref.setPlaceholderText("FK: جدول مرجعي | referenced table")
        self.con_refcols = QLineEdit()
        self.con_refcols.setPlaceholderText("FK: أعمدة مرجعية | referenced columns")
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
        tabs.addTab(kw, "القيود | constraints")
        close = QPushButton("قفل | close")
        close.clicked.connect(self.accept)
        lay.addWidget(close)
        self._reload()

    def _reload(self):
        self.cols.setRowCount(0)
        for name, typ, nn, pk in self.backend.list_columns(self.table):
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

    def _add_col(self):
        name = self.new_name.text().strip()
        if not name:
            return
        try:
            dbstudio.alter_add_column(self.backend, self.table, name,
                                      self.new_type.currentText().strip(),
                                      self.new_nn.isChecked(),
                                      self.new_default.text().strip() or None)
        except Exception as e:
            QMessageBox.warning(self, "add column | إضافة عمود", "%s" % e)
            return
        self.new_name.clear()
        self._reload()

    def _drop_col(self):
        r = self.cols.currentRow()
        if r < 0:
            return
        name = self.cols.item(r, 0).text()
        if QMessageBox.question(self, "drop column | مسح عمود",
                                "امسح العمود %s نهائي؟ | drop column %s for good?" % (name, name)) != QMessageBox.Yes:
            return
        try:
            dbstudio.alter_drop_column(self.backend, self.table, name)
        except Exception as e:
            QMessageBox.warning(self, "drop column | مسح عمود", "%s" % e)
            return
        self._reload()

    def _rename(self):
        new, ok = QInputDialog.getText(self, "rename table | تغيير الاسم",
                                       "الاسم الجديد | new name:", text=self.table)
        if not ok or not new.strip() or new.strip() == self.table:
            return
        try:
            dbstudio.alter_rename_table(self.backend, self.table, new.strip())
        except Exception as e:
            QMessageBox.warning(self, "rename | تغيير الاسم", "%s" % e)
            return
        self.table = new.strip()
        self.setWindowTitle("تصميم %s | design %s" % (self.table, self.table))
        self._reload()

    def _create_idx(self):
        name = self.idx_name.text().strip()
        cols = [c.strip() for c in self.idx_cols.text().split(",") if c.strip()]
        if not name or not cols:
            return
        try:
            dbstudio.create_index(self.backend, self.table, name, cols, self.idx_unique.isChecked(),
                                  method=self.idx_method.text().strip() or None,
                                  where=self.idx_where.text().strip() or None,
                                  raw=self.idx_expr.isChecked())
        except Exception as e:
            QMessageBox.warning(self, "create index | إنشاء فهرس", "%s" % e)
            return
        self.idx_name.clear()
        self.idx_cols.clear()
        self._reload()

    def _drop_idx(self):
        r = self.idxs.currentRow()
        if r < 0:
            return
        name = self.idxs.item(r, 0).text()
        try:
            dbstudio.drop_index(self.backend, self.table, name)
        except Exception as e:
            QMessageBox.warning(self, "drop index | مسح فهرس", "%s" % e)
            return
        self._reload()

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
            dbstudio.add_constraint(self.backend, self.table, typ,
                                    name=self.con_name.text().strip() or None, columns=cols,
                                    expr=self.con_expr.text(), ref_table=self.con_ref.text().strip() or None,
                                    ref_cols=refc, on_delete=self.con_del.currentText() or None)
        except Exception as e:
            QMessageBox.warning(self, "add constraint | إضافة قيد", "%s" % e)
            return
        for w in (self.con_name, self.con_cols, self.con_expr, self.con_ref, self.con_refcols):
            w.clear()
        self._reload()

    def _drop_con(self):
        r = self.cons.currentRow()
        if r < 0:
            return
        name, typ = self.cons.item(r, 0).text(), self.cons.item(r, 1).text()
        if QMessageBox.question(self, "drop constraint | مسح قيد",
                                "امسح القيد %s؟ | drop constraint %s?" % (name, name)) != QMessageBox.Yes:
            return
        try:
            dbstudio.drop_constraint(self.backend, self.table, name, typ)
        except Exception as e:
            QMessageBox.warning(self, "drop constraint | مسح قيد", "%s" % e)
            return
        self._reload()

    def _validate_con(self):
        r = self.cons.currentRow()
        if r < 0:
            return
        try:
            dbstudio.validate_constraint(self.backend, self.table, self.cons.item(r, 0).text())
        except Exception as e:
            QMessageBox.warning(self, "validate | تحقق", "%s" % e)
            return
        QMessageBox.information(self, "validate | تحقق", "OK")
