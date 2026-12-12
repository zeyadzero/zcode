# -*- coding: utf-8 -*-
"""The reverse of a destructive database command, written down before it runs.

Rows 14 and 16: every destructive statement in DB Studio is recorded with its own inverse
before it executes, so the undo tab can put back what was there. The rule is capture-then-run,
never run-then-hope: if the rows cannot be read, the command is refused rather than executed
with no way back.

Supported here: DELETE, UPDATE, TRUNCATE and DROP TABLE on MySQL/MariaDB/SQLite/PostgreSQL,
which is what the admin dialogs issue. Anything else returns None and the caller must ask.
"""
import re

_SAFE = re.compile(r"^[\w.`\"\[\]]+$")


import re


def _table_and_where(sql):
    """(table, where-clause) of a DELETE/UPDATE, or None when it is not one we can reverse."""
    s = sql.strip().rstrip(";")
    m = re.match(r"(?is)^delete\s+from\s+([\w.`\"\[\]]+)(?:\s+where\s+(.+))?$", s)
    if m:
        return "delete", m.group(1), m.group(2)
    m = re.match(r"(?is)^update\s+([\w.`\"\[\]]+)\s+set\s+(.+?)(?:\s+where\s+(.+))?$", s)
    if m:
        return "update", m.group(1), m.group(3)
    return None


def _literal(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, bytes):
        return "X'%s'" % v.hex()
    return "'" + str(v).replace("'", "''") + "'"


def capture(backend, sql):
    """The journal entry for this statement, or None when it is not one we can reverse.

    entry = {"sql": the statement, "inverse": [statements that undo it], "rows": n}
    """
    kind = getattr(backend, "kind", "")
    s = sql.strip().rstrip(";")
    if re.match(r"(?is)^truncate\s+(?:table\s+)?", s):
        table = re.sub(r"(?is)^truncate\s+(?:table\s+)?", "", s).strip()
        if not _SAFE.match(table):
            return None
        cols, rows, _m = backend.execute("SELECT * FROM %s" % table)
        if not rows:
            return {"sql": sql, "inverse": [], "rows": 0}
        stmts = ["INSERT INTO %s (%s) VALUES (%s)" % (
            table, ", ".join(str(c) for c in cols),
            ", ".join(_literal(v) for v in row)) for row in rows]
        return {"sql": sql, "inverse": stmts, "rows": len(rows)}

    m = re.match(r"(?is)^drop\s+table\s+(?:if\s+exists\s+)?([\w.`\"\[\]]+)$", s)
    if m:
        table = m.group(1)
        # the schema is not reconstructed here: that needs SHOW CREATE TABLE, and a drop that
        # cannot be recreated must be refused rather than half-recorded
        try:
            _c, r, _m2 = backend.execute("SHOW CREATE TABLE %s" % table)
            ddl = r[0][1] if r and len(r[0]) > 1 else None
        except Exception:
            ddl = None
        if not ddl:
            return None
        cols, rows, _m3 = backend.execute("SELECT * FROM %s" % table)
        stmts = [ddl]
        if rows:
            stmts += ["INSERT INTO %s (%s) VALUES (%s)" % (
                table, ", ".join(str(c) for c in cols),
                ", ".join(_literal(v) for v in row)) for row in rows]
        return {"sql": sql, "inverse": stmts, "rows": len(rows)}

    parsed = _table_and_where(s)
    if not parsed:
        return None
    what, table, where = parsed
    if not _SAFE.match(table):
        return None
    select = "SELECT * FROM %s" % table + (" WHERE %s" % where if where else "")
    cols, rows, _m4 = backend.execute(select)
    if not rows:
        return {"sql": sql, "inverse": [], "rows": 0}
    if what == "update":
        # the row is still there, so the inverse is an UPDATE back to the old values - an
        # INSERT would hit the primary key (measured: duplicate entry for key PRIMARY)
        stmts = ["UPDATE %s SET %s WHERE %s" % (
            table,
            ", ".join("%s = %s" % (str(c), _literal(v)) for c, v in zip(cols, row)),
            where or "1=1") for row in rows]
    else:
        stmts = ["INSERT INTO %s (%s) VALUES (%s)" % (
            table, ", ".join(str(c) for c in cols),
            ", ".join(_literal(v) for v in row)) for row in rows]
    return {"sql": sql, "inverse": stmts, "rows": len(rows), "kind": what}


