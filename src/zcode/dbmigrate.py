"""Structural migrations for the Database Studio (3.92.0).

Every schema change is built as the exact statements first, shown to the
operator in a preview, and only then run. Nothing here touches a server
until run_migration() is called from the preview's apply button.
Logic only, no Qt except the preview dialog at the bottom.
"""
from .dbclient import qident, qtable
from . import confirm

_UNSET = object()

ENGINES_ALTER_COLUMN = ("PostgreSQL", "MySQL", "SQLite")   # SQLite gets a table rebuild (row 224)


def _t(kind, table):
    return qtable(kind, table)


def _i(kind, name):
    return qident(kind, name)


def _lit(value):
    """A DEFAULT literal: keep numbers, keywords and already-quoted text as
    they are, quote everything else."""
    v = str(value).strip()
    up = v.upper()
    if up in ("NULL", "TRUE", "FALSE") or up.startswith("CURRENT_TIMESTAMP") or up.startswith("NOW()"):
        return v
    if v.startswith("'") and v.endswith("'"):
        return v
    try:
        float(v)
        return v
    except ValueError:
        pass
    return "'%s'" % v.replace("'", "''")


def column_meta(backend, table, column):
    """The column's full current definition: type text, not-null, default,
    extra (MySQL AUTO_INCREMENT and friends)."""
    kind = backend.kind
    esc = lambda s: str(s).replace("'", "''")
    if kind == "MySQL":
        rows = backend.execute(
            "SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, EXTRA FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = '%s' AND COLUMN_NAME = '%s'"
            % (esc(table), esc(column)))[1]
        if not rows:
            raise RuntimeError(T("العمود غير موجود: %s | no such column: %s" % (column, column)))
        typ, nul, dflt, extra = rows[0]
        return {"type": typ, "not_null": nul == "NO", "default": dflt, "extra": extra or ""}
    if kind == "PostgreSQL":
        sch, name = backend._split_schema(table, "public")
        rows = backend.execute(
            "SELECT format_type(a.atttypid, a.atttypmod), a.attnotnull, "
            "pg_get_expr(d.adbin, d.adrelid) FROM pg_attribute a "
            "LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
            "WHERE a.attrelid = '%s'::regclass AND a.attname = '%s' AND a.attnum > 0"
            % (esc(_t(kind, table)), esc(column)))[1]
        if not rows:
            raise RuntimeError(T("العمود غير موجود: %s | no such column: %s" % (column, column)))
        typ, notnull, dflt = rows[0]
        return {"type": typ, "not_null": bool(notnull), "default": dflt, "extra": ""}
    if kind == "SQLite":
        rows = backend.execute('PRAGMA table_info("%s")' % table.replace('"', ''))[1]
        for r in rows:
            if r[1] == column:
                return {"type": r[2], "not_null": bool(r[3]), "default": r[4], "extra": ""}
        raise RuntimeError("العمود غير موجود | no such column: %s" % column)
    raise RuntimeError("هذا المحرّك غير مدعوم هنا | this engine is not covered here: %s" % kind)


# ---------------- builders: each returns the statements to run ----------------

def sql_add_column(kind, table, name, typ, not_null=False, default=None):
    if kind == "SQL Server":
        s = "ALTER TABLE %s ADD %s %s" % (_t(kind, table), _i(kind, name), typ)
    else:
        s = "ALTER TABLE %s ADD COLUMN %s %s" % (_t(kind, table), _i(kind, name), typ)
    if not_null:
        s += " NOT NULL"
    if default not in (None, ""):
        s += " DEFAULT %s" % default
    return [s]


def sql_drop_column(kind, table, name):
    return ["ALTER TABLE %s DROP COLUMN %s" % (_t(kind, table), _i(kind, name))]


def sql_rename_column(kind, table, name, new_name):
    if kind == "SQL Server":
        return ["EXEC sp_rename '%s.%s', '%s', 'COLUMN'" % (
            table.replace("'", "''"), name.replace("'", "''"), new_name.replace("'", "''"))]
    return ["ALTER TABLE %s RENAME COLUMN %s TO %s" % (
        _t(kind, table), _i(kind, name), _i(kind, new_name))]


