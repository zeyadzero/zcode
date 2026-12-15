"""Undo records for destructive schema changes in DB Studio (row 13).

The table designer can drop a column, and until now that was the one action with no
way back inside the app: the only rollback was a script the operator wrote himself.
This keeps a record of every destructive statement the designer runs, with the
statements that put the object back.

Two decisions, both written here because they decide what the record is worth:

* The record lives in the app's own state file, keyed by the connection name, not
  next to the database. A sidecar beside the file only exists for a local SQLite
  database; a record whose location depends on the engine is a bug waiting for the
  first remote connection.
* A record that restores the column's shape is not the same as one that restores its
  data. Each record says which it is in `restores`, and the confirmation the operator
  reads before the drop says the same thing in plain words. A column that comes back
  empty is never described as "undone".
"""
import datetime
import json
import os
import uuid

from . import dbmigrate
from .i18n import rows_ar

STATE_FILE = os.path.expanduser("~/.zcode/db_ddl_undo.json")
KEEP = 100          # records kept on disk
DATA_LIMIT = 200    # rows captured for a data restore, per drop


def _path():
    return STATE_FILE


def load():
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(records):
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records[-KEEP:], f, ensure_ascii=False, indent=1)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def record(conn, table, what, statements, undo, restores, note=""):
    """Store what ran and what puts it back. Called BEFORE the statements run, so a
    crash after the change still leaves the way back on disk."""
    rec = {
        # two drops in the same second share (conn, at, what), and mark_undone matched on
        # that triple: restoring one record marked the other undone too, so it vanished
        # from the screen while its change was still in place. A uid per record ends it.
        "uid": uuid.uuid4().hex,
        "conn": conn,
        "table": table,
        "what": what,
        "at": datetime.datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "statements": list(statements or []),
        "undo": list(undo or []),
        "restores": restores,          # "structure+data" or "structure"
        "note": note,
    }
    records = load()
    records.append(rec)
    save(records)
    return rec


def pending(conn=None):
    """Records whose undo has not been run from the app, newest first."""
    out = [r for r in load() if not r.get("undone_at")]
    if conn is not None:
        out = [r for r in out if r.get("conn") == conn]
    return list(reversed(out))


def mark_undone(rec):
    records = load()
    uid = rec.get("uid")
    for r in records:
        same = (r.get("uid") == uid) if uid else (
            (r.get("conn"), r.get("at"), r.get("what")) ==
            (rec.get("conn"), rec.get("at"), rec.get("what")))
        if same:
            r["undone_at"] = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
    save(records)


def _pk_columns(backend, table):
    try:
        return [row[0] for row in backend.list_columns(table) if row[3]]
    except Exception:
        return []


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, bytes):
        return "X'%s'" % value.hex()
    return "'%s'" % str(value).replace("'", "''")


def capture_drop_column(backend, table, column, limit=DATA_LIMIT):
    """What it takes to put this column back: its definition, and its values when the
    table has a primary key and the column holds no more than `limit` rows.

    Returns (undo_statements, restores, note).
    """
    meta = dbmigrate.column_meta(backend, table, column)
    kind = backend.kind
    add = dbmigrate.sql_add_column(kind, table, column, meta["type"],
                                   meta.get("not_null", False), meta.get("default"))
    undo = list(add)
    note = ""
    pk = _pk_columns(backend, table)
    if not pk:
        note = ("الجدول مفيهوش مفتاح أساسي، فالبيانات مش مضمونة الرجوع | "
                "the table has no primary key, so the data cannot be matched back")
        return undo, "structure", note
    sel = "SELECT %s, %s FROM %s" % (
        ", ".join(dbmigrate._i(kind, c) for c in pk), dbmigrate._i(kind, column),
        dbmigrate._t(kind, table))
    try:
        rows = backend.execute(sel)[1]
    except Exception as e:
        return undo, "structure", "مقدرتش أقرا القيم: %s | could not read the values: %s" % (e, e)
    if len(rows) > limit:
        note = ("الصفوف أكتر من %d، فالبيانات مش هترجع — الشكل بس | "
                "more than %d rows, so only the shape comes back" % (limit, limit))
        return undo, "structure", note
    where = " AND ".join("%s = %s" % (dbmigrate._i(kind, c), "%s") for c in pk)
    for row in rows:
        keys, value = row[:len(pk)], row[len(pk)]
        if value is None:
            continue
        stmt = "UPDATE %s SET %s = %s WHERE %s" % (
            dbmigrate._t(kind, table), dbmigrate._i(kind, column), _literal(value), where)
        # the key values go in as literals, one statement per row, so the record is
        # readable and can be run by hand if the app is gone
        undo.append(stmt % tuple(_literal(k) for k in keys))
    note = "%s هيرجع بقيمه | %d row(s) come back with their values" % (rows_ar(len(rows)), len(rows))
    note = note.replace("%d" % len(rows), "%d" % len(rows))
    return undo, "structure+data", note


