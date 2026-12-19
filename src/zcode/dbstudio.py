"""Data studio layer I (3.86.0): import and transfer logic, no Qt.

  read_source(path)         -> (columns, rows) from a CSV, TSV or JSON file
  infer_types(columns, rows)-> {column: "INTEGER" | "REAL" | "TEXT"}
  create_table_ddl(kind, table, columns, types)
  import_rows(backend, table, columns, rows, create=True, types=None)
  transfer_table(src_backend, dst_backend, table, dst_table=None, limit=None)

Works on the SQL engines through DBBackend (DB-API cursors): SQLite, MySQL,
PostgreSQL, SQL Server. Values are always bound as parameters, identifiers are
always quoted per engine. Nothing is stored; passwords stay in the backend.
"""
import csv
import json
import os

from .dbclient import qident, qtable
from . import dbundo
from .i18n import T, rows_ar# compare_data builds its note with T(); it was used without an import and raised NameError

PLACEHOLDER = {"SQLite": "?", "MySQL": "%s", "PostgreSQL": "%s", "SQL Server": "%s"}
TYPE_NAMES = {
    "SQLite": {"INTEGER": "INTEGER", "REAL": "REAL", "TEXT": "TEXT"},
    "MySQL": {"INTEGER": "BIGINT", "REAL": "DOUBLE", "TEXT": "TEXT"},
    "PostgreSQL": {"INTEGER": "BIGINT", "REAL": "DOUBLE PRECISION", "TEXT": "TEXT"},
    "SQL Server": {"INTEGER": "BIGINT", "REAL": "FLOAT", "TEXT": "NVARCHAR(MAX)"},
}


def read_source(path):
    """Return (columns, rows). CSV/TSV use the first row as the header; JSON
    must be a list of flat objects (or {"rows": [...]}). Rows are lists."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data = data.get("rows") or data.get("data") or []
        if not isinstance(data, list) or not data:
            raise ValueError("JSON must be a non-empty list of objects")
        cols = []
        for d in data:
            if not isinstance(d, dict):
                raise ValueError("JSON rows must be objects")
            for k in d:
                if k not in cols:
                    cols.append(k)
        rows = []
        for d in data:
            rows.append([_flat(d.get(c)) for c in cols])
        return cols, rows
    delim = "\t" if ext in (".tsv", ".tab") else ","
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        if ext not in (".tsv", ".tab"):
            try:
                delim = csv.Sniffer().sniff(f.read(4096), delimiters=",;\t|").delimiter
            except csv.Error:
                delim = ","
            f.seek(0)
        rd = csv.reader(f, delimiter=delim)
        try:
            header = next(rd)
        except StopIteration:
            raise ValueError("file is empty")
        cols = _unique([(h or "col%d" % (i + 1)).strip() for i, h in enumerate(header)])
        rows = []
        for r in rd:
            if not any(x.strip() for x in r):
                continue
            r = (r + [""] * len(cols))[:len(cols)]
            rows.append([None if x == "" else x for x in r])
    return cols, rows


def _flat(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return v


def _unique(names):
    seen, out = {}, []
    for n in names:
        k = n
        i = 2
        while k in seen:
            k = "%s_%d" % (n, i)
            i += 1
        seen[k] = True
        out.append(k)
    return out


def _kind_of(v):
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return "INTEGER"
    if isinstance(v, int):
        return "INTEGER"
    if isinstance(v, float):
        return "REAL"
    s = str(v).strip()
    try:
        int(s)
        return "INTEGER" if not (len(s) > 1 and s[0] == "0" and s.isdigit()) else "TEXT"
    except ValueError:
        pass
    try:
        float(s)
        return "REAL"
    except ValueError:
        return "TEXT"


def infer_types(columns, rows):
    out = {}
    for i, c in enumerate(columns):
        kinds = {_kind_of(r[i]) for r in rows if i < len(r)} - {None}
        if not kinds:
            out[c] = "TEXT"
        elif kinds == {"INTEGER"}:
            out[c] = "INTEGER"
        elif kinds <= {"INTEGER", "REAL"}:
            out[c] = "REAL"
        else:
            out[c] = "TEXT"
    return out


def create_table_ddl(kind, table, columns, types):
    names = TYPE_NAMES[kind]
    cols = ", ".join("%s %s" % (qident(kind, c), names[types.get(c, "TEXT")]) for c in columns)
    return "CREATE TABLE %s (%s)" % (qtable(kind, table), cols)


def _convert(v, t):
    if v is None:
        return None
    if t == "INTEGER":
        return int(str(v).strip())
    if t == "REAL":
        return float(str(v).strip())
    return v if isinstance(v, str) else str(v)


def import_rows(backend, table, columns, rows, create=True, types=None, batch=500):
    """Insert rows into table (creating it when create=True). Runs in one
    transaction: any failure rolls everything back and raises. Returns the
    number of rows inserted."""
    kind = backend.kind
    if kind not in PLACEHOLDER:
        raise ValueError("import supports SQL engines only (%s)" % kind)
    types = types or infer_types(columns, rows)
    ph = PLACEHOLDER[kind]
    sql = "INSERT INTO %s (%s) VALUES (%s)" % (
        qtable(kind, table), ", ".join(qident(kind, c) for c in columns),
        ", ".join([ph] * len(columns)))
    cur = backend._db.cursor()
    try:
        if create:
            cur.execute(create_table_ddl(kind, table, columns, types))
        n = 0
        for i in range(0, len(rows), batch):
            chunk = [[_convert(v, types.get(c, "TEXT")) for v, c in zip(r, columns)]
                     for r in rows[i:i + batch]]
            cur.executemany(sql, chunk)
            n += len(chunk)
        backend._db.commit()
        return n
    except Exception:
        try:
            backend._db.rollback()
        except Exception:
            pass
        raise


def _col_types_from(backend, table):
    """Best-effort source column list [(name, type_text)] via the backend."""
    return [(c[0], str(c[1]) if len(c) > 1 else "") for c in backend.list_columns(table)]


def transfer_table(src, dst, table, dst_table=None, limit=None, create=True):
    """Copy a table from one connection to another (any two SQL engines).
    Types are mapped to the portable INTEGER/REAL/TEXT set from the data.
    Returns the number of rows copied."""
    if src.kind not in PLACEHOLDER or dst.kind not in PLACEHOLDER:
        raise ValueError("transfer supports SQL engines only")
    cur = src._db.cursor()
    sql = "SELECT * FROM %s" % qtable(src.kind, table)
    if limit:
        sql = sql.replace("SELECT *", "SELECT TOP %d *" % limit) if src.kind == "SQL Server" \
            else sql + " LIMIT %d" % int(limit)
    cur.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = [list(r) for r in cur.fetchall()]
    types = infer_types(cols, [[None if v is None else v for v in r] for r in rows])
    # keep native numeric Python types: infer from values already typed
    return import_rows(dst, dst_table or table, cols, rows, create=create, types=types)


# ---------------- SSH tunnel (3.86.0) ----------------
import shutil
import socket
import subprocess
import time


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class SshTunnel:
    """A local port forward through the system ssh client (key auth only,
    BatchMode, so ssh never prompts and no password is ever stored).

        t = SshTunnel(ssh_host, ssh_user, ssh_port, key_path, remote_host, remote_port)
        t.start()            # returns the local port
        ...connect the DB client to 127.0.0.1:<t.local_port>...
        t.stop()
    """

    def __init__(self, ssh_host, ssh_user, ssh_port, key_path, remote_host, remote_port,
                 known_hosts=None):
        self.ssh_host = ssh_host
        self.ssh_user = ssh_user
        self.ssh_port = int(ssh_port or 22)
        self.key_path = key_path
        self.remote_host = remote_host
        self.remote_port = int(remote_port)
        self.known_hosts = known_hosts      # None = system default (accept-new)
        self.local_port = None
        self.proc = None

    def command(self, local_port):
        argv = [shutil.which("ssh") or "ssh", "-N", "-T",
                "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes",
                "-o", "ServerAliveInterval=15",
                "-o", "StrictHostKeyChecking=accept-new",
                "-p", str(self.ssh_port)]
        if self.known_hosts:
            argv += ["-o", "UserKnownHostsFile=" + self.known_hosts]
        if self.key_path:
            argv += ["-i", self.key_path, "-o", "IdentitiesOnly=yes"]
        argv += ["-L", "127.0.0.1:%d:%s:%d" % (local_port, self.remote_host, self.remote_port),
                 "%s@%s" % (self.ssh_user, self.ssh_host) if self.ssh_user else self.ssh_host]
        return argv

    def start(self, timeout=15):
        if not shutil.which("ssh"):
            raise RuntimeError("ssh client not found | عميل ssh غير موجود")
        self.local_port = free_port()
        self.proc = subprocess.Popen(self.command(self.local_port), stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None:
                err = (self.proc.stderr.read() or b"").decode("utf-8", "replace").strip()
                raise RuntimeError("ssh tunnel failed: %s" % (err or "exit %s" % self.proc.returncode))
            try:
                socket.create_connection(("127.0.0.1", self.local_port), timeout=0.5).close()
                return self.local_port
            except OSError:
                time.sleep(0.15)
        self.stop()
        raise RuntimeError("ssh tunnel timed out | الاتصال بالنفق خد وقت طويل")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.kill()
        self.proc = None


# ---------------- schema introspection for the designer + ERD (3.87.0) ----------------

def list_fks(backend, table=None):
    """Foreign keys: [(table, column, ref_table, ref_column)]. With table=None,
    every FK in the current database/schema."""
    t = backend.kind
    esc = lambda s: s.replace("'", "''")
    if t == "SQLite":
        out = []
        tables = [table] if table else backend.list_tables()
        for tb in tables:
            rows = backend.execute('PRAGMA foreign_key_list("%s")' % tb.replace('"', ''))[1]
            for r in rows:  # id, seq, table, from, to, ...
                out.append((tb, r[3], r[2], r[4]))
        return out
    if t == "MySQL":
        q = ("SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "
             "FROM information_schema.KEY_COLUMN_USAGE "
             "WHERE REFERENCED_TABLE_NAME IS NOT NULL AND TABLE_SCHEMA = DATABASE()")
        if table:
            q += " AND TABLE_NAME = '%s'" % esc(table)
        return list(backend.execute(q)[1])
    if t == "PostgreSQL":
        q = ("SELECT tc.table_name, kcu.column_name, ccu.table_name, ccu.column_name "
             "FROM information_schema.table_constraints tc "
             "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
             "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
             "WHERE tc.constraint_type = 'FOREIGN KEY'")
        if table:
            q += " AND tc.table_name = '%s'" % esc(table.split(".")[-1])
        return list(backend.execute(q)[1])
    if t == "SQL Server":
        q = ("SELECT OBJECT_NAME(fkc.parent_object_id), COL_NAME(fkc.parent_object_id, fkc.parent_column_id), "
             "OBJECT_NAME(fkc.referenced_object_id), COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) "
             "FROM sys.foreign_key_columns fkc")
        if table:
            q += " WHERE OBJECT_NAME(fkc.parent_object_id) = '%s'" % esc(table.split(".")[-1])
        return list(backend.execute(q)[1])
    return []


# ---------------- table designer (3.87.0) ----------------

def create_table_design(backend, table, columns, pk=None, fks=None):
    """columns: [(name, type_text, not_null, default_or_None)]. pk: [col,...].
    fks: [(col, ref_table, ref_col), ...]. One CREATE TABLE, runs in the
    backend's transaction (roll back on error like import_rows)."""
    kind = backend.kind
    pk = pk or []
    parts = []
    for name, typ, nn, default in columns:
        c = "%s %s" % (qident(kind, name), typ)
        if nn:
            c += " NOT NULL"
        if default not in (None, ""):
            c += " DEFAULT %s" % default
        parts.append(c)
    if pk:
        parts.append("PRIMARY KEY (%s)" % ", ".join(qident(kind, c) for c in pk))
    for col, rt, rc in fks or []:
        parts.append("FOREIGN KEY (%s) REFERENCES %s (%s)" %
                     (qident(kind, col), qtable(kind, rt), qident(kind, rc)))
    sql = "CREATE TABLE %s (%s)" % (qtable(kind, table), ", ".join(parts))
    if kind == "MySQL":
        sql += " DEFAULT CHARSET=utf8mb4"
    cur = backend._db.cursor()
    try:
        cur.execute(sql)
        backend._db.commit()
    except Exception:
        try:
            backend._db.rollback()
        except Exception:
            pass
        raise
    return sql


def alter_add_column(backend, table, name, typ, not_null=False, default=None):
    kind = backend.kind
    sql = "ALTER TABLE %s ADD COLUMN %s %s" % (qtable(kind, table), qident(kind, name), typ)
    if kind == "SQL Server":
        sql = "ALTER TABLE %s ADD %s %s" % (qtable(kind, table), qident(kind, name), typ)
    if not_null:
        sql += " NOT NULL"
    if default not in (None, ""):
        sql += " DEFAULT %s" % default
    backend.execute(sql)
    return sql


def alter_drop_column(backend, table, name):
    kind = backend.kind
    sql = "ALTER TABLE %s DROP COLUMN %s" % (qtable(kind, table), qident(kind, name))
    # the column's own definition, so the drop can be put back: name, type, null, default
    try:
        _c, rows, _m = backend.execute(
            "SELECT column_name, data_type, is_nullable, column_default FROM "
            "information_schema.columns WHERE table_name = '%s' AND column_name = '%s'"
            % (_esc(table), _esc(name)))
        if rows:
            cname, ctype, nullable, dflt = rows[0][:4]
            col = "%s %s" % (qident(kind, cname), ctype)
            col += " NULL" if str(nullable).upper() in ("YES", "TRUE", "T") else " NOT NULL"
            if dflt is not None:
                col += " DEFAULT %s" % dflt
            _journal({"what": "column %s.%s | عمود %s.%s" % (table, name, table, name),
                             "inverse": ["ALTER TABLE %s ADD COLUMN %s" % (qtable(kind, table), col)]})
    except Exception:
        pass
    dbundo.run(backend, sql)
    return sql


def alter_rename_table(backend, table, new_name):
    kind = backend.kind
    if kind == "MySQL":
        sql = "RENAME TABLE %s TO %s" % (qtable(kind, table), qtable(kind, new_name))
    elif kind == "SQL Server":
        sql = "EXEC sp_rename '%s', '%s'" % (table.replace("'", "''"), new_name.replace("'", "''"))
    else:
        sql = "ALTER TABLE %s RENAME TO %s" % (qtable(kind, table), qtable(kind, new_name))
    backend.execute(sql)
    return sql


def index_sql(kind, table, name, columns, unique=False, method=None, where=None, raw=False):
    """The CREATE INDEX text for this engine, built but not run."""
    if where and kind == "MySQL":
        raise RuntimeError("MariaDB/MySQL لا تدعم الفهرس الجزئي | MariaDB/MySQL has no partial indexes")
    if raw and kind in ("MySQL", "SQL Server"):
        raise RuntimeError("فهرس التعبير غير متاح هنا | expression indexes are not available on this engine")
    if raw:
        cols = ", ".join("(%s)" % c.strip() for c in columns)
    else:
        cols = ", ".join(qident(kind, c) for c in columns)
    using = ""
    if method:
        if not method.replace("_", "").isalnum():
            raise RuntimeError("bad index method")
        if kind == "PostgreSQL":
            using = " USING %s" % method
    sql = "CREATE %sINDEX %s ON %s%s (%s)" % (
        "UNIQUE " if unique else "", qident(kind, name), qtable(kind, table), using, cols)
    if method and kind == "MySQL":
        sql += " USING %s" % method
    if where:
        sql += " WHERE %s" % where
    return sql


def create_index(backend, table, name, columns, unique=False, method=None, where=None, raw=False):
    """columns are quoted as identifiers unless raw=True (expression index,
    PostgreSQL / SQLite). method: btree/hash/gin/gist (PG), BTREE/HASH (MariaDB).
    where: partial-index predicate (PostgreSQL, SQLite, SQL Server only)."""
    sql = index_sql(backend.kind, table, name, columns, unique=unique, method=method,
                    where=where, raw=raw)
    backend.execute(sql)
    return sql


