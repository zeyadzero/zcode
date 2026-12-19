"""Data tab (3.38.0, was the DB tab): the existing SQL/Redis/Mongo client plus
Kafka/RabbitMQ browser, visual query builder, ER diagram (rendered as Mermaid)
and a fake-data generator.

Drivers stay optional: kafka-python / pika are used only if importable, with an
honest hint otherwise. SQL text builders and fake-data generation are pure and
unit-tested; the ER diagram reuses the Mermaid renderer, nothing new to install."""
import os
import random
import re
import time

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox, QSpinBox, QTabWidget, QPlainTextEdit,
                             QMessageBox, QListWidget, QCheckBox)

from .i18n import T, cols_ar, rows_ar, set_textT
from .dbclient import DBPanel, DBBackend, load_conns, driver_missing
from . import confirm


# ---------- pure SQL builders (unit-tested) ----------

def quote_ident(name):
    """Double-quote an identifier; refuse anything but a plain name."""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_.$]*$", name or ""):
        raise ValueError("bad identifier: %r" % name)
    return '"' + name.replace('"', '""') + '"'


def build_select_sql(table, columns, wheres, order_by=None, limit=None):
    """wheres: [(column, op, value)] with op in a fixed set; values are quoted
    as string literals (numbers pass through when they look numeric)."""
    cols = ", ".join(quote_ident(c) for c in columns) if columns else "*"
    sql = "SELECT %s FROM %s" % (cols, quote_ident(table))
    clauses = []
    for col, op, val in wheres:
        if op not in ("=", "!=", "<", "<=", ">", ">=", "LIKE", "IS NULL", "IS NOT NULL"):
            raise ValueError("bad op: %r" % op)
        if op in ("IS NULL", "IS NOT NULL"):
            clauses.append("%s %s" % (quote_ident(col), op))
        else:
            if re.match(r"^-?\d+(\.\d+)?$", val or ""):
                lit = val
            else:
                lit = "'" + (val or "").replace("'", "''") + "'"
            clauses.append("%s %s %s" % (quote_ident(col), op, lit))
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    if order_by:
        col, direction = order_by
        if direction not in ("ASC", "DESC"):
            raise ValueError("bad direction")
        sql += " ORDER BY %s %s" % (quote_ident(col), direction)
    if limit:
        sql += " LIMIT %d" % int(limit)
    return sql + ";"


def fk_sql(dbtype):
    """Per-engine FK introspection query (table, column, ref_table, ref_column)."""
    if dbtype == "sqlite":
        return None  # handled with PRAGMA foreign_key_list per table
    if dbtype == "postgres":
        return ("SELECT tc.table_name, kcu.column_name, ccu.table_name, ccu.column_name "
                "FROM information_schema.table_constraints tc "
                "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
                "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
                "WHERE tc.constraint_type = 'FOREIGN KEY'")
    if dbtype == "mysql":
        return ("SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "
                "FROM information_schema.KEY_COLUMN_USAGE "
                "WHERE REFERENCED_TABLE_NAME IS NOT NULL AND TABLE_SCHEMA = DATABASE()")
    return None


def schema_to_mermaid_er(tables, fks):
    """tables: {name: [(col, type, is_pk)]}; fks: [(table, col, ref_table, ref_col)].
    -> Mermaid erDiagram source."""
    lines = ["erDiagram"]
    for t, cols in sorted(tables.items()):
        lines.append("  %s {" % t.replace("-", "_"))
        for col, ctype, is_pk in cols:
            base = re.sub(r"[^A-Za-z0-9_]", "", ctype or "text") or "text"
            pk = " PK" if is_pk else ""
            lines.append("    %s %s%s" % (base, col.replace("-", "_"), pk))
        lines.append("  }")
    for t, c, rt, rc in fks:
        lines.append("  %s ||--o{ %s : \"%s\"" % (rt.replace("-", "_"), t.replace("-", "_"), c))
    return "\n".join(lines) + "\n"


# ---------- fake data (unit-tested) ----------

_FIRST = ["Zeyad", "Omar", "Ali", "Mona", "Sara", "Kareem", "Nour", "Hana",
          "Youssef", "Farida", "Tarek", "Laila", "Hassan", "Dina", "Amr", "Salma"]
_LAST = ["Hossam", "Ibrahim", "Mahmoud", "El-Sayed", "Abdelaziz", "Farouk",
         "Naguib", "Shawky", "Hegazy", "Mansour"]
_WORDS = ["alpha", "bravo", "cloud", "delta", "ember", "falcon", "granite",
          "harbor", "ion", "juniper", "kelp", "lunar", "matrix", "nova"]


def fake_value(col_name, col_type, rng):
    """One plausible value for a column; name hints beat type."""
    n = (col_name or "").lower()
    t = (col_type or "").lower()
    if "email" in n:
        return "%s.%s@example.com" % (rng.choice(_FIRST).lower(), rng.choice(_LAST).lower())
    if n in ("name", "full_name", "username") or n.endswith("_name"):
        return rng.choice(_FIRST) + " " + rng.choice(_LAST)
    if "phone" in n:
        return "+2010%08d" % rng.randint(0, 99999999)
    if "city" in n:
        return rng.choice(["Cairo", "Giza", "Alexandria", "Mansoura", "Aswan"])
    if "country" in n:
        return "Egypt"
    if "date" in t or "time" in t:
        return "%04d-%02d-%02d %02d:%02d:00" % (
            rng.randint(2023, 2026), rng.randint(1, 12), rng.randint(1, 28),
            rng.randint(0, 23), rng.randint(0, 59))
    if any(k in t for k in ("int", "serial", "bigint", "smallint")):
        return rng.randint(1, 100000)
    if any(k in t for k in ("real", "float", "double", "numeric", "decimal")):
        return round(rng.uniform(1, 10000), 2)
    if "bool" in t:
        return rng.choice([True, False])
    return "%s-%s-%04d" % (rng.choice(_WORDS), rng.choice(_WORDS), rng.randint(0, 9999))


