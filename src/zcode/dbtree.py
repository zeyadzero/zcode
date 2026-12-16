"""Object tree for the Database Studio, laid out the way SSMS and MySQL
Workbench lay it out:

    connection (server name and engine)
      Databases                      every database on the server
        database
          Schemas                    engines that have schemas (PostgreSQL, SQL Server)
            schema
              Tables / Views / Routines / Functions / Triggers / Events
                table
                  Columns / Keys / Constraints / Indexes
                    column           name, type, PK, NOT NULL, default

Every group node carries one placeholder child and is filled the first time it
is opened. The fill runs on a worker thread with its own short-lived
connection, so opening a node never freezes the window and never shares a
driver connection with a running query.

Search filters the tree in place (a node stays if it or a descendant matches);
the system toggle hides information_schema, pg_catalog, mysql,
performance_schema and sys.
"""
import os

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem, QHeaderView

from . import icons
from .i18n import T
from .theme import ui as _ui

SYSTEM_SCHEMAS = {"information_schema", "pg_catalog", "pg_toast", "pg_temp_1",
                  "mysql", "performance_schema", "sys", "INFORMATION_SCHEMA",
                  "db_owner", "guest"}

GLYPH = {
    "connection": "servers", "databases": "db", "database": "db",
    "schemas": "box", "schema": "box",
    "tables": "doc", "table": "doc",
    "columns": "outline", "column": "tag",
    "keys": "lock", "key": "lock",
    "constraints": "shield", "constraint": "shield",
    "indexes": "checklist", "index": "checklist",
    "views": "preview", "view": "preview",
    "routines": "run", "routine": "run",
    "functions": "flow", "function": "flow",
    "triggers": "bolt", "trigger": "bolt",
    "events": "clock", "event": "clock",
    "note": "warn",
}


def _esc(v):
    return str(v).replace("'", "''")


def has_schemas(kind):
    return kind in ("PostgreSQL", "SQL Server")


def _rows(b, sql):
    return b.execute(sql)[1]


# --------------------------------------------------------------- listing SQL
def list_schemas(b):
    k = b.kind
    if k == "PostgreSQL":
        return [r[0] for r in _rows(b, "SELECT nspname FROM pg_namespace "
                                        "WHERE nspname NOT LIKE 'pg\\_%' ORDER BY 1")]
    if k == "SQL Server":
        return [r[0] for r in _rows(b, "SELECT name FROM sys.schemas WHERE schema_id < 16384 ORDER BY 1")]
    return []