def index_stats(backend, table):
    """PostgreSQL only: [(index, size_bytes, scans)]. Other engines do not
    expose per-index usage counters to a plain client."""
    if backend.kind != "PostgreSQL":
        raise RuntimeError("إحصائيات الفهارس متاحة في PostgreSQL فقط | index usage stats exist only on PostgreSQL")
    sch, name = backend._split_schema(table, "public")
    return list(backend.execute(
        "SELECT s.indexrelname, pg_relation_size(s.indexrelid), s.idx_scan FROM pg_stat_user_indexes s "
        "WHERE s.schemaname = '%s' AND s.relname = '%s' ORDER BY 1" % (_esc(sch), _esc(name)))[1])


def drop_index(backend, table, name):
    kind = backend.kind
    if kind == "MySQL":
        sql = "DROP INDEX %s ON %s" % (qident(kind, name), qtable(kind, table))
    elif kind == "SQL Server":
        sql = "DROP INDEX %s ON %s" % (qident(kind, name), qtable(kind, table))
    else:
        sql = "DROP INDEX %s" % qident(kind, name)
    try:
        if kind == "MySQL":
            _c, rows, _m = backend.execute("SHOW CREATE TABLE %s" % qtable(kind, table))
            ddl = str(rows[0][1]) if rows and len(rows[0]) > 1 else ""
            for line in ddl.splitlines():
                if ("KEY `%s`" % name) in line or ("KEY %s " % name) in line:
                    _journal({"what": "index %s on %s | فهرس %s على %s" % (name, table, name, table),
                                     "inverse": ["ALTER TABLE %s ADD %s"
                                                 % (qtable(kind, table), line.strip().rstrip(","))]})
                    break
        elif kind == "SQLite":
            # sqlite_master holds the index's own CREATE, so the line is a real way back.
            # An index SQLite made for a UNIQUE/PRIMARY KEY constraint has no sql: it comes back
            # with the constraint, and the line says so instead of leaving the journal empty.
            _c, rows, _m = backend.execute(
                "SELECT sql FROM sqlite_master WHERE type='index' AND name='%s'" % _esc(name))
            ddl = str(rows[0][0]) if rows and rows[0] and rows[0][0] else ""
            if ddl.strip().upper().startswith("CREATE"):
                _journal({"what": "index %s on %s | فهرس %s على %s" % (name, table, name, table),
                          "inverse": [ddl.strip()]})
            else:
                _record_irreversible(
                    "index %s on %s | فهرس %s على %s" % (name, table, name, table),
                    "the index belongs to a UNIQUE or PRIMARY KEY constraint, so it comes back with "
                    "the constraint | الفهرس تابع لـUNIQUE أو PRIMARY KEY، فبيرجع مع القيد")
        else:
            _c, rows, _m = backend.execute(
                "SELECT indexdef FROM pg_indexes WHERE indexname = '%s'" % _esc(name))
            if rows and rows[0][0]:
                _journal({"what": "index %s" % name, "inverse": [str(rows[0][0])]})
    except Exception:
        pass
    dbundo.run(backend, sql)
    return sql


# ======================================================================
# Data studio layer III (3.88.0): server admin, no Qt.
#   sessions / kill, users / roles / grants, backup / restore,
#   routine (procedure / function) editing, explain plans.
# Everything runs through the live DBBackend against the real server.
# Passwords are used for the one statement that needs them and never stored.
# ======================================================================
import base64 as _b64
import datetime as _dt


def _esc(s):
    return str(s).replace("'", "''")


# ---------------- sessions ----------------

def list_sessions(backend):
    """(columns, rows) of the server's live sessions / connections."""
    kind = backend.kind
    if kind == "MySQL":
        if os.environ.get("ZC_MUTATE_89") == "1":
            return [], []          # the state the row described: no sessions read at all
        cols, rows, _ = backend.execute_live("SHOW FULL PROCESSLIST")
        return cols, rows
    if kind == "PostgreSQL":
        # 3.92.6: background workers (checkpointer, walwriter, autovacuum launcher...)
        # have NULL user/db/state/query, so the list used to open on rows of blanks
        # with no way to tell what they were. Name the worker type, put real client
        # sessions first, and give the duration in seconds instead of a timedelta.
        cols, rows, _ = backend.execute_live(
            "SELECT pid, coalesce(usename, '') AS usename, coalesce(datname, '') AS datname, "
            "coalesce(client_addr::text, '') AS client_addr, backend_type, "
            "coalesce(state, '') AS state, "
            "CASE WHEN query_start IS NULL THEN NULL "
            "ELSE round(extract(epoch FROM now() - query_start))::text END AS duration_s, "
            "coalesce(left(query, 200), '') AS query "
            "FROM pg_stat_activity WHERE pid <> pg_backend_pid() "
            "ORDER BY (backend_type = 'client backend') DESC, query_start NULLS LAST, pid")
        return cols, rows
    if kind == "SQL Server":
        cols, rows, _ = backend.execute_live(
            "SELECT session_id, login_name, host_name, program_name, status "
            "FROM sys.dm_exec_sessions WHERE is_user_process = 1 ORDER BY session_id")
        return cols, rows
    if kind == "MongoDB":
        rep = backend._db.admin.command("currentOp", {"$all": True})
        rows = []
        for op in rep.get("inprog", []):
            rows.append((op.get("opid"), op.get("op"), op.get("ns", ""),
                         op.get("client", ""), op.get("secs_running", 0),
                         str(op.get("command", ""))[:200]))
        return ["opid", "op", "ns", "client", "secs_running", "command"], rows
    if kind == "Redis":
        raw = backend._db.execute_command("CLIENT", "LIST")
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        rows = []
        for line in raw.strip().splitlines():
            d = dict(kv.split("=", 1) for kv in line.split(" ") if "=" in kv)
            rows.append((d.get("id"), d.get("addr"), d.get("name", ""),
                         d.get("age"), d.get("idle"), d.get("db"), d.get("cmd")))
        return ["id", "addr", "name", "age", "idle", "db", "cmd"], rows
    raise RuntimeError("الجلسات غير متاحة في %s | sessions not available for %s" % (kind, kind))


def redis_scan(backend, pattern="*", limit=500):
    """(columns, rows) of keys matching a pattern: key, type, ttl, size.

    The TTL is what a key browser is for: a key with no expiry shows an em dash,
    never -1, so "never expires" cannot be misread as "about to expire". The same
    em dash stands in for a size the server did not report (MEMORY USAGE disabled
    or refused): an empty cell there reads as "0 bytes" instead of "unknown"."""
    if backend.kind != "Redis":
        raise RuntimeError("متصفح المفاتيح للـRedis فقط | the key browser is Redis only")
    db = backend._db

    def _s(v):
        return v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)

    rows = []
    if os.environ.get("ZC_MUTATE_23") == "1":
        return ["key", "type", "ttl_s", "bytes"], []   # the state the rows described: no browser
    for raw in db.scan_iter(match=pattern or "*", count=200):
        if len(rows) >= limit:
            break
        try:
            ktype = _s(db.type(raw))
        except Exception:
            ktype = "?"
        try:
            ttl = db.ttl(raw)
        except Exception:
            ttl = None
        try:
            size = db.memory_usage(raw)
        except Exception:
            size = None
        rows.append((_s(raw), ktype, "—" if ttl in (None, -1) else ttl,
                     "—" if size is None else size))
    return ["key", "type", "ttl_s", "bytes"], rows


def redis_value(backend, key):
    """(type, readable text) of one Redis key, capped so a huge value cannot hang the UI."""
    if backend.kind != "Redis":
        raise RuntimeError("متصفح المفاتيح للـRedis فقط | the key browser is Redis only")
    db = backend._db

    def _s(v):
        return v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)

    t = _s(db.type(key))
    if t == "none":
        return t, ""
    if t == "string":
        return t, _s(db.get(key))
    if t == "list":
        return t, "\n".join(_s(v) for v in db.lrange(key, 0, 199))
    if t == "hash":
        return t, "\n".join("%s: %s" % (_s(k), _s(v)) for k, v in db.hgetall(key).items())
    if t == "set":
        return t, "\n".join(_s(v) for v in list(db.smembers(key))[:200])
    if t == "zset":
        return t, "\n".join("%s  %s" % (_s(v), sc) for v, sc in db.zrange(key, 0, 199, withscores=True))
    if t == "stream":
        return t, "\n".join(str(x) for x in db.xrange(key, count=50))
    return t, "(type %s not rendered) | (النوع %s غير معروض)" % (t, t)


def kill_session(backend, sid):
    """Terminate one session by the id shown in list_sessions."""
    kind = backend.kind
    _record_irreversible("session %s | الجلسة %s" % (sid, sid),
                         "the work in a killed session is gone; a session cannot be restarted "
                           "| العمل الذي في الجلسة يضيع معها، والجلسة لا تُسترجَع")
    if kind == "MySQL":
        dbundo.run(backend, "KILL %d" % int(sid))
        return
    if kind == "PostgreSQL":
        _, rows, _ = backend.execute("SELECT pg_terminate_backend(%d)" % int(sid))
        if not rows or not rows[0][0]:
            raise RuntimeError("الخادم رفض ينهي الجلسة | server refused to terminate pid %s" % sid)
        return
    if kind == "SQL Server":
        # SQL Server refuses KILL inside a user transaction, and the undo wrapper runs every
        # statement in one - so the kill goes out on its own connection, autocommit, the same
        # way backend.cancel() already does it (row 24, measured 19 Dec).
        if os.environ.get("ZC_MUTATE_24") == "1":
            dbundo.run(backend, "KILL %d" % int(sid))
            return
        import pytds
        host, port = backend._conn_args()
        c = pytds.connect(server=host, port=int(port), user=backend.cfg.get("user") or "sa",
                          password=backend.password or "", database=backend.cfg.get("db") or "master",
                          timeout=10, login_timeout=10, autocommit=True)
        try:
            c.cursor().execute("KILL %d" % int(sid))
        finally:
            c.close()
        return
    if kind == "MongoDB":
        opid = sid
        if isinstance(sid, str) and sid.isdigit():
            opid = int(sid)
        backend._db.admin.command("killOp", op=opid)
        return
    if kind == "Redis":
        backend._db.execute_command("CLIENT", "KILL", "ID", str(sid))
        return
    raise RuntimeError("إنهاء الجلسات غير متاح في %s | kill not available for %s" % (kind, kind))


# ---------------- users / roles / grants ----------------

def backup_database_native(backend, path):
    """BACKUP DATABASE ... TO DISK, then read the file's own header back.

    A backup that is not read back is a claim, not a backup: RESTORE HEADERONLY parses the
    file the server just wrote and answers with the database name, size and date inside it
    (row 24, 19 Dec). Returns (columns, rows) of that header.
    """
    if backend.kind != "SQL Server":
        raise RuntimeError("النسخ الاحتياطي ده لـSQL Server | this backup path is SQL Server only")
    # SQL Server refuses BACKUP inside a user transaction, and the backend runs statements in
    # one - so the backup goes out on its own autocommit connection, like the KILL fix above.
    import pytds
    db = backend.cfg.get("db") or "master"
    host, port = backend._conn_args()
    c = pytds.connect(server=host, port=int(port), user=backend.cfg.get("user") or "sa",
                      password=backend.password or "", database=db,
                      timeout=120, login_timeout=15, autocommit=True)
    try:
        cur = c.cursor()
        cur.execute("BACKUP DATABASE [%s] TO DISK = N'%s' WITH INIT, FORMAT"
                    % (db.replace("]", "]]"), path.replace("'", "''")))
        cur.execute("RESTORE HEADERONLY FROM DISK = N'%s'" % path.replace("'", "''"))
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
    finally:
        c.close()
    return cols, rows


def list_jobs(backend):
    """(columns, rows) of the agent's jobs with their last run, from msdb."""
    if backend.kind != "SQL Server":
        raise RuntimeError("قايمة الـjobs لـSQL Server بس | jobs are SQL Server only")
    return backend.execute(
        "SELECT j.name, j.enabled, j.date_created, "
        "  (SELECT TOP 1 h.run_status FROM msdb.dbo.sysjobhistory h "
        "   WHERE h.job_id = j.job_id AND h.step_id = 0 ORDER BY h.instance_id DESC) AS last_run_status, "
        "  (SELECT TOP 1 CONVERT(varchar(19), msdb.dbo.agent_datetime(h.run_date, h.run_time), 120) "
        "   FROM msdb.dbo.sysjobhistory h WHERE h.job_id = j.job_id AND h.step_id = 0 "
        "   ORDER BY h.instance_id DESC) AS last_run_at "
        "FROM msdb.dbo.sysjobs j ORDER BY j.name")[:2]


def start_job(backend, name):
    """Ask the agent to start one job now (sp_start_job)."""
    if backend.kind != "SQL Server":
        raise RuntimeError("تشغيل الـjobs لـSQL Server بس | starting jobs is SQL Server only")
    backend.execute("EXEC msdb.dbo.sp_start_job @job_name = N'%s'" % name.replace("'", "''"))


def list_users(backend):
    """(columns, rows) of users / roles known to the server."""
    kind = backend.kind
    if kind == "MySQL":
        cols, rows, _ = backend.execute(
            "SELECT User, Host, Select_priv, Insert_priv, Update_priv, Delete_priv, "
            "Create_priv, Drop_priv, Super_priv FROM mysql.user ORDER BY 1, 2")
        return cols, rows
    if kind == "PostgreSQL":
        cols, rows, _ = backend.execute(
            "SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
            "rolconnlimit FROM pg_roles ORDER BY 1")
        return cols, rows
    if kind == "SQL Server":
        cols, rows, _ = backend.execute(
            "SELECT name, type_desc, is_disabled FROM sys.server_principals "
            "WHERE type IN ('S','U','G') ORDER BY 1")
        return cols, rows
    if kind == "MongoDB":
        db = backend._db[backend.cfg.get("db") or "test"]
        rep = db.command("usersInfo")
        rows = [(u.get("user"), u.get("db"),
                 ", ".join("%s@%s" % (r.get("role"), r.get("db")) for r in u.get("roles", [])))
                for u in rep.get("users", [])]
        return ["user", "db", "roles"], rows
    if kind == "Redis":
        raw = backend._db.execute_command("ACL", "LIST")
        rows = []
        for line in raw:
            if isinstance(line, bytes):
                line = line.decode("utf-8", "replace")
            parts = str(line).split()
            name = parts[1] if len(parts) > 1 else "?"
            flags = " ".join(p for p in parts[2:] if p in ("on", "off", "nopass", "allkeys", "allcommands"))
            keys = " ".join(p for p in parts[2:] if p.startswith("~"))
            rows.append((name, flags, " ".join(p for p in parts[2:] if p.startswith(("+@", "-@"))), keys))
        return ["user", "flags", "command rules", "key patterns"], rows
    raise RuntimeError("المستخدمون غير متاحين في %s | users not available for %s" % (kind, kind))


def user_grants(backend, user):
    """(columns, rows) with the grants of one user ('u' or 'u@host' for MySQL)."""
    kind = backend.kind
    if kind == "MySQL":
        if "@" in user:
            u, h = user.split("@", 1)
        else:
            u, h = user, "%"
        cols, rows, _ = backend.execute("SHOW GRANTS FOR '%s'@'%s'" % (_esc(u), _esc(h)))
        return cols, rows
    if kind == "PostgreSQL":
        cols, rows, _ = backend.execute(
            "SELECT table_schema, table_name, privilege_type "
            "FROM information_schema.role_table_grants WHERE grantee = '%s' "
            "ORDER BY 1, 2, 3" % _esc(user))
        return cols, rows
    if kind == "MongoDB":
        db = backend._db[backend.cfg.get("db") or "test"]
        rep = db.command({"usersInfo": user})
        us = rep.get("users", [])
        if not us:
            return ["role"], []
        return ["role", "db"], [(r.get("role"), r.get("db")) for r in us[0].get("roles", [])]
    if kind == "Redis":
        raw = backend._db.execute_command("ACL", "GETUSER", user)
        flat = []
        for i in range(0, len(raw), 2):
            k = raw[i]
            if isinstance(k, bytes):
                k = k.decode()
            flat.append((k, str(raw[i + 1])))
        return ["property", "value"], flat
    raise RuntimeError("الصلاحيات غير متاحة في %s | grants not available for %s" % (kind, kind))