def sql_literal(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def generate_inserts_sql(table, cols, n, seed=42, quote_table=None, quote_col=None,
                         overrides=None):
    """cols: [(name, type)]. n rows of INSERTs with deterministic fake data.
    quote_table / quote_col let the caller use the target engine's own quoting.
    overrides: {column: [values]} - real parent keys for foreign-key columns; the
    values cycle over the rows so every child row points at a row that exists."""
    rng = random.Random(seed)
    qt = quote_table or quote_ident
    qc = quote_col or quote_ident
    overrides = overrides or {}
    col_names = ", ".join(qc(c) for c, _t in cols)
    out = []
    for i in range(n):
        vals = []
        for c, t in cols:
            src = overrides.get(c)
            if src:
                vals.append(sql_literal(src[i % len(src)]))
            else:
                vals.append(sql_literal(fake_value(c, t, rng)))
        out.append("INSERT INTO %s (%s) VALUES (%s);" % (qt(table), col_names, ", ".join(vals)))
    return "\n".join(out) + "\n"


def table_fks(backend, table):
    """[(column, ref_table, ref_column)] foreign keys that leave this table."""
    out = []
    k = getattr(backend, "kind", "")
    try:
        if k == "SQLite":
            for row in backend.execute("PRAGMA foreign_key_list(%s)" % quote_ident(table))[1]:
                out.append((str(row[3]), str(row[2]), str(row[4])))
        elif k in ("MySQL", "MariaDB"):
            for row in backend.execute(
                    "SELECT COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "
                    "FROM information_schema.KEY_COLUMN_USAGE WHERE REFERENCED_TABLE_NAME IS NOT NULL "
                    "AND TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s" % sql_literal(table))[1]:
                out.append((str(row[0]), str(row[1]), str(row[2])))
        elif k == "PostgreSQL":
            for row in backend.execute(
                    "SELECT kcu.column_name, ccu.table_name, ccu.column_name "
                    "FROM information_schema.table_constraints tc "
                    "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
                    "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
                    "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_name = %s" % sql_literal(table))[1]:
                out.append((str(row[0]), str(row[1]), str(row[2])))
    except Exception:
        return []
    return out


def parent_keys(backend, ref_table, ref_column, limit=500):
    """The real key values that already exist in the parent table."""
    from .dbclient import qident, qtable
    k = getattr(backend, "kind", "")
    sql = "SELECT DISTINCT %s FROM %s LIMIT %d" % (qident(k, ref_column), qtable(k, ref_table), int(limit))
    rows = backend.execute(sql)[1]
    return [r[0] for r in rows if r and r[0] is not None]


# ---------- pages ----------

def _hint(pair):
    lb = QLabel(pair)
    lb.setWordWrap(True)
    lb.setObjectName("hint")
    return lb


class QueryBuilderPage(QWidget):
    """Pick a table + columns + filters, get the SQL, run it on the saved
    connection through the existing DB client backend."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Build a SELECT without typing SQL, preview it, then run it on the saved connection. | "
            "ابني SELECT من غير ما تكتب SQL، راجعه، وبعدها شغّله على الاتصال المحفوظ."))
        row = QHBoxLayout()
        self.table = QLineEdit()
        self.table.setPlaceholderText("table | الجدول")
        row.addWidget(self.table, 1)
        self.columns = QLineEdit()
        self.columns.setPlaceholderText("columns, comma separated (empty = *) | الأعمدة")
        row.addWidget(self.columns, 2)
        lay.addLayout(row)
        self.where = QTableWidget(0, 3)
        self.where.setHorizontalHeaderLabels(["Column | العمود", "Op | العملية", "Value | القيمة"])
        self.where.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.where, 1)
        row2 = QHBoxLayout()
        add = QPushButton("+ where | شرط")
        add.clicked.connect(self._add_where)
        row2.addWidget(add)
        self.order = QComboBox()
        self.order.addItems(["", "ASC", "DESC"])
        row2.addWidget(QLabel("order by | رتّب"))
        self.order_col = QLineEdit()
        self.order_col.setPlaceholderText("column | العمود")
        row2.addWidget(self.order_col)
        row2.addWidget(self.order)
        row2.addWidget(QLabel(T("limit | الحد")))
        self.limit = QSpinBox()
        self.limit.setRange(0, 100000)
        self.limit.setValue(100)
        self.limit.setSpecialValueText("-")
        row2.addWidget(self.limit)
        lay.addLayout(row2)
        row3 = QHBoxLayout()
        gen = QPushButton("Generate SQL | إنشاء SQL")
        gen.clicked.connect(self.generate)
        row3.addWidget(gen)
        self.run_btn = QPushButton("Run | تشغيل")
        self.run_btn.setObjectName("accent")
        row3.addWidget(self.run_btn)
        lay.addLayout(row3)
        self.sql = QPlainTextEdit()
        self.sql.setMaximumBlockCount(100)
        self.sql.setPlaceholderText("-- generated SQL | SQL المتولّد")
        lay.addWidget(self.sql)

    def _add_where(self):
        r = self.where.rowCount()
        self.where.insertRow(r)
        combo = QComboBox()
        combo.addItems(["=", "!=", "<", "<=", ">", ">=", "LIKE", "IS NULL", "IS NOT NULL"])
        self.where.setCellWidget(r, 1, combo)

    def spec(self):
        wheres = []
        for i in range(self.where.rowCount()):
            col = self.where.item(i, 0).text().strip() if self.where.item(i, 0) else ""
            op_w = self.where.cellWidget(i, 1)
            op = op_w.currentText() if op_w else "="
            val = self.where.item(i, 2).text() if self.where.item(i, 2) else ""
            if col:
                wheres.append((col, op, val))
        cols = [c.strip() for c in self.columns.text().split(",") if c.strip()]
        order = None
        if self.order.currentText() and self.order_col.text().strip():
            order = (self.order_col.text().strip(), self.order.currentText())
        limit = self.limit.value() or None
        return self.table.text().strip(), cols, wheres, order, limit

    def generate(self):
        table, cols, wheres, order, limit = self.spec()
        if not table:
            self.sql.setPlainText(T("-- pick a table first | -- اختر جدولًا أولًا"))
            return
        try:
            self.sql.setPlainText(build_select_sql(table, cols, wheres, order, limit))
        except ValueError as e:
            self.sql.setPlainText("-- %s" % e)


class FakeDataPage(QWidget):
    """Generate INSERT statements with plausible fake rows for a table, and run
    them against the real table when asked."""

    def __init__(self, get_backends=None, parent=None):
        super().__init__(parent)
        self._get_backends = get_backends or (lambda: {})
        self._w = None
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Generate realistic INSERT rows for a table definition. Names, emails, phones, "
            "dates, numbers - deterministic with the same seed. Nothing runs until you copy or run it. | "
            "ولّد صفوف INSERT شكلها حقيقي لتعريف جدول. "
            "أسماء وإيميلات وتيليفونات وتواريخ وأرقام - "
            "نفس البذرة تنتج نفس البيانات. لا يُنفَّذ شيء إلا عند النسخ أو التشغيل."))
        # read the columns of a real table, so nobody has to type them (3.92.2)
        pick = QHBoxLayout()
        pick.addWidget(QLabel("connection | الاتصال"))
        self.conn = QComboBox()
        self.conn.currentIndexChanged.connect(self.fill_tables)
        pick.addWidget(self.conn, 1)
        pick.addWidget(QLabel("table | الجدول"))
        self.tbl = QComboBox()
        pick.addWidget(self.tbl, 1)
        read = QPushButton("اقرأ الأعمدة | read columns")
        read.clicked.connect(self.read_columns)
        pick.addWidget(read)
        lay.addLayout(pick)
        row = QHBoxLayout()
        self.table = QLineEdit()
        self.table.setPlaceholderText("table | الجدول")
        row.addWidget(self.table, 1)
        self.cols = QLineEdit()
        self.cols.setPlaceholderText("name:type, name:type - e.g. id:int, email:text | الأعمدة")
        row.addWidget(self.cols, 2)
        row.addWidget(QLabel("rows | صفوف"))
        self.n = QSpinBox()
        self.n.setRange(1, 10000)
        self.n.setValue(10)
        row.addWidget(self.n)
        go = QPushButton("Generate | توليد")
        go.setObjectName("accent")
        go.clicked.connect(self.generate)
        row.addWidget(go)
        ins = QPushButton("أدخلها في قاعدة البيانات | insert into the database")
        ins.setToolTip(T("شغّل الصفوف المولّدة داخل معاملة واحدة: إما كلها أو لا شيء | "
                         "run the generated rows in one transaction: all or nothing"))
        ins.clicked.connect(self.insert_rows)
        row.addWidget(ins)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    # ---------- read a real table, and insert into it (3.92.2) ----------
    def showEvent(self, e):
        self.fill_conns()
        super().showEvent(e)

    def fill_conns(self):
        cur = self.conn.currentText()
        names = sorted(self._get_backends().keys())
        if [self.conn.itemText(i) for i in range(self.conn.count())] == names:
            return
        self.conn.blockSignals(True)
        self.conn.clear()
        self.conn.addItems(names)
        if cur in names:
            self.conn.setCurrentText(cur)
        self.conn.blockSignals(False)
        self.fill_tables()

    def fill_tables(self):
        b = self._get_backends().get(self.conn.currentText())
        self.tbl.clear()
        if b is None:
            return
        try:
            self.tbl.addItems([str(t) for t in list(b.list_tables())[:500]])
        except Exception:
            pass

    def read_columns(self):
        b = self._get_backends().get(self.conn.currentText())
        table = self.tbl.currentText().strip()
        if b is None or not table:
            self.out.setPlainText(T("-- اختر اتصالًا وجدولًا أولًا | -- pick a connection and a table first"))
            return
        try:
            cols = b.list_columns(table)
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
            return
        self.table.setText(table)
        self.cols.setText(", ".join("%s:%s" % (c[0], c[1] or "text") for c in cols))
        self.out.setPlainText(T("-- %s من %s | -- %d columns read from %s"
                                % (cols_ar(len(cols)), table, len(cols), table)))

    def insert_rows(self):
        b = self._get_backends().get(self.conn.currentText())
        table = self.table.text().strip()
        specs = self.col_specs()
        if b is None or not table or not specs:
            self.out.setPlainText(T("-- اتصال وجدول وأعمدة مطلوبين | -- connection, table and columns needed"))
            return
        if self._w is not None:
            self.out.setPlainText(T("-- عملية إدخال أخرى ما زالت تعمل | -- another insert is still running"))
            return
        from .danger import ask
        if not ask(self, "insert into the database | إدراج في القاعدة",
                   "Rows will be written into table %s on connection %s, inside one transaction, "
                   "and there is no undo. | "
                   "ستُكتب صفوف في الجدول %s على الاتصال %s داخل معاملة واحدة، ولا رجوع بعدها."
                   % (table, self.conn.currentText(), table, self.conn.currentText())):
            return
        from .dbclient import _Bg, _split_sql, qident, qtable
        k = b.kind
        # a child row whose parent does not exist is a broken database that looks fine,
        # so every foreign-key column is filled from the real parent table (or refused)
        names = [c for c, _t in specs]
        overrides = {}
        for col, ref_table, ref_col in table_fks(b, table):
            if col not in names:
                continue
            try:
                keys = parent_keys(b, ref_table, ref_col)
            except Exception as e:
                self.out.setPlainText(T("-- تعذّر قراءة مفاتيح الجدول الأب %s | -- could not read "
                                        "parent keys from %s: %s" % (ref_table, ref_table, e)))
                return
            if not keys:
                self.out.setPlainText(T(
                    "-- الجدول الأب %s فارغ، فلا توجد مفاتيح صالحة للعمود %s. "
                    "املأ الجدول الأب أولًا ثم أعد المحاولة.\n"
                    "-- parent table %s has no rows, so there is no valid %s to point at. "
                    "Fill the parent table first, then run this again."
                    % (ref_table, col, ref_table, col)))
                return
            overrides[col] = keys
        sql = generate_inserts_sql(table, specs, self.n.value(),
                                   quote_table=lambda name: qtable(k, name),
                                   quote_col=lambda name: qident(k, name),
                                   overrides=overrides)
        stmts = _split_sql(sql)
        self.out.setPlainText(T("-- جارٍ إدخال %s... | -- inserting %d rows..." % (rows_ar(len(stmts)), len(stmts))))
        self._w = _Bg(lambda: self._insert_now(b, stmts))
        self._w.done.connect(self._insert_done)
        self._w.start()

    def _insert_now(self, b, stmts):
        n = 0
        with b._lock:
            cur = b._db.cursor()
            try:
                for st in stmts:
                    cur.execute(st)
                    n += 1
                b._db.commit()
            except Exception:
                try:
                    b._db.rollback()
                except Exception:
                    pass
                raise
        return n

    def _insert_done(self, payload):
        kind, data = payload
        self._w = None
        if kind == "err":
            self.out.setPlainText(T("-- فشل الإدخال وتراجع كل شيء | -- insert failed, everything rolled back: %s" % data))
            return
        self.out.setPlainText(T("-- أُدخل %s في %s ✓ | -- inserted %d row(s) into %s"
                                % (rows_ar(data), self.table.text().strip(), data, self.table.text().strip())))

    def col_specs(self):
        specs = []
        # split on commas that are not inside a type, so decimal(10,2) stays one type
        parts, depth, buf = [], 0, ""
        for ch in self.cols.text():
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            if ch == "," and depth == 0:
                parts.append(buf); buf = ""
            else:
                buf += ch
        if buf.strip():
            parts.append(buf)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if ":" in part:
                n, t = part.split(":", 1)
            else:
                n, t = part, "text"
            specs.append((n.strip(), t.strip()))
        return specs

    def generate(self):
        table = self.table.text().strip()
        specs = self.col_specs()
        if not table or not specs:
            self.out.setPlainText(T("-- table + columns needed | -- الجدول والأعمدة مطلوبين"))
            return
        try:
            self.out.setPlainText(generate_inserts_sql(table, specs, self.n.value()))
        except ValueError as e:
            self.out.setPlainText("-- %s" % e)


class ERDiagramPage(QWidget):
    """Introspect the saved connection and render the schema as a Mermaid
    erDiagram (reuses the Mermaid preview)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Read the schema (tables, columns, foreign keys) from the saved connection and "
            "generate a Mermaid ER diagram you can paste into the Mermaid tab. | "
            "اقرأ المخطط (جداول وأعمدة ومفاتيح أجنبية) من الاتصال المحفوظ وولّد مخطط ER "
            "بصيغة Mermaid تلصقه في تبويب Mermaid."))
        row = QHBoxLayout()
        self.conn = QComboBox()
        self._fill_conns()
        row.addWidget(self.conn, 1)
        go = QPushButton("Introspect | قراءة المخطط")
        go.setObjectName("accent")
        go.clicked.connect(self.introspect)
        row.addWidget(go)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    def _fill_conns(self):
        keep = self.conn.currentText()
        self.conn.clear()
        for c in load_conns():
            self.conn.addItem(c.get("name") or c.get("dbtype") or "?", c)
        i = self.conn.findText(keep)
        if i >= 0:
            self.conn.setCurrentIndex(i)

    def showEvent(self, ev):
        # 3.67.1: connections saved after startup show up when the tab is opened
        self._fill_conns()
        super().showEvent(ev)

    def introspect(self):
        cfg = self.conn.currentData()
        if not cfg:
            self.out.setPlainText(T("-- no saved connections (add one in the Client sub-tab) | "
                                    "-- لا توجد اتصالات محفوظة (أضف واحدًا من تبويب العميل)"))
            return
        dbtype = cfg.get("dbtype", "sqlite")
        if driver_missing(dbtype):
            self.out.setPlainText("-- driver missing: %s" % driver_missing(dbtype))
            return
        backend = DBBackend(cfg)
        try:
            backend.connect()
            tables = {}
            for t in backend.list_tables():
                cols = backend.list_columns(t)
                pk = set(backend.primary_keys(t))
                tables[t] = [(c[0], c[1] if len(c) > 1 else "text", c[0] in pk) for c in cols]
            fks = []
            if dbtype == "sqlite":
                for t in tables:
                    for row in backend.execute("PRAGMA foreign_key_list(%s)" % quote_ident(t))[1]:
                        # (id, seq, ref_table, from_col, to_col, ...)
                        fks.append((t, row[3], row[2], row[4]))
            else:
                q = fk_sql(dbtype)
                if q:
                    for t, c, rt, rc in backend.execute(q)[1]:
                        fks.append((t, c, rt, rc))
            self.out.setPlainText(schema_to_mermaid_er(tables, fks))
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
        finally:
            try:
                backend.close()
            except Exception:
                pass