def capture_drop_index(backend, table, name):
    """The index's own definition, so undo can create it again exactly."""
    kind = backend.kind
    try:
        if kind == "PostgreSQL":
            rows = backend.execute("SELECT pg_get_indexdef('%s'::regclass)"
                                   % str(name).replace("'", "''"))[1]
            if rows and rows[0][0]:
                return [rows[0][0]], "structure+data", "تعريف الفهرس اتحفظ | the index definition is kept"
        elif kind == "SQLite":
            rows = backend.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name='%s'"
                                   % str(name).replace("'", "''"))[1]
            if rows and rows[0][0]:
                return [rows[0][0]], "structure+data", "تعريف الفهرس اتحفظ | the index definition is kept"
    except Exception as e:
        return [], "structure", "مقدرتش أقرا تعريف الفهرس: %s | could not read the index definition: %s" % (e, e)
    return [], "structure", "المحرّك مش بيرجّع تعريف الفهرس | this engine does not hand back the index definition"


def capture_drop_constraint(backend, table, name, ctype=""):
    """The constraint's definition, rebuilt as an ADD CONSTRAINT for undo."""
    kind = backend.kind
    if kind == "PostgreSQL":
        try:
            rows = backend.execute(
                "SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c "
                "JOIN pg_class t ON t.oid = c.conrelid "
                "WHERE t.relname = '%s' AND c.conname = '%s'"
                % (str(table).replace("'", "''").split(".")[-1], str(name).replace("'", "''")))[1]
            if rows and rows[0][0]:
                stmt = "ALTER TABLE %s ADD CONSTRAINT %s %s" % (
                    dbmigrate._t(kind, table), dbmigrate._i(kind, name), rows[0][0])
                return [stmt], "structure+data", "تعريف القيد اتحفظ | the constraint definition is kept"
        except Exception as e:
            return [], "structure", "مقدرتش أقرا تعريف القيد: %s | could not read the constraint definition: %s" % (e, e)
    return [], "structure", "المحرّك مش بيرجّع تعريف القيد | this engine does not hand back the constraint definition"


def capture_truncate(backend, table, limit=DATA_LIMIT):
    """Every row as an INSERT, so a truncated table can come back."""
    kind = backend.kind
    try:
        cols = [r[0] for r in backend.list_columns(table)]
    except Exception as e:
        return [], "structure", "مقدرتش أقرا الأعمدة: %s | could not read the columns: %s" % (e, e)
    sel = "SELECT %s FROM %s" % (", ".join(dbmigrate._i(kind, c) for c in cols), dbmigrate._t(kind, table))
    try:
        rows = backend.execute(sel)[1]
    except Exception as e:
        return [], "structure", "مقدرتش أقرا الصفوف: %s | could not read the rows: %s" % (e, e)
    if len(rows) > limit:
        return [], "structure", ("الصفوف أكتر من %d فمش هتترجع — الشكل بس | "
                                 "more than %d rows, so they do not come back" % (limit, limit))
    undo = []
    for row in rows:
        vals = ", ".join(_literal(v) for v in row)
        undo.append("INSERT INTO %s (%s) VALUES (%s)" % (
            dbmigrate._t(kind, table), ", ".join(dbmigrate._i(kind, c) for c in cols), vals))
    note = "%s هيرجع | %d row(s) come back" % (rows_ar(len(rows)), len(rows))
    return undo, "structure+data", note


