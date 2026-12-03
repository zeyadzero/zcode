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
            raise RuntimeError("ssh client not found | عميل ssh مش موجود")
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
    backend.execute(sql)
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


def create_index(backend, table, name, columns, unique=False):
    kind = backend.kind
    sql = "CREATE %sINDEX %s ON %s (%s)" % (
        "UNIQUE " if unique else "", qident(kind, name), qtable(kind, table),
        ", ".join(qident(kind, c) for c in columns))
    backend.execute(sql)
    return sql


def drop_index(backend, table, name):
    kind = backend.kind
    if kind == "MySQL":
        sql = "DROP INDEX %s ON %s" % (qident(kind, name), qtable(kind, table))
    elif kind == "SQL Server":
        sql = "DROP INDEX %s ON %s" % (qident(kind, name), qtable(kind, table))
    else:
        sql = "DROP INDEX %s" % qident(kind, name)
    backend.execute(sql)
    return sql