class MongoPage(QWidget):
    """MongoDB: build an aggregation pipeline stage by stage, run it against the real
    collection, see the server's plan, and manage that collection's indexes."""

    def __init__(self, get_backends=None, parent=None):
        super().__init__(parent)
        self._get_backends = get_backends or (lambda: {})
        from .dbstudio import MONGO_STAGES as _STAGES
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Build an aggregation pipeline stage by stage and run it against the collection. "
            "The index panel lists, creates and drops indexes on that collection. | "
            "ابْنِ خط أنابيب التجميع مرحلة بمرحلة وشغّله على المجموعة. "
            "لوحة الفهارس تعرض وتنشئ وتحذف فهارس هذه المجموعة."))
        pick = QHBoxLayout()
        pick.addWidget(QLabel("connection | الاتصال"))
        self.conn = QComboBox()
        self.conn.currentIndexChanged.connect(self.fill_colls)
        pick.addWidget(self.conn, 1)
        pick.addWidget(QLabel("collection | المجموعة"))
        self.coll = QComboBox()
        self.coll.currentIndexChanged.connect(self.load_indexes)
        pick.addWidget(self.coll, 1)
        lay.addLayout(pick)
        # empty state: with no MongoDB connection the two pickers and the index
        # table are empty, so say where a connection comes from instead of
        # leaving an empty table on screen
        self.conn_hint = QLabel()
        self.conn_hint.setObjectName("hint")
        self.conn_hint.setWordWrap(True)
        self.conn_hint.setVisible(False)
        lay.addWidget(self.conn_hint)

        body = QHBoxLayout()
        # ---- left: the stages ----
        left = QVBoxLayout()
        addrow = QHBoxLayout()
        self.stage_pick = QComboBox()
        for name, _tpl in _STAGES:
            self.stage_pick.addItem(name)
        addrow.addWidget(self.stage_pick, 1)
        addb = QPushButton("add stage | أضف مرحلة")
        addb.clicked.connect(self.add_stage)
        addrow.addWidget(addb)
        left.addLayout(addrow)
        self.stages = QListWidget()
        self.stages.setMinimumWidth(260)
        left.addWidget(self.stages, 1)
        mv = QHBoxLayout()
        for text, fn in (("▲", lambda: self.move_stage(-1)), ("▼", lambda: self.move_stage(1)),
                         ("remove | إزالة", self.remove_stage),
                         ("clear | امسح الكل", self.clear_stages)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            mv.addWidget(b)
        left.addLayout(mv)
        body.addLayout(left)

        # ---- right: pipeline text, run, results ----
        right = QVBoxLayout()
        right.addWidget(QLabel("pipeline | خط الأنابيب"))
        self.pipe = QPlainTextEdit()
        self.pipe.setPlaceholderText('[{"$match": {"tag": "x"}}]')
        self.pipe.setMaximumHeight(120)
        right.addWidget(self.pipe)
        runrow = QHBoxLayout()
        runb = QPushButton("run | تشغيل")
        runb.setObjectName("accent")
        runb.clicked.connect(self.run_pipeline)
        runrow.addWidget(runb)
        expb = QPushButton("server plan | خطة الخادم")
        expb.clicked.connect(self.explain_pipeline)
        runrow.addWidget(expb)
        self.status = QLabel("")
        runrow.addWidget(self.status, 1)
        right.addLayout(runrow)
        # 3.92.6: a failed read or run used to leave the previous result on screen
        # with the reason tucked into the status line. The reason now gets its own
        # line and the grid it belongs to is cleared, so nothing stale reads as current.
        self.err = QLabel()
        self.err.setObjectName("hint")
        self.err.setWordWrap(True)
        self.err.setVisible(False)
        right.addWidget(self.err)
        self.result = QTableWidget(0, 0)
        right.addWidget(self.result, 1)

        right.addWidget(QLabel("indexes | الفهارس"))
        self.idx = QTableWidget(0, 3)
        self.idx.setHorizontalHeaderLabels(["name | الاسم", "keys | المفاتيح", "unique | فريد"])
        self.idx.setMinimumHeight(120)      # three rows of indexes must stay visible
        right.addWidget(self.idx, 1)
        ixrow = QHBoxLayout()
        self.keys = QLineEdit()
        self.keys.setPlaceholderText('{"field": 1}')
        ixrow.addWidget(self.keys, 2)
        self.uniq = QCheckBox("unique | فريد")
        ixrow.addWidget(self.uniq)
        mk = QPushButton("create index | إنشاء فهرس")
        mk.clicked.connect(self.create_index)
        ixrow.addWidget(mk)
        rm = QPushButton("drop selected | حذف المحدد")
        rm.clicked.connect(self.drop_index)
        ixrow.addWidget(rm)
        right.addLayout(ixrow)
        body.addLayout(right, 1)
        lay.addLayout(body, 1)

    def _show_error(self, e):
        # the row counter from the last successful run must not survive a failure:
        # "2 row(s) from the server" above an empty grid reads as a fresh result
        self.status.clear()
        set_textT(self.err, "-- %s" % e)
        self.err.setVisible(True)

    def _clear_error(self):
        self.err.setVisible(False)

    # ---------- lists ----------
    def showEvent(self, e):
        self.fill_conns()
        super().showEvent(e)

    def _mongo_backends(self):
        return {k: v for k, v in self._get_backends().items()
                if getattr(v, "kind", "") == "MongoDB"}

    def fill_conns(self):
        cur = self.conn.currentText()
        names = sorted(self._mongo_backends().keys())
        if hasattr(self, "conn_hint"):
            if names:
                self.conn_hint.setVisible(False)
            else:
                set_textT(self.conn_hint,
                          "no MongoDB connection yet - connect one in Data -> Client and it shows up here | "
                          "لا يوجد اتصال MongoDB بعد - اوصل واحدًا من Data -> Client وسيظهر هنا")
                self.conn_hint.setVisible(True)
        if [self.conn.itemText(i) for i in range(self.conn.count())] == names:
            return
        self.conn.blockSignals(True)
        self.conn.clear()
        self.conn.addItems(names)
        if cur in names:
            self.conn.setCurrentText(cur)
        self.conn.blockSignals(False)
        self.fill_colls()

    def _backend(self):
        return self._mongo_backends().get(self.conn.currentText())

    def fill_colls(self):
        b = self._backend()
        self.coll.clear()
        self.idx.setRowCount(0)
        if b is None:
            return
        if getattr(b, "_db", None) is None:
            # an unopened backend used to raise "'NoneType' object is not subscriptable",
            # which tells the user nothing about what to do
            self._show_error(T("اتصال MongoDB غير مفتوح - وصّله من Data -> Client | "
                               "the MongoDB connection is not open - connect it in Data -> Client"))
            return
        try:
            self.coll.addItems([str(t) for t in list(b.list_tables())[:500]])
            self._clear_error()
        except Exception as e:
            msg = str(e)
            if "after close" in msg:
                # pymongo's wording for a connection that failed and closed itself
                msg = T("اتصال MongoDB غير مفتوح - وصّله من Data -> Client | "
                        "the MongoDB connection is not open - connect it in Data -> Client")
            self._show_error(msg)
        self.load_indexes()

    # ---------- stages ----------
    def add_stage(self):
        name = self.stage_pick.currentText()
        from .dbstudio import MONGO_STAGES as _S2
        tpl = dict(_S2).get(name, "{}")
        self.stages.addItem("%s %s" % (name, tpl))
        self._sync_pipeline()

    def remove_stage(self):
        row = self.stages.currentRow()
        if row >= 0:
            self.stages.takeItem(row)
            self._sync_pipeline()

    def clear_stages(self):
        self.stages.clear()
        self._sync_pipeline()

    def move_stage(self, delta):
        row = self.stages.currentRow()
        to = row + delta
        if row < 0 or to < 0 or to >= self.stages.count():
            return
        item = self.stages.takeItem(row)
        self.stages.insertItem(to, item)
        self.stages.setCurrentRow(to)
        self._sync_pipeline()

    def _sync_pipeline(self):
        parts = []
        for i in range(self.stages.count()):
            text = self.stages.item(i).text()
            name, _, tpl = text.partition(" ")
            parts.append('{"%s": %s}' % (name, tpl.strip() or "{}"))
        self.pipe.setPlainText("[" + ", ".join(parts) + "]" if parts else "")

    # ---------- run ----------
    def _coll(self):
        return self.coll.currentText().strip()

    def run_pipeline(self):
        from . import dbstudio as S
        b = self._backend()
        coll = self._coll()
        if b is None or not coll:
            self.status.setText(T("-- اختر اتصالًا ومجموعة | -- pick a connection and a collection"))
            return
        try:
            cols, rows = S.mongo_aggregate(b, coll, self.pipe.toPlainText().strip() or "[]")
        except Exception as e:
            self.result.setRowCount(0)
            self.result.setColumnCount(0)
            self._show_error(e)
            return
        self._clear_error()
        self.result.setColumnCount(len(cols))
        self.result.setHorizontalHeaderLabels([str(c) for c in cols])
        self.result.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.result.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
        self.result.resizeColumnsToContents()
        self.status.setText(T("صفًا من الخادم: %d | %d row(s) from the server"
                              % (len(rows), len(rows))))

    def explain_pipeline(self):
        from . import dbstudio as S
        b = self._backend()
        coll = self._coll()
        if b is None or not coll:
            return
        try:
            plan = S.mongo_explain_pipeline(b, coll, self.pipe.toPlainText().strip() or "[]")
        except Exception as e:
            self._show_error(e)
            return
        self._clear_error()
        self.status.setText(" | ".join(p.strip() for p in plan[:6]))

    # ---------- indexes ----------
    def load_indexes(self):
        from . import dbstudio as S
        b = self._backend()
        coll = self._coll()
        self.idx.setRowCount(0)
        if b is None or not coll:
            return
        try:
            rows = S.mongo_indexes(b, coll)
        except Exception as e:
            self._show_error(e)
            return
        self._clear_error()
        self.idx.setRowCount(len(rows))
        for i, (name, keys, uniq) in enumerate(rows):
            self.idx.setItem(i, 0, QTableWidgetItem(name))
            self.idx.setItem(i, 1, QTableWidgetItem(keys))
            self.idx.setItem(i, 2, QTableWidgetItem("yes" if uniq else ""))
        self.idx.resizeColumnsToContents()

    def create_index(self):
        from . import dbstudio as S
        b = self._backend()
        coll = self._coll()
        if b is None or not coll:
            return
        try:
            name = S.mongo_create_index(b, coll, self.keys.text().strip(), self.uniq.isChecked())
        except Exception as e:
            self._show_error(e)
            return
        self._clear_error()
        self.status.setText(T("أنشأ الخادم الفهرس %s | the server created index %s" % (name, name)))
        self.load_indexes()

    def drop_index(self):
        from . import dbstudio as S
        b = self._backend()
        coll = self._coll()
        row = self.idx.currentRow()
        if b is None or not coll or row < 0:
            self.status.setText(T("-- اختر فهرسًا أولًا | -- pick an index first"))
            return
        name = self.idx.item(row, 0).text()
        # dropping an index has no undo: say exactly what is about to go
        ask = T("سيُحذف الفهرس %s من المجموعة %s على الاتصال %s. "
                "لا يمكن التراجع. أنكمل؟\n"
                "Index %s will be dropped from collection %s on %s. "
                "This cannot be undone. Continue?"
                % (name, coll, self.conn.currentText(), name, coll, self.conn.currentText()))
        if not confirm.ask(self, T("حذف الفهرس | drop index"), ask):
            return
        try:
            S.mongo_drop_index(b, coll, name)
        except Exception as e:
            self._show_error(e)
            return
        self._clear_error()
        self.status.setText(T("حُذف الفهرس %s | dropped index %s" % (name, name)))
        self.load_indexes()


class RedisPage(QWidget):
    """Redis: browse keys by pattern, read each key's TTL, open one key's value.

    Read-only on purpose: a key browser that can also delete is one mis-click from
    losing data, and the point of this page is to see what is on the server."""

    def __init__(self, get_backends=None, parent=None):
        super().__init__(parent)
        self._get_backends = get_backends or (lambda: {})
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Browse keys by pattern, read each key's TTL and open its value. Reading only until you turn on «enable writing»: then a delete asks first and names the key, and only a string value can be edited. | تصفّح المفاتيح بنمط، واعرض مدة الصلاحية (TTL) لكل مفتاح وافتح قيمته. القراءة بس لحد ما تشغّل «تمكين الكتابة»: ساعتها الحذف بيسأل وبيسمّي المفتاح، والتعديل للـstring بس."))
        pick = QHBoxLayout()
        pick.addWidget(QLabel("connection | الاتصال"))
        self.conn = QComboBox()
        self.conn.currentIndexChanged.connect(self.scan)
        pick.addWidget(self.conn, 1)
        pick.addWidget(QLabel("pattern | النمط"))
        self.pattern = QLineEdit("*")
        self.pattern.returnPressed.connect(self.scan)
        pick.addWidget(self.pattern, 1)
        gob = QPushButton()
        set_textT(gob, "امسح | scan")
        gob.clicked.connect(self.scan)
        pick.addWidget(gob)
        lay.addLayout(pick)
        # writing is off by default: a key browser that can delete is one mis-click from
        # losing data. The switch has to be turned on, and it says what that means.
        wrow = QHBoxLayout()
        self.write_on = QCheckBox()
        set_textT(self.write_on, "تمكين الكتابة | enable writing")
        self.write_on.toggled.connect(self._write_toggled)
        wrow.addWidget(self.write_on)
        self.warn = QLabel()
        set_textT(self.warn, "الكتابة على Redis مباشرة — الحذف لا يمكن التراجع عنه. | "
                             "Writes go straight to Redis - a delete does not come back.")
        self.warn.setObjectName("hint")
        self.warn.setStyleSheet("color:#b3261e;font-weight:700")
        self.warn.setVisible(False)
        wrow.addWidget(self.warn, 1)
        self.del_btn = QPushButton()
        set_textT(self.del_btn, "حذف المفتاح | delete key")
        self.del_btn.clicked.connect(self.delete_key)
        self.del_btn.setEnabled(False)
        wrow.addWidget(self.del_btn)
        self.del_pat_btn = QPushButton()
        set_textT(self.del_pat_btn, "حذف المطابق | delete matching")
        self.del_pat_btn.clicked.connect(self.delete_matching)
        self.del_pat_btn.setEnabled(False)
        wrow.addWidget(self.del_pat_btn)
        self.save_btn = QPushButton()
        set_textT(self.save_btn, "حفظ القيمة | save value")
        self.save_btn.clicked.connect(self.save_value)
        self.save_btn.setEnabled(False)
        wrow.addWidget(self.save_btn)
        lay.addLayout(wrow)
        self.err = QLabel()
        self.err.setObjectName("hint")
        self.err.setWordWrap(True)
        self.err.setVisible(False)
        lay.addWidget(self.err)
        body = QHBoxLayout()
        self.keys = QTableWidget(0, 4)
        self.keys.setHorizontalHeaderLabels(["key | المفتاح", "type | النوع", "ttl_s | العمر (ثانية)",
                                             "memory | الذاكرة (بايت)"])
        self.keys.setMinimumWidth(480)  # narrow window used to clip the "bytes" header
        self.keys.setEditTriggers(QTableWidget.NoEditTriggers)
        self.keys.setSelectionBehavior(QTableWidget.SelectRows)
        self.keys.itemSelectionChanged.connect(self.load_value)
        self.keys.itemSelectionChanged.connect(lambda: self._sync_write_buttons())
        body.addWidget(self.keys, 3)
        right = QVBoxLayout()
        self.type_lbl = QLabel("")
        self.type_lbl.setObjectName("hint")
        right.addWidget(self.type_lbl)
        # 19 Dec 17:05, owner: the table's fourth column is MEMORY USAGE (the key's whole
        # footprint), so a 63-byte value reads 136 there. The value's own length is what a
        # person reads a key browser for, so it is stated here, on the row being looked at.
        self.len_lbl = QLabel("")
        self.len_lbl.setObjectName("hint")
        right.addWidget(self.len_lbl)
        self.value = QPlainTextEdit()
        self.value.setReadOnly(True)
        right.addWidget(self.value, 1)
        body.addLayout(right, 2)
        lay.addLayout(body, 1)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        lay.addWidget(self.status)

    def showEvent(self, e):
        self.fill_conns()
        super().showEvent(e)

    def _backends(self):
        return {k: v for k, v in self._get_backends().items()
                if getattr(v, "kind", "") == "Redis"}

    def _backend(self):
        return self._backends().get(self.conn.currentText())

    def fill_conns(self):
        cur = self.conn.currentText()
        names = sorted(self._backends().keys())
        if [self.conn.itemText(i) for i in range(self.conn.count())] == names:
            return
        self.conn.blockSignals(True)
        self.conn.clear()
        self.conn.addItems(names)
        if cur in names:
            self.conn.setCurrentText(cur)
        self.conn.blockSignals(False)
        self.scan()

    def _show_error(self, e):
        # same rule as the admin dialogs and the Mongo page: no stale rows, no stale count
        self.status.clear()
        self.keys.setRowCount(0)
        self.value.clear()
        self.type_lbl.clear()
        set_textT(self.err, "-- %s" % e)
        self.err.setVisible(True)

    def scan(self):
        from . import dbstudio as S
        b = self._backend()
        self.keys.setRowCount(0)
        if b is None:
            set_textT(self.err, "no Redis connection yet - connect one in Client | "
                                "لا يوجد اتصال Redis بعد - وصّله من Client")
            self.err.setVisible(True)
            return
        if getattr(b, "_db", None) is None:
            self._show_error("the Redis connection is not open - connect it in Client | "
                             "اتصال Redis غير مفتوح - وصّله من Client")
            return
        try:
            cols, rows = S.redis_scan(b, self.pattern.text().strip() or "*")
        except Exception as e:
            self._show_error(e)
            return
        self.err.setVisible(False)
        self.keys.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.keys.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
        self._fit_columns()
        self.status.setText(T("المفاتيح: %d | %d key(s)" % (len(rows), len(rows))))

    # ---------- writing: off until the switch says otherwise ----------
    WRITE_LOG = os.path.join(os.path.expanduser("~"), ".zcode", "redis_writes.log")

    def _write_toggled(self, on):
        self.warn.setVisible(bool(on))
        self._sync_write_buttons()

    def _sync_write_buttons(self):
        on = self.write_on.isChecked()
        row = self.keys.currentRow()
        self.del_btn.setEnabled(on and row >= 0)
        self.del_pat_btn.setEnabled(on and bool(self.pattern.text().strip()))
        self.save_btn.setEnabled(on and row >= 0 and getattr(self, "_cur_type", "") == "string")

    def _log_write(self, line):
        """Every write goes to one line in the write log, so nothing changes silently."""
        try:
            d = os.path.dirname(self.WRITE_LOG)
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            with open(self.WRITE_LOG, "a", encoding="utf-8") as f:
                f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), line))
        except OSError:
            pass

    def _db_index(self, b):
        try:
            return int(b.cfg.get("db") or 0)
        except (TypeError, ValueError):
            return 0

    def delete_key(self):
        from . import dbstudio as S  # noqa: F401  (kept for symmetry with scan/load_value)
        b = self._backend()
        row = self.keys.currentRow()
        if b is None or row < 0:
            return
        item = self.keys.item(row, 0)
        if item is None:
            return
        key = item.text()
        dbn = self._db_index(b)
        if not confirm.ask(self, T("delete key | حذف المفتاح"),
                           T("Delete the key «%s» from DB %d? This does not come back. | "
                             "أتريد حذف المفتاح «%s» من قاعدة رقم %d؟ الحذف لا يمكن التراجع عنه." % (key, dbn, key, dbn))):
            return
        try:
            gone = b._db.delete(key)
        except Exception as e:
            self._show_error(e)
            return
        self._log_write("DEL %s (db %d) -> %s" % (key, dbn, gone))
        self.scan()
        self.status.setText(T("اتحذف: %s | deleted: %s" % (key, key)))

    def delete_matching(self):
        b = self._backend()
        pat = self.pattern.text().strip()
        if b is None or not pat:
            return
        try:
            n = sum(1 for _ in b._db.scan_iter(match=pat, count=500))
        except Exception as e:
            self._show_error(e)
            return
        dbn = self._db_index(b)
        if n == 0:
            self.status.setText(T("لا توجد مفاتيح مطابقة | nothing matches %s" % pat))
            return
        if not confirm.ask(self, T("delete matching | حذف المطابق"),
                           T("Delete %d key(s) matching «%s» from DB %d? This does not come back. | "
                             "أتريد حذف %d مفتاح مطابق «%s» من قاعدة رقم %d؟ الحذف لا يمكن التراجع عنه."
                             % (n, pat, dbn, n, pat, dbn))):
            return
        try:
            gone = 0
            for k in b._db.scan_iter(match=pat, count=500):
                gone += b._db.delete(k)
        except Exception as e:
            self._show_error(e)
            return
        self._log_write("DELMATCH %s (db %d) -> %d of %d" % (pat, dbn, gone, n))
        self.scan()
        self.status.setText(T("اتحذف %d مفتاح | deleted %d key(s)" % (gone, gone)))

    def save_value(self):
        b = self._backend()
        row = self.keys.currentRow()
        if b is None or row < 0:
            return
        item = self.keys.item(row, 0)
        if item is None:
            return
        key = item.text()
        if getattr(self, "_cur_type", "") != "string":
            self.status.setText(T("التعديل للـstring فقط — هذا النوع للقراءة فقط | "
                                  "editing is for strings only - this type is read-only"))
            return
        val = self.value.toPlainText()
        dbn = self._db_index(b)
        if not confirm.ask(self, T("save value | حفظ القيمة"),
                           T("Overwrite «%s» in DB %d with the text in the box? | "
                             "أتستبدل «%s» في قاعدة رقم %d بالنص الذي في الصندوق؟" % (key, dbn, key, dbn))):
            return
        try:
            b._db.set(key, val)
        except Exception as e:
            self._show_error(e)
            return
        self._log_write("SET %s (db %d) <- %d bytes" % (key, dbn, len(val.encode("utf-8"))))
        self.scan()
        self.status.setText(T("تم الحفظ: %s | saved: %s" % (key, key)))

    def _fit_columns(self):
        """The key column takes the window's width; the rest keep their own size.

        Headers are wider than the values ("ttl_s", "bytes" ran together), and a
        column narrower than its own header clips the title ("bytes" read "tes"),
        so the three narrow columns get a floor. The key column is the one that
        was left short of the window: it stretches now.
        """
        self.keys.resizeColumnsToContents()
        hdr = self.keys.horizontalHeader()
        for c, least in enumerate((200, 90, 80, 80)):
            if c == 0:
                continue
            need = max(least, hdr.sectionSizeHint(c) + 16)
            if self.keys.columnWidth(c) < need:
                self.keys.setColumnWidth(c, need)
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)

    def load_value(self):
        from . import dbstudio as S
        b = self._backend()
        row = self.keys.currentRow()
        if b is None or row < 0:
            return
        item = self.keys.item(row, 0)
        if item is None:
            return
        key = item.text()
        try:
            t, text = S.redis_value(b, key)
        except Exception as e:
            self._show_error(e)
            return
        self.err.setVisible(False)
        self.type_lbl.setText("%s · %s" % (key, t))
        _n = len(text.encode("utf-8"))
        self.len_lbl.setText(T("طول القيمة | value length") + ": %d" % _n)
        self._cur_type = t
        self.value.setPlainText(text)
        # only a string is editable; the other types stay a read-only preview
        self.value.setReadOnly(not (self.write_on.isChecked() and t == "string"))
        self._sync_write_buttons()