def capture_create_table(backend, table, limit=DATA_LIMIT):
    """A CREATE TABLE built from the server's own column list, so a dropped table can
    be rebuilt before its rows go back in."""
    kind = backend.kind
    cols = backend.list_columns(table)
    parts = []
    for name, typ, not_null, pk in cols:
        piece = "%s %s" % (dbmigrate._i(kind, name), typ)
        if not_null:
            piece += " NOT NULL"
        parts.append(piece)
    pk_cols = [c[0] for c in cols if c[3]]
    if pk_cols:
        parts.append("PRIMARY KEY (%s)" % ", ".join(dbmigrate._i(kind, c) for c in pk_cols))
    return ["CREATE TABLE %s (%s)" % (dbmigrate._t(kind, table), ", ".join(parts))]

def capture_table_extras(backend, table, skip=()):
    """The indexes and constraints hanging off a table, so dropping the table does not
    quietly take them with it and bring back a table that only looks like the old one.

    The primary key is not here: capture_create_table rebuilds it with the table, and a
    second copy of it would fail on the way back. Returns (statements, note).
    """
    kind = backend.kind
    t = str(table).split(".")[-1].replace("'", "''")
    stmts, idx_n, con_n = [], 0, 0
    if kind == "PostgreSQL":
        try:
            cons = backend.execute(
                "SELECT c.conname, pg_get_constraintdef(c.oid) FROM pg_constraint c "
                "JOIN pg_class t ON t.oid = c.conrelid "
                "WHERE t.relname = '%s' AND c.contype <> 'p'" % t)[1]
        except Exception as e:
            return [], "مقدرتش أقرا القيود: %s | could not read the constraints: %s" % (e, e)
        for name, definition in cons:
            if str(name) in skip:
                continue
            stmts.append("ALTER TABLE %s ADD CONSTRAINT %s %s" % (
                dbmigrate._t(kind, table), dbmigrate._i(kind, name), definition))
            con_n += 1
        try:
            idx = backend.execute(
                "SELECT pg_get_indexdef(i.indexrelid) FROM pg_index i "
                "JOIN pg_class t ON t.oid = i.indrelid "
                "WHERE t.relname = '%s' AND NOT i.indisprimary "
                "AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = i.indexrelid)"
                % t)[1]
        except Exception as e:
            return stmts, ("قيود اتحفظت: %d، والفهارس مقدرتش أقراها: %s | %d constraint(s) kept, "
                           "indexes could not be read: %s" % (con_n, e, con_n, e))
        for row in idx:
            if row[0]:
                stmts.append(row[0])
                idx_n += 1
    elif kind == "SQLite":
        try:
            idx = backend.execute(
                "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='%s' "
                "AND sql IS NOT NULL" % t)[1]
        except Exception as e:
            return [], "مقدرتش أقرا الفهارس: %s | could not read the indexes: %s" % (e, e)
        for row in idx:
            if row[0]:
                stmts.append(row[0])
                idx_n += 1
        # SQLite keeps UNIQUE/CHECK/FOREIGN KEY inside the table's own CREATE statement,
        # so the columns alone do not carry them. Say so instead of pretending.
        if con_n == 0:
            return stmts, ("فهارس اتحفظت: %d؛ القيود في SQLite جوه تعريف الجدول نفسه "
                           "| %d index(es) kept; SQLite keeps constraints inside the table "
                           "definition itself" % (idx_n, idx_n))
    else:
        return [], "المحرّك مش بيرجّع تعريفات الفهارس والقيود | this engine does not hand back index and constraint definitions"
    return stmts, "فهارس %d وقيود %d هيرجعوا | %d index(es) and %d constraint(s) come back" % (
        idx_n, con_n, idx_n, con_n)

def mark_redone(rec):
    """The record's change was made again on purpose, so it is not redo-able twice."""
    records = load()
    uid = rec.get("uid")
    for r in records:
        same = (r.get("uid") == uid) if uid else (
            (r.get("conn"), r.get("at"), r.get("what")) ==
            (rec.get("conn"), rec.get("at"), rec.get("what")))
        if same:
            r["redone_at"] = datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
            # the change is in place again, so the way back is available again too. Leaving
            # undone_at set would have told the screen the change was undone while it was
            # not, which is the one thing this file exists to prevent.
            r.pop("undone_at", None)
    save(records)


def redoable(conn=None):
    """Records that were undone and whose change can be made again, newest first.

    Redo re-runs the statements the record captured, so it is a destructive change in its
    own right: the screen that offers it says what goes, exactly like the first time.
    """
    out = [r for r in load() if r.get("undone_at") and not r.get("redone_at")]
    if conn is not None:
        out = [r for r in out if r.get("conn") == conn]
    return list(reversed(out))