def create_user(backend, user, password, host=None, roles=None):
    """Create a login. password is used in this statement only, never stored.
    roles: MongoDB list of role names on the connection's db."""
    kind = backend.kind
    if kind == "MySQL":
        h = host or "%"
        backend.execute("CREATE USER '%s'@'%s' IDENTIFIED BY '%s'" % (_esc(user), _esc(h), _esc(password)))
        return "%s@%s" % (user, h)
    if kind == "PostgreSQL":
        backend.execute("CREATE USER %s WITH PASSWORD '%s'" % (qident(kind, user), _esc(password)))
        return user
    if kind == "SQL Server":
        backend.execute("CREATE LOGIN %s WITH PASSWORD = '%s'" % (qident(kind, user), _esc(password)))
        return user
    if kind == "MongoDB":
        db = backend._db[backend.cfg.get("db") or "test"]
        db.command("createUser", user, pwd=password, roles=roles or ["read"])
        return user
    if kind == "Redis":
        backend._db.execute_command("ACL", "SETUSER", user, "on", ">" + password)
        return user
    raise RuntimeError("إنشاء مستخدم غير متاح في %s | create user not available for %s" % (kind, kind))


def drop_user(backend, user, host=None):
    kind = backend.kind
    if kind == "MySQL":
        if "@" in user:
            u, h = user.split("@", 1)
        else:
            u, h = user, host or "%"
        try:
            _c, _g, _m = backend.execute("SHOW GRANTS FOR '%s'@'%s'" % (_esc(u), _esc(h)))
            inv = ["CREATE USER '%s'@'%s'" % (_esc(u), _esc(h))]
            for row in _g:
                g = str(row[0])
                if g.upper().startswith("GRANT USAGE"):
                    continue        # USAGE is what CREATE USER already gives
                inv.append(g)
            _journal({"what": "user %s | مستخدم %s" % (u, u), "inverse": inv})
        except Exception:
            pass
        dbundo.run(backend, "DROP USER '%s'@'%s'" % (_esc(u), _esc(h)))
        return
    if kind == "PostgreSQL":
        try:
            _record_irreversible("role %s | الدور %s" % (user, user),
                                 "أُزيل الدور مع صلاحياته، ولا طريق للرجوع | "
                                 "the role was dropped with its grants and cannot be restored")
            dbundo.run(backend, "DROP ROLE %s" % qident(kind, user))
        except Exception:
            # the role still holds privileges: strip the public-schema ones,
            # then retry; if it OWNS objects the error surfaces honestly
            for stmt in ("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM %s",
                         "REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM %s",
                         "REVOKE ALL PRIVILEGES ON SCHEMA public FROM %s"):
                try:
                    backend.execute(stmt % qident(kind, user))
                except Exception:
                    pass
            _record_irreversible("role %s | الدور %s" % (user, user),
                                 "أُزيل الدور مع صلاحياته، ولا طريق للرجوع | "
                                 "the role was dropped with its grants and cannot be restored")
            dbundo.run(backend, "DROP ROLE %s" % qident(kind, user))
        return
    if kind == "SQL Server":
        dbundo.run(backend, "DROP LOGIN %s" % qident(kind, user))
        return
    if kind == "MongoDB":
        db = backend._db[backend.cfg.get("db") or "test"]
        db.command("dropUser", user)
        return
    if kind == "Redis":
        backend._db.execute_command("ACL", "DELUSER", user)
        return
    raise RuntimeError("حذف مستخدم غير متاح في %s | drop user not available for %s" % (kind, kind))


def _qstar(kind, v):
    return "*" if v == "*" else qident(kind, v)


def grant_privs(backend, user, privs, db="*", table="*", host=None):
    """GRANT privs (e.g. 'SELECT, INSERT') on db.table to user."""
    kind = backend.kind
    if kind == "MySQL":
        if "@" in user:
            u, h = user.split("@", 1)
        else:
            u, h = user, host or "%"
        backend.execute("GRANT %s ON %s.%s TO '%s'@'%s'" % (
            privs, _qstar(kind, db), _qstar(kind, table), _esc(u), _esc(h)))
        return
    if kind == "PostgreSQL":
        if table == "*":
            backend.execute("GRANT %s ON ALL TABLES IN SCHEMA public TO %s" % (privs, qident(kind, user)))
        else:
            backend.execute("GRANT %s ON %s TO %s" % (privs, qtable(kind, table), qident(kind, user)))
        return
    if kind == "MongoDB":
        dbh = backend._db[backend.cfg.get("db") or "test"]
        dbh.command("grantRolesToUser", user, roles=[r.strip() for r in privs.split(",") if r.strip()])
        return
    if kind == "Redis":
        # privs here is an ACL rule string, e.g. "~app:* +@read -@dangerous"
        parts = [user] + [p for p in privs.split() if p]
        backend._db.execute_command("ACL", "SETUSER", *parts)
        return
    raise RuntimeError("GRANT غير متاح في %s | grant not available for %s" % (kind, kind))


def revoke_privs(backend, user, privs, db="*", table="*", host=None):
    kind = backend.kind
    if kind == "MySQL":
        if "@" in user:
            u, h = user.split("@", 1)
        else:
            u, h = user, host or "%"
        backend.execute("REVOKE %s ON %s.%s FROM '%s'@'%s'" % (
            privs, _qstar(kind, db), _qstar(kind, table), _esc(u), _esc(h)))
        return
    if kind == "PostgreSQL":
        if table == "*":
            backend.execute("REVOKE %s ON ALL TABLES IN SCHEMA public FROM %s" % (privs, qident(kind, user)))
        else:
            backend.execute("REVOKE %s ON %s FROM %s" % (privs, qtable(kind, table), qident(kind, user)))
        return
    if kind == "MongoDB":
        dbh = backend._db[backend.cfg.get("db") or "test"]
        dbh.command("revokeRolesFromUser", user, roles=[r.strip() for r in privs.split(",") if r.strip()])
        return
    if kind == "Redis":
        parts = [user] + [p for p in privs.split() if p]
        backend._db.execute_command("ACL", "SETUSER", *parts)
        return
    raise RuntimeError("REVOKE غير متاح في %s | revoke not available for %s" % (kind, kind))


def set_password(backend, user, password, host=None):
    """Change a user's password. Used in one statement, never stored."""
    kind = backend.kind
    if kind == "MySQL":
        if "@" in user:
            u, h = user.split("@", 1)
        else:
            u, h = user, host or "%"
        backend.execute("ALTER USER '%s'@'%s' IDENTIFIED BY '%s'" % (_esc(u), _esc(h), _esc(password)))
        return
    if kind == "PostgreSQL":
        backend.execute("ALTER USER %s WITH PASSWORD '%s'" % (qident(kind, user), _esc(password)))
        return
    if kind == "SQL Server":
        backend.execute("ALTER LOGIN %s WITH PASSWORD = '%s'" % (qident(kind, user), _esc(password)))
        return
    if kind == "MongoDB":
        dbh = backend._db[backend.cfg.get("db") or "test"]
        dbh.command("updateUser", user, pwd=password)
        return
    if kind == "Redis":
        backend._db.execute_command("ACL", "SETUSER", user, ">" + password)
        return
    raise RuntimeError("تغيير كلمة المرور غير متاح في %s | set password not available for %s" % (kind, kind))


# ---------------- backup / restore ----------------

def _lit(v, kind):
    """SQL literal for a value in a dump file."""
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return ("TRUE" if v else "FALSE") if kind == "PostgreSQL" else ("1" if v else "0")
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (bytes, bytearray)):
        h = bytes(v).hex()
        if kind == "PostgreSQL":
            return "'\\x%s'" % h
        return "X'%s'" % h
    if isinstance(v, (_dt.datetime, _dt.date, _dt.time)):
        return "'%s'" % str(v)
    s = str(v)
    if kind == "MySQL":
        s = s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")
        return "'%s'" % s
    return "'%s'" % s.replace("'", "''")


def _table_ddl_for_dump(backend, table):
    """Full CREATE TABLE text for the dump, text only (never executed).
    MySQL / SQLite: the server's own stored DDL. PostgreSQL / SQL Server:
    rebuilt from catalog introspection (columns, NOT NULL, PK, FKs)."""
    kind = backend.kind
    if kind == "MySQL":
        _, rows, _ = backend.execute("SHOW CREATE TABLE %s" % qtable(kind, table))
        return rows[0][1]
    if kind == "SQLite":
        _, rows, _ = backend.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = '%s'" % _esc(table))
        if not rows or not rows[0][0]:
            raise RuntimeError("no stored DDL for %s" % table)
        return rows[0][0]
    if kind == "PostgreSQL":
        # format_type keeps varchar lengths / numeric precision, which
        # information_schema.data_type loses
        sch, name = backend._split_schema(table, "public")
        _, rows, _ = backend.execute(
            "SELECT a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod), a.attnotnull "
            "FROM pg_attribute a WHERE a.attrelid = '%s.%s'::regclass "
            "AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum" % (_esc(sch), _esc(name)))
        cols = [(r[0], r[1], r[2], False) for r in rows]
    else:
        cols = backend.list_columns(table)  # [(name, type, notnull, pk)]
    pk = [c[0] for c in (cols if kind == "PostgreSQL" else backend.list_columns(table)) if c[3]]
    if kind == "PostgreSQL":
        pkrows = backend.execute(
            "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
            "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = '%s'::regclass AND i.indisprimary"
            % _esc(qtable("PostgreSQL", table)))[1]
        pk = [r[0] for r in pkrows]
    parts = []
    for name, typ, nn, _pk in cols:
        c = "%s %s" % (qident(kind, name), typ or "TEXT")
        if nn:
            c += " NOT NULL"
        parts.append(c)
    if pk:
        parts.append("PRIMARY KEY (%s)" % ", ".join(qident(kind, c) for c in pk))
    for _t, col, rt, rc in list_fks(backend, table):
        parts.append("FOREIGN KEY (%s) REFERENCES %s (%s)" % (
            qident(kind, col), qtable(kind, rt), qident(kind, rc)))
    return "CREATE TABLE %s (%s)" % (qtable(kind, table), ", ".join(parts))


def backup_database(backend, path, tables=None, progress=None):
    """Logical backup to one file. SQL engines -> .sql script; MongoDB and
    Redis -> JSON lines. Returns (object_count, row_count)."""
    kind = backend.kind
    if kind in ("SQLite", "MySQL", "PostgreSQL", "SQL Server"):
        return _backup_sql(backend, path, tables, progress)
    if kind == "MongoDB":
        return _backup_mongo(backend, path, progress)
    if kind == "Redis":
        return _backup_redis(backend, path, progress)
    raise RuntimeError("النسخ الاحتياطي غير متاح في %s | backup not available for %s" % (kind, kind))


def _backup_sql(backend, path, tables, progress):
    kind = backend.kind
    tables = tables or backend.list_tables()
    nrows = 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("-- Z Code logical backup (%s) - %s\n" % (kind, _dt.datetime.now().isoformat(" ", "seconds")))
        f.write("-- logical dump: schema + rows; not a physical backup\n\n")
        if kind == "MySQL":
            f.write("SET FOREIGN_KEY_CHECKS=0;\n\n")
        for t in tables:
            if progress:
                progress(t)
            f.write("-- ---- %s ----\n" % t)
            f.write("DROP TABLE IF EXISTS %s;\n" % qtable(kind, t))
            try:
                ddl = _table_ddl_for_dump(backend, t)
            except Exception as e:
                f.write("-- (definition unavailable: %s)\n\n" % e)
                continue
            f.write(ddl.rstrip(";") + ";\n")
            cols, rows, _ = backend.execute("SELECT * FROM %s" % qtable(kind, t))
            for i in range(0, len(rows), 100):
                chunk = rows[i:i + 100]
                vals = ",\n  ".join("(" + ", ".join(_lit(v, kind) for v in r) + ")" for r in chunk)
                f.write("INSERT INTO %s (%s) VALUES\n  %s;\n" % (
                    qtable(kind, t), ", ".join(qident(kind, c) for c in cols), vals))
                nrows += len(chunk)
            f.write("\n")
        if kind == "MySQL":
            f.write("SET FOREIGN_KEY_CHECKS=1;\n")
    return len(tables), nrows


def _backup_mongo(backend, path, progress):
    db = backend._db[backend.cfg.get("db") or "test"]
    names = db.list_collection_names()
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for name in names:
            if progress:
                progress(name)
            for doc in db[name].find():
                doc["_id"] = str(doc.get("_id"))
                f.write(json.dumps({"c": name, "d": doc}, default=str, ensure_ascii=False) + "\n")
                n += 1
    return len(names), n


def _backup_redis(backend, path, progress):
    r = backend._db
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        cur = 0
        while True:
            cur, keys = r.scan(cursor=cur, count=200)
            for k in keys:
                if progress:
                    progress(k)
                payload = r.dump(k)
                if payload is None:
                    continue
                ttl = r.pttl(k)
                f.write(json.dumps({
                    "key": _b64.b64encode(k if isinstance(k, bytes) else str(k).encode()).decode(),
                    "ttl": ttl if ttl and ttl > 0 else 0,
                    "data": _b64.b64encode(payload).decode()}) + "\n")
                n += 1
            if not cur:
                break
    return n, n


def _split_statements(text):
    """Split a SQL script on ';' outside strings/comments."""
    out, buf = [], []
    i, n = 0, len(text)
    state = None  # None | "'" | '"' | '`' | 'line' | 'block'
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "line":
            buf.append(ch)
            if ch == "\n":
                state = None
        elif state == "block":
            buf.append(ch)
            if ch == "*" and nxt == "/":
                buf.append(nxt)
                i += 1
                state = None
        elif state in ("'", '"', "`"):
            buf.append(ch)
            if ch == "\\" and state == "'" and nxt:
                buf.append(nxt)
                i += 1
            elif ch == state:
                if nxt == state and state in ("'", '"'):
                    buf.append(nxt)
                    i += 1
                else:
                    state = None
        else:
            if ch == "-" and nxt == "-":
                state = "line"
                buf.append(ch)
            elif ch == "#":
                state = "line"
                buf.append(ch)
            elif ch == "/" and nxt == "*":
                state = "block"
                buf.append(ch)
            elif ch in ("'", '"', "`"):
                state = ch
                buf.append(ch)
            elif ch == ";":
                stmt = "".join(buf).strip()
                if stmt:
                    out.append(stmt)
                buf = []
            else:
                buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def restore_database(backend, path, progress=None):
    """Restore a file written by backup_database. Returns objects restored."""
    kind = backend.kind
    if kind in ("SQLite", "MySQL", "PostgreSQL", "SQL Server"):
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        stmts = [s for s in _split_statements(text) if not s.startswith("-- Z Code logical backup")]
        done = 0
        for s in stmts:
            body = "\n".join(l for l in s.splitlines() if not l.strip().startswith("--")).strip()
            if not body:
                continue
            if progress:
                progress(body.split("\n", 1)[0][:60])
            backend.execute(body)
            done += 1
        return done
    if kind == "MongoDB":
        db = backend._db[backend.cfg.get("db") or "test"]
        batch, coll, done = [], None, 0
        def flush():
            nonlocal done, batch, coll
            if batch:
                db[coll].insert_many(batch)
                done += len(batch)
                batch = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if rec["c"] != coll:
                    flush()
                    coll = rec["c"]
                    db[coll].drop()
                batch.append(rec["d"])
                if len(batch) >= 500:
                    flush()
        flush()
        return done
    if kind == "Redis":
        r = backend._db
        done = 0
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if progress:
                    progress(rec["key"][:40])
                r.restore(_b64.b64decode(rec["key"]), rec["ttl"], _b64.b64decode(rec["data"]), replace=True)
                done += 1
        return done
    raise RuntimeError("الاستعادة غير متاحة في %s | restore not available for %s" % (kind, kind))


