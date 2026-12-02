"""SSMS-like DB client: SQLite (built-in), MySQL, PostgreSQL, SQL Server, MongoDB, Redis.
Connections tree + query tabs + results grid + CSV/JSON export.
Passwords are prompted at connect and kept in memory only - never written to disk.
Non-SQLite drivers are optional (pip install --user); missing ones show a hint."""
import csv
import json
import os
import sqlite3
from PyQt5.QtWidgets import (QSizePolicy, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTreeWidget, QTreeWidgetItem, QTabWidget, QPlainTextEdit,
                             QTableWidget, QTableWidgetItem, QFileDialog, QComboBox,
                             QLineEdit, QInputDialog, QSplitter, QHeaderView, QFormLayout,
                             QDialog, QDialogButtonBox, QAbstractItemView)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

CONNS_FILE = os.path.expanduser("~/.zcode/db_connections.json")

DRIVERS = {
    "SQLite": None,
    "MySQL": "pymysql",
    "PostgreSQL": "psycopg2",
    "SQL Server": "pymssql",
    "MongoDB": "pymongo",
    "Redis": "redis",
}
PIP_NAMES = {
    "pymysql": "pymysql", "psycopg2": "psycopg2-binary", "pymssql": "pymssql",
    "pymongo": "pymongo", "redis": "redis",
}