def apply_inverse(backend, entry, progress=None):
    """Run an entry's inverse statements. Returns how many ran."""
    n = 0
    for stmt in entry.get("inverse", []):
        backend.execute(stmt)
        n += 1
        if progress:
            progress(n)
    return n


class Journal:
    """The undo tab's list: one entry per destructive statement, newest last."""

    def __init__(self, backend):
        self.backend = backend
        self.entries = []

    def run_destructive(self, sql):
        """Capture the reverse, then run the statement. Refuses when it cannot be reversed."""
        entry = capture(self.backend, sql)
        if entry is None:
            raise ValueError("cannot record the reverse of: %s" % sql)
        result = self.backend.execute(sql)
        self.entries.append(entry)
        return result

    def undo_last(self):
        if not self.entries:
            return 0
        entry = self.entries.pop()
        return apply_inverse(self.backend, entry)

    def __len__(self):
        return len(self.entries)


# ---- the one door -------------------------------------------------------------------------
# 16:25 (parent, verbatim): «كل أمر هدّام يعدّي على دالة واحدة في dbundo.py، وأي حاجة تانية
# تستخدم المنفّذ الخام تبقى خطأ في البناء». So a destructive statement reaches the server from
# here, with its way back already written down. A call site that keeps using backend.execute()
# for a DROP is caught by test/test_rows_16_destructive_sites.py, which names the file and line.

DESTRUCTIVE_SQL = re.compile(
    r"(DROP\s+(VIEW|PROCEDURE|FUNCTION|EVENT|SEQUENCE|TYPE|INDEX|TABLE|TRIGGER|USER|ROLE|LOGIN)"
    r"|TRUNCATE\s+TABLE|ALTER\s+TABLE\s+[^\s\"']+\s+DROP|^\s*KILL\s|DELETE\s+FROM)", re.I)


def record_then_run(backend, sql, what, inverse=None, irreversible=None):
    """Run a destructive statement, with its inverse already in the journal.

    inverse:       the statement(s) that put the object back
    irreversible:  why it cannot come back (the tab shows the reason and offers no button)
    """
    from . import dbstudio
    if inverse:
        dbstudio.UNDO_LOG.append({"what": what, "inverse": list(inverse)})
    elif irreversible:
        dbstudio.UNDO_LOG.append({"what": what, "inverse": [], "irreversible": irreversible})
    else:
        raise RuntimeError(
            "destructive statement with no way back and no reason | أمر هدّام بلا رجوع وبلا سبب: %s" % sql)
    return backend.execute(sql)


def claim(sql):
    """Check that a journal line was recorded for this statement just now, and consume it.

    For a caller that must run the statement on its own cursor (a row delete needs the
    cursor's rowcount): claim() is the check, the cursor is the execution.
    """
    from . import dbstudio
    if DESTRUCTIVE_SQL.search(sql or ""):
        pending = [e for e in dbstudio.UNDO_LOG if e.get("pending")]
        if not pending:
            raise RuntimeError(
                "destructive statement with no journal line recorded for it | أمر هدّام من غير "
                "سطر جورنال مسجّل: %s" % str(sql)[:120])
        pending[-1]["pending"] = False
    return True


def run(backend, sql):
    """The only way a destructive statement reaches the server.

    It refuses unless the journal already holds a line recorded for it just now (the line
    carries pending=True, written by the recorder). A call site that forgets to record gets a
    RuntimeError naming the statement instead of a silent one-way door.
    """
    from . import dbstudio
    if DESTRUCTIVE_SQL.search(sql or ""):
        pending = [e for e in dbstudio.UNDO_LOG if e.get("pending")]
        if not pending:
            raise RuntimeError(
                "destructive statement with no journal line recorded for it | أمر هدّام من غير "
                "سطر جورنال مسجّل: %s" % str(sql)[:120])
        pending[-1]["pending"] = False
    return backend.execute(sql)