# ---------------- routines (procedures / functions) ----------------

def list_routines_full(backend):
    """(columns, rows) name / type / extra for procedures and functions."""
    kind = backend.kind
    if kind == "MySQL":
        cols, rows, _ = backend.execute(
            "SELECT ROUTINE_NAME, ROUTINE_TYPE, LAST_ALTERED "
            "FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = DATABASE() "
            "ORDER BY 2, 1")
        return cols, rows
    if kind == "PostgreSQL":
        cols, rows, _ = backend.execute(
            "SELECT p.proname, CASE p.prokind WHEN 'p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, "
            "l.lanname FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "JOIN pg_language l ON l.oid = p.prolang "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') ORDER BY 1")
        return cols, rows
    if kind == "SQL Server":
        cols, rows, _ = backend.execute(
            "SELECT s.name + '.' + o.name, o.type_desc, o.modify_date "
            "FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
            "WHERE o.type IN ('P','FN','IF','TF') AND o.is_ms_shipped = 0 ORDER BY 1")
        return cols, rows
    raise RuntimeError("الإجراءات غير متاحة في %s | routines not available for %s" % (kind, kind))


def routine_definition(backend, name, rtype=None):
    """The full CREATE text of one routine."""
    kind = backend.kind
    if kind == "MySQL":
        rt = (rtype or "").upper() or None
        if not rt:
            _, rows, _ = backend.execute(
                "SELECT ROUTINE_TYPE FROM information_schema.ROUTINES "
                "WHERE ROUTINE_SCHEMA = DATABASE() AND ROUTINE_NAME = '%s'" % _esc(name))
            rt = rows[0][0] if rows else "PROCEDURE"
        _, rows, _ = backend.execute("SHOW CREATE %s %s" % (rt, qident(kind, name)))
        return rows[0][2]
    if kind == "PostgreSQL":
        _, rows, _ = backend.execute(
            "SELECT pg_get_functiondef(p.oid) FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE p.proname = '%s' AND n.nspname NOT IN ('pg_catalog','information_schema') "
            "ORDER BY p.oid LIMIT 1" % _esc(name))
        if not rows:
            raise RuntimeError("تعذّر العثور على الدالة | function not found: %s" % name)
        return rows[0][0]
    if kind == "SQL Server":
        _, rows, _ = backend.execute(
            "SELECT OBJECT_DEFINITION(o.object_id) FROM sys.objects o "
            "JOIN sys.schemas s ON s.schema_id = o.schema_id "
            "WHERE o.name = '%s'" % _esc(name.split(".")[-1]))
        if not rows or not rows[0][0]:
            raise RuntimeError("تعذّر العثور على الإجراء | routine not found: %s" % name)
        return rows[0][0]
    raise RuntimeError("routines not available for %s | الإجراءات غير متاحة في %s" % (kind, kind))


def routine_apply(backend, name, rtype, sql, old_sql=None):
    """Save an edited routine. MySQL: DROP + CREATE (recreates the old text if
    the new one fails). PostgreSQL: the text itself must be CREATE OR REPLACE."""
    kind = backend.kind
    if "CREATE" not in sql.upper():
        raise RuntimeError("يجب أن يبدأ النص بـ CREATE | the text must be a CREATE statement")
    if kind == "MySQL":
        rt = (rtype or "PROCEDURE").upper()
        dbundo.run(backend, "DROP %s IF EXISTS %s" % (rt, qident(kind, name)))
        try:
            backend.execute(sql)
        except Exception:
            if old_sql:
                try:
                    backend.execute(old_sql)
                except Exception:
                    pass
            raise
        return
    backend.execute(sql)


def routine_drop(backend, name, rtype):
    kind = backend.kind
    rt = (rtype or "PROCEDURE").upper()
    if kind in ("MySQL", "PostgreSQL"):
        what = "%s %s | %s %s" % (rt.lower(), name, rt.lower(), name)
        if kind == "MySQL":
            _record_drop(backend, what, "SHOW CREATE %s %s" % (rt, qident(kind, name)))
        else:
            # PostgreSQL: the text comes back from pg_get_functiondef. When it cannot be read the
            # drop still has to leave a journal line, or dbundo.run refuses it (run on HEAD
            # 844b4dda, 15 Dec 11:41: smoke_3751/3753 raised "no journal line" on DROP FUNCTION).
            ddl = None
            try:
                _c, _r, _m = backend.execute(
                    "SELECT pg_get_functiondef(to_regproc('%s'))" % _esc(name))
                ddl = str(_r[0][0]) if _r and _r[0][0] else None
            except Exception:
                ddl = None
            if ddl:
                _journal({"what": what, "inverse": [ddl]})
            else:
                _record_irreversible(what, "تعذّر قراءة تعريف الإجراء، فلا طريق للرجوع | "
                                           "the routine's definition could not be read, so there is no way back")
        dbundo.run(backend, "DROP %s IF EXISTS %s" % (rt, qident(kind, name)))
        return
    if kind == "SQL Server":
        dbundo.run(backend, "DROP %s %s" % (rt, qtable(kind, name)))
        return
    raise RuntimeError("الحذف غير متاح في %s | drop not available for %s" % (kind, kind))


# ---------------- explain ----------------

def explain_mongo(backend, query):
    """EXPLAIN a MongoDB find (same JSON shape the query tab uses).
    Returns (columns, rows) of the winning plan stages."""
    spec = json.loads(query)
    coll = spec.pop("$collection")
    db = backend._db[backend.cfg.get("db") or "test"]
    rep = db.command("explain", {"find": coll, "filter": spec})
    rows = []

    def walk(node, depth):
        rows.append(("  " * depth + node.get("stage", "?"),
                     node.get("indexName", "") or "",
                     node.get("docsExamined", "") if "docsExamined" in node else ""))
        for ch in node.get("inputStages", []) or []:
            walk(ch, depth + 1)
        ch = node.get("inputStage")
        if ch:
            walk(ch, depth + 1)

    qp = rep.get("queryPlanner", {})
    walk(qp.get("winningPlan", {"stage": "?"}), 0)
    st = rep.get("executionStats", {})
    if st:
        rows.append(("nReturned", "", st.get("nReturned")))
        rows.append(("docsExamined", "", st.get("totalDocsExamined")))
        rows.append(("keysExamined", "", st.get("totalKeysExamined")))
        rows.append(("executionTimeMillis", "", st.get("executionTimeMillis")))
    return ["stage", "index", "detail"], rows


# ======================================================================
# Data studio layer IV (3.89.0): the remaining object types, no Qt.
#   views (list/define/apply/drop), trigger editing, MariaDB events,
#   PostgreSQL sequences and custom types.
# ======================================================================

def list_views(backend):
    """(columns, rows) name (+ definition length) of views."""
    kind = backend.kind
    if kind == "SQLite":
        return backend.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'view' ORDER BY name")[:2]
    if kind == "MySQL":
        return backend.execute(
            "SELECT TABLE_NAME, VIEW_DEFINITION FROM information_schema.VIEWS "
            "WHERE TABLE_SCHEMA = DATABASE() ORDER BY 1")[:2]
    if kind == "PostgreSQL":
        return backend.execute(
            "SELECT table_name, view_definition FROM information_schema.views "
            "WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1")[:2]
    if kind == "SQL Server":
        return backend.execute(
            "SELECT s.name + '.' + v.name, m.definition FROM sys.views v "
            "JOIN sys.schemas s ON s.schema_id = v.schema_id "
            "JOIN sys.sql_modules m ON m.object_id = v.object_id "
            "WHERE v.is_ms_shipped = 0 ORDER BY 1")[:2]
    raise RuntimeError("views غير متاحة في %s | views not available for %s" % (kind, kind))


def view_definition(backend, name):
    kind = backend.kind
    if kind == "SQLite":
        _, rows, _ = backend.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'view' AND name = '%s'" % _esc(name))
        if not rows or not rows[0][0]:
            raise RuntimeError("view not found: %s" % name)
        return rows[0][0]
    if kind == "MySQL":
        _, rows, _ = backend.execute("SHOW CREATE VIEW %s" % qtable(kind, name))
        return rows[0][1]
    if kind == "PostgreSQL":
        _, rows, _ = backend.execute(
            "SELECT 'CREATE OR REPLACE VIEW %s AS ' || view_definition "
            "FROM information_schema.views WHERE table_name = '%s' "
            "AND table_schema NOT IN ('pg_catalog','information_schema')"
            % (qtable(kind, name), _esc(name)))
        if not rows:
            raise RuntimeError("view not found: %s" % name)
        return rows[0][0]
    if kind == "SQL Server":
        _, rows, _ = backend.execute(
            "SELECT m.definition FROM sys.views v "
            "JOIN sys.sql_modules m ON m.object_id = v.object_id WHERE v.name = '%s'" % _esc(name))
        if not rows:
            raise RuntimeError("view not found: %s" % name)
        return rows[0][0]
    raise RuntimeError("views غير متاحة في %s | views not available for %s" % (kind, kind))


def view_apply(backend, name, sql, old_sql=None):
    """Save a view. Text must be a CREATE [OR REPLACE] VIEW. Engines without
    OR REPLACE get DROP + CREATE with rollback to the old definition."""
    kind = backend.kind
    # a successful replace throws the old definition away, and "restored on failure" says
    # nothing about that: the old definition is journaled first, so it can come back either way
    try:
        _c, _r, _m = backend.execute("SHOW CREATE VIEW %s" % qtable(kind, name))
        if _r and len(_r[0]) > 1 and _r[0][1]:
            _journal({"what": "view %s | عرض %s" % (name, name),
                             "inverse": [str(_r[0][1])]})
    except Exception:
        pass
    if "CREATE" not in sql.upper() or "VIEW" not in sql.upper():
        raise RuntimeError("يجب أن يكون النص CREATE VIEW | the text must be a CREATE VIEW statement")
    if kind in ("PostgreSQL", "SQL Server"):
        if kind == "PostgreSQL" and "OR REPLACE" not in sql.upper():
            sql = sql.replace("CREATE VIEW", "CREATE OR REPLACE VIEW", 1)
        if kind == "SQL Server" and "OR ALTER" not in sql.upper() and "OR REPLACE" not in sql.upper():
            sql = sql.replace("CREATE VIEW", "CREATE OR ALTER VIEW", 1)
        try:
            backend.execute(sql)
            return
        except Exception:
            if kind == "SQL Server":
                raise
            # PostgreSQL: OR REPLACE cannot drop or retype columns - fall
            # back to DROP + CREATE, restoring the old view on failure
            if old_sql:
                _journal({"what": "view %s | عرض %s" % (name, name), "inverse": [old_sql]})
            else:
                _record_irreversible("view %s | عرض %s" % (name, name),
                                     "the view is being replaced and its old text was not read")
            dbundo.run(backend, "DROP VIEW IF EXISTS %s" % qtable(kind, name))
            try:
                backend.execute(sql.replace("CREATE OR REPLACE VIEW", "CREATE VIEW", 1))
            except Exception:
                if old_sql:
                    try:
                        backend.execute(old_sql.replace("CREATE OR REPLACE VIEW", "CREATE VIEW", 1)
                                        if "CREATE OR REPLACE VIEW" in old_sql.upper() else old_sql)
                    except Exception:
                        pass
                raise
            return
    if old_sql:
        _journal({"what": "view %s | عرض %s" % (name, name), "inverse": [old_sql]})
    else:
        _record_irreversible("view %s | عرض %s" % (name, name),
                             "the view is being replaced and its old text was not read")
    dbundo.run(backend, "DROP VIEW IF EXISTS %s" % qtable(kind, name))
    try:
        backend.execute(sql)
    except Exception:
        if old_sql:
            try:
                backend.execute(old_sql)
            except Exception:
                pass
        raise


# ---------------- undo journal for object drops (rows 14/16) ----------------
# A dropped view, event, sequence, type or routine is gone with no way back. Each drop records
# the object's own CREATE statement first, so the undo tab can put it back. If the CREATE text
# cannot be read, the drop still happens but nothing is recorded - and the caller can see that
# from the return value instead of believing there is a way back that does not exist.
UNDO_LOG = []


def _journal(entry):
    """Append to the journal and mark the line as waiting for the statement it describes.

    dbundo.run() consumes that mark: a destructive statement cannot run unless a line was
    recorded for it just now, so a call site that forgets to record fails instead of passing.
    """
    entry["pending"] = True
    UNDO_LOG.append(entry)
    return entry


def _record_drop(backend, what, create_sql):
    """Append the object's CREATE statement to UNDO_LOG. True when it was recorded."""
    try:
        _c, rows, _m = backend.execute(create_sql)
    except Exception:
        return False
    ddl = None
    for row in (rows or []):
        for cell in row:
            if isinstance(cell, str) and cell.strip().upper().startswith("CREATE"):
                ddl = cell.strip()
                break
        if ddl:
            break
    if not ddl:
        return False
    _journal({"what": what, "inverse": [ddl]})
    return True


def _record_irreversible(what, reason):
    """A destructive action with no way back. It is still journaled: the tab must show it and
    say why it cannot be restored, or the user reads an empty journal as 'nothing happened'."""
    _journal({"what": what, "inverse": [], "irreversible": reason})
    return True


def _ensure_journaled(what):
    """A drop whose definition could not be read still leaves a journal line: dbundo.run
    refuses a destructive statement that has none, and a swallowed read error must not turn
    into a drop that cannot be run at all (15 Dec 11:41: DROP SEQUENCE / TYPE / EVENT)."""
    if not any(e.get("pending") for e in UNDO_LOG):
        _record_irreversible(what, "تعذّر قراءة التعريف، فلا طريق للرجوع | "
                                   "the definition could not be read, so there is no way back")


def undo_last_drop(backend):
    """Put back the last dropped object. Returns how many statements ran."""
    if not UNDO_LOG:
        return 0
    entry = UNDO_LOG.pop()
    n = 0
    for stmt in entry["inverse"]:
        backend.execute(stmt)
        n += 1
    return n


def view_drop(backend, name):
    kind = backend.kind
    if kind in ("SQLite", "MySQL", "PostgreSQL", "SQL Server"):
        what = "view %s | عرض %s" % (name, name)
        if not _record_drop(backend, what, "SHOW CREATE VIEW %s" % qtable(kind, name)):
            # SHOW CREATE VIEW is MySQL's syntax; on PostgreSQL it fails and the view's text
            # cannot be read that way. The drop still has to happen - but it must leave a
            # journal line, or dbundo.run refuses it and the user cannot drop a view at all
            # (run 49483459343, 15 Dec 09:11: DROP VIEW raised "no journal line recorded").
            _record_irreversible(what, "تعذّر قراءة تعريف العرض، فلا طريق للرجوع | "
                                       "the view's definition could not be read, so there is no way back")
        dbundo.run(backend, "DROP VIEW IF EXISTS %s" % qtable(kind, name))
        return
    raise RuntimeError("views غير متاحة في %s | views not available for %s" % (kind, kind))


# ---------------- trigger editing ----------------

def trigger_full_definition(backend, name, table=None):
    """Full CREATE TRIGGER text (MariaDB / PostgreSQL / SQLite)."""
    kind = backend.kind
    if kind == "MySQL":
        _, rows, _ = backend.execute("SHOW CREATE TRIGGER %s" % qident(kind, name))
        # columns: Trigger, sql_mode, SQL Original Statement, ...
        return rows[0][2]
    if kind == "PostgreSQL":
        _, rows, _ = backend.execute(
            "SELECT pg_get_triggerdef(t.oid) FROM pg_trigger t "
            "WHERE t.tgname = '%s' AND NOT t.tgisinternal" % _esc(name))
        if not rows:
            raise RuntimeError("trigger not found: %s" % name)
        return rows[0][0] + ";"
    if kind == "SQLite":
        _, rows, _ = backend.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'trigger' AND name = '%s'" % _esc(name))
        if not rows or not rows[0][0]:
            raise RuntimeError("trigger not found: %s" % name)
        return rows[0][0]
    raise RuntimeError("تعديل Triggers غير متاح في %s | trigger editing not available for %s" % (kind, kind))