def load_conns():
    try:
        with open(CONNS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_conns(rows):
    os.makedirs(os.path.dirname(CONNS_FILE), exist_ok=True)
    # defense in depth: strip any password-like key before persisting
    clean = [{k: v for k, v in r.items() if "pass" not in k.lower() and "pwd" not in k.lower()}
             for r in rows]
    with open(CONNS_FILE, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=2)
    os.chmod(CONNS_FILE, 0o600)


def driver_missing(dbtype):
    mod = DRIVERS.get(dbtype)
    if mod is None:
        return None
    try:
        __import__(mod)
        return None
    except ImportError:
        apt = {"pymongo": "python3-pymongo", "psycopg2": "python3-psycopg2",
               "pymysql": "python3-pymysql", "redis": "python3-redis"}.get(mod)
        if apt:
            return "sudo apt install %s  (أو | or: pip install --user %s)" % (apt, PIP_NAMES.get(mod, mod))
        return "pip install --user " + PIP_NAMES.get(mod, mod)


class DBBackend:
    """Uniform execute() over the supported engines."""
    def __init__(self, conn_cfg, password=""):
        self.cfg = conn_cfg
        self.password = password
        self.kind = conn_cfg.get("type", "SQLite")
        self._db = None

    def connect(self):
        t = self.kind
        if t == "SQLite":
            self._db = sqlite3.connect(self.cfg.get("path") or ":memory:")
        elif t == "MySQL":
            import pymysql
            self._db = pymysql.connect(host=self.cfg.get("host", "localhost"),
                                       port=int(self.cfg.get("port") or 3306),
                                       user=self.cfg.get("user", ""), password=self.password,
                                       database=self.cfg.get("db") or None, connect_timeout=6)
        elif t == "PostgreSQL":
            import psycopg2
            self._db = psycopg2.connect(host=self.cfg.get("host", "localhost"),
                                        port=int(self.cfg.get("port") or 5432),
                                        user=self.cfg.get("user", ""), password=self.password,
                                        dbname=self.cfg.get("db") or "postgres", connect_timeout=6)
        elif t == "SQL Server":
            import pymssql
            self._db = pymssql.connect(server=self.cfg.get("host", "localhost"),
                                       port=str(self.cfg.get("port") or 1433),
                                       user=self.cfg.get("user", ""), password=self.password,
                                       database=self.cfg.get("db") or "master", login_timeout=6)
        elif t == "MongoDB":
            import pymongo
            uri = "mongodb://"
            if self.cfg.get("user"):
                uri += self.cfg["user"] + (":" + self.password if self.password else "") + "@"
            uri += self.cfg.get("host", "localhost") + ":" + str(self.cfg.get("port") or 27017)
            self._db = pymongo.MongoClient(uri, serverSelectionTimeoutMS=6000)
        elif t == "Redis":
            import redis
            self._db = redis.Redis(host=self.cfg.get("host", "localhost"),
                                   port=int(self.cfg.get("port") or 6379),
                                   password=self.password or None,
                                   db=int(self.cfg.get("db") or 0), socket_timeout=6)
        return self

    def execute(self, query):
        """Return (columns, rows, message)."""
        t = self.kind
        if t == "Redis":
            parts = query.strip().split()
            if not parts:
                return [], [], "أمر فاضي | empty command"
            res = self._db.execute_command(*parts)
            if isinstance(res, dict):
                return ["key", "value"], [(k, v) for k, v in res.items()], ""
            if isinstance(res, (list, tuple, set)):
                return ["value"], [(x,) for x in res], ""
            return ["result"], [(res,)], ""
        if t == "MongoDB":
            db = self._db[self.cfg.get("db") or "test"]
            spec = json.loads(query)
            coll = db[spec.pop("$collection")]
            docs = list(coll.find(spec).limit(500))
            cols = sorted({k for d in docs for k in d})[:20]
            return cols, [[str(d.get(c, "")) for c in cols] for d in docs], ""
        cur = self._db.cursor()
        cur.execute(query)
        if cur.description:
            cols = [d[0] for d in cur.description]
            rows = cur.fetchmany(1000)
            return cols, rows, ""
        self._db.commit()
        return [], [], "%d صف متأثر | rows affected" % (cur.rowcount if cur.rowcount >= 0 else 0)

    def close(self):
        try:
            self._db.close()
        except Exception:
            pass


    # ---------- introspection (pro) ----------
    def list_databases(self):
        t = self.kind
        if t == "SQLite":
            return [os.path.basename(self.cfg.get("path") or ":memory:")]
        if t == "MySQL":
            return [r[0] for r in self.execute("SHOW DATABASES")[1]]
        if t == "PostgreSQL":
            return [r[0] for r in self.execute("SELECT datname FROM pg_database WHERE datistemplate = false")[1]]
        if t == "SQL Server":
            return [r[0] for r in self.execute("SELECT name FROM sys.databases")[1]]
        if t == "MongoDB":
            return self._db.list_database_names()
        if t == "Redis":
            return ["db%d" % int(self.cfg.get("db") or 0)]
        return []

    def list_tables(self):
        t = self.kind
        if t == "SQLite":
            return [r[0] for r in self.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")[1]]
        if t == "MySQL":
            return [r[0] for r in self.execute("SHOW FULL TABLES")[1]]
        if t == "PostgreSQL":
            return [r[0] for r in self.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name")[1]]
        if t == "SQL Server":
            return [r[0] for r in self.execute("SELECT name FROM sys.tables ORDER BY name")[1]]
        if t == "MongoDB":
            return self._db[self.cfg.get("db") or "test"].list_collection_names()
        if t == "Redis":
            return [k.decode() if isinstance(k, bytes) else k
                    for k in self._db.keys("*")[:200]]
        return []

    def list_columns(self, table):
        """Return [(name, type, notnull, pk)]."""
        t = self.kind
        if t == "SQLite":
            rows = self.execute('PRAGMA table_info("%s")' % table.replace('"', ''))[1]
            return [(r[1], r[2], bool(r[3]), bool(r[5])) for r in rows]
        if t == "MySQL":
            rows = self.execute(
                "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY FROM information_schema.COLUMNS "
                "WHERE TABLE_NAME = '%s' ORDER BY ORDINAL_POSITION" % table.replace("'", "''"))[1]
            return [(r[0], r[1], r[2] == "NO", r[3] == "PRI") for r in rows]
        if t == "PostgreSQL":
            rows = self.execute(
                "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
                "WHERE table_name = '%s' ORDER BY ordinal_position" % table.replace("'", "''"))[1]
            pks = {r[0] for r in self.execute(
                "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
                "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = '%s'::regclass AND i.indisprimary" % table.replace("'", "''"))[1]}
            return [(r[0], r[1], r[2] == "NO", r[0] in pks) for r in rows]
        if t == "SQL Server":
            rows = self.execute(
                "SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_NAME = '%s' ORDER BY ORDINAL_POSITION" % table.replace("'", "''"))[1]
            return [(r[0], r[1], r[2] == "NO", False) for r in rows]
        if t == "MongoDB":
            docs = list(self._db[self.cfg.get("db") or "test"][table].find().limit(20))
            keys = sorted({k for d in docs for k in d})
            return [(k, "field", False, k == "_id") for k in keys]
        return []

    def list_indexes(self, table):
        t = self.kind
        try:
            if t == "SQLite":
                out = []
                for r in self.execute('PRAGMA index_list("%s")' % table.replace('"', ''))[1]:
                    cols = [c[2] for c in self.execute('PRAGMA index_info("%s")' % r[1])[1]]
                    out.append((r[1], ", ".join(cols), bool(r[2])))
                return out
            if t == "PostgreSQL":
                return [(r[0], r[1], False) for r in self.execute(
                    "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = '%s'" % table.replace("'", "''"))[1]]
            if t == "MySQL":
                return [(r[2], r[4], not r[1]) for r in self.execute('SHOW INDEX FROM `%s`' % table.replace("`", ""))[1]]
        except Exception:
            pass
        return []

    def explain(self, query):
        t = self.kind
        if t == "SQLite":
            return self.execute("EXPLAIN QUERY PLAN " + query)
        if t == "PostgreSQL":
            return self.execute("EXPLAIN " + query)
        if t == "MySQL":
            return self.execute("EXPLAIN " + query)
        return [], [], "EXPLAIN مش مدعوم هنا | not supported for " + t

    def primary_keys(self, table):
        return [c[0] for c in self.list_columns(table) if c[3]]

    def update_row(self, table, pk_cols, pk_vals, col, new_val):
        where = " AND ".join('"%s" = ?' % c for c in pk_cols) if self.kind == "SQLite" else                 " AND ".join("%s = %%s" % c for c in pk_cols)
        sql = 'UPDATE "%s" SET "%s" = ? WHERE %s' % (table, col, where) if self.kind == "SQLite" else               "UPDATE %s SET %s = %%s WHERE %s" % (table, col, where)
        cur = self._db.cursor()
        cur.execute(sql, [new_val] + list(pk_vals))
        self._db.commit()
        return cur.rowcount

    def insert_row(self, table, cols, vals):
        if self.kind == "SQLite":
            sql = 'INSERT INTO "%s" ("%s") VALUES (%s)' % (table, '", "'.join(cols), ", ".join("?" * len(vals)))
        else:
            sql = "INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(cols), ", ".join(["%s"] * len(vals)))
        cur = self._db.cursor()
        cur.execute(sql, list(vals))
        self._db.commit()
        return cur.rowcount

    def delete_row(self, table, pk_cols, pk_vals):
        ph = "?" if self.kind == "SQLite" else "%s"
        q = '"' if self.kind == "SQLite" else ""
        where = (" AND ".join('%s%s%s = %s' % (q, c, q, ph) for c in pk_cols))
        sql = "DELETE FROM %s%s%s WHERE %s" % (q, table, q, where)
        cur = self._db.cursor()
        cur.execute(sql, list(pk_vals))
        self._db.commit()
        return cur.rowcount


def inserts_sql(table, cols, rows, sqlite_style=True):
    """Build SQL INSERT statements for export."""
    out = []
    q = '"' if sqlite_style else ""
    for r in rows:
        vals = []
        for v in r:
            if v is None:
                vals.append("NULL")
            elif isinstance(v, (int, float)):
                vals.append(str(v))
            else:
                vals.append("'" + str(v).replace("'", "''") + "'")
        out.append("INSERT INTO %s%s%s (%s) VALUES (%s);" % (
            q, table, q, ", ".join(q + str(c) + q for c in cols), ", ".join(vals)))
    return "\n".join(out) + "\n"


def create_table_sql(table, cols, sqlite_style=True):
    """cols: [(name, type, pk, notnull)]."""
    q = '"' if sqlite_style else ""
    defs = []
    for name, typ, pk, nn in cols:
        d = "%s%s%s %s" % (q, name, q, typ or "TEXT")
        if nn:
            d += " NOT NULL"
        if pk:
            d += " PRIMARY KEY"
        defs.append(d)
    return "CREATE TABLE %s%s%s (\n  %s\n);" % (q, table, q, ",\n  ".join(defs))


class QueryTab(QWidget):
    """One query editor tab: SQL editor with schema autocomplete, multi result
    sets, explain, history, saved queries, CSV/JSON/SQL export."""
    def __init__(self, panel, name):
        super().__init__()
        from PyQt5.Qsci import QsciScintilla, QsciLexerSQL, QsciAPIs
        self.panel = panel
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.sql = QsciScintilla()
        lex = QsciLexerSQL()
        from .theme import ui as _ui
        from PyQt5.QtGui import QColor
        lex.setDefaultColor(QColor(_ui()["text"]))
        lex.setDefaultPaper(QColor(_ui()["editor_bg"]))
        self.sql.setLexer(lex)
        self._lex = lex
        self._apis = QsciAPIs(lex)
        for kw in ("SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "GROUP BY",
                   "ORDER BY", "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM",
                   "CREATE TABLE", "ALTER TABLE", "DROP TABLE", "LIMIT", "HAVING", "DISTINCT",
                   "COUNT", "SUM", "AVG", "MAX", "MIN", "EXPLAIN"):
            self._apis.add(kw)
        self._apis.prepare()
        self.sql.setAutoCompletionSource(QsciScintilla.AcsAPIs)
        self.sql.setAutoCompletionThreshold(2)
        self.sql.setAutoCompletionCaseSensitivity(False)
        self.sql.setMarginLineNumbers(0, True)
        self.sql.setMarginWidth(0, "000")
        self.sql.setFolding(QsciScintilla.NoFoldStyle)
        self.sql.setMaximumHeight(150)
        lay.addWidget(self.sql)
        row = QHBoxLayout()
        run = QPushButton("▶ شغّل | Run  Ctrl+Enter")
        run.setObjectName("accent")
        run.clicked.connect(lambda: panel.run_query(self))
        row.addWidget(run)
        ex = QPushButton("Explain | خطة")
        ex.clicked.connect(lambda: panel.explain_query(self))
        row.addWidget(ex)
        save = QPushButton("احفظ الاستعلام | save query")
        save.clicked.connect(lambda: panel.save_query(self))
        row.addWidget(save)
        opensql = QPushButton(".sql ↓")
        opensql.setToolTip("افتح سكريبت SQL | open .sql script")
        opensql.clicked.connect(self.open_sql_file)
        row.addWidget(opensql)
        savesql = QPushButton(".sql ↑")
        savesql.setToolTip("احفظ كسكريبت SQL | save as .sql")
        savesql.clicked.connect(self.save_sql_file)
        row.addWidget(savesql)
        for label, fn in (("CSV", lambda: panel.export(self, "csv")),
                          ("JSON", lambda: panel.export(self, "json")),
                          ("SQL", lambda: panel.export(self, "sql"))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.count = QLabel("")
        row.addWidget(self.count, 1)
        lay.addLayout(row)
        self.results = QTabWidget()
        self.results.setTabsClosable(True)
        self.results.tabCloseRequested.connect(self.results.removeTab)
        lay.addWidget(self.results, 1)
        self._last = ([], [])

    def open_sql_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "افتح | open .sql", "", "SQL (*.sql)")
        if not path:
            return
        with open(path, encoding="utf-8") as f:
            self.sql.setText(f.read())
        self.count.setText("اتفتح ✓ | loaded: " + os.path.basename(path))

    def save_sql_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "احفظ | save .sql", "query.sql", "SQL (*.sql)")
        if not path:
            return
        if not path.lower().endswith(".sql"):
            path += ".sql"
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.sql.text())
        self.count.setText("اتحفظ ✓ | saved: " + os.path.basename(path))

    def seed_autocomplete(self, words):
        try:
            for w in words:
                self._apis.add(w)
            self._apis.prepare()
        except RuntimeError:
            self._apis = QsciAPIs(self._lex)
            for w in words:
                self._apis.add(w)
            self._apis.prepare()

    def query_text(self):
        return self.sql.text().strip()

    def show_result_sets(self, sets, msg=""):
        """sets: [(title, cols, rows)]."""
        self.results.clear()
        total = 0
        for title, cols, rows in sets:
            grid = QTableWidget()
            grid.setAlternatingRowColors(True)
            grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
            grid.setSortingEnabled(True)
            if cols:
                grid.setColumnCount(len(cols))
                grid.setHorizontalHeaderLabels([str(c) for c in cols])
                grid.setRowCount(min(len(rows), 1000))
                for i, r in enumerate(rows[:1000]):
                    for j, v in enumerate(r):
                        it = QTableWidgetItem("" if v is None else str(v))
                        grid.setItem(i, j, it)
                grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            self.results.addTab(grid, title)
            total += len(rows)
            if self._last == ([], []) and cols:
                self._last = (cols, rows)
        self.count.setText(msg or ("%d صف | rows" % total))

    def show_result(self, cols, rows, msg):
        self._last = (cols, rows)
        self.show_result_sets([("نتيجة | result", cols, rows)], msg)


class DataTab(QWidget):
    """Editable table data grid: double-click cell, edit, Save writes UPDATEs by PK."""
    def __init__(self, panel, backend, table):
        super().__init__()
        self.panel, self.backend, self.table = panel, backend, table
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        top.addWidget(QLabel("table: " + table))
        rf = QPushButton("حدّث | refresh")
        rf.clicked.connect(self.reload)
        top.addWidget(rf)
        add = QPushButton("+ صف | row")
        add.clicked.connect(self.add_row)
        top.addWidget(add)
        dele = QPushButton("− امسح الصف | delete")
        dele.clicked.connect(self.delete_row)
        top.addWidget(dele)
        sv = QPushButton("احفظ التعديلات | save")
        sv.setObjectName("accent")
        sv.clicked.connect(self.save_edits)
        top.addWidget(sv)
        self.msg = QLabel("")
        top.addWidget(self.msg, 1)
        lay.addLayout(top)
        self.grid = QTableWidget()
        self.grid.setAlternatingRowColors(True)
        self.grid.itemChanged.connect(self._mark)
        lay.addWidget(self.grid, 1)
        self._dirty = set()
        self._pk = []
        self.reload()

    def reload(self):
        self._dirty = set()
        try:
            cols, rows, _m = self.backend.execute(
                'SELECT * FROM "%s" LIMIT 500' % self.table if self.backend.kind == "SQLite"
                else "SELECT * FROM %s LIMIT 500" % self.table)
        except Exception as e:
            self.msg.setText("خطأ | error: %s" % e)
            return
        self._cols = [str(c) for c in cols]
        self._pk = self.backend.primary_keys(self.table) or (self._cols[:1] if self._cols else [])
        self.grid.blockSignals(True)
        self.grid.setColumnCount(len(self._cols))
        self.grid.setHorizontalHeaderLabels(
            [c + (" [PK]" if c in self._pk else "") for c in self._cols])
        self.grid.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.grid.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
        self.grid.blockSignals(False)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.msg.setText("%d صف | rows — PK: %s" % (len(rows), ", ".join(self._pk) or "?"))

    def _mark(self, item):
        self._dirty.add(item.row())
        self.msg.setText("تعديلات غير محفوظة | unsaved edits")

    def _pk_vals(self, row):
        vals = []
        for c in self._pk:
            it = self.grid.item(row, self._cols.index(c))
            vals.append(it.text() if it else "")
        return vals

    def save_edits(self):
        if not self._pk:
            self.msg.setText("مفيش PK — مش هينفع الحفظ | no PK, edit-in-grid unavailable")
            return
        done = 0
        for row in sorted(self._dirty):
            for j, c in enumerate(self._cols):
                if c in self._pk:
                    continue
                it = self.grid.item(row, j)
                if it is None:
                    continue
                try:
                    done += self.backend.update_row(self.table, self._pk,
                                                    self._pk_vals(row), c, it.text())
                except Exception as e:
                    self.msg.setText("خطأ صف %d | row error: %s" % (row + 1, e))
                    return
        self._dirty = set()
        self.msg.setText("اتحفظ ✓ | saved")
        self.panel.record_history("-- edit %s" % self.table)

    def add_row(self):
        vals = {}
        for c in self._cols:
            v, ok = QInputDialog.getText(self, "صف جديد | new row", c + ":")
            if not ok:
                return
            vals[c] = v
        try:
            self.backend.insert_row(self.table, list(vals), list(vals.values()))
            self.reload()
        except Exception as e:
            self.msg.setText("خطأ | error: %s" % e)

    def delete_row(self):
        row = self.grid.currentRow()
        if row < 0 or not self._pk:
            return
        try:
            self.backend.delete_row(self.table, self._pk, self._pk_vals(row))
            self.reload()
        except Exception as e:
            self.msg.setText("خطأ | error: %s" % e)


def _split_sql(q):
    """Split a script into statements on ; outside quotes/comments (SQLite runs one at a time)."""
    out, buf = [], []
    i, n = 0, len(q)
    in_s = None  # ', ", or `
    while i < n:
        ch = q[i]
        if in_s:
            buf.append(ch)
            if ch == in_s:
                if in_s == "'" and i + 1 < n and q[i + 1] == "'":
                    buf.append(q[i + 1])
                    i += 1
                else:
                    in_s = None
        elif ch in ("'", '"', "`"):
            in_s = ch
            buf.append(ch)
        elif ch == "-" and i + 1 < n and q[i + 1] == "-":
            while i < n and q[i] != "\n":
                buf.append(q[i])
                i += 1
            continue
        elif ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    stmt = "".join(buf).strip()
    if stmt:
        out.append(stmt)
    return out or [q]


HIST_FILE = os.path.expanduser("~/.zcode/db_history.json")
SAVED_FILE = os.path.expanduser("~/.zcode/db_saved_queries.json")


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.chmod(path, 0o600)


class DBPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        self._passwords = {}
        self._backends = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.left_tabs = QTabWidget()
        schema_w = QWidget()
        sl = QVBoxLayout(schema_w)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(QLabel("الاتصالات + المخطط | connections & schema"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(self._connect_item)
        self.tree.itemExpanded.connect(self._expand_item)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        sl.addWidget(self.tree, 1)
        from PyQt5.QtWidgets import QGridLayout
        row = QGridLayout()
        row.setSpacing(4)
        for pos, (label, fn) in enumerate((("+ جديد | add", self._add), ("✕", self._remove),
                          ("اتصل | connect", self._connect_sel),
                          ("open .db | افتح", self._open_db),
                         ("جدول جديد | new table", self._designer))):
            b = QPushButton(label)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(fn)
            row.addWidget(b, pos // 3, pos % 3)
        sl.addLayout(row)
        self.left_tabs.addTab(schema_w, "مخطط | Schema")
        hist_w = QWidget()
        hl = QVBoxLayout(hist_w)
        self.hist_list = QTreeWidget()
        self.hist_list.setHeaderLabels(["Query | الاستعلام"])
        self.hist_list.itemDoubleClicked.connect(self._hist_reuse)
        hl.addWidget(self.hist_list)
        self.left_tabs.addTab(hist_w, "سجل | History")
        saved_w = QWidget()
        svl = QVBoxLayout(saved_w)
        self.saved_list = QTreeWidget()
        self.saved_list.setHeaderLabels(["Name | الاسم", "Query | الاستعلام"])
        self.saved_list.itemDoubleClicked.connect(self._saved_reuse)
        svl.addWidget(self.saved_list)
        self.left_tabs.addTab(saved_w, "محفوظة | Saved")
        ll.addWidget(self.left_tabs, 1)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.tabs.removeTab)
        rl.addWidget(self.tabs, 1)
        self.status = QLabel("دوس مرتين على اتصال | double-click a connection")
        self.status.setWordWrap(True)
        rl.addWidget(self.status)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        left.setMaximumWidth(300)
        self._reload()
        self._reload_hist()
        self._reload_saved()

    # ---------- connections ----------
    def _reload(self):
        self.tree.clear()
        for c in load_conns():
            it = QTreeWidgetItem(["%s (%s)" % (c.get("name", "?"), c.get("type", "?"))])
            it.setData(0, Qt.UserRole, c)
            self.tree.addTopLevelItem(it)

    def _add(self):
        d = QDialog(self)
        d.setWindowTitle("اتصال جديد | new connection")
        f = QFormLayout(d)
        typ = QComboBox()
        typ.addItems(list(DRIVERS))
        name = QLineEdit()
        host = QLineEdit("localhost")
        port = QLineEdit()
        user = QLineEdit()
        db = QLineEdit()
        path = QLineEdit()
        pick = QPushButton("…")
        pick.clicked.connect(lambda: path.setText(
            QFileDialog.getOpenFileName(d, "SQLite file")[0] or path.text()))
        prow = QHBoxLayout()
        prow.addWidget(path, 1)
        prow.addWidget(pick)
        pw = QWidget()
        pw.setLayout(prow)
        f.addRow("الاسم | name", name)
        f.addRow("النوع | type", typ)
        f.addRow("host", host)
        f.addRow("port", port)
        f.addRow("user", user)
        f.addRow("db", db)
        f.addRow("SQLite file", pw)
        res = QLabel("")
        res.setWordWrap(True)
        f.addRow(res)

        def cfg():
            return {"name": name.text() or (path.text() or host.text()),
                    "type": typ.currentText(), "host": host.text(),
                    "port": port.text(), "user": user.text(),
                    "db": db.text(), "path": path.text()}

        def test():
            miss = driver_missing(typ.currentText())
            if miss:
                res.setText("الدرايفر ناقص | driver missing: " + miss)
                return
            pwrd = ""
            if typ.currentText() != "SQLite":
                pwrd, ok = QInputDialog.getText(d, "password | الباسورد",
                                                "password (مش بتتحفظ | never saved):",
                                                QLineEdit.Password)
                if not ok:
                    return
            try:
                b = DBBackend(cfg(), pwrd).connect()
                b.close()
                res.setText("✓ الاتصال شغال | connection works")
            except Exception as e:
                res.setText("✗ %s" % e)

        tb = QPushButton("اختبر | test")
        tb.clicked.connect(test)
        f.addRow(tb)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec_():
            rows = load_conns()
            rows.append(cfg())
            save_conns(rows)
            self._reload()

    def _remove(self):
        it = self.tree.currentItem()
        if not it or it.parent():
            return
        cfg = it.data(0, Qt.UserRole)
        rows = [r for r in load_conns() if r.get("name") != cfg.get("name")]
        save_conns(rows)
        self._reload()

    def _connect_sel(self):
        it = self.tree.currentItem()
        if it and not it.parent():
            self._connect_item(it)

    def _connect_item(self, item, _col=0):
        if item.parent():
            data = item.data(0, Qt.UserRole)
            if isinstance(data, dict) and data.get("table"):
                self.open_table(data["conn"], data["table"])
            return
        cfg = item.data(0, Qt.UserRole)
        if not isinstance(cfg, dict):
            return
        name = cfg.get("name", "?")
        miss = driver_missing(cfg.get("type", "SQLite"))
        if miss:
            self.status.setText("الدرايفر ناقص | driver missing: " + miss)
            return
        if name in self._backends:
            self._populate_schema(item, name)
            return
        pwrd = ""
        if cfg.get("type") != "SQLite":
            pwrd, ok = QInputDialog.getText(self, "password | الباسورد",
                                            name + " password (مش بتتحفظ | never saved):",
                                            QLineEdit.Password)
            if not ok:
                return
        try:
            b = DBBackend(cfg, pwrd).connect()
        except Exception as e:
            self.status.setText("فشل الاتصال | connect failed: %s" % e)
            return
        self._passwords[name] = pwrd  # memory only
        self._backends[name] = b
        self._populate_schema(item, name)
        self.open_query(name)
        self.status.setText("متصل ✓ | connected: " + name)

    def _populate_schema(self, conn_item, name):
        b = self._backends[name]
        conn_item.takeChildren()
        try:
            tables = b.list_tables()
        except Exception as e:
            self.status.setText("schema error: %s" % e)
            return
        for t in tables[:300]:
            ti = QTreeWidgetItem([t])
            ti.setData(0, Qt.UserRole, {"conn": name, "table": t})
            ci = QTreeWidgetItem(["…"])
            ci.setData(0, Qt.UserRole, {"conn": name, "table": t, "cols": True})
            ti.addChild(ci)
            conn_item.addChild(ti)
        conn_item.setExpanded(True)

    def _expand_item(self, item):
        data = item.data(0, Qt.UserRole)
        if not isinstance(data, dict) or not data.get("cols"):
            return
        parent = item.parent()
        name, table = data["conn"], data["table"]
        parent.takeChildren()
        b = self._backends.get(name)
        if not b:
            return
        for cname, ctype, nn, pk in b.list_columns(table)[:80]:
            badge = "  [PK]" if pk else (" *" if nn else "")
            ci = QTreeWidgetItem(["%s %s%s" % (cname, ctype, badge)])
            ci.setData(0, Qt.UserRole, {"leaf": True})
            parent.addChild(ci)
        for iname, icols, uniq in b.list_indexes(table)[:40]:
            ii = QTreeWidgetItem(["idx: %s (%s)%s" % (iname, icols, " uniq" if uniq else "")])
            ii.setData(0, Qt.UserRole, {"leaf": True})
            parent.addChild(ii)

    def _tree_menu(self, pos):
        item = self.tree.itemAt(pos)
        menu = QMenu(self)
        data = item.data(0, Qt.UserRole) if item else None
        if isinstance(data, dict) and data.get("table") and not data.get("cols"):
            menu.addAction("افتح البيانات | open data",
                           lambda: self.open_table(data["conn"], data["table"]))
            menu.addAction("SELECT top 100",
                           lambda: self.run_snippet(data["conn"],
                               'SELECT * FROM "%s" LIMIT 100;' % data["table"]))
            menu.addAction("عدّ الصفوف | count rows",
                           lambda: self.run_snippet(data["conn"],
                               'SELECT COUNT(*) FROM "%s";' % data["table"]))
            menu.addAction("أضف عمود | add column",
                           lambda: self._alter_add_column(data["conn"], data["table"]))
        menu.exec_(self.tree.viewport().mapToGlobal(pos))

    # ---------- tabs ----------
    def open_query(self, conn_name, sql_text=""):
        tab = QueryTab(self, conn_name)
        tab._conn = conn_name
        b = self._backends.get(conn_name)
        if b:
            words = []
            try:
                for t in b.list_tables()[:100]:
                    words.append(t)
                    for c in b.list_columns(t)[:30]:
                        words.append(c[0])
            except Exception:
                pass
            tab.seed_autocomplete(words)
        if sql_text:
            tab.sql.setText(sql_text)
        self.tabs.addTab(tab, conn_name + " #" + str(self.tabs.count() + 1))
        self.tabs.setCurrentWidget(tab)
        return tab

    def open_table(self, conn_name, table):
        b = self._backends.get(conn_name)
        if not b:
            return
        tab = DataTab(self, b, table)
        self.tabs.addTab(tab, table)
        self.tabs.setCurrentWidget(tab)

    def run_snippet(self, conn_name, sql):
        tab = self.open_query(conn_name, sql)
        self.run_query(tab)

    def run_query(self, tab):
        b = self._backends.get(tab._conn)
        if not b:
            return
        q = tab.query_text()
        if not q:
            return
        try:
            if b.kind == "Redis" or b.kind == "MongoDB":
                cols, rows, msg = b.execute(q)
                tab.show_result(cols, rows, msg)
            else:
                sets = []
                stmts = _split_sql(q) if b.kind == "SQLite" else [q]
                n = 0
                for stmt in stmts:
                    cur = b._db.cursor()
                    cur.execute(stmt)
                    while True:
                        if cur.description:
                            cols = [d[0] for d in cur.description]
                            rows = cur.fetchmany(1000)
                            sets.append(("نتيجة %d | result %d" % (n + 1, n + 1), cols, rows))
                        else:
                            sets.append(("متأثر | affected", ["rows"], [(cur.rowcount,)]))
                        n += 1
                        if not getattr(cur, "nextset", lambda: None)():
                            break
                try:
                    b._db.commit()
                except Exception:
                    pass
                tab.show_result_sets(sets or [("result", [], [])])
        except Exception as e:
            tab.show_result([], [], "خطأ | error: %s" % e)
        self.record_history(q)

    def explain_query(self, tab):
        b = self._backends.get(tab._conn)
        if not b:
            return
        q = tab.query_text()
        if not q:
            return
        try:
            cols, rows, msg = b.explain(q)
            tab.show_result_sets([("خطة | plan", cols, rows)], msg)
        except Exception as e:
            tab.show_result([], [], "explain error: %s" % e)

    # ---------- history / saved ----------
    def record_history(self, q):
        hist = _load_json(HIST_FILE, [])
        hist.insert(0, q)
        _save_json(HIST_FILE, hist[:200])
        self._reload_hist()

    def _reload_hist(self):
        self.hist_list.clear()
        for q in _load_json(HIST_FILE, [])[:100]:
            self.hist_list.addTopLevelItem(QTreeWidgetItem([q.replace("\n", " ")[:120]]))

    def _hist_reuse(self, item, _c=0):
        tab = self.tabs.currentWidget()
        if isinstance(tab, QueryTab):
            tab.sql.setText(item.text(0))

    def save_query(self, tab):
        name, ok = QInputDialog.getText(self, "احفظ | save query", "name:")
        if not ok or not name.strip():
            return
        saved = _load_json(SAVED_FILE, {})
        saved[name.strip()] = tab.query_text()
        _save_json(SAVED_FILE, saved)
        self._reload_saved()

    def _reload_saved(self):
        self.saved_list.clear()
        for n, q in _load_json(SAVED_FILE, {}).items():
            self.saved_list.addTopLevelItem(QTreeWidgetItem([n, q.replace("\n", " ")[:80]]))

    def _saved_reuse(self, item, _c=0):
        tab = self.tabs.currentWidget()
        if isinstance(tab, QueryTab):
            saved = _load_json(SAVED_FILE, {})
            tab.sql.setText(saved.get(item.text(0), ""))

    def _open_db(self):
        path, _ = QFileDialog.getOpenFileName(self, "افتح قاعدة | open database", "",
                                              "SQLite (*.db *.sqlite *.sqlite3)")
        if not path:
            return
        name = os.path.basename(path)
        rows = load_conns()
        if not any(r.get("name") == name for r in rows):
            rows.append({"name": name, "type": "SQLite", "path": path})
            save_conns(rows)
        self._reload()
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            cfg = it.data(0, Qt.UserRole)
            if isinstance(cfg, dict) and cfg.get("name") == name:
                self._connect_item(it)
                break

    # ---------- designer ----------
    def _current_backend(self):
        tab = self.tabs.currentWidget()
        name = getattr(tab, "_conn", None) or getattr(getattr(tab, "backend", None), "cfg", {}).get("name")
        if name and name in self._backends:
            return name, self._backends[name]
        if self._backends:
            name = next(iter(self._backends))
            return name, self._backends[name]
        return None, None

    def _designer(self):
        name, b = self._current_backend()
        if not b:
            self.status.setText("اتصل الأول | connect first")
            return
        d = QDialog(self)
        d.setWindowTitle("جدول جديد | new table — " + name)
        f = QFormLayout(d)
        tname = QLineEdit()
        f.addRow("الاسم | name", tname)
        grid = QTableWidget(4, 4)
        grid.setHorizontalHeaderLabels(["Column | العمود", "Type | النوع", "PK", "NOT NULL"])
        f.addRow(grid)
        more = QPushButton("+ عمود | column")
        more.clicked.connect(lambda: grid.setRowCount(grid.rowCount() + 1))
        f.addRow(more)
        res = QLabel("")
        f.addRow(res)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec_() and tname.text().strip():
            cols = []
            for r in range(grid.rowCount()):
                cn = grid.item(r, 0)
                if not cn or not cn.text().strip():
                    continue
                ct = grid.item(r, 1)
                pk = grid.item(r, 2)
                nn = grid.item(r, 3)
                cols.append((cn.text().strip(), (ct.text().strip() if ct else "") or "TEXT",
                             bool(pk and pk.checkState() == Qt.Checked),
                             bool(nn and nn.checkState() == Qt.Checked)))
            if not cols:
                return
            sql = create_table_sql(tname.text().strip(), cols, sqlite_style=(b.kind == "SQLite"))
            try:
                b.execute(sql)
                self.status.setText("اتعمل ✓ | created: " + tname.text())
                top = self.tree.topLevelItem
                for i in range(self.tree.topLevelItemCount()):
                    it = top(i)
                    cfg = it.data(0, Qt.UserRole)
                    if isinstance(cfg, dict) and cfg.get("name") == name:
                        self._populate_schema(it, name)
            except Exception as e:
                self.status.setText("خطأ | error: %s" % e)

    def _alter_add_column(self, conn, table):
        b = self._backends.get(conn)
        if not b:
            return
        col, ok = QInputDialog.getText(self, "عمود جديد | add column",
                                       "name TYPE (e.g. age INTEGER):")
        if not ok or not col.strip():
            return
        q = '"' if b.kind == "SQLite" else ""
        try:
            b.execute("ALTER TABLE %s%s%s ADD COLUMN %s" % (q, table, q, col.strip()))
            self.status.setText("اتضاف ✓ | column added")
        except Exception as e:
            self.status.setText("خطأ | error: %s" % e)

    # ---------- export ----------
    def export(self, tab, fmt):
        cols, rows = tab._last
        if not cols:
            tab.count.setText("مفيش نتايج | no results")
            return
        if fmt == "csv":
            path, _ = QFileDialog.getSaveFileName(self, "CSV", "result.csv", "CSV (*.csv)")
            if not path:
                return
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow([str(c) for c in cols])
                for r in rows:
                    w.writerow(["" if v is None else v for v in r])
        elif fmt == "json":
            path, _ = QFileDialog.getSaveFileName(self, "JSON", "result.json", "JSON (*.json)")
            if not path:
                return
            with open(path, "w", encoding="utf-8") as f:
                json.dump([dict(zip([str(c) for c in cols],
                                    [None if v is None else str(v) for v in r])) for r in rows],
                          f, indent=2, ensure_ascii=False, default=str)
        else:
            table, ok = QInputDialog.getText(self, "SQL inserts", "table name | اسم الجدول:")
            if not ok or not table.strip():
                return
            path, _ = QFileDialog.getSaveFileName(self, "SQL", "result.sql", "SQL (*.sql)")
            if not path:
                return
            with open(path, "w", encoding="utf-8") as f:
                f.write(inserts_sql(table.strip(), [str(c) for c in cols], rows,
                                    sqlite_style=self._backends.get(tab._conn, DBBackend({})).kind == "SQLite"))
        tab.count.setText("اتصدر ✓ | exported: " + os.path.basename(path))