def sql_alter_column(backend, table, column, new_type=None, not_null=None, default=_UNSET):
    """Change a column's type, nullability or default. PostgreSQL gets one
    ALTER COLUMN per change; MariaDB needs the whole definition repeated, so
    the current one is read first and kept unless the caller changes it."""
    kind = backend.kind
    if kind == "SQLite":
        # Row 224: SQLite has no ALTER COLUMN, so the table is rebuilt with the column's
        # definition rewritten and the rows copied across. The statements are returned, not
        # run, so the operator still sees the preview and the change still goes through the
        # same _apply path as every other edit.
        import re
        from . import dbstudio
        head, items, tail = dbstudio._sqlite_parts(backend, table)
        meta = column_meta(backend, table, column)
        typ = new_type or meta["type"]
        nn = meta["not_null"] if not_null is None else bool(not_null)
        dflt = meta["default"] if default is _UNSET else default
        new_items, hit = [], False
        for it in items:
            m = re.match(r'(?is)^\s*("[^"]+"|`[^`]+`|\[[^\]]+\]|\S+)\s+(.*)$', it)
            if m and m.group(1).strip('"`[]') == column:
                hit = True
                raw_name = m.group(1)
                rest = re.sub(r'(?is)\s+NOT\s+NULL', '', m.group(2))
                rest = re.sub(r"(?is)\s+DEFAULT\s+('[^']*'|\"[^\"]*\"|\S+)", '', rest)
                bits = rest.split(None, 1)
                keep_tail = bits[1] if len(bits) > 1 else ''
                rebuilt = "%s %s" % (raw_name, typ)
                if nn:
                    rebuilt += " NOT NULL"
                if dflt not in (None, "", _UNSET):
                    rebuilt += " DEFAULT %s" % _lit(dflt)
                if keep_tail:
                    rebuilt += " " + keep_tail
                new_items.append(rebuilt)
            else:
                new_items.append(it)
        if not hit:
            raise RuntimeError(T("العمود غير موجود: %s | no such column: %s" % (column, column)))
        tmp = table + "__zc_new"
        head2 = re.sub(r'(?is)^(\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?)("[^"]+"|`[^`]+`|\[[^\]]+\]|\S+)',
                       lambda mm: mm.group(1) + qident("SQLite", tmp), head, count=1)
        stmts = ["%s(%s)%s" % (head2, ", ".join(new_items), tail),
                 "INSERT INTO %s SELECT * FROM %s" % (qident("SQLite", tmp), qident("SQLite", table)),
                 "DROP TABLE %s" % qident("SQLite", table),
                 "ALTER TABLE %s RENAME TO %s" % (qident("SQLite", tmp), qident("SQLite", table))]
        extra = [r[0] for r in backend.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name='%s' AND type IN ('index','trigger') AND sql IS NOT NULL"
            % str(table).replace("'", "''"))[1]]
        stmts.extend(extra)
        return stmts
    if kind not in ENGINES_ALTER_COLUMN:
        raise RuntimeError(
            "تغيير نوع عمود غير مدعوم على %s في هذه النسخة (يحتاج إعادة بناء الجدول) | "
            "altering a column type is not supported on %s in this build (it needs a table rebuild)" % (kind, kind))
    if kind == "PostgreSQL":
        out = []
        base = "ALTER TABLE %s ALTER COLUMN %s" % (_t(kind, table), _i(kind, column))
        if new_type:
            out.append("%s TYPE %s" % (base, new_type))
        if not_null is True:
            out.append("%s SET NOT NULL" % base)
        elif not_null is False:
            out.append("%s DROP NOT NULL" % base)
        if default is not _UNSET:
            if default in (None, ""):
                out.append("%s DROP DEFAULT" % base)
            else:
                out.append("%s SET DEFAULT %s" % (base, _lit(default)))
        return out
    meta = column_meta(backend, table, column)
    typ = new_type or meta["type"]
    nn = meta["not_null"] if not_null is None else bool(not_null)
    dflt = meta["default"] if default is _UNSET else default
    s = "ALTER TABLE %s MODIFY COLUMN %s %s" % (_t(kind, table), _i(kind, column), typ)
    s += " NOT NULL" if nn else " NULL"
    if dflt not in (None, ""):
        s += " DEFAULT %s" % _lit(dflt)
    if "auto_increment" in (meta.get("extra") or "").lower():
        s += " AUTO_INCREMENT"
    return [s]


def sql_create_index(backend, table, name, columns, unique=False, method=None, where=None, raw=False):
    from . import dbstudio
    return [dbstudio.index_sql(backend.kind, table, name, columns, unique=unique,
                               method=method, where=where, raw=raw)]


def sql_drop_index(kind, table, name):
    if kind in ("MySQL", "SQL Server"):
        return ["DROP INDEX %s ON %s" % (_i(kind, name), _t(kind, table))]
    return ["DROP INDEX %s" % _i(kind, name)]