def trigger_apply(backend, name, sql, old_sql=None, table=None):
    """Save an edited trigger: DROP + CREATE, old text restored on failure.
    PostgreSQL drops need the table; it is looked up when not passed."""
    kind = backend.kind
    if "CREATE" not in sql.upper() or "TRIGGER" not in sql.upper():
        raise RuntimeError("يجب أن يكون النص CREATE TRIGGER | the text must be a CREATE TRIGGER statement")
    if kind not in ("MySQL", "PostgreSQL", "SQLite"):
        raise RuntimeError("تعديل Triggers غير متاح في %s | trigger editing not available for %s" % (kind, kind))
    if kind == "PostgreSQL":
        if not table:
            _, rows, _ = backend.execute(
                "SELECT t.tgrelid::regclass::text FROM pg_trigger t "
                "WHERE t.tgname = '%s' AND NOT t.tgisinternal LIMIT 1" % _esc(name))
            table = rows[0][0] if rows else None
        if table:
            try:
                _c, _r, _m = backend.execute(
                    "SELECT pg_get_triggerdef(t.oid) FROM pg_trigger t WHERE t.tgname = '%s' "
                    "AND NOT t.tgisinternal LIMIT 1" % _esc(name))
                if _r and _r[0][0]:
                    _journal({"what": "trigger %s | مشغّل %s" % (name, name),
                                     "inverse": [str(_r[0][0])]})
                else:
                    raise LookupError("no definition")
            except Exception:
                _record_irreversible("trigger %s | مشغّل %s" % (name, name),
                                     "تعذّر قراءة تعريف المشغّل، فلا طريق للرجوع | "
                                     "the trigger's definition could not be read, so there is no way back")
            dbundo.run(backend, "DROP TRIGGER IF EXISTS %s ON %s" % (
                qident(kind, name), qtable(kind, table)))
    else:
        try:
            _c, _r, _m = backend.execute("SHOW CREATE TRIGGER %s" % qident(kind, name))
            ddl = str(_r[0][2]) if _r and len(_r[0]) > 2 else ""
            if ddl:
                _journal({"what": "trigger %s | مشغّل %s" % (name, name),
                                 "inverse": [ddl]})
            else:
                raise LookupError("no definition")
        except Exception:
            _record_irreversible("trigger %s | مشغّل %s" % (name, name),
                                 "تعذّر قراءة تعريف المشغّل، فلا طريق للرجوع | "
                                 "the trigger's definition could not be read, so there is no way back")
        dbundo.run(backend, "DROP TRIGGER IF EXISTS %s" % qident(kind, name))
    try:
        backend.execute(sql)
    except Exception:
        if old_sql:
            try:
                backend.execute(old_sql)
            except Exception:
                pass
        raise


# ---------------- MariaDB events ----------------

def list_events(backend):
    """(columns, rows) of scheduled events (MariaDB/MySQL only)."""
    kind = backend.kind
    if kind != "MySQL":
        raise RuntimeError("الأحداث المجدولة متاحة في MariaDB/MySQL فقط | scheduled events exist only on MariaDB/MySQL")
    return backend.execute(
        "SELECT EVENT_NAME, STATUS, EVENT_TYPE, INTERVAL_VALUE, INTERVAL_FIELD, "
        "LAST_EXECUTED FROM information_schema.EVENTS WHERE EVENT_SCHEMA = DATABASE() "
        "ORDER BY 1")[:2]


def event_definition(backend, name):
    if backend.kind != "MySQL":
        raise RuntimeError("الأحداث متاحة في MariaDB/MySQL فقط | events exist only on MariaDB/MySQL")
    _, rows, _ = backend.execute("SHOW CREATE EVENT %s" % qident("MySQL", name))
    return rows[0][3]


def event_apply(backend, name, sql, old_sql=None):
    if backend.kind != "MySQL":
        raise RuntimeError("الأحداث متاحة في MariaDB/MySQL فقط | events exist only on MariaDB/MySQL")
    if "CREATE" not in sql.upper() or "EVENT" not in sql.upper():
        raise RuntimeError("يجب أن يكون النص CREATE EVENT | the text must be a CREATE EVENT statement")
    try:
        _c, _r, _m = backend.execute("SHOW CREATE EVENT %s" % qident("MySQL", name))
        if _r and len(_r[0]) > 2 and _r[0][2]:
            _journal({"what": "event %s | حدث %s" % (name, name),
                             "inverse": [str(_r[0][2])]})
    except Exception:
        pass
    _ensure_journaled("event %s | حدث %s" % (name, name))
    dbundo.run(backend, "DROP EVENT IF EXISTS %s" % qident("MySQL", name))
    try:
        backend.execute(sql)
    except Exception:
        if old_sql:
            try:
                backend.execute(old_sql)
            except Exception:
                pass
        raise


def event_set_status(backend, name, enable=True):
    if backend.kind != "MySQL":
        raise RuntimeError("الأحداث متاحة في MariaDB/MySQL فقط | events exist only on MariaDB/MySQL")
    backend.execute("ALTER EVENT %s %s" % (qident("MySQL", name), "ENABLE" if enable else "DISABLE"))


def event_drop(backend, name):
    if backend.kind != "MySQL":
        raise RuntimeError("الأحداث متاحة في MariaDB/MySQL فقط | events exist only on MariaDB/MySQL")
    _record_drop(backend, "event %s | حدث %s" % (name, name), "SHOW CREATE EVENT %s" % qident("MySQL", name))
    _ensure_journaled("event %s | حدث %s" % (name, name))
    dbundo.run(backend, "DROP EVENT IF EXISTS %s" % qident("MySQL", name))


# ---------------- PostgreSQL sequences ----------------

def list_sequences(backend):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("Sequences متاحة في PostgreSQL فقط | sequences exist only on PostgreSQL")
    return backend.execute(
        "SELECT sequence_name, data_type, start_value, minimum_value, maximum_value, "
        "increment FROM information_schema.sequences "
        "WHERE sequence_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1")[:2]


def create_sequence(backend, name, start=1, increment=1):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("Sequences متاحة في PostgreSQL فقط | sequences exist only on PostgreSQL")
    backend.execute("CREATE SEQUENCE %s START WITH %d INCREMENT BY %d" % (
        qident("PostgreSQL", name), int(start), int(increment)))


def sequence_restart(backend, name, value):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("Sequences متاحة في PostgreSQL فقط | sequences exist only on PostgreSQL")
    backend.execute("ALTER SEQUENCE %s RESTART WITH %d" % (qident("PostgreSQL", name), int(value)))


def sequence_value(backend, name):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("Sequences متاحة في PostgreSQL فقط | sequences exist only on PostgreSQL")
    _, rows, _ = backend.execute("SELECT nextval('%s')" % _esc(name))
    return rows[0][0]


def drop_sequence(backend, name):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("Sequences متاحة في PostgreSQL فقط | sequences exist only on PostgreSQL")
    # a sequence has no SHOW CREATE: its inverse is rebuilt from its own parameters
    try:
        _c, rows, _m = backend.execute(
            "SELECT data_type, start_value, increment_by, min_value, max_value, cycle "
            "FROM information_schema.sequences WHERE sequence_name = '%s'" % _esc(name))
        if rows:
            r = rows[0]
            _journal({"what": "sequence %s | تسلسل %s" % (name, name), "inverse": [
                "CREATE SEQUENCE %s AS %s START WITH %s INCREMENT BY %s MINVALUE %s MAXVALUE %s %s"
                % (qident("PostgreSQL", name), r[0], r[1], r[2], r[3], r[4],
                   "CYCLE" if str(r[5]).upper() in ("YES", "TRUE", "T") else "NO CYCLE")]})
    except Exception:
        pass
    _ensure_journaled("sequence %s | تسلسل %s" % (name, name))
    dbundo.run(backend, "DROP SEQUENCE IF EXISTS %s" % qident("PostgreSQL", name))


# ---------------- PostgreSQL custom types ----------------

def list_types(backend):
    """(columns, rows) of user-defined enum / composite types (PostgreSQL)."""
    if backend.kind != "PostgreSQL":
        raise RuntimeError("الأنواع المخصصة متاحة في PostgreSQL فقط | custom types exist only on PostgreSQL")
    return backend.execute(
        "SELECT t.typname, CASE t.typtype WHEN 'e' THEN 'enum' WHEN 'c' THEN 'composite' "
        "ELSE 'other' END, "
        "(SELECT string_agg(e.enumlabel, ', ' ORDER BY e.enumsortorder) "
        " FROM pg_enum e WHERE e.enumtypid = t.oid) "
        "FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
        "WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND t.typtype IN ('e','c') "
        "ORDER BY 1")[:2]


def create_enum_type(backend, name, labels):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("الأنواع المخصصة متاحة في PostgreSQL فقط | custom types exist only on PostgreSQL")
    if not labels:
        raise RuntimeError("يلزم وجود قيمة واحدة على الأقل | at least one label is required")
    backend.execute("CREATE TYPE %s AS ENUM (%s)" % (
        qident("PostgreSQL", name), ", ".join("'%s'" % _esc(l) for l in labels)))


def drop_type(backend, name):
    if backend.kind != "PostgreSQL":
        raise RuntimeError("الأنواع المخصصة متاحة في PostgreSQL فقط | custom types exist only on PostgreSQL")
    try:
        _c, rows, _m = backend.execute(
            "SELECT enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid "
            "WHERE t.typname = '%s' ORDER BY e.enumsortorder" % _esc(name))
        if rows:
            _journal({"what": "type %s | نوع %s" % (name, name), "inverse": [
                "CREATE TYPE %s AS ENUM (%s)" % (qident("PostgreSQL", name),
                                                 ", ".join("'%s'" % _esc(r[0]) for r in rows))]})
    except Exception:
        pass
    _ensure_journaled("type %s | نوع %s" % (name, name))
    dbundo.run(backend, "DROP TYPE IF EXISTS %s" % qident("PostgreSQL", name))


# ---------------- constraints (3.90.0) ----------------

def _split_top(body):
    """Split a CREATE TABLE body on top-level commas (quotes / parens aware)."""
    out, cur, depth, q = [], [], 0, None
    for ch in body:
        if q:
            cur.append(ch)
            if ch == q:
                q = None
            continue
        if ch in "\"'`[":
            q = "]" if ch == "[" else ch
            cur.append(ch)
        elif ch == "(":
            depth += 1; cur.append(ch)
        elif ch == ")":
            depth -= 1; cur.append(ch)
        elif ch == "," and depth == 0:
            out.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def _sqlite_parts(backend, table):
    rows = backend.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='%s'" % _esc(table))[1]
    if not rows:
        raise RuntimeError("no such table: %s" % table)
    sql = rows[0][0]
    a, b = sql.index("("), sql.rindex(")")
    return sql[:a], _split_top(sql[a + 1:b]), sql[b + 1:]


_SQ_KINDS = (("PRIMARY", "PRIMARY KEY"), ("UNIQUE", "UNIQUE"), ("CHECK", "CHECK"), ("FOREIGN", "FOREIGN KEY"))


def list_constraints(backend, table):
    """[(name, type, columns_text, definition)] for PRIMARY KEY / UNIQUE /
    FOREIGN KEY / CHECK on one table."""
    import re
    kind = backend.kind
    if kind == "SQLite":
        _h, items, _t = _sqlite_parts(backend, table)
        out = []
        for it in items:
            m = re.match(r"(?is)^(?:CONSTRAINT\s+(\S+)\s+)?(PRIMARY|UNIQUE|CHECK|FOREIGN)\b(.*)$", it)
            if m:
                typ = dict(_SQ_KINDS)[m.group(1 + 1).upper()]
                cm = re.match(r"\s*(?:KEY\s*)?\(([^)]*)\)", m.group(3))
                cols = cm.group(1).strip() if cm and typ != "CHECK" else ""
                out.append(((m.group(1) or "").strip('"`[]'), typ, cols, it))
            else:
                cname = re.match(r'\s*("[^"]+"|`[^`]+`|\[[^\]]+\]|\S+)', it).group(1).strip('"`[]')
                if re.search(r"(?i)\bPRIMARY\s+KEY\b", it):
                    out.append(("", "PRIMARY KEY", cname, it))
                if re.search(r"(?i)\bUNIQUE\b", it):
                    out.append(("", "UNIQUE", cname, it))
                if re.search(r"(?i)\bCHECK\s*\(", it):
                    out.append(("", "CHECK", cname, it))
                if re.search(r"(?i)\bREFERENCES\b", it):
                    out.append(("", "FOREIGN KEY", cname, it))
        return out
    if kind == "PostgreSQL":
        q = ("SELECT c.conname, CASE c.contype WHEN 'p' THEN 'PRIMARY KEY' WHEN 'u' THEN 'UNIQUE' "
             "WHEN 'f' THEN 'FOREIGN KEY' WHEN 'c' THEN 'CHECK' WHEN 'x' THEN 'EXCLUDE' END, "
             "COALESCE((SELECT string_agg(a.attname, ', ') FROM pg_attribute a WHERE a.attrelid = c.conrelid "
             "AND a.attnum = ANY(c.conkey)), ''), pg_get_constraintdef(c.oid) "
             "FROM pg_constraint c WHERE c.conrelid = '%s'::regclass AND c.contype IN ('p','u','f','c','x') ORDER BY 2, 1"
             % _esc(qtable(kind, table)))
        return [tuple(r) for r in backend.execute(q)[1]]
    if kind == "MySQL":
        t = _esc(table)
        rows = backend.execute(
            "SELECT tc.CONSTRAINT_NAME, tc.CONSTRAINT_TYPE, "
            "COALESCE((SELECT GROUP_CONCAT(k.COLUMN_NAME ORDER BY k.ORDINAL_POSITION SEPARATOR ', ') "
            "FROM information_schema.KEY_COLUMN_USAGE k WHERE k.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA "
            "AND k.TABLE_NAME = tc.TABLE_NAME AND k.CONSTRAINT_NAME = tc.CONSTRAINT_NAME), ''), "
            "COALESCE((SELECT CONCAT('REFERENCES ', k.REFERENCED_TABLE_NAME, '(', k.REFERENCED_COLUMN_NAME, ')') "
            "FROM information_schema.KEY_COLUMN_USAGE k WHERE k.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA "
            "AND k.TABLE_NAME = tc.TABLE_NAME AND k.CONSTRAINT_NAME = tc.CONSTRAINT_NAME "
            "AND k.REFERENCED_TABLE_NAME IS NOT NULL LIMIT 1), '') "
            "FROM information_schema.TABLE_CONSTRAINTS tc "
            "WHERE tc.TABLE_SCHEMA = DATABASE() AND tc.TABLE_NAME = '%s' ORDER BY 2, 1" % t)[1]
        out = [tuple(r) for r in rows]
        try:
            ck = backend.execute("SELECT CONSTRAINT_NAME, CHECK_CLAUSE FROM information_schema.CHECK_CONSTRAINTS "
                                 "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = '%s'" % t)[1]
            have = {(r[0], r[1]) for r in out}
            out = [r for r in out if r[1] != "CHECK"] + [(r[0], "CHECK", "", r[1]) for r in ck]
        except Exception:
            pass
        return out
    if kind == "SQL Server":
        sch, name = backend._split_schema(table, "dbo")
        o = "OBJECT_ID('%s')" % _esc(qtable(kind, table))
        out = []
        for r in backend.execute(
                "SELECT kc.name, CASE kc.type WHEN 'PK' THEN 'PRIMARY KEY' ELSE 'UNIQUE' END, "
                "STRING_AGG(c.name, ', ') FROM sys.key_constraints kc JOIN sys.index_columns ic "
                "ON ic.object_id = kc.parent_object_id AND ic.index_id = kc.unique_index_id "
                "JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id "
                "WHERE kc.parent_object_id = %s GROUP BY kc.name, kc.type" % o)[1]:
            out.append((r[0], r[1], r[2], ""))
        for r in backend.execute("SELECT name, 'CHECK', '', definition FROM sys.check_constraints "
                                 "WHERE parent_object_id = %s" % o)[1]:
            out.append(tuple(r))
        for r in backend.execute("SELECT name, 'FOREIGN KEY', '', OBJECT_NAME(referenced_object_id) "
                                 "FROM sys.foreign_keys WHERE parent_object_id = %s" % o)[1]:
            out.append(tuple(r))
        return out
    raise RuntimeError("constraints are for relational engines | القيود لقواعد البيانات العلائقية فقط")