def list_tables(b, schema):
    k = b.kind
    if k == "PostgreSQL":
        return [r[0] for r in _rows(
            b, "SELECT table_name FROM information_schema.tables WHERE table_schema = '%s' "
               "AND table_type = 'BASE TABLE' ORDER BY 1" % _esc(schema))]
    if k == "MySQL":
        return [r[0] for r in _rows(b, "SHOW FULL TABLES WHERE Table_type = 'BASE TABLE'")]
    if k == "SQL Server":
        return [r[0] for r in _rows(
            b, "SELECT o.name FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
               "WHERE o.type = 'U' AND o.is_ms_shipped = 0 AND s.name = '%s' ORDER BY 1" % _esc(schema))]
    if k == "SQLite":
        return [r[0] for r in _rows(b, "SELECT name FROM sqlite_master WHERE type = 'table' "
                                       "AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
    return b.list_tables()


def list_views(b, schema):
    k = b.kind
    if k == "PostgreSQL":
        return [r[0] for r in _rows(
            b, "SELECT table_name FROM information_schema.views WHERE table_schema = '%s' ORDER BY 1" % _esc(schema))]
    if k == "MySQL":
        return [r[0] for r in _rows(b, "SHOW FULL TABLES WHERE Table_type = 'VIEW'")]
    if k == "SQL Server":
        return [r[0] for r in _rows(
            b, "SELECT o.name FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
               "WHERE o.type = 'V' AND s.name = '%s' ORDER BY 1" % _esc(schema))]
    if k == "SQLite":
        return [r[0] for r in _rows(b, "SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY 1")]
    return []


def list_types(b, schema):
    """Custom types in one schema: enums, composites, domains. PostgreSQL only."""
    if b.kind != "PostgreSQL":
        return []
    return [(r[0], r[1]) for r in _rows(
        b, "SELECT t.typname, t.typtype FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
           "WHERE n.nspname = '%s' AND t.typtype IN ('e','c','d') "
           "AND t.typname NOT LIKE '\\_%%' ORDER BY 1" % _esc(schema))]


def list_sequences(b, schema):
    """Sequence names in one schema. PostgreSQL only - nothing else has them."""
    if b.kind != "PostgreSQL":
        return []
    return [r[0] for r in _rows(
        b, "SELECT sequence_name FROM information_schema.sequences "
           "WHERE sequence_schema = '%s' ORDER BY 1" % _esc(schema))]


def list_matviews(b, schema):
    """Materialized views in one schema. PostgreSQL only - information_schema.views does not list them."""
    if b.kind != "PostgreSQL":
        return []
    return [r[0] for r in _rows(
        b, "SELECT matviewname FROM pg_matviews WHERE schemaname = '%s' ORDER BY 1" % _esc(schema))]


def list_extensions(b):
    """[(name, version)] - installed extensions in the current database. PostgreSQL only."""
    if b.kind != "PostgreSQL":
        return []
    return [(r[0], r[1]) for r in _rows(
        b, "SELECT extname, extversion FROM pg_extension ORDER BY 1")]


def list_roles(b):
    """[(name, superuser, can_login)] - PostgreSQL roles/users. Cluster-wide, so not per schema."""
    if b.kind != "PostgreSQL":
        return []
    return [(r[0], bool(r[1]), bool(r[2])) for r in _rows(
        b, "SELECT rolname, rolsuper, rolcanlogin FROM pg_roles "
           "WHERE rolname NOT LIKE 'pg\_%' ORDER BY 1")]


def list_routines(b, schema):
    """[(name, 'PROCEDURE'|'FUNCTION')] for one schema."""
    k = b.kind
    try:
        if k == "PostgreSQL":
            return [(r[0], r[1]) for r in _rows(
                b, "SELECT routine_name, routine_type FROM information_schema.routines "
                   "WHERE routine_schema = '%s' ORDER BY 1" % _esc(schema))]
        if k == "MySQL":
            return [(r[0], r[1]) for r in _rows(
                b, "SELECT ROUTINE_NAME, ROUTINE_TYPE FROM information_schema.ROUTINES "
                   "WHERE ROUTINE_SCHEMA = DATABASE() ORDER BY 1")]
        if k == "SQL Server":
            return [(r[0], r[1]) for r in _rows(
                b, "SELECT o.name, CASE WHEN o.type = 'P' THEN 'PROCEDURE' ELSE 'FUNCTION' END "
                   "FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
                   "WHERE o.type IN ('P','FN','IF','TF') AND s.name = '%s' ORDER BY 1" % _esc(schema))]
    except Exception:
        pass
    return []


def list_triggers(b, schema):
    """[(name, table, detail)] for one schema."""
    k = b.kind
    try:
        if k == "PostgreSQL":
            return [(r[0], r[1], r[2]) for r in _rows(
                b, "SELECT trigger_name, event_object_table, action_timing || ' ' || event_manipulation "
                   "FROM information_schema.triggers WHERE trigger_schema = '%s' ORDER BY 1" % _esc(schema))]
        if k == "MySQL":
            return [(r[0], r[2], "%s %s" % (r[4], r[1])) for r in _rows(b, "SHOW TRIGGERS")]
        if k == "SQLite":
            return [(r[0], r[1], "") for r in _rows(
                b, "SELECT name, tbl_name, '' FROM sqlite_master WHERE type = 'trigger' ORDER BY 1")]
    except Exception:
        pass
    return []


def list_events(b):
    if b.kind in ("MySQL", "MariaDB"):
        try:
            return [r[0] for r in _rows(
                b, "SELECT EVENT_NAME FROM information_schema.EVENTS "
                   "WHERE EVENT_SCHEMA = DATABASE() ORDER BY 1")]
        except Exception:
            return []
    return []


def list_columns(b, schema, table):
    """[(name, type, notnull, pk, default)]."""
    k = b.kind
    if k == "PostgreSQL":
        rows = _rows(b, "SELECT column_name, data_type, is_nullable, column_default "
                        "FROM information_schema.columns WHERE table_schema = '%s' "
                        "AND table_name = '%s' ORDER BY ordinal_position" % (_esc(schema), _esc(table)))
        pks = set()
        try:
            pks = {r[0] for r in _rows(
                b, "SELECT a.attname FROM pg_index i JOIN pg_attribute a "
                   "ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
                   "WHERE i.indrelid = '\"%s\".\"%s\"'::regclass AND i.indisprimary"
                   % (_esc(schema), _esc(table)))}
        except Exception:
            pass
        return [(r[0], r[1], r[2] == "NO", r[0] in pks, r[3]) for r in rows]
    if k == "MySQL":
        return [(r[0], r[1], r[2] == "NO", r[4] == "PRI", r[3]) for r in _rows(
            b, "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY "
               "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
               "AND TABLE_NAME = '%s' ORDER BY ORDINAL_POSITION" % _esc(table))]
    if k == "SQLite":
        return [(r[1], r[2], bool(r[3]), bool(r[5]), r[4]) for r in
                _rows(b, 'PRAGMA table_info("%s")' % _esc(table))]
    if k == "SQL Server":
        return [(r[0], r[1], not r[2], bool(r[3]), r[4]) for r in _rows(
            b, "SELECT c.name, ty.name, c.is_nullable, "
               "CASE WHEN EXISTS (SELECT 1 FROM sys.index_columns ic JOIN sys.indexes i "
               "ON i.object_id = ic.object_id AND i.index_id = ic.index_id "
               "WHERE i.is_primary_key = 1 AND ic.object_id = c.object_id AND ic.column_id = c.column_id) "
               "THEN 1 ELSE 0 END, dc.definition FROM sys.columns c "
               "JOIN sys.types ty ON ty.user_type_id = c.user_type_id "
               "LEFT JOIN sys.default_constraints dc ON dc.object_id = c.default_object_id "
               "WHERE c.object_id = OBJECT_ID('%s') ORDER BY c.column_id" % _esc("%s.%s" % (schema, table)))]
    return []


def list_keys(b, schema, table):
    """[(kind, name, detail)] - primary key columns and foreign keys."""
    out = []
    for cname, ctype, nn, pk, dflt in list_columns(b, schema, table):
        if pk:
            out.append(("pk", T("PK: %s | مفتاح: %s" % (cname, cname)), ctype))
    k = b.kind
    try:
        if k == "PostgreSQL":
            for r in _rows(b, "SELECT con.conname, pg_get_constraintdef(con.oid) "
                              "FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid "
                              "JOIN pg_namespace n ON n.oid = c.relnamespace "
                              "WHERE con.contype = 'f' AND n.nspname = '%s' AND c.relname = '%s'"
                              % (_esc(schema), _esc(table))):
                out.append(("fk", r[0], r[1]))
        elif k == "MySQL":
            for r in _rows(b, "SELECT CONSTRAINT_NAME, REFERENCED_TABLE_NAME, COLUMN_NAME "
                              "FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA = DATABASE() "
                              "AND TABLE_NAME = '%s' AND REFERENCED_TABLE_NAME IS NOT NULL"
                              % _esc(table)):
                out.append(("fk", r[0], "%s -> %s" % (r[2], r[1])))
    except Exception:
        pass
    return out


def list_constraints(b, schema, table):
    """[(name, type, detail)] - unique, check and exclusion constraints."""
    k = b.kind
    out = []
    try:
        if k == "PostgreSQL":
            for r in _rows(b, "SELECT con.conname, con.contype, pg_get_constraintdef(con.oid) "
                              "FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid "
                              "JOIN pg_namespace n ON n.oid = c.relnamespace "
                              "WHERE n.nspname = '%s' AND c.relname = '%s' ORDER BY 1"
                              % (_esc(schema), _esc(table))):
                out.append((r[0], {"p": "PRIMARY KEY", "f": "FOREIGN KEY", "u": "UNIQUE",
                                   "c": "CHECK", "x": "EXCLUDE"}.get(r[1], r[1]), r[2]))
        elif k == "MySQL":
            for r in _rows(b, "SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE "
                              "FROM information_schema.TABLE_CONSTRAINTS WHERE TABLE_SCHEMA = DATABASE() "
                              "AND TABLE_NAME = '%s' ORDER BY 1" % _esc(table)):
                out.append((r[0], r[1], ""))
    except Exception:
        pass
    return out


def list_indexes(b, schema, table):
    """[(name, columns, unique)]."""
    k = b.kind
    try:
        if k == "PostgreSQL":
            rows = _rows(b, "SELECT i.relname, a.attname, ix.indisunique FROM pg_index ix "
                            "JOIN pg_class i ON i.oid = ix.indexrelid "
                            "JOIN pg_class t ON t.oid = ix.indrelid "
                            "JOIN pg_namespace n ON n.oid = t.relnamespace "
                            "JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey) "
                            "WHERE n.nspname = '%s' AND t.relname = '%s' ORDER BY 1, 2"
                            % (_esc(schema), _esc(table)))
            grouped, order = {}, []
            for name, col, uniq in rows:
                if name not in grouped:
                    grouped[name] = {"cols": [], "uniq": bool(uniq)}
                    order.append(name)
                grouped[name]["cols"].append(col)
            return [(n, ", ".join(grouped[n]["cols"]), grouped[n]["uniq"]) for n in order]
        if k == "MySQL":
            return [(r[2], r[4], not r[1]) for r in _rows(b, 'SHOW INDEX FROM `%s`' % _esc(table))]
        if k == "SQLite":
            out = []
            for r in _rows(b, 'PRAGMA index_list("%s")' % _esc(table)):
                cols = [c[2] for c in _rows(b, 'PRAGMA index_info("%s")' % _esc(r[1]))]
                out.append((r[1], ", ".join(c or "?" for c in cols), bool(r[2])))
            return out
    except Exception:
        pass
    return []


# ------------------------------------------------------------------ the tree
class _Load(QThread):
    """One node's children, fetched off the UI thread."""

    done = pyqtSignal(object, object)

    def __init__(self, item, fn):
        super().__init__()
        self.item, self.fn = item, fn

    def run(self):
        try:
            res = self.fn()
        except Exception as e:                       # reported as a note node
            res = e
        self.done.emit(self.item, res)


class DBTree(QTreeWidget):
    """The studio's object tree. Emits what the panel should open."""

    open_table = pyqtSignal(str, str)          # conn, table (schema-qualified)
    open_object = pyqtSignal(str, str, str, str)   # conn, kind, name, extra
    note = pyqtSignal(str)                     # status line text

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setUniformRowHeights(True)
        self.setExpandsOnDoubleClick(False)
        self.setTextElideMode(Qt.ElideNone)
        # a deep label must stay readable: the column is as wide as its content and the view
        # scrolls sideways instead of cutting the name short
        self.header().setStretchLastSection(False)   # otherwise the last section is forced to the viewport
        self.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollMode(self.ScrollPerPixel)
        self._connector = None                 # name -> fresh connected DBBackend
        self._jobs = set()
        self._hide_system = True
        self._filter = ""
        self._icons = {}
        self._theme = None
        self.itemExpanded.connect(self._expanded)

    # ---------------------------------------------------------- wiring
    def set_connector(self, fn):
        self._connector = fn

    def set_hide_system(self, on):
        self._hide_system = bool(on)
        self._apply_system_filter()
        # a level read while system schemas were hidden has to be read again
        for it in self._loaded_nodes():
            d = it.data(0, Qt.UserRole) or {}
            if d.get("kind") == "schemas":
                self._reload_keep(it)

    def _loaded_nodes(self):
        out = []

        def walk(it):
            for i in range(it.childCount()):
                ch = it.child(i)
                if (ch.data(0, Qt.UserRole) or {}).get("loaded"):
                    out.append(ch)
                walk(ch)
        walk(self.invisibleRootItem())
        return out

    def _apply_system_filter(self):
        def walk(it):
            for i in range(it.childCount()):
                ch = it.child(i)
                d = ch.data(0, Qt.UserRole) or {}
                sys_node = (d.get("schema") in SYSTEM_SCHEMAS
                            or d.get("database") in SYSTEM_SCHEMAS
                            or (ch.text(0) or "") in SYSTEM_SCHEMAS)
                if sys_node:
                    ch.setHidden(self._hide_system)
                walk(ch)
        walk(self.invisibleRootItem())

    def _reload_keep(self, item):
        """Re-read one node and re-open the children that were open before."""
        keep = set()
        for i in range(item.childCount()):
            ch = item.child(i)
            if ch.isExpanded():
                keep.add(ch.text(0))
        d = item.data(0, Qt.UserRole) or {}
        d.pop("loaded", None)
        item.setData(0, Qt.UserRole, d)
        item.takeChildren()
        self._placeholder(item)
        self._pending_keep = getattr(self, "_pending_keep", {})
        self._pending_keep[id(item)] = keep
        self._request(item)
        item.setExpanded(True)

    def set_filter(self, text):
        self._filter = (text or "").strip().lower()
        self._apply_filter()

    # ---------------------------------------------------------- icons
    def _icon(self, glyph):
        key = _ui().get("text", "#ddd")
        ck = (glyph, key)
        if ck not in self._icons:
            try:
                self._icons[ck] = icons.icon(glyph, key, 16)
            except Exception:
                self._icons[ck] = None
        return self._icons[ck]

    def refresh_theme(self):
        self._icons.clear()
        self._repaint_icons(self.invisibleRootItem())

    def _repaint_icons(self, root):
        for i in range(root.childCount()):
            ch = root.child(i)
            d = ch.data(0, Qt.UserRole) or {}
            ic = self._icon(GLYPH.get(d.get("kind") or "note", "doc"))
            if ic is not None:
                ch.setIcon(0, ic)
            self._repaint_icons(ch)

    # ---------------------------------------------------------- building
    def _make(self, label, data, group=False, tip=""):
        it = QTreeWidgetItem([label])
        it.setData(0, Qt.UserRole, data)
        ic = self._icon(GLYPH.get(data.get("kind") or "note", "doc"))
        if ic is not None:
            it.setIcon(0, ic)
        it.setToolTip(0, tip or str(label))     # the full name is always readable on hover
        if group:
            self._placeholder(it)
        return it

    def _placeholder(self, item):
        """One 'loading' child so the node shows an expander before it is opened."""
        ph = QTreeWidgetItem(["\u2026"])
        ph.setData(0, Qt.UserRole, {"kind": "note", "placeholder": True})
        item.addChild(ph)

    def add_connection(self, cfg):
        name = cfg.get("name") or "?"
        label = "%s  (%s)" % (name, cfg.get("type") or "")
        it = self._make(label, {"conn": name, "kind": "connection", "cfg": cfg,
                                "name": name, "type": cfg.get("type"), "node_group": True},
                        group=True, tip=label)
        self.addTopLevelItem(it)
        return it

    def set_connections(self, cfgs):
        self.clear()
        for c in cfgs:
            self.add_connection(c)
        self._apply_filter()

    def connection_item(self, name):
        for i in range(self.topLevelItemCount()):
            it = self.topLevelItem(i)
            d = it.data(0, Qt.UserRole) or {}
            if d.get("conn") == name:
                return it
        return None

    # ---------------------------------------------------------- loading
    def _expanded(self, item):
        d = item.data(0, Qt.UserRole) or {}
        if not d.get("node_group") or d.get("loaded"):
            return
        if item.childCount() == 1 and (item.child(0).data(0, Qt.UserRole) or {}).get("placeholder"):
            pass
        self._request(item)

    def _request(self, item):
        d = item.data(0, Qt.UserRole) or {}
        if self._connector is None:
            return
        conn = d.get("conn")
        spec = dict(d)
        hide = self._hide_system

        def work():
            b = self._connector(conn)
            if b is None:
                raise RuntimeError("no connection")
            try:
                return load_children(b, spec, hide)
            finally:
                try:
                    b.close()
                except Exception:
                    pass

        job = _Load(item, work)
        job.done.connect(self._filled)
        job.finished.connect(lambda j=job: self._jobs.discard(j))
        self._jobs.add(job)
        job.start()

    def refresh_node(self, item):
        d = item.data(0, Qt.UserRole) or {}
        if not d.get("node_group"):
            return
        d.pop("loaded", None)
        item.setData(0, Qt.UserRole, d)
        item.takeChildren()
        self._placeholder(item)
        if item.isExpanded():
            self._request(item)

    def refresh_all(self):
        for i in range(self.topLevelItemCount()):
            self.refresh_node(self.topLevelItem(i))

    def _filled(self, item, rows):
        try:
            if item is None or item.treeWidget() is not self:
                return
        except RuntimeError:
            return
        d = item.data(0, Qt.UserRole) or {}
        d["loaded"] = True
        item.setData(0, Qt.UserRole, d)
        item.takeChildren()
        if isinstance(rows, Exception):
            n = self._make("\u26a0 %s" % rows, {"kind": "note"})
            item.addChild(n)
            # T() resolves the pair to ONE language, so the string it returns has a single
            # %s; passing two arguments raised "not all arguments converted" and the note
            # was never emitted (the error node above still appeared, which hid it).
            # The pair the i18n audit lists is this one: a schema read that fails must say so
            # on the status line, not only inside the node (row 217, 13 Dec).
            self.note.emit(T("schema error: %s | خطأ في المخطط: %s") % rows)
            return
        for r in rows:
            item.addChild(self._make(r["label"], r["data"], r.get("group", False), r.get("tip", "")))
        if not rows:
            item.addChild(self._make(T("(empty) | (فارغ)"), {"kind": "note"}))
        keep = getattr(self, "_pending_keep", {}).pop(id(item), None)
        if keep:
            for i in range(item.childCount()):
                ch = item.child(i)
                if ch.text(0) in keep:
                    ch.setExpanded(True)
        self._apply_system_filter()
        self._apply_filter()

    # ---------------------------------------------------------- filtering
    def _apply_filter(self):
        f = self._filter

        def walk(it):
            label = (it.text(0) or "").lower()
            hit = bool(f) and f in label
            child_hit = False
            for i in range(it.childCount()):
                if walk(it.child(i)):
                    child_hit = True
            show = (not f) or hit or child_hit
            it.setHidden(not show)
            if f and child_hit:
                it.setExpanded(True)
            return show

        for i in range(self.topLevelItemCount()):
            walk(self.topLevelItem(i))

    # ---------------------------------------------------------- activation
    def activate(self, item):
        """Double-click / Enter on a node: connect, drill in, or open an object."""
        d = item.data(0, Qt.UserRole) or {}
        kind = d.get("kind")
        if kind in ("connection", "databases", "schemas"):
            item.setExpanded(True)
            self._expanded(item)
            return
        if kind == "database":
            item.setExpanded(True)
            self._expanded(item)
            return
        if kind == "schema":
            item.setExpanded(True)
            self._expanded(item)
            return
        if kind == "table":
            conn = d.get("conn")
            table = d.get("table")
            if d.get("schema") and d["schema"] != "public" and "." not in table:
                table = "%s.%s" % (d["schema"], table)
            self.open_table.emit(conn, table)
            return
        if kind in ("view", "matview", "routine", "function", "trigger", "event", "sequence", "type",
                    "role", "extension"):
            self.open_object.emit(d.get("conn"), kind, d.get("name"), d.get("table") or "")


def load_children(b, d, hide_system=True):
    """Children of one node, as [{label, data, group, tip}]."""
    kind = d.get("kind")
    conn = d.get("conn")
    schema = d.get("schema") or ("public" if b.kind == "PostgreSQL" else "dbo")
    table = d.get("table")
    out = []

    def grp(name, label, key, **extra):
        data = {"conn": conn, "kind": "group", "group": key, "node_group": True,
                "database": d.get("database"), "schema": schema, "table": table}
        data.update(extra)
        out.append({"label": label, "data": data, "group": True})

    if kind == "connection":
        out.append({"label": T("Databases | قواعد البيانات"),
                    "data": {"conn": conn, "kind": "databases", "node_group": True}, "group": True})
        return out

    if kind == "databases":
        for name in b.list_databases():
            out.append({"label": name,
                        "data": {"conn": conn, "kind": "database", "database": name, "node_group": True},
                        "group": True})
        return out

    if kind == "database":
        db = d.get("database")
        if has_schemas(b.kind):
            out.append({"label": T("Schemas | المخططات"),
                        "data": {"conn": conn, "kind": "schemas", "database": db, "node_group": True},
                        "group": True})
            if b.kind == "PostgreSQL":
                grp("roles", T("Users & Roles | المستخدمون والأدوار"), "roles",
                    database=db, schema=None)
                grp("extensions", T("Extensions | الإضافات"), "extensions",
                    database=db, schema=None)
            return out
        if b.kind in ("MySQL", "MariaDB") and db:
            try:
                b.execute("USE `%s`" % str(db).replace("`", "``"))
            except Exception:
                pass
        # row 357: this list was the MySQL set for every engine, so a SQLite connection showed
        # Routines, Functions and Users & Roles as (empty) - nodes that say "your engine has
        # this and it is empty", which is false for SQLite and sends the user looking for a
        # feature the engine never had. Each engine gets the groups it can actually fill.
        groups = [("tables", T("Tables | الجداول")),
                  ("views", T("Views | العروض"))]
        if b.kind != "SQLite":
            groups.append(("routines", T("Routines | الإجراءات")))
            groups.append(("functions", T("Functions | الدوال")))
        groups.append(("triggers", T("Triggers | المشغّلات")))
        if b.kind in ("MySQL", "MariaDB"):
            groups.append(("events", T("Events | الأحداث")))
        # row 140: users and roles had dialogs but no node, so they were the only objects
        # unreachable from the tree. The group is cluster-wide, so it sits next to the object
        # groups of whichever database is open - and SQLite has no users to list.
        if b.kind != "SQLite":
            groups.append(("users", T("Users & Roles | المستخدمون والأدوار")))
        for key, label in groups:
            grp(key, label, key, database=db, schema=None)
        return out

    if kind == "schemas":
        for s in list_schemas(b):
            if hide_system and s in SYSTEM_SCHEMAS:
                continue
            out.append({"label": s,
                        "data": {"conn": conn, "kind": "schema", "database": d.get("database"),
                                 "schema": s, "node_group": True}, "group": True})
        return out

    if kind == "schema":
        groups = [("tables", T("Tables | الجداول")),
                  ("views", T("Views | العروض")),
                  ("routines", T("Routines | الإجراءات")),
                  ("functions", T("Functions | الدوال")),
                  ("triggers", T("Triggers | المشغّلات"))]
        if b.kind in ("MySQL", "MariaDB"):
            groups.append(("events", T("Events | الأحداث")))
        if b.kind == "PostgreSQL":
            groups.append(("sequences", T("Sequences | التسلسلات")))
            groups.append(("types", T("Types | الأنواع")))
            groups.append(("matviews", T("Materialized views | العروض المحسوبة")))
        for key, label in groups:
            grp(key, label, key)
        return out

    if kind == "group":
        which = d.get("group")
        if which == "tables":
            for t in list_tables(b, schema):
                out.append({"label": t,
                            "data": {"conn": conn, "kind": "table", "database": d.get("database"),
                                     "schema": schema, "table": t, "node_group": True}, "group": True})
        elif which == "views":
            for v in list_views(b, schema):
                out.append({"label": v, "data": {"conn": conn, "kind": "view", "name": v,
                                                 "schema": schema}})
        elif which in ("routines", "functions"):
            for name, rtype in list_routines(b, schema):
                if which == "routines" and rtype != "PROCEDURE":
                    continue
                if which == "functions" and rtype != "FUNCTION":
                    continue
                out.append({"label": name,
                            "data": {"conn": conn, "kind": "routine" if which == "routines" else "function",
                                     "name": name, "rtype": rtype, "schema": schema}})
        elif which == "triggers":
            for name, tbl, detail in list_triggers(b, schema):
                out.append({"label": "%s  (%s)" % (name, tbl) if tbl else name,
                            "data": {"conn": conn, "kind": "trigger", "name": name, "table": tbl,
                                     "schema": schema}, "tip": detail})
        elif which == "types":
            kind_label = {"e": "enum", "c": "composite", "d": "domain"}
            for name, typtype in list_types(b, schema):
                out.append({"label": "%s  (%s)" % (name, kind_label.get(typtype, typtype)),
                            "data": {"conn": conn, "kind": "type", "name": name,
                                     "schema": schema}})
        elif which == "matviews":
            for mv in list_matviews(b, schema):
                out.append({"label": "%s  (matview)" % mv,
                            "data": {"conn": conn, "kind": "matview", "name": mv,
                                     "schema": schema}})
        elif which == "users":
            # row 140: the same dialog the tree could not reach before, now one double-click away
            from . import dbstudio as _ds
            try:
                cols, rows = _ds.list_users(b)
            except Exception as e:
                out.append({"label": T("⚠ cannot list users: %s | تعذّر عرض المستخدمين: %s"
                                       % (e, e)), "data": {"leaf": True}})
                rows = []
            for r in rows:
                nm = str(r[0])
                bits = [str(x) for x in list(r[1:]) if x not in (None, "")]
                out.append({"label": nm, "data": {"conn": conn, "kind": "role", "name": nm},
                            "tip": ", ".join(bits) if bits else nm})
        elif which == "extensions":
            for xname, xver in list_extensions(b):
                out.append({"label": "%s  (%s)" % (xname, xver),
                            "data": {"conn": conn, "kind": "extension", "name": xname,
                                     "version": xver},
                            "tip": "%s %s - double-click lists the objects it installed" % (xname, xver)})
        elif which == "roles":
            for rname, is_super, can_login in list_roles(b):
                bits = []
                if is_super:
                    bits.append("superuser")
                bits.append("login" if can_login else "no login")
                out.append({"label": "%s  (%s)" % (rname, ", ".join(bits)),
                            "data": {"conn": conn, "kind": "role", "name": rname,
                                     "super": is_super, "login": can_login}})
        elif which == "sequences":
            for sq in list_sequences(b, schema):
                out.append({"label": sq, "data": {"conn": conn, "kind": "sequence", "name": sq,
                                                 "schema": schema}})
        elif which == "events":
            for e in list_events(b):
                out.append({"label": e, "data": {"conn": conn, "kind": "event", "name": e}})
        elif which == "columns":
            for cname, ctype, nn, pk, dflt in list_columns(b, schema, table):
                bits = [cname, ctype]
                if pk:
                    bits.append("[PK]")
                bits.append("NOT NULL" if nn else "NULL")
                tip = " ".join(str(x) for x in bits)
                if dflt not in (None, ""):
                    tip += T("  default: %s |   الافتراضي: %s" % (dflt, dflt))
                out.append({"label": "  ".join(str(x) for x in bits),
                            "data": {"conn": conn, "kind": "column", "name": cname,
                                     "ctype": ctype, "pk": pk, "notnull": nn, "default": dflt},
                            "tip": tip})
        elif which == "keys":
            for kk, name, detail in list_keys(b, schema, table):
                out.append({"label": name, "data": {"conn": conn, "kind": "key", "name": name},
                            "tip": detail})
        elif which == "constraints":
            for name, ctype, detail in list_constraints(b, schema, table):
                out.append({"label": "%s  (%s)" % (name, ctype),
                            "data": {"conn": conn, "kind": "constraint", "name": name}, "tip": detail})
        elif which == "indexes":
            for name, cols, uniq in list_indexes(b, schema, table):
                out.append({"label": "%s  (%s)%s" % (name, cols, "  UNIQUE" if uniq else ""),
                            "data": {"conn": conn, "kind": "index", "name": name}, "tip": cols})
        return out

    if kind == "table":
        for key, label in (("columns", T("Columns | الأعمدة")),
                           ("keys", T("Keys | المفاتيح")),
                           ("constraints", T("Constraints | القيود")),
                           ("indexes", T("Indexes | الفهارس"))):
            grp(key, label, key)
        return out

    return out