SQLITE_REBUILD_WARNING = (
    "إعادة بناء جدول على SQLite: الصفوف تُنسخ إلى جدول جديد، والجدول القديم يُمسح، والقيد الجديد "
    "يتحقق أثناء النسخ. العملية لا تُرجَع بعد ما تبدأ، والقيود الأجنبية تُوقف أثناء البناء وتُرجَع بعده. "
    "| rebuilding a table on SQLite: the rows are copied into a new table, the old table is dropped, and the "
    "new constraint is checked while copying. Once it starts it cannot be undone, and foreign keys are "
    "switched off during the rebuild and switched back on afterwards.")


def sqlite_rebuild_statements(backend, table, extra_items):
    """The exact statements that rebuild one SQLite table with new body items.

    SQLite has no ALTER for constraints, so the table is rebuilt: a new table
    with the same columns plus the new item, the rows copied into it (the copy
    validates them), the old table dropped and the new one renamed back, then
    the indexes and triggers recreated. Returning the text - rather than
    running it - is what makes the rebuild previewable before it starts.
    """
    import re
    from . import dbstudio
    head, items, tail = dbstudio._sqlite_parts(backend, table)
    tmp = table + "__zc_new"
    head2 = re.sub(r'(?is)^(\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?)("[^"]+"|`[^`]+`|\[[^\]]+\]|\S+)',
                   lambda m: m.group(1) + dbstudio.qident("SQLite", tmp), head, count=1)
    create = "%s(%s)%s" % (head2, ", ".join(list(items) + list(extra_items)), tail)
    extra = [r[0] for r in backend.execute(
        "SELECT sql FROM sqlite_master WHERE tbl_name='%s' AND type IN ('index','trigger') AND sql IS NOT NULL"
        % dbstudio._esc(table))[1]]

    def q(n):
        return dbstudio.qident("SQLite", n)

    out = [create,
           "INSERT INTO %s SELECT * FROM %s" % (q(tmp), q(table)),
           "DROP TABLE %s" % q(table),
           "ALTER TABLE %s RENAME TO %s" % (q(tmp), q(table))]
    out += extra
    return out


def is_sqlite_rebuild(statements):
    """True when these statements are a SQLite table rebuild, not plain ALTERs."""
    for s in statements:
        u = s.lstrip().upper()
        if u.startswith("ALTER TABLE") and "__ZC_NEW" in u:
            return True
    return False


def run_sqlite_rebuild(backend, statements):
    """Run a rebuild as one unit: foreign keys off, one transaction, and a
    failure rolls the whole thing back so the old table stays as it was."""
    db = getattr(backend, "_db", None)
    if db is None:
        raise RuntimeError("لا يوجد اتصال | no connection")
    old_iso = db.isolation_level
    db.isolation_level = None
    cur = db.cursor()
    current = None
    try:
        cur.execute("PRAGMA foreign_keys=OFF")
        cur.execute("BEGIN")
        for current in statements:
            cur.execute(current)
        cur.execute("COMMIT")
    except Exception as e:
        try:
            cur.execute("ROLLBACK")
        except Exception:
            pass
        raise RuntimeError("%s\n\n%s" % (e, current))
    finally:
        try:
            cur.execute("PRAGMA foreign_keys=ON")
        except Exception:
            pass
        db.isolation_level = old_iso
    return statements


def sql_add_constraint(backend, table, ctype, name=None, columns=None, expr=None,
                       ref_table=None, ref_cols=None, on_delete=None, on_update=None):
    from . import dbstudio
    kind = backend.kind
    clause = dbstudio._constraint_clause(kind, ctype, name, columns, expr, ref_table,
                                         ref_cols, on_delete, on_update)
    if kind == "SQLite":
        if ctype.upper() == "PRIMARY KEY" and any(
                c[1] == "PRIMARY KEY" for c in dbstudio.list_constraints(backend, table)):
            raise RuntimeError("الجدول عنده مفتاح أساسي بالفعل | the table already has a primary key")
        return sqlite_rebuild_statements(backend, table, [clause])
    return ["ALTER TABLE %s ADD %s" % (_t(kind, table), clause)]


def sql_drop_constraint(kind, table, name, ctype=None):
    if kind == "SQLite":
        raise RuntimeError(
            "مسح قيد على SQLite يعيد بناء الجدول ولا يمكن معاينته قبل التنفيذ | "
            "dropping a constraint on SQLite rebuilds the table and cannot be previewed first")
    t = (ctype or "").upper()
    if kind == "MySQL":
        if "FOREIGN" in t:
            return ["ALTER TABLE %s DROP FOREIGN KEY %s" % (_t(kind, table), _i(kind, name))]
        if "PRIMARY" in t:
            return ["ALTER TABLE %s DROP PRIMARY KEY" % _t(kind, table)]
        return ["ALTER TABLE %s DROP INDEX %s" % (_t(kind, table), _i(kind, name))]
    return ["ALTER TABLE %s DROP CONSTRAINT %s" % (_t(kind, table), _i(kind, name))]