def _constraint_clause(kind, ctype, name, columns, expr, ref_table, ref_cols, on_delete, on_update):
    ctype = ctype.upper()
    pre = ("CONSTRAINT %s " % qident(kind, name)) if name else ""
    cols = ", ".join(qident(kind, c) for c in columns or [])
    if ctype in ("PRIMARY KEY", "UNIQUE"):
        if not columns:
            raise RuntimeError("اختر عمودًا واحدًا على الأقل | pick at least one column")
        return "%s%s (%s)" % (pre, ctype, cols)
    if ctype == "CHECK":
        if not (expr or "").strip():
            raise RuntimeError("اكتب شرط الـ CHECK | the CHECK expression is empty")
        return "%sCHECK (%s)" % (pre, expr.strip())
    if ctype == "FOREIGN KEY":
        if not (columns and ref_table and ref_cols):
            raise RuntimeError("FK يتطلب أعمدة وجدولًا مرجعيًا | FK needs columns and a referenced table/columns")
        c = "%sFOREIGN KEY (%s) REFERENCES %s (%s)" % (
            pre, cols, qtable(kind, ref_table), ", ".join(qident(kind, x) for x in ref_cols))
        for word, act in (("DELETE", on_delete), ("UPDATE", on_update)):
            if act:
                if act.upper() not in ("CASCADE", "SET NULL", "SET DEFAULT", "RESTRICT", "NO ACTION"):
                    raise RuntimeError("bad referential action")
                c += " ON %s %s" % (word, act.upper())
        return c
    raise RuntimeError("unknown constraint type: %s" % ctype)


def _rebuild_journal_entry(backend, table, extra):
    """The journal line for a SQLite table rebuild: how to put the old shape and its rows back."""
    undo_tbl = table + "__zc_undo"
    orig = None
    try:
        _c, rows, _m = backend.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='%s'" % _esc(table))
        for row in (rows or []):
            if row and isinstance(row[0], str) and row[0].strip().upper().startswith("CREATE"):
                orig = row[0].strip()
                break
    except Exception:
        orig = None
    what = "rebuild %s | إعادة بناء %s" % (table, table)
    if not orig:
        return {"what": what, "inverse": [],
                "irreversible": "the original CREATE could not be read, so the old shape cannot be "
                                "rebuilt | تعذّرت قراءة تعريف الجدول الأصلي، فلا يمكن إعادة الشكل القديم"}
    return {"what": what, "inverse":
            ["CREATE TABLE %s AS SELECT * FROM %s" % (qident("SQLite", undo_tbl), qident("SQLite", table)),
             "DROP TABLE %s" % qident("SQLite", table),
             orig] + list(extra) +
            ["INSERT INTO %s SELECT * FROM %s" % (qident("SQLite", table), qident("SQLite", undo_tbl)),
             "DROP TABLE %s" % qident("SQLite", undo_tbl)]}


def _sqlite_rebuild(backend, table, new_items):
    """SQLite cannot ALTER constraints: rebuild the table with the edited
    body, copy the rows (the copy itself validates them), restore indexes and
    triggers. All inside one transaction; any failure rolls back."""
    db = backend._db
    head, _items, tail = _sqlite_parts(backend, table)
    extra = [r[0] for r in backend.execute(
        "SELECT sql FROM sqlite_master WHERE tbl_name='%s' AND type IN ('index','trigger') AND sql IS NOT NULL" % _esc(table))[1]]
    tmp = table + "__zc_new"
    import re
    head2 = re.sub(r'(?is)^(\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?)("[^"]+"|`[^`]+`|\[[^\]]+\]|\S+)',
                   lambda m: m.group(1) + qident("SQLite", tmp), head, count=1)
    new_sql = "%s(%s)%s" % (head2, ", ".join(new_items), tail)
    old_iso = db.isolation_level
    db.isolation_level = None
    cur = db.cursor()
    _jentry = None
    try:
        cur.execute("PRAGMA foreign_keys=OFF")
        cur.execute("BEGIN")
        cur.execute(new_sql)
        cur.execute("INSERT INTO %s SELECT * FROM %s" % (qident("SQLite", tmp), qident("SQLite", table)))
        # The rebuild drops the real table, so it is journaled like every other drop: the line
        # carries the original CREATE, the indexes and triggers, and a side copy of the rows, so
        # undo puts the old shape back with its data. Without a line the user would see an empty
        # journal after a destructive statement - and dbundo.run refuses to run it at all.
        _jentry = _journal(_rebuild_journal_entry(backend, table, extra))
        dbundo.run(cur, "DROP TABLE %s" % qident("SQLite", table))
        cur.execute("ALTER TABLE %s RENAME TO %s" % (qident("SQLite", tmp), qident("SQLite", table)))
        for x in extra:
            cur.execute(x)
        cur.execute("COMMIT")
    except Exception:
        if _jentry is not None and _jentry in UNDO_LOG:
            UNDO_LOG.remove(_jentry)   # the rebuild rolled back: the journal must not claim it
        try:
            cur.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        try:
            cur.execute("PRAGMA foreign_keys=ON")
        except Exception:
            pass
        db.isolation_level = old_iso
    return new_sql


def add_constraint(backend, table, ctype, name=None, columns=None, expr=None,
                   ref_table=None, ref_cols=None, on_delete=None, on_update=None):
    kind = backend.kind
    clause = _constraint_clause(kind, ctype, name, columns, expr, ref_table, ref_cols, on_delete, on_update)
    if kind == "SQLite":
        _h, items, _t = _sqlite_parts(backend, table)
        if ctype.upper() == "PRIMARY KEY" and any(c[1] == "PRIMARY KEY" for c in list_constraints(backend, table)):
            raise RuntimeError("الجدول عنده مفتاح أساسي بالفعل | the table already has a primary key")
        return _sqlite_rebuild(backend, table, items + [clause])
    sql = "ALTER TABLE %s ADD %s" % (qtable(kind, table), clause)
    backend.execute(sql)
    return sql


def drop_constraint(backend, table, name, ctype=None):
    kind = backend.kind
    ctype = (ctype or "").upper()
    if kind == "SQLite":
        import re
        _h, items, _t = _sqlite_parts(backend, table)
        keep, hit = [], False
        for it in items:
            m = re.match(r"(?is)^CONSTRAINT\s+(\S+)\s+", it)
            if m and m.group(1).strip('"`[]') == name:
                hit = True
                continue
            keep.append(it)
        if not hit:
            raise RuntimeError("SQLite: يمكن حذف القيود المسماة على مستوى الجدول فقط | "
                               "SQLite can only drop named table-level constraints (unnamed or inline ones need a table redesign)")
        return _sqlite_rebuild(backend, table, keep)
    t = qtable(kind, table)
    if kind == "MySQL":
        if ctype == "PRIMARY KEY":
            sql = "ALTER TABLE %s DROP PRIMARY KEY" % t
        elif ctype == "FOREIGN KEY":
            sql = "ALTER TABLE %s DROP FOREIGN KEY %s" % (t, qident(kind, name))
        elif ctype == "UNIQUE":
            sql = "ALTER TABLE %s DROP INDEX %s" % (t, qident(kind, name))
        else:
            sql = "ALTER TABLE %s DROP CONSTRAINT %s" % (t, qident(kind, name))
    else:
        sql = "ALTER TABLE %s DROP CONSTRAINT %s" % (t, qident(kind, name))
    # the constraint's own definition, read before the drop, so ADD CONSTRAINT can put it back
    try:
        _inv = None
        if kind == "MySQL":
            _c, _cols, _m = backend.execute(
                "SELECT column_name, referenced_table_name, referenced_column_name "
                "FROM information_schema.key_column_usage WHERE table_schema = DATABASE() "
                "AND table_name = '%s' AND constraint_name = '%s' ORDER BY ordinal_position"
                % (_esc(table), _esc(name)))
            if _cols:
                _c2, _rule, _m2 = backend.execute(
                    "SELECT delete_rule, update_rule FROM information_schema.referential_constraints "
                    "WHERE constraint_schema = DATABASE() AND constraint_name = '%s'"
                    % _esc(name))
                cols = ", ".join(qident(kind, r[0]) for r in _cols)
                if ctype == "PRIMARY KEY":
                    _inv = "ALTER TABLE %s ADD PRIMARY KEY (%s)" % (t, cols)
                elif ctype == "UNIQUE":
                    _inv = "ALTER TABLE %s ADD UNIQUE KEY %s (%s)" % (t, qident(kind, name), cols)
                elif ctype == "FOREIGN KEY" and _cols[0][1]:
                    rule = (" ON DELETE %s ON UPDATE %s" % (_rule[0][0], _rule[0][1])
                            if _rule else "")
                    _inv = ("ALTER TABLE %s ADD CONSTRAINT %s FOREIGN KEY (%s) REFERENCES %s (%s)%s"
                            % (t, qident(kind, name), cols, qtable(kind, _cols[0][1]),
                               ", ".join(qident(kind, r[2]) for r in _cols), rule))
        else:
            _c, _def, _m = backend.execute(
                "SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c "
                "JOIN pg_class t ON t.oid = c.conrelid WHERE t.relname = '%s' AND c.conname = '%s'"
                % (_esc(table), _esc(name)))
            if _def and _def[0][0]:
                _inv = "ALTER TABLE %s ADD CONSTRAINT %s %s" % (t, qident(kind, name), _def[0][0])
        if _inv:
            _journal({"what": "constraint %s | قيد %s" % (name, name), "inverse": [_inv]})
        else:
            _record_irreversible("constraint %s | قيد %s" % (name, name),
                                 "the server gave no definition to rebuild this constraint "
                                 "| السيرفر مدّاش تعريف يتعاد بيه القيد")
    except Exception:
        pass
    dbundo.run(backend, sql)
    return sql


def validate_constraint(backend, table, name):
    """PostgreSQL: VALIDATE CONSTRAINT (for constraints added NOT VALID)."""
    if backend.kind != "PostgreSQL":
        raise RuntimeError("VALIDATE CONSTRAINT متاح في PostgreSQL فقط | VALIDATE CONSTRAINT exists only on PostgreSQL")
    backend.execute("ALTER TABLE %s VALIDATE CONSTRAINT %s" % (qtable("PostgreSQL", table), qident("PostgreSQL", name)))


# ---------------- definition + dependencies (3.92.2) ----------------

def object_ddl(backend, kind, name, table=None, schema=""):
    """The object's definition as SQL text, read from the server's own catalog.
    Never guessed: an engine that cannot produce it raises with a plain reason."""
    import re  # noqa: F401  (kept local; the module imports it inside helpers)
    k = backend.kind
    if kind == "table":
        return _table_ddl_for_dump(backend, name)
    if kind == "view":
        return view_definition(backend, name)
    if kind in ("routine", "function"):
        return routine_definition(backend, name)
    if kind == "trigger":
        return trigger_full_definition(backend, name, table)
    if kind == "event":
        return event_definition(backend, name)
    if kind == "index":
        if k == "PostgreSQL":
            rows = backend.execute("SELECT indexdef FROM pg_indexes WHERE indexname = '%s'" % _esc(name))[1]
            if rows:
                return rows[0][0]
        elif k == "SQLite":
            rows = backend.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = '%s'"
                                   % _esc(name))[1]
            if rows and rows[0][0]:
                return rows[0][0]
            return "-- %s\n-- (auto index from a UNIQUE or PRIMARY KEY constraint: no separate DDL)" % name
        elif k == "MySQL":
            # MySQL keeps no index DDL: rebuild the statement from SHOW INDEX
            rows = backend.execute("SHOW INDEX FROM %s" % qtable(k, table))[1]
            want = [r for r in rows if r[2] == name]
            if not want:
                raise RuntimeError("index %s not found on %s | الفهرس غير موجود" % (name, table))
            cols = [r[4] for r in sorted(want, key=lambda r: r[3])]
            uniq = "UNIQUE " if not want[0][1] else ""
            return "CREATE %sINDEX %s ON %s (%s);" % (
                uniq, qident(k, name), qtable(k, table), ", ".join(qident(k, c) for c in cols))
        raise RuntimeError("لا يوجد تعريف مخزّن لهذا الفهرس | no stored index definition on this engine")
    if kind == "sequence":
        if k != "PostgreSQL":
            raise RuntimeError("Sequences على PostgreSQL فقط | sequences are PostgreSQL only")
        rows = backend.execute(
            "SELECT sequencename, start_value, increment_by, min_value, max_value, cycle "
            "FROM pg_sequences WHERE sequencename = '%s'" % _esc(name))[1]
        if not rows:
            raise RuntimeError("sequence %s not found | غير موجود" % name)
        r = rows[0]
        return ("CREATE SEQUENCE %s\n    START WITH %s\n    INCREMENT BY %s\n"
                "    MINVALUE %s\n    MAXVALUE %s\n    %s;" % (
                    qident(k, r[0]), r[1], r[2], r[3], r[4], "CYCLE" if r[5] else "NO CYCLE"))
    raise RuntimeError("نوع غير معروف | unknown object kind: %s" % kind)


def dependencies(backend, table, schema=""):
    """What this table depends on, and what depends on it.
    Returns [(relation, name, detail)] with relation one of
    out / in / view / trigger / routine."""
    import re
    k = backend.kind
    tname = str(table).split(".")[-1]
    out = []
    try:
        fks = list_fks(backend, None)
    except Exception:
        fks = []
    for src, col, rt, rc in fks:
        if str(src).lower() == tname.lower():
            out.append(("out", str(rt), "%s.%s -> %s.%s" % (src, col, rt, rc)))
        elif str(rt).lower() == tname.lower():
            out.append(("in", str(src), "%s.%s -> %s.%s" % (src, col, rt, rc)))
    try:
        _cols, vrows = list_views(backend)      # (columns, rows): row 0 is the name
        for row in list(vrows)[:300]:
            vname = str(row[0])
            body = str(row[1] or "") if len(row) > 1 else ""
            if not body:
                try:
                    body = view_definition(backend, vname) or ""
                except Exception:
                    body = ""
            if re.search(r"\b%s\b" % re.escape(tname), body, re.I):
                out.append(("view", vname, ""))
    except Exception:
        pass
    try:
        if k == "MySQL":
            rows = backend.execute("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS "
                                   "WHERE EVENT_OBJECT_TABLE = '%s' AND TRIGGER_SCHEMA = DATABASE()"
                                   % _esc(tname))[1]
        elif k == "SQLite":
            rows = backend.execute("SELECT name FROM sqlite_master WHERE type = 'trigger' "
                                   "AND tbl_name = '%s'" % _esc(tname))[1]
        elif k == "PostgreSQL":
            rows = backend.execute(
                "SELECT t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
                "WHERE NOT t.tgisinternal AND c.relname = '%s'" % _esc(tname))[1]
        elif k == "SQL Server":
            rows = backend.execute("SELECT name FROM sys.triggers WHERE parent_id = OBJECT_ID('%s')"
                                   % _esc(tname))[1]
        else:
            rows = []
        for r in rows:
            out.append(("trigger", str(r[0]), ""))
    except Exception:
        pass
    try:
        if k in ("MySQL", "PostgreSQL", "SQL Server"):
            q = ("SELECT ROUTINE_NAME FROM information_schema.ROUTINES "
                 "WHERE ROUTINE_DEFINITION LIKE '%%%s%%'" % tname)
            for r in backend.execute(q)[1][:200]:
                out.append(("routine", str(r[0]), ""))
    except Exception:
        pass
    return out


