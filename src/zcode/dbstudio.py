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