def sql_rename_table(kind, table, new_name):
    if kind == "MySQL":
        return ["RENAME TABLE %s TO %s" % (_t(kind, table), _t(kind, new_name))]
    if kind == "SQL Server":
        return ["EXEC sp_rename '%s', '%s'" % (table.replace("'", "''"), new_name.replace("'", "''"))]
    return ["ALTER TABLE %s RENAME TO %s" % (_t(kind, table), _i(kind, new_name))]


def sql_drop_table(kind, table):
    return ["DROP TABLE %s" % _t(kind, table)]


def sql_truncate(kind, table):
    if kind == "SQLite":
        return ["DELETE FROM %s" % _t(kind, table)]
    return ["TRUNCATE TABLE %s" % _t(kind, table)]


# ---------------- running ----------------

def run_migration(backend, statements):
    """Run the statements in order. PostgreSQL DDL is transactional, so a
    failure leaves the schema untouched; MariaDB commits each statement as it
    goes and cannot undo the earlier ones (the preview says so)."""
    if not statements:
        return []
    db = getattr(backend, "_db", None)
    if db is None:
        raise RuntimeError("لا يوجد اتصال | no connection")
    cur = db.cursor()
    current = None
    try:
        for current in statements:
            cur.execute(current)
        db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        raise RuntimeError("%s\n\n%s" % (e, current))
    return statements


def notes_for(kind):
    if kind == "MySQL":
        return ("MariaDB ينفّذ كل عبارة على حِدة ولا يستطيع التراجع عن ALTER بعد تنفيذه. "
                "راجع النص قبل التطبيق | MariaDB applies each statement on its own and cannot roll an "
                "ALTER back once it ran. Read the text before you apply.")
    if kind == "PostgreSQL":
        return ("PostgreSQL ينفّذ العبارات في معاملة واحدة: لو فشل أي سطر يرجع المخطط كما كان | "
                "PostgreSQL runs these in one transaction: if any line fails the schema is left as it was.")
    return ""


# ---------------- the preview dialog ----------------

def preview_migration(backend, statements, parent=None, title="معاينة الترحيل | migration preview"):
    """Show the exact statements and run them only when the operator applies."""
    import os as _os
    danger = is_sqlite_rebuild(statements)
    runner = run_sqlite_rebuild if danger else run_migration
    if _os.environ.get("ZCODE_MIGRATE_PREVIEW") == "off":
        # Non-interactive runs (tests, CI) must never block on a modal dialog: the
        # same statements run, exactly as if the operator had pressed «تطبيق».
        # Same pattern as ZCODE_RECOVERY=off for the recovery dialog (9925f99).
        try:
            runner(backend, list(statements))
        except Exception as _e:
            print("migration failed (ZCODE_MIGRATE_PREVIEW=off): %s" % _e)
            return False
        return True
    from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                                 QPlainTextEdit, QApplication, QMessageBox)
    from PyQt5.QtGui import QFont
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.resize(760, 420)
    lay = QVBoxLayout(d)
    if danger:
        from .i18n import T as _T
        warn = QLabel(_T(SQLITE_REBUILD_WARNING))
        warn.setWordWrap(True)
        warn.setStyleSheet("color:#a11;font-weight:bold")
        lay.addWidget(warn)
    lay.addWidget(QLabel("سيُنفَّذ هذا النص بالحرف | this is the exact text that will run:"))
    te = QPlainTextEdit("\n".join(s.rstrip().rstrip(";") + ";" for s in statements))
    te.setReadOnly(True)
    f = QFont("DejaVu Sans Mono")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(10)
    te.setFont(f)
    lay.addWidget(te, 1)
    note = notes_for(backend.kind)
    if note:
        lb = QLabel(note)
        lb.setWordWrap(True)
        lay.addWidget(lb)
    row = QHBoxLayout()
    cp = QPushButton("نسخ | copy")
    cp.clicked.connect(lambda: QApplication.clipboard().setText(te.toPlainText()))
    apply_b = QPushButton("أعد بناء الجدول الآن | rebuild the table now" if danger
                         else "تطبيق | apply")
    cancel = QPushButton("إلغاء | cancel")
    row.addWidget(cp)
    row.addStretch(1)
    row.addWidget(apply_b)
    row.addWidget(cancel)
    lay.addLayout(row)
    out = {"ok": False}

    def _apply():
        try:
            runner(backend, list(statements))
        except Exception as e:
            confirm.notice(d, "فشل التنفيذ | migration failed", "%s" % e)
            return
        out["ok"] = True
        d.accept()

    apply_b.clicked.connect(_apply)
    cancel.clicked.connect(d.reject)
    d.exec_()
    return out["ok"]