# ---------------- server status / slow queries / maintenance (3.92.2) ----------------

def server_status(backend):
    """[(label, value)] describing the server that is connected right now."""
    k = backend.kind
    out = []
    def one(q):
        try:
            return backend.execute_live(q)[1]
        except Exception:
            return []
    if k == "MySQL":
        for q in ("SELECT VERSION()", "SELECT DATABASE()"):
            r = one(q)
            if r:
                out.append(("version" if "VERSION" in q else "database", str(r[0][0])))
        for name in ("Uptime", "Threads_connected", "Threads_running", "Questions",
                     "Slow_queries", "Aborted_connects"):
            r = one("SHOW GLOBAL STATUS LIKE '%s'" % name)
            if r:
                out.append((str(r[0][0]), str(r[0][1])))
        r = one("SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) "
                "FROM information_schema.tables WHERE table_schema = DATABASE()")
        if r and r[0][0] is not None:
            out.append(("size_mb", str(r[0][0])))
    elif k == "PostgreSQL":
        for label, q in (("version", "SELECT version()"), ("database", "SELECT current_database()"),
                         ("connections", "SELECT count(*) FROM pg_stat_activity"),
                         ("active", "SELECT count(*) FROM pg_stat_activity WHERE state = 'active'"),
                         ("size", "SELECT pg_size_pretty(pg_database_size(current_database()))")):
            r = one(q)
            if r:
                out.append((label, str(r[0][0])))
    elif k == "SQLite":
        for label, q in (("file", "PRAGMA database_list"), ("page_size", "PRAGMA page_size"),
                         ("page_count", "PRAGMA page_count"), ("journal", "PRAGMA journal_mode"),
                         ("foreign_keys", "PRAGMA foreign_keys")):
            r = one(q)
            if r:
                if label == "file":
                    out.append(("file", str(r[0][2])))
                else:
                    out.append((label, str(r[0][0])))
    elif k == "SQL Server":
        for label, q in (("version", "SELECT @@VERSION"), ("database", "SELECT DB_NAME()"),
                         ("connections", "SELECT COUNT(*) FROM sys.dm_exec_sessions"),
                         ("size_mb", "SELECT CAST(SUM(size) * 8.0 / 1024 AS DECIMAL(10,2)) "
                                     "FROM sys.database_files")):
            r = one(q)
            if r:
                out.append((label, str(r[0][0])))
    else:
        out.append(("engine", k))
    return out


def slow_queries(backend, limit=20):
    """(columns, rows, note). Real server data where the engine keeps it: MariaDB
    and MySQL from performance_schema digests, PostgreSQL from pg_stat_statements
    when that extension is installed, and the live process list as a fallback."""
    k = backend.kind
    if k == "MySQL":
        try:
            rows = backend.execute(
                "SELECT DIGEST_TEXT, COUNT_STAR AS runs, "
                "ROUND(SUM_TIMER_WAIT / 1000000000000, 3) AS total_s, "
                "ROUND(AVG_TIMER_WAIT / 1000000000, 2) AS avg_ms "
                "FROM performance_schema.events_statements_summary_by_digest "
                "WHERE DIGEST_TEXT IS NOT NULL ORDER BY SUM_TIMER_WAIT DESC LIMIT %d" % int(limit))[1]
            if rows:
                return (["statement", "runs", "total_s", "avg_ms"], rows,
                        "from performance_schema (totals since the server started)")
        except Exception as e:
            pass
        rows = backend.execute(
            "SELECT ID, USER, HOST, DB, TIME AS seconds, LEFT(INFO, 120) AS statement "
            "FROM information_schema.PROCESSLIST WHERE COMMAND <> 'Sleep' ORDER BY TIME DESC "
            "LIMIT %d" % int(limit))[1]
        return (["id", "user", "host", "db", "seconds", "statement"], rows,
                "live process list (performance_schema has no digests on this server)")
    if k == "PostgreSQL":
        try:
            rows = backend.execute(
                "SELECT left(query, 120) AS statement, calls, "
                "round(total_exec_time::numeric, 2) AS total_ms, "
                "round(mean_exec_time::numeric, 2) AS mean_ms "
                "FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT %d" % int(limit))[1]
            if rows:
                return (["statement", "calls", "total_ms", "mean_ms"], rows,
                        "from pg_stat_statements")
        except Exception:
            pass
        rows = backend.execute_live(
            "SELECT pid, usename, state, now() - query_start AS running, left(query, 120) AS statement "
            "FROM pg_stat_activity WHERE state <> 'idle' ORDER BY query_start LIMIT %d" % int(limit))[1]
        return (["pid", "user", "state", "running", "statement"], rows,
                "live activity (pg_stat_statements is not installed here)")
    if k == "SQL Server":
        rows = backend.execute(
            "SELECT TOP %d r.session_id, r.status, r.total_elapsed_time / 1000 AS seconds, "
            "LEFT(t.text, 120) AS statement FROM sys.dm_exec_requests r "
            "CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) t ORDER BY r.total_elapsed_time DESC"
            % int(limit))[1]
        return (["session", "status", "seconds", "statement"], rows, "live requests")
    return ([], [], "هذا المحرك لا يسجّل استعلامات | this engine keeps no query log")


def maintenance_sql(backend, table, op):
    """The statement that runs maintenance on one table, per engine."""
    k = backend.kind
    t = qtable(k, table)
    if op == "analyze":
        if k in ("MySQL", "MariaDB"):
            return "ANALYZE TABLE %s" % t
        if k == "SQLite":
            return "ANALYZE"
        if k == "PostgreSQL":
            return "ANALYZE %s" % t
        if k == "SQL Server":
            return "UPDATE STATISTICS %s" % t
    if op == "optimize":
        if k == "MySQL":
            return "OPTIMIZE TABLE %s" % t
        if k == "SQLite":
            return "VACUUM"
        if k == "PostgreSQL":
            return "VACUUM (ANALYZE) %s" % t
        if k == "SQL Server":
            return "ALTER INDEX ALL ON %s REORGANIZE" % t
    raise RuntimeError("عملية غير مدعومة هنا | not supported on %s" % k)


def run_maintenance(backend, table, op):
    """Run the maintenance statement and return the server's own answer.

    VACUUM refuses to run inside a transaction, and the PostgreSQL connection is
    normally left in transaction mode, so the statement failed with
    "VACUUM cannot run inside a transaction block". Turn autocommit on for this one
    statement and put the connection back the way it was afterwards."""
    sql = maintenance_sql(backend, table, op)
    db = getattr(backend, "_db", None)
    was = None
    if backend.kind == "PostgreSQL" and db is not None and hasattr(db, "autocommit"):
        try:
            was = bool(db.autocommit)
            if not was:
                try:
                    db.rollback()
                except Exception:
                    pass
                db.autocommit = True
        except Exception:
            was = None
    try:
        cols, rows, msg = backend.execute(sql)
    finally:
        if was is not None:
            try:
                db.autocommit = was
            except Exception:
                pass
    try:
        backend._db.commit()
    except Exception:
        pass
    return sql, cols, rows, msg


# ---------------- compare, sync and snapshots (3.92.2) ----------------
# A snapshot is plain JSON, so two snapshots can be diffed offline - the servers do
# not have to be reachable at the same time, and an old snapshot keeps its evidence.

SNAP_DIR = os.path.expanduser("~/.zcode/db_snapshots")


def _col_detail(backend, table):
    """[(name, type, nullable, default)] - the four things a compare cares about."""
    k = backend.kind
    esc = lambda s: str(s).replace("'", "''")
    if k == "SQLite":
        rows = backend.execute('PRAGMA table_info("%s")' % str(table).replace('"', ''))[1]
        return [(r[1], str(r[2] or ""), not bool(r[3]), r[4]) for r in rows]
    if k == "MySQL":
        rows = backend.execute(
            "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = '%s' ORDER BY ORDINAL_POSITION" % esc(table))[1]
        return [(r[0], r[1], r[2] == "YES", r[3]) for r in rows]
    if k == "PostgreSQL":
        rows = backend.execute(
            "SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns "
            "WHERE table_name = '%s' ORDER BY ordinal_position" % esc(table))[1]
        return [(r[0], r[1], r[2] == "YES", r[3]) for r in rows]
    if k == "SQL Server":
        rows = backend.execute(
            "SELECT c.name, ty.name, c.is_nullable, dc.definition FROM sys.columns c "
            "JOIN sys.types ty ON ty.user_type_id = c.user_type_id "
            "LEFT JOIN sys.default_constraints dc ON dc.object_id = c.default_object_id "
            "WHERE c.object_id = OBJECT_ID('%s') ORDER BY c.column_id" % esc(table))[1]
        return [(r[0], r[1], bool(r[2]), r[3]) for r in rows]
    return []


def _index_detail(backend, table):
    """[{"name","unique","columns"}] - enough to recreate the index."""
    k = backend.kind
    esc = lambda s: str(s).replace("'", "''")
    out = []
    if k == "SQLite":
        for r in backend.execute('PRAGMA index_list("%s")' % str(table).replace('"', ''))[1]:
            cols = [c[2] for c in backend.execute('PRAGMA index_info("%s")' % str(r[1]).replace('"', ''))[1]]
            out.append({"name": str(r[1]), "unique": bool(r[2]), "columns": [str(c) for c in cols if c]})
    elif k in ("MySQL", "MariaDB"):
        rows = backend.execute("SHOW INDEX FROM `%s`" % str(table).replace("`", ""))[1]
        grouped = {}
        for r in rows:
            name = str(r[2]); col = str(r[4])
            if name == "PRIMARY":
                continue
            grouped.setdefault(name, {"name": name, "unique": not bool(r[1]), "columns": []})
            grouped[name]["columns"].append((int(r[3]), col))
        for g in grouped.values():
            g["columns"] = [c for _i, c in sorted(g["columns"])]
            out.append(g)
    elif k == "SQL Server":
        # unproven here: there is no SQL Server on this machine to drive it against
        rows = backend.execute(
            "SELECT i.name, i.is_unique, c.name, ic.key_ordinal FROM sys.indexes i "
            "JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id "
            "JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id "
            "WHERE i.object_id = OBJECT_ID('%s') AND i.is_primary_key = 0 AND i.name IS NOT NULL "
            "ORDER BY i.name, ic.key_ordinal" % esc(table))[1]
        grouped = {}
        for r in rows:
            g = grouped.setdefault(str(r[0]), {"name": str(r[0]), "unique": bool(r[1]), "columns": []})
            g["columns"].append(str(r[2]))
        out = list(grouped.values())
    elif k == "PostgreSQL":
        for r in backend.execute(
                "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = '%s'" % esc(table))[1]:
            definition = str(r[1])
            unique = " UNIQUE " in definition.upper()
            cols = definition[definition.find("(") + 1:definition.rfind(")")]
            out.append({"name": str(r[0]), "unique": unique,
                        "columns": [c.strip().strip('"') for c in cols.split(",") if c.strip()]})
    return out


def _fk_detail(backend, table):
    """[{"name","columns","ref_table","ref_columns","on_delete"}]."""
    k = backend.kind
    esc = lambda s: str(s).replace("'", "''")
    out = []
    if k == "SQLite":
        for r in backend.execute('PRAGMA foreign_key_list("%s")' % str(table).replace('"', ''))[1]:
            out.append({"name": "fk_%s_%s" % (table, r[3]), "columns": [str(r[3])],
                        "ref_table": str(r[2]), "ref_columns": [str(r[4])], "on_delete": str(r[6] or "")})
    elif k in ("MySQL", "MariaDB"):
        rows = backend.execute(
            "SELECT k.CONSTRAINT_NAME, k.COLUMN_NAME, k.REFERENCED_TABLE_NAME, k.REFERENCED_COLUMN_NAME, "
            "r.DELETE_RULE FROM information_schema.KEY_COLUMN_USAGE k "
            "JOIN information_schema.REFERENTIAL_CONSTRAINTS r ON r.CONSTRAINT_NAME = k.CONSTRAINT_NAME "
            "AND r.CONSTRAINT_SCHEMA = k.TABLE_SCHEMA "
            "WHERE k.TABLE_SCHEMA = DATABASE() AND k.TABLE_NAME = '%s' "
            "AND k.REFERENCED_TABLE_NAME IS NOT NULL ORDER BY k.ORDINAL_POSITION" % esc(table))[1]
        grouped = {}
        for r in rows:
            g = grouped.setdefault(str(r[0]), {"name": str(r[0]), "columns": [], "ref_table": str(r[2]),
                                               "ref_columns": [], "on_delete": str(r[4] or "")})
            g["columns"].append(str(r[1])); g["ref_columns"].append(str(r[3]))
        out = list(grouped.values())
    elif k == "PostgreSQL":
        rows = backend.execute(
            "SELECT tc.constraint_name, kcu.column_name, ccu.table_name, ccu.column_name, rc.delete_rule "
            "FROM information_schema.table_constraints tc "
            "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
            "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
            "LEFT JOIN information_schema.referential_constraints rc ON rc.constraint_name = tc.constraint_name "
            "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_name = '%s' "
            "ORDER BY kcu.ordinal_position" % esc(table))[1]
        grouped = {}
        for r in rows:
            g = grouped.setdefault(str(r[0]), {"name": str(r[0]), "columns": [], "ref_table": str(r[2]),
                                               "ref_columns": [], "on_delete": str(r[4] or "")})
            g["columns"].append(str(r[1])); g["ref_columns"].append(str(r[3]))
        out = list(grouped.values())
    return out


def schema_snapshot(backend, tables=None):
    """{table: {columns, pk, fks, indexes}} read from the live server.
    `tables` narrows the snapshot to those tables (a compare of two schemas, not two servers)."""
    from .datapanel import table_fks
    snap = {}
    try:
        views = {str(v[0]) for v in list_views(backend)}
    except Exception:
        views = set()
    have = sorted(str(x) for x in backend.list_tables())
    if tables is not None:
        want = [str(t) for t in tables]
        have = [t for t in want if t in have]
    for t in have:
        try:
            cols = _col_detail(backend, t)
        except Exception:
            cols = []
        try:
            pk = [str(c) for c in backend.primary_keys(t)]
        except Exception:
            pk = []
        try:
            fks = _fk_detail(backend, t)
        except Exception:
            fks = []
        try:
            idx = _index_detail(backend, t)
        except Exception:
            idx = []
        snap[t] = {"kind": "view" if t in views else "table",
                   "columns": [[c[0], str(c[1] or ""), bool(c[2]),
                                None if c[3] is None else str(c[3])] for c in cols],
                   "pk": pk, "fks": fks, "indexes": idx}
    return snap


def snapshot_save(name, snap):
    os.makedirs(SNAP_DIR, exist_ok=True)
    safe = "".join(ch if (ch.isalnum() or ch in "-_.") else "_" for ch in str(name)) or "snapshot"
    path = os.path.join(SNAP_DIR, safe + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=1, sort_keys=True)
    return path


def snapshot_load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def list_snapshots():
    try:
        return sorted(os.path.join(SNAP_DIR, n) for n in os.listdir(SNAP_DIR) if n.endswith(".json"))
    except OSError:
        return []