class MQPage(QWidget):
    """Kafka / RabbitMQ browser. Uses kafka-python / pika only if installed;
    honest hint otherwise. Read-only peek + publish."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        have_kafka = have_pika = False
        try:
            from .drivers import use
            use('kafka')  # noqa
            have_kafka = True
        except ImportError:
            pass
        try:
            from .drivers import use
            use('pika')  # noqa
            have_pika = True
        except ImportError:
            pass
        if not (have_kafka or have_pika):
            lay.addWidget(_hint(
                "The bundled Kafka/RabbitMQ drivers are missing: reinstall Z Code. | "
                "درايفرات Kafka/RabbitMQ المدمجة ناقصة: أعد تثبيت Z Code."))
            self.ready = False
            return
        self.ready = True
        lay.addWidget(_hint(
            "Peek at topics/queues and publish a message. Credentials are asked each time, "
            "never stored. | اطلع على التوبيكس/الطوابير وانشر رسالة. البيانات السرية تُطلب كل مرة "
            "ولا تُحفظ."))
        # full browser UI lands with the first broker to test against
        lay.addStretch(1)


class DataTabsPanel(QWidget):
    """One Data tool tab: the existing DB client + query builder + ER diagram
    + fake data + MQ browser."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(4)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        head.addWidget(self.tabs, 1)
        # The studio needs the whole screen: a 470 px dock clips the SQL and
        # leaves the results grid two rows tall. This hands the page to a real
        # window (own title, resizable, maximised) and back again on close.
        self.pop_btn = QPushButton("\u29c9")
        self.pop_btn.setObjectName("accent")
        self.pop_btn.setFixedWidth(42)
        self.pop_btn.setToolTip("افتح الاستوديو في نافذة كبيرة | "
                                "open the studio in its own wide window")
        self.pop_btn.clicked.connect(self.pop_out)
        head.addWidget(self.pop_btn, 0)
        lay.addLayout(head)
        self.client = DBPanel()
        self.qb = QueryBuilderPage()
        from .erdcanvas import ErdPage
        self.er = ErdPage(lambda: self.client._backends)   # 3.87.0: real drawn ERD canvas
        self.client.conns_changed = self.er._fill_conns    # keep the connection list fresh
        self.fake = FakeDataPage(lambda: self.client._backends)
        self.mq = MQPage()
        self.mongo = MongoPage(lambda: self.client._backends)
        self.redis = RedisPage(lambda: self.client._backends)
        self.tabs.addTab(self.client, T("Client | عميل"))
        self.tabs.addTab(self.qb, T("Query builder | بناء الاستعلام"))
        self.tabs.addTab(self.er, T("ER diagram | مخطط ER"))
        self.tabs.addTab(self.fake, T("Fake data | بيانات تجريبية"))
        self.tabs.addTab(self.mq, "Kafka/MQ")
        self.tabs.addTab(self.mongo, T("Mongo | تجميع"))
        self.tabs.addTab(self.redis, T("Redis | مفاتيح"))
        # labels built after the startup language pass: split them now so no
        # raw "EN | AR" pair can show while one language is selected
        try:
            from .i18n import apply_language, current_lang
            apply_language(self, current_lang())
        except Exception:
            pass

    # ------------------------------------------------------------ own window
    def pop_out(self):
        """The whole studio page in its own wide window, maximised."""
        from .hub import pop_out_page
        win = pop_out_page(self.window(), self,
                            win_title="Database Studio | استوديو قواعد البيانات",
                            maximize=True)
        if win is not None:
            self.pop_btn.hide()          # it is already in its own window
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(60, lambda: self.client.widen_tree(420))
        return win

    def _on_returned(self):
        """Back in the dock: the pop-out control is useful again."""
        self.pop_btn.show()