def diff_snapshots(left, right):
    """[(kind, table, detail)] describing how `right` differs from `left`."""
    out = []
    for t in sorted(set(left) | set(right)):
        if t not in right:
            out.append(("table_missing", t, "in left only"))
            continue
        if t not in left:
            out.append(("table_extra", t, "in right only"))
            continue
        lc = {c[0]: c for c in left[t].get("columns", [])}
        rc = {c[0]: c for c in right[t].get("columns", [])}
        for name in [c[0] for c in left[t].get("columns", [])]:
            if name not in rc:
                out.append(("column_missing", t, name))
                continue
            a, b = lc[name], rc[name]
            if str(a[1]).lower() != str(b[1]).lower():
                out.append(("type_differs", t, "%s: %s -> %s" % (name, b[1], a[1])))
            if bool(a[2]) != bool(b[2]):
                out.append(("null_differs", t, "%s: nullable %s -> %s" % (name, b[2], a[2])))
            if (a[3] or None) != (b[3] or None):
                out.append(("default_differs", t, "%s: %s -> %s" % (name, b[3], a[3])))
        for name in [c[0] for c in right[t].get("columns", [])]:
            if name not in lc:
                out.append(("column_extra", t, name))
        if sorted(left[t].get("pk", [])) != sorted(right[t].get("pk", [])):
            out.append(("pk_differs", t, "%s -> %s" % (right[t].get("pk"), left[t].get("pk"))))
        def fk_key(f):
            return (tuple(f.get("columns", [])), f.get("ref_table", ""),
                    tuple(f.get("ref_columns", [])), (f.get("on_delete") or "").upper())
        lf = {fk_key(f): f for f in left[t].get("fks", [])}
        rf = {fk_key(f): f for f in right[t].get("fks", [])}
        for k in sorted(set(lf) - set(rf)):
            out.append(("fk_missing", t, "%s -> %s" % (",".join(k[0]), k[1])))
        for k in sorted(set(rf) - set(lf)):
            out.append(("fk_extra", t, "%s -> %s" % (",".join(k[0]), k[1])))

        def ix_key(i):
            return (tuple(i.get("columns", [])), bool(i.get("unique")))
        li = {ix_key(i): i for i in left[t].get("indexes", [])}
        ri = {ix_key(i): i for i in right[t].get("indexes", [])}
        for k in sorted(set(li) - set(ri)):
            out.append(("index_missing", t, "%s%s on (%s)" % (
                "unique " if k[1] else "", li[k].get("name", ""), ", ".join(k[0]))))
        for k in sorted(set(ri) - set(li)):
            out.append(("index_extra", t, "%s on (%s)" % (ri[k].get("name", ""), ", ".join(k[0]))))
    return out


def _sql_lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def _col_def(kind, col):
    """One column definition from a snapshot entry [name, type, nullable, default]."""
    name, ctype, nullable, default = col[0], col[1], col[2], col[3]
    d = "%s %s" % (qident(kind, name), ctype)
    d += "" if nullable else " NOT NULL"
    if default is not None and str(default) != "":
        d += " DEFAULT %s" % (default if str(default).upper().startswith(("CURRENT_", "NOW(", "NULL")) or str(default).replace(".", "", 1).isdigit() else _sql_lit(default))
    return d


def sync_plan(diffs, kind, left_snap=None, ddl_of=None):
    """(statements to run, comments to review) that make the right side look like the
    left. Additive changes and type fixes run; anything that drops a table, column or
    index is left as a comment, because a compare tool that deletes on its own is not one."""
    left_snap = left_snap or {}
    run, manual = [], []
    qt = lambda n: qtable(kind, n)
    def col_of(table, name):
        for c in left_snap.get(table, {}).get("columns", []):
            if c[0] == name:
                return c
        return None
    # a child table cannot be created before its parent: order the missing tables so
    # every table comes after the tables it points at
    missing = [d[1] for d in diffs if d[0] == "table_missing"]
    order, placed = [], set()
    for _ in range(len(missing) + 1):
        for t in missing:
            if t in placed:
                continue
            refs = {f.get("ref_table") for f in left_snap.get(t, {}).get("fks", []) if f.get("ref_table")}
            if all((r not in missing) or (r in placed) for r in refs):
                order.append(t); placed.add(t)
    order += [t for t in missing if t not in placed]
    # a view needs the tables it reads, so it is created after every table
    order = ([t for t in order if left_snap.get(t, {}).get("kind") != "view"] +
             [t for t in order if left_snap.get(t, {}).get("kind") == "view"])
    rest = [d for d in diffs if d[0] != "table_missing"]
    table_diffs = [("table_missing", t, "in left only") for t in order]
    for kind_name, table, detail in table_diffs + rest:
        if kind_name == "table_missing":
            ddl = ddl_of(table) if ddl_of else None
            if ddl:
                run.append(str(ddl).strip().rstrip(";") + ";")
            else:
                manual.append("-- create table %s (no DDL available)" % table)
        elif kind_name == "column_missing":
            c = col_of(table, detail)
            if c and kind in ("MySQL", "MariaDB", "PostgreSQL", "SQL Server", "SQLite"):
                run.append("ALTER TABLE %s ADD COLUMN %s;" % (qt(table), _col_def(kind, c)))
            else:
                manual.append("-- add column %s.%s (type unknown)" % (table, detail))
        elif kind_name in ("type_differs", "null_differs", "default_differs"):
            colname = detail.split(":")[0].strip()
            c = col_of(table, colname)
            if not c:
                manual.append("-- %s %s.%s (no definition in the snapshot)" % (kind_name, table, colname))
            elif kind in ("MySQL", "MariaDB"):
                run.append("ALTER TABLE %s MODIFY COLUMN %s;" % (qt(table), _col_def(kind, c)))
            elif kind == "PostgreSQL":
                run.append("ALTER TABLE %s ALTER COLUMN %s TYPE %s;" % (qt(table), qident(kind, colname), c[1]))
                run.append("ALTER TABLE %s ALTER COLUMN %s %s NOT NULL;"
                           % (qt(table), qident(kind, colname), "DROP" if c[2] else "SET"))
            else:
                manual.append("-- fix %s on %s.%s (this engine needs a table rebuild)"
                              % (kind_name, table, colname))
        elif kind_name == "index_missing":
            idx = None
            for i in left_snap.get(table, {}).get("indexes", []):
                label = "%s%s on (%s)" % ("unique " if i.get("unique") else "", i.get("name", ""),
                                          ", ".join(i.get("columns", [])))
                if label == detail:
                    idx = i
                    break
            if idx and kind in ("MySQL", "MariaDB", "PostgreSQL", "SQLite", "SQL Server"):
                run.append("CREATE %sINDEX %s ON %s (%s);" % (
                    "UNIQUE " if idx.get("unique") else "", qident(kind, idx["name"]), qt(table),
                    ", ".join(qident(kind, c) for c in idx["columns"])))
            else:
                manual.append("-- create index on %s: %s" % (table, detail))
        elif kind_name == "fk_missing":
            fk = None
            for f in left_snap.get(table, {}).get("fks", []):
                label = "%s -> %s" % (",".join(f.get("columns", [])), f.get("ref_table", ""))
                if label == detail:
                    fk = f
                    break
            if fk:
                run.append("ALTER TABLE %s ADD CONSTRAINT %s FOREIGN KEY (%s) REFERENCES %s (%s)%s;" % (
                    qt(table), qident(kind, fk.get("name") or ("fk_%s" % table)),
                    ", ".join(qident(kind, c) for c in fk["columns"]), qt(fk["ref_table"]),
                    ", ".join(qident(kind, c) for c in fk["ref_columns"]),
                    (" ON DELETE " + fk["on_delete"]) if fk.get("on_delete") and
                    fk["on_delete"].upper() not in ("NO ACTION", "RESTRICT") else ""))
            else:
                manual.append("-- add foreign key on %s: %s" % (table, detail))
        elif kind_name in ("table_extra", "column_extra", "index_extra", "fk_extra"):
            manual.append("-- %s %s %s exists only on the right (dropping it is your call)"
                          % (kind_name.split("_")[0], table, detail))
        else:
            manual.append("-- %s on %s: %s" % (kind_name, table, detail))
    return run, manual


def sync_sql(diffs, kind, left_snap=None, ddl_of=None):
    """The sync script as text: the statements, then what a human must decide."""
    run, manual = sync_plan(diffs, kind, left_snap, ddl_of)
    head = ["-- %d statement(s) to run, %d to review" % (len(run), len(manual))]
    body = ["-- run:"] + (run or ["-- (none)"])
    if manual:
        body += ["", "-- review (not run):"] + manual
    return "\n".join(head + [""] + body) + "\n"


def apply_sync(backend, diffs, kind, left_snap=None, ddl_of=None):
    """Run the additive part of the sync and return (ran, failed)."""
    ran, failed = [], []
    stmts, _manual = sync_plan(diffs, kind, left_snap, ddl_of)
    for st in stmts:
        try:
            backend.execute(st)
            ran.append(st)
        except Exception as e:
            failed.append((st, str(e)))
    try:
        backend._db.commit()
    except Exception:
        pass
    return ran, failed


def compare_data(backend_a, backend_b, table, key_cols=None, limit=20000):
    """Row-level compare keyed by the primary key. -> (columns, rows, note)."""
    kind_a, kind_b = backend_a.kind, backend_b.kind
    cols = [c[0] for c in _col_detail(backend_a, table)]
    key = list(key_cols or [])
    if not key:
        try:
            key = [str(c) for c in backend_a.primary_keys(table)]
        except Exception:
            key = []
    if not key:
        return (["note"], [[T("no primary key on %s - a row compare needs a key | "
                             "لا يوجد مفتاح أساسي على %s — المقارنة محتاجة مفتاح" % (table, table))]],
                T("no primary key | لا يوجد مفتاح أساسي"))
    sel = ", ".join(qident(kind_a, c) for c in cols)
    qa = "SELECT %s FROM %s ORDER BY %s LIMIT %d" % (sel, qtable(kind_a, table),
                                                     ", ".join(qident(kind_a, k) for k in key), int(limit))
    qb = "SELECT %s FROM %s ORDER BY %s LIMIT %d" % (sel, qtable(kind_b, table),
                                                     ", ".join(qident(kind_b, k) for k in key), int(limit))
    ra = backend_a.execute(qa)[1]
    rb = backend_b.execute(qb)[1]
    ki = [cols.index(k) for k in key]
    def index(rows):
        d = {}
        for r in rows:
            d[tuple(str(r[i]) for i in ki)] = tuple(r)
        return d
    da, db_ = index(ra), index(rb)
    rows = []
    for k in sorted(set(da) | set(db_)):
        if k not in db_:
            rows.append([", ".join(k), "only in left", ""])
        elif k not in da:
            rows.append([", ".join(k), "only in right", ""])
        elif da[k] != db_[k]:
            diff_cols = [cols[i] for i in range(len(cols)) if da[k][i] != db_[k][i]]
            rows.append([", ".join(k), "differs", ", ".join(diff_cols)])
    note = T("%d row(s) on the left, %d on the right, %d difference(s) | %s على الشمال، %d على اليمين، %d اختلاف" % (len(ra), len(rb), len(rows), rows_ar(len(ra)), len(rb), len(rows)))
    return (["key", "state", "columns"], rows, note)


def data_sync_sql(backend_a, backend_b, table, key_cols=None, limit=20000):
    """INSERT the rows that exist only on the left and UPDATE the rows that differ,
    with the left's own values. Never deletes anything on the right."""
    kind = backend_b.kind
    cols = [c[0] for c in _col_detail(backend_a, table)]
    key = list(key_cols or [])
    if not key:
        try:
            key = [str(c) for c in backend_a.primary_keys(table)]
        except Exception:
            key = []
    if not key:
        return ""
    sel = ", ".join(qident(kind, c) for c in cols)
    ra = backend_a.execute("SELECT %s FROM %s LIMIT %d" % (sel, qtable(kind, table), int(limit)))[1]
    rb = backend_b.execute("SELECT %s FROM %s LIMIT %d" % (sel, qtable(kind, table), int(limit)))[1]
    ki = [cols.index(k) for k in key]
    index = lambda rows: {tuple(str(r[i]) for i in ki): tuple(r) for r in rows}
    da, db_ = index(ra), index(rb)
    out = []
    for k, row in sorted(da.items()):
        if k not in db_:
            out.append("INSERT INTO %s (%s) VALUES (%s);" % (
                qtable(kind, table), ", ".join(qident(kind, c) for c in cols),
                ", ".join(_sql_lit(v) for v in row)))
            continue
        other = db_[k]
        if row != other:
            where = " AND ".join("%s = %s" % (qident(kind, c), _sql_lit(row[cols.index(c)])) for c in key)
            changed = [cols[i] for i in range(len(cols)) if row[i] != other[i]]
            sets = ", ".join("%s = %s" % (qident(kind, c), _sql_lit(row[cols.index(c)])) for c in changed)
            out.append("UPDATE %s SET %s WHERE %s;" % (qtable(kind, table), sets, where))
    return "\n".join(out) + ("\n" if out else "")


# ---------------- MongoDB: aggregation builder and index management (3.92.2) ----------------

MONGO_STAGES = [
    ("$match", '{"field": "value"}'),
    ("$group", '{"_id": "$field", "count": {"$sum": 1}}'),
    ("$sort", '{"field": -1}'),
    ("$project", '{"field": 1, "_id": 0}'),
    ("$limit", "10"),
    ("$skip", "0"),
    ("$unwind", '"$arrayField"'),
    ("$lookup", '{"from": "other", "localField": "a", "foreignField": "_id", "as": "joined"}'),
    ("$addFields", '{"newField": {"$multiply": ["$price", 1.2]}}'),
    ("$count", '"total"'),
]


def mongo_coll(backend, coll):
    return backend._db[backend.cfg.get("db") or "test"][coll]


def mongo_aggregate(backend, coll, pipeline, limit=200):
    """Run an aggregation pipeline (a JSON list of stages) and return (columns, rows).
    Raises ValueError with the server's own message when the pipeline is bad."""
    try:
        stages = json.loads(pipeline) if isinstance(pipeline, str) else list(pipeline)
    except ValueError as e:
        raise ValueError("pipeline is not valid JSON: %s" % e)
    if not isinstance(stages, list):
        raise ValueError("the pipeline must be a JSON list of stages, e.g. [{\"$match\": {...}}]")
    cur = mongo_coll(backend, coll).aggregate(stages)
    docs = []
    for d in cur:                      # a CommandCursor has no limit(); stop at the cap
        docs.append(d)
        if len(docs) >= int(limit):
            break
    cols = []
    for d in docs:
        for k in d:
            if k not in cols:
                cols.append(k)
    rows = [[json.dumps(d.get(c), default=str) if isinstance(d.get(c), (dict, list)) else d.get(c)
             for c in cols] for d in docs]
    return cols, rows


def mongo_explain_pipeline(backend, coll, pipeline):
    """The server's own plan for the pipeline: stage names in order."""
    stages = json.loads(pipeline) if isinstance(pipeline, str) else list(pipeline)
    db = backend._db[backend.cfg.get("db") or "test"]
    rep = db.command("aggregate", coll, pipeline=stages, explain=True)
    out = []
    def walk(node, depth=0):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "stage":
                    out.append("  " * depth + str(v))
                elif isinstance(v, (dict, list)):
                    walk(v, depth + 1)
        elif isinstance(node, list):
            for x in node:
                walk(x, depth)
    walk(rep)
    return out


def mongo_indexes(backend, coll):
    """[(name, keys, unique)] read from the collection itself."""
    out = []
    for name, spec in mongo_coll(backend, coll).index_information().items():
        keys = ", ".join("%s %s" % (k, v) for k, v in spec.get("key", []))
        out.append((str(name), keys, bool(spec.get("unique"))))
    return out


def mongo_create_index(backend, coll, keys, unique=False, name=None):
    """keys: {"field": 1, "other": -1}. Returns the server's own answer (the index name)."""
    if isinstance(keys, str):
        keys = json.loads(keys)
    if not isinstance(keys, dict) or not keys:
        raise ValueError('index keys must be a JSON object, e.g. {"email": 1}')
    kwargs = {"unique": True} if unique else {}
    if name:
        kwargs["name"] = str(name)
    return str(mongo_coll(backend, coll).create_index(list(keys.items()), **kwargs))


def mongo_drop_index(backend, coll, name):
    mongo_coll(backend, coll).drop_index(str(name))
    return str(name)
