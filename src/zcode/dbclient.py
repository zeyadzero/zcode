"""DB client: SQLite, MySQL, PostgreSQL, SQL Server, MongoDB, Redis, Memcached, RabbitMQ.
Connections tree + query tabs + results grid + CSV/JSON export, editable data grid, triggers,
schema browsing and connection-string generation for every engine.
Passwords are prompted at connect and kept in memory only - never written to disk.
All drivers are bundled with Z Code (zcode/vendor, pure Python); nothing to pip-install."""
import base64
import csv
import json
import os
import time
import re
import socket
import threading
import sqlite3
import urllib.request
from PyQt5.QtWidgets import (QSizePolicy, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox,
                             QTreeWidget, QTreeWidgetItem, QTabWidget, QPlainTextEdit,
                             QTableWidget, QTableWidgetItem, QFileDialog, QComboBox,
                             QLineEdit, QInputDialog, QSplitter, QHeaderView, QFormLayout,
                             QDialog, QDialogButtonBox, QAbstractItemView, QToolButton,
                             QScrollArea, QFrame)
from PyQt5.QtCore import Qt, QThread, QEvent, pyqtSignal
from PyQt5.QtWidgets import QMessageBox, QMenu
from PyQt5.QtGui import QFont
from . import drivers
from . import userfile as _uf
from .i18n import T, rows_ar, set_textT, current_lang
from . import confirm


def _pair_suffix(pair, suffix):
    """Turn an 'EN | AR' pair into a pair whose two sides both carry a dynamic suffix,
    so a dialog title built from live data can still be translated after it was built."""
    if " | " not in pair:
        return pair
    a, b = pair.split(" | ", 1)
    return a + suffix + " | " + b + suffix

CONNS_FILE = os.path.expanduser("~/.zcode/db_connections.json")

# type -> python module that must be importable (system copy first, bundled copy second)
DRIVERS = {
    "SQLite": None,
    "MySQL": "pymysql",
    "PostgreSQL": ("psycopg2", "pg8000"),     # either one
    "SQL Server": "pytds",
    "MongoDB": "pymongo",
    "Redis": "redis",
    "Memcached": "pymemcache",
    "RabbitMQ": None,                          # HTTP management API (stdlib)
}
DEFAULT_PORTS = {"MySQL": 3306, "PostgreSQL": 5432, "SQL Server": 1433, "MongoDB": 27017,
                 "Redis": 6379, "Memcached": 11211, "RabbitMQ": 15672}
SQL_KINDS = ("SQLite", "MySQL", "PostgreSQL", "SQL Server")


def _real(path):
    """The default ~/.zcode files resolve through userfile() (writable fallback);
    a path a test or the user set explicitly is used as is."""
    if os.path.dirname(path) == _uf.PRIMARY_DIR:
        return _uf.userfile(os.path.basename(path))
    return path


def load_conns():
    try:
        with open(_real(CONNS_FILE), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_conns(rows):
    target = _real(CONNS_FILE)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    # defense in depth: strip any password-like key before persisting
    clean = [{k: v for k, v in r.items() if "pass" not in k.lower() and "pwd" not in k.lower()}
             for r in rows]
    with open(target, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=2)
    os.chmod(target, 0o600)
    return target


def driver_missing(dbtype):
    """None when usable. Drivers ship inside Z Code, so this only fires on a broken install."""
    mod = DRIVERS.get(dbtype)
    if mod is None:
        return None
    mods = mod if isinstance(mod, tuple) else (mod,)
    for m in mods:
        if drivers.available(m):
            return None
    return "Driver المدمج غير موجود. أعد تثبيت Z Code | bundled driver missing - reinstall Z Code (%s)" % "/".join(mods)


# ---------- SQL helpers (engine-specific quoting / paging) ----------
def qident(kind, name):
    if kind == "MySQL":
        return "`" + name.replace("`", "``") + "`"
    if kind == "SQL Server":
        return "[" + name.replace("]", "]]") + "]"
    return '"' + name.replace('"', '""') + '"'


def qtable(kind, table):
    """'dbo.Users' -> [dbo].[Users]; plain names are quoted whole."""
    if kind in ("PostgreSQL", "SQL Server") and "." in table:
        return ".".join(qident(kind, p) for p in table.split(".", 1))
    return qident(kind, table)


def select_sql(kind, table, n=100):
    t = qtable(kind, table)
    if kind == "SQL Server":
        return "SELECT TOP %d * FROM %s;" % (n, t)
    return "SELECT * FROM %s LIMIT %d;" % (t, n)


def split_go(q):
    """SQL Server batches are separated by lines holding only GO."""
    parts = re.split(r"(?im)^\s*GO\s*;?\s*$", q)
    return [p.strip() for p in parts if p.strip()] or [q]


def connection_strings(cfg):
    """[(label, string)] for the connection - the password is always a placeholder."""
    t = cfg.get("type", "SQLite")
    h = cfg.get("host") or "localhost"
    p = cfg.get("port") or DEFAULT_PORTS.get(t, "")
    u = cfg.get("user") or ""
    d = cfg.get("db") or ""
    pw = "<password>"
    auth = (u + ":" + pw + "@") if u else ""
    if t == "SQLite":
        return [("SQLite URL", "sqlite:///" + (cfg.get("path") or ":memory:")),
                ("Python", "sqlite3.connect(%r)" % (cfg.get("path") or ":memory:"))]
    if t == "MySQL":
        return [("URL", "mysql://%s%s:%s/%s" % (auth, h, p, d)),
                ("SQLAlchemy", "mysql+pymysql://%s%s:%s/%s" % (auth, h, p, d)),
                ("ADO.NET", "Server=%s;Port=%s;Database=%s;Uid=%s;Pwd=%s;" % (h, p, d, u, pw))]
    if t == "PostgreSQL":
        return [("URL", "postgresql://%s%s:%s/%s" % (auth, h, p, d or "postgres")),
                ("libpq", "host=%s port=%s dbname=%s user=%s password=%s" % (h, p, d or "postgres", u, pw)),
                ("JDBC", "jdbc:postgresql://%s:%s/%s" % (h, p, d or "postgres"))]
    if t == "SQL Server":
        return [("ADO.NET", "Server=%s,%s;Database=%s;User Id=%s;Password=%s;Encrypt=False;TrustServerCertificate=True;" % (h, p, d or "master", u, pw)),
                ("SQLAlchemy", "mssql+pytds://%s%s:%s/%s" % (auth, h, p, d or "master")),
                ("ODBC", "Driver={ODBC Driver 18 for SQL Server};Server=%s,%s;Database=%s;Uid=%s;Pwd=%s;TrustServerCertificate=yes;" % (h, p, d or "master", u, pw)),
                ("JDBC", "jdbc:sqlserver://%s:%s;databaseName=%s;user=%s;password=%s;trustServerCertificate=true" % (h, p, d or "master", u, pw))]
    if t == "MongoDB":
        return [("URI", "mongodb://%s%s:%s/%s" % (auth, h, p, d))]
    if t == "Redis":
        return [("URL", "redis://%s%s:%s/%s" % ((":" + pw + "@") if u or True else "", h, p, d or 0)),
                ("redis-cli", "redis-cli -h %s -p %s -a '<password>'" % (h, p))]
    if t == "Memcached":
        return [("host:port", "%s:%s" % (h, p)), ("telnet", "telnet %s %s" % (h, p))]
    if t == "RabbitMQ":
        return [("AMQP", "amqp://%s%s:5672/%s" % (auth, h, "%2F")),
                ("Management API", "http://%s:%s/api/" % (h, p))]
    return []


def trigger_template(kind, table):
    """Starter CREATE TRIGGER text for a table, per engine (user edits then runs)."""
    t = qtable(kind, table)
    base = table.split(".")[-1].replace(" ", "_")
    if kind == "SQL Server":
        return ("CREATE TRIGGER trg_%s_audit ON %s\nAFTER INSERT, UPDATE\nAS\nBEGIN\n"
                "    SET NOCOUNT ON;\n    -- inserted / deleted pseudo-tables hold the new / old rows\n"
                "    SELECT * FROM inserted;\nEND" % (base, t))
    if kind == "MySQL":
        return ("CREATE TRIGGER trg_%s_bi BEFORE INSERT ON %s\nFOR EACH ROW\nBEGIN\n"
                "    -- SET NEW.col = ...;\nEND" % (base, t))
    if kind == "PostgreSQL":
        return ("CREATE OR REPLACE FUNCTION trg_%s_fn() RETURNS trigger AS $$\nBEGIN\n"
                "    -- NEW / OLD hold the rows\n    RETURN NEW;\nEND;\n$$ LANGUAGE plpgsql;\n\n"
                "CREATE TRIGGER trg_%s BEFORE INSERT OR UPDATE ON %s\n"
                "FOR EACH ROW EXECUTE FUNCTION trg_%s_fn();" % (base, base, t, base))
    return ("CREATE TRIGGER trg_%s_ai AFTER INSERT ON %s\nBEGIN\n"
            "    -- NEW.col / OLD.col\n    SELECT 1;\nEND;" % (base, t))


class DBBackend:
    """Uniform execute() over the supported engines."""
    def __init__(self, conn_cfg, password=""):
        self.cfg = conn_cfg
        self.password = password
        self.kind = conn_cfg.get("type", "SQLite")
        self._db = None
        self._pg8000 = False
        self._lock = threading.RLock()   # 3.92.2: serialise GUI-thread and worker-thread use
        self._server_pid = None      # 3.92.2: session id on the server, for KILL/cancel
        self._cancelled = False      # set by cancel(), read when the error comes back
        self._tunnel = None

    @property
    def is_sql(self):
        return self.kind in SQL_KINDS

    def _port(self):
        if getattr(self, "_port_override", None):
            return self._port_override
        return int(self.cfg.get("port") or DEFAULT_PORTS.get(self.kind, 0) or 0)

    def connect(self):
        t = self.kind
        host = self.cfg.get("host") or "localhost"
        self._tunnel = None
        self._port_override = None
        if t != "SQLite" and self.cfg.get("ssh_host"):
            # 3.86.0: reach the server through an SSH local forward (key auth via system ssh)
            from .dbstudio import SshTunnel
            self._tunnel = SshTunnel(self.cfg["ssh_host"], self.cfg.get("ssh_user", ""),
                                     self.cfg.get("ssh_port") or 22, self.cfg.get("ssh_key", ""),
                                     host, self._port(), known_hosts=self.cfg.get("ssh_known_hosts"))
            self._port_override = self._tunnel.start()
            host = "127.0.0.1"
        try:
            res = self._connect_inner(t, host)
        except Exception:
            self.close()
            raise
        # 3.92.2: remember the server-side session id so a running statement can be killed
        self._capture_pid()
        return res

    # ---------- cancel a running statement (3.92.2) ----------
    def _conn_args(self):
        """(host, port) of the server this backend talks to, SSH tunnel included."""
        host = "127.0.0.1" if getattr(self, "_tunnel", None) else (self.cfg.get("host") or "localhost")
        return host, self._port()

    def _capture_pid(self):
        self._server_pid = None
        try:
            if self.kind == "MySQL":
                self._server_pid = int(self._db.thread_id())
            elif self.kind == "PostgreSQL":
                cur = self._db.cursor()
                cur.execute("SELECT pg_backend_pid()")
                self._server_pid = int(cur.fetchone()[0])
                try:
                    self._db.commit()
                except Exception:
                    pass
            elif self.kind == "SQL Server":
                cur = self._db.cursor()
                cur.execute("SELECT @@SPID")
                self._server_pid = int(cur.fetchone()[0])
        except Exception:
            self._server_pid = None

    def cancel(self):
        """Stop the statement running on this connection. Returns (ok, note).
        SQLite interrupts in-process; MySQL, PostgreSQL and SQL Server get a
        KILL / pg_cancel_backend from a second connection, because the first one
        is busy inside the statement."""
        self._cancelled = True
        t = self.kind
        if t == "SQLite":
            try:
                self._db.interrupt()      # sqlite3 interrupt() is safe from another thread
                return True, ""
            except Exception as e:
                return False, str(e)
        pid = getattr(self, "_server_pid", None)
        if not pid:
            return False, T("رقم الجلسة على الخادم غير معروف | the server session id is unknown")
        host, port = self._conn_args()
        try:
            if t == "MySQL":
                pymysql = drivers.use("pymysql")
                c = pymysql.connect(host=host, port=int(port), user=self.cfg.get("user") or "root",
                                    password=self.password or "", connect_timeout=6)
                try:
                    c.cursor().execute("KILL QUERY %d" % int(pid))
                finally:
                    c.close()
                return True, ""
            if t == "PostgreSQL":
                if self._pg8000:
                    pg = drivers.use("pg8000.dbapi")
                    c = pg.connect(user=self.cfg.get("user", ""), host=host, port=int(port),
                                   password=self.password or "", database=self.cfg.get("db") or "postgres",
                                   timeout=6)
                else:
                    psycopg2 = drivers.use("psycopg2")
                    c = psycopg2.connect(host=host, port=int(port), user=self.cfg.get("user") or "postgres",
                                         password=self.password or "", dbname=self.cfg.get("db") or "postgres",
                                         connect_timeout=6)
                try:
                    c.cursor().execute("SELECT pg_cancel_backend(%d)" % int(pid))
                finally:
                    c.close()
                return True, ""
            if t == "SQL Server":
                pytds = drivers.use("pytds")
                c = pytds.connect(server=host, port=int(port), user=self.cfg.get("user") or "sa",
                                  password=self.password or "", database=self.cfg.get("db") or "master",
                                  timeout=6, login_timeout=6)
                try:
                    c.cursor().execute("KILL %d" % int(pid))
                finally:
                    c.close()
                return True, ""
        except Exception as e:
            return False, str(e)
        return False, T("هذا المحرك لا يدعم الإلغاء | this engine cannot cancel a running statement")

    def _ssl_on(self):
        return str(self.cfg.get("ssl", "")).lower() in ("1", "true", "yes", "on")

    def _ssl_ctx(self):
        """TLS context: verifies the server against ssl_ca when given; with no
        CA the link is encrypted but the certificate is NOT verified (said in the UI)."""
        import ssl as _ssl
        ca = (self.cfg.get("ssl_ca") or "").strip()
        if ca:
            return _ssl.create_default_context(cafile=ca)
        ctx = _ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = _ssl.CERT_NONE
        return ctx

    def _connect_inner(self, t, host):
        ssl_on = self._ssl_on() and t != "SQLite"
        ca = (self.cfg.get("ssl_ca") or "").strip()
        if t == "SQLite":
            # 3.92.2: statements run on a worker thread now, so the connection must
            # accept being used from it; one lock keeps the two threads apart.
            self._db = sqlite3.connect(self.cfg.get("path") or ":memory:", check_same_thread=False)
            self._db.execute("PRAGMA foreign_keys = ON")
        elif t == "MySQL":
            pymysql = drivers.use("pymysql")
            self._db = pymysql.connect(host=host, port=self._port(),
                                       user=self.cfg.get("user", ""), password=self.password,
                                       database=self.cfg.get("db") or None, connect_timeout=6,
                                       charset="utf8mb4",
                                       **({"ssl": self._ssl_ctx()} if ssl_on else {}))
        elif t == "PostgreSQL":
            try:
                psycopg2 = drivers.use("psycopg2")
                self._db = psycopg2.connect(host=host, port=self._port(),
                                            user=self.cfg.get("user", ""), password=self.password,
                                            dbname=self.cfg.get("db") or "postgres", connect_timeout=6,
                                            **({"sslmode": "verify-full" if ca else "require",
                                                **({"sslrootcert": ca} if ca else {})} if ssl_on else {}))
            except ImportError:
                pg = drivers.use("pg8000.dbapi")
                self._pg8000 = True
                self._db = pg.connect(user=self.cfg.get("user", ""), host=host, port=self._port(),
                                      database=self.cfg.get("db") or "postgres",
                                      password=self.password, timeout=6,
                                      **({"ssl_context": self._ssl_ctx()} if ssl_on else {}))
        elif t == "SQL Server":
            pytds = drivers.use("pytds")
            self._db = pytds.connect(server=host, port=self._port(),
                                     user=self.cfg.get("user", ""), password=self.password,
                                     database=self.cfg.get("db") or "master",
                                     login_timeout=6, timeout=30, autocommit=False,
                                     **({"cafile": ca or None, "validate_host": bool(ca),
                                         "enc_login_only": False} if ssl_on else {}))
        elif t == "MongoDB":
            pymongo = drivers.use("pymongo")
            uri = "mongodb://"
            if self.cfg.get("user"):
                from urllib.parse import quote_plus
                uri += quote_plus(self.cfg["user"]) + (":" + quote_plus(self.password) if self.password else "") + "@"
            uri += host + ":" + str(self._port())
            kw = {}
            if ssl_on:
                kw["tls"] = True
                if ca:
                    kw["tlsCAFile"] = ca
                else:
                    kw["tlsAllowInvalidCertificates"] = True
            self._db = pymongo.MongoClient(uri, serverSelectionTimeoutMS=6000, **kw)
            self._db.admin.command("ping")
        elif t == "Redis":
            redis = drivers.use("redis")
            self._db = redis.Redis(host=host, port=self._port(),
                                   password=self.password or None,
                                   db=int(self.cfg.get("db") or 0), socket_timeout=6,
                                   **({"ssl": True, "ssl_ca_certs": ca or None,
                                       "ssl_cert_reqs": "required" if ca else "none",
                                       "ssl_check_hostname": False} if ssl_on else {}))
            self._db.ping()
        elif t == "Memcached":
            pm = drivers.use("pymemcache.client.base")
            self._db = pm.Client((host, self._port()), connect_timeout=6, timeout=6)
            self._db.version()
        elif t == "RabbitMQ":
            self._db = {"base": "http://%s:%d/api/" % (host, self._port()),
                        "auth": "Basic " + base64.b64encode(
                            ("%s:%s" % (self.cfg.get("user", "guest"), self.password)).encode()).decode()}
            self._http("overview")
        return self

    # ---------- RabbitMQ / Memcached raw helpers ----------
    def _http(self, path):
        req = urllib.request.Request(self._db["base"] + path, headers={"Authorization": self._db["auth"]})
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def _mc_raw(self, cmd):
        s = socket.create_connection((self.cfg.get("host") or "localhost", self._port()), timeout=6)
        try:
            s.sendall(cmd.encode() + b"\r\n")
            buf = b""
            while not buf.endswith(b"END\r\n") and not buf.endswith(b"ERROR\r\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
            return buf.decode("utf-8", "replace")
        finally:
            s.close()

    def _mc_keys(self):
        keys = []
        for line in self._mc_raw("stats items").splitlines():
            m = re.match(r"STAT items:(\d+):number", line)
            if m:
                out = self._mc_raw("stats cachedump %s 200" % m.group(1))
                keys += re.findall(r"ITEM (\S+)", out)
        return keys

    def execute(self, query):
        """Return (columns, rows, message)."""
        t = self.kind
        if t == "Redis":
            parts = query.strip().split()
            if not parts:
                return [], [], "أمر فاضي | empty command"
            res = self._db.execute_command(*parts)
            def _txt(x):
                # redis-py hands back bytes; the grid must show readable text
                if isinstance(x, bytes):
                    return x.decode("utf-8", "replace")
                if isinstance(x, (list, tuple)):
                    return [_txt(i) for i in x]
                return x
            if isinstance(res, dict):
                return ["key", "value"], [(_txt(k), _txt(v)) for k, v in res.items()], ""
            if isinstance(res, (list, tuple, set)):
                return ["value"], [(_txt(x),) for x in res], ""
            return ["result"], [(_txt(res),)], ""
        if t == "MongoDB":
            db = self._db[self.cfg.get("db") or "test"]
            spec = json.loads(query)
            coll = db[spec.pop("$collection")]
            docs = list(coll.find(spec).limit(500))
            cols = sorted({k for d in docs for k in d})[:20]
            return cols, [[str(d.get(c, "")) for c in cols] for d in docs], ""
        if t == "Memcached":
            p = query.strip().split(None, 2)
            if not p:
                return [], [], "أمر فاضي | empty command"
            c = p[0].lower()
            if c == "keys":
                return ["key"], [(k,) for k in self._mc_keys()], ""
            if c == "stats":
                return ["stat", "value"], [(k.decode() if isinstance(k, bytes) else k,
                                            v.decode() if isinstance(v, bytes) else v)
                                           for k, v in self._db.stats().items()], ""
            if c == "get" and len(p) > 1:
                v = self._db.get(p[1])
                return ["key", "value"], [(p[1], v.decode("utf-8", "replace") if isinstance(v, bytes) else v)], ""
            if c == "set" and len(p) > 2:
                self._db.set(p[1], p[2])
                return [], [], "STORED"
            if c == "delete" and len(p) > 1:
                return [], [], "DELETED" if self._db.delete(p[1]) else "NOT_FOUND"
            if c == "flush_all":
                self._db.flush_all()
                return [], [], "OK"
            if c == "version":
                return ["version"], [(self._db.version().decode(),)], ""
            return [], [], "أوامر | commands: keys, stats, get K, set K V, delete K, flush_all, version"
        if t == "RabbitMQ":
            path = query.strip().lstrip("/") or "overview"
            data = self._http(path)
            if isinstance(data, dict):
                flat = [(k, json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in data.items()]
                return ["key", "value"], flat, ""
            cols = []
            for d in data:
                for k, v in d.items():
                    if not isinstance(v, (dict, list)) and k not in cols:
                        cols.append(k)
            cols = cols[:14]
            return cols, [[d.get(c, "") for c in cols] for d in data], ""
        cur = self._db.cursor()
        if t == "SQL Server":
            batches = split_go(query)
        else:
            batches = [query]
        try:
            for b in batches[:-1]:
                cur.execute(b)
            cur.execute(batches[-1])
        except Exception:
            # 3.87.0: a failed statement must not poison the connection
            # (PostgreSQL aborts the whole transaction otherwise)
            try:
                self._db.rollback()
            except Exception:
                pass
            raise
        if cur.description:
            cols = [d[0] for d in cur.description]
            rows = cur.fetchmany(1000)
            return cols, rows, ""
        self._db.commit()
        return [], [], "الصفوف المتأثرة: %d | rows affected" % (cur.rowcount if cur.rowcount >= 0 else 0)

    def execute_live(self, query):
        """A read of the server's own live state, in its own short transaction (row 405).

        The app keeps one transaction open for ordinary reads: harmless for tables (READ
        COMMITTED gives every statement a fresh snapshot) but not for the server's activity
        views. Inside an open transaction PostgreSQL keeps the pg_stat_activity snapshot it
        started with, so a session opened or killed outside the app never appeared in the
        sessions dialog, the dashboard counters or the running-queries list. Commit whatever
        is open, read, and end the read's transaction too.
        """
        if getattr(self, "_in_script", False):
            return self.execute(query)
        with self._lock:
            try:
                self._db.commit()
            except Exception:
                pass
            cols, rows, msg = self.execute(query)
            try:
                self._db.commit()
            except Exception:
                pass
        return cols, rows, msg

    def close(self):
        try:
            if self.kind != "RabbitMQ" and self._db is not None:
                self._db.close()
        except Exception:
            pass
        t = getattr(self, "_tunnel", None)
        if t is not None:
            t.stop()
            self._tunnel = None

    # ---------- introspection ----------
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
        if t == "RabbitMQ":
            return [v["name"] for v in self._http("vhosts")]
        return []

    def list_tables(self):
        t = self.kind
        if t == "SQLite":
            return [r[0] for r in self.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")[1]]
        if t == "MySQL":
            return [r[0] for r in self.execute("SHOW FULL TABLES")[1]]
        if t == "PostgreSQL":
            return [(r[1] if r[0] == "public" else "%s.%s" % (r[0], r[1])) for r in self.execute(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1, 2")[1]]
        if t == "SQL Server":
            return ["%s.%s" % (r[0], r[1]) for r in self.execute(
                "SELECT s.name, o.name FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
                "WHERE o.type IN ('U','V') AND o.is_ms_shipped = 0 ORDER BY s.name, o.name")[1]]
        if t == "MongoDB":
            return self._db[self.cfg.get("db") or "test"].list_collection_names()
        if t == "Redis":
            return [k.decode() if isinstance(k, bytes) else k
                    for k in self._db.keys("*")[:200]]
        if t == "Memcached":
            return self._mc_keys()
        if t == "RabbitMQ":
            return ["%s  [%s]" % (q["name"], q.get("vhost", "/")) for q in self._http("queues")]
        return []

    def list_routines(self):
        """Stored procedures / functions (SQL Server, MySQL, PostgreSQL)."""
        try:
            if self.kind == "SQL Server":
                return ["%s.%s" % (r[0], r[1]) for r in self.execute(
                    "SELECT s.name, o.name FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id "
                    "WHERE o.type IN ('P','FN','IF','TF') AND o.is_ms_shipped = 0 ORDER BY 1, 2")[1]]
            if self.kind == "MySQL":
                return [r[0] for r in self.execute("SELECT ROUTINE_NAME FROM information_schema.ROUTINES "
                                                   "WHERE ROUTINE_SCHEMA = DATABASE()")[1]]
            if self.kind == "PostgreSQL":
                return [r[0] for r in self.execute("SELECT routine_name FROM information_schema.routines "
                                                   "WHERE routine_schema NOT IN ('pg_catalog','information_schema')")[1]]
        except Exception:
            pass
        return []

    def _split_schema(self, table, default):
        if "." in table:
            s, n = table.split(".", 1)
            return s, n
        return default, table

    def list_columns(self, table):
        """Return [(name, type, notnull, pk)]."""
        t = self.kind
        esc = lambda s: s.replace("'", "''")
        if t == "SQLite":
            rows = self.execute('PRAGMA table_info("%s")' % table.replace('"', ''))[1]
            return [(r[1], r[2], bool(r[3]), bool(r[5])) for r in rows]
        if t == "MySQL":
            rows = self.execute(
                "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY FROM information_schema.COLUMNS "
                "WHERE TABLE_NAME = '%s' AND TABLE_SCHEMA = DATABASE() ORDER BY ORDINAL_POSITION" % esc(table))[1]
            return [(r[0], r[1], r[2] == "NO", r[3] == "PRI") for r in rows]
        if t == "PostgreSQL":
            sch, name = self._split_schema(table, "public")
            rows = self.execute(
                "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
                "WHERE table_schema = '%s' AND table_name = '%s' ORDER BY ordinal_position" % (esc(sch), esc(name)))[1]
            pks = {r[0] for r in self.execute(
                "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
                "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = '%s'::regclass AND i.indisprimary"
                % esc(qtable("PostgreSQL", table)))[1]}
            return [(r[0], r[1], r[2] == "NO", r[0] in pks) for r in rows]
        if t == "SQL Server":
            sch, name = self._split_schema(table, "dbo")
            rows = self.execute(
                "SELECT c.name, ty.name, c.is_nullable, "
                "CASE WHEN EXISTS (SELECT 1 FROM sys.index_columns ic JOIN sys.indexes i "
                "ON i.object_id = ic.object_id AND i.index_id = ic.index_id "
                "WHERE i.is_primary_key = 1 AND ic.object_id = c.object_id AND ic.column_id = c.column_id) THEN 1 ELSE 0 END "
                "FROM sys.columns c JOIN sys.types ty ON ty.user_type_id = c.user_type_id "
                "WHERE c.object_id = OBJECT_ID('%s') ORDER BY c.column_id"
                % esc(qtable("SQL Server", "%s.%s" % (sch, name))))[1]
            return [(r[0], r[1], not r[2], bool(r[3])) for r in rows]
        if t == "MongoDB":
            docs = list(self._db[self.cfg.get("db") or "test"][table].find().limit(20))
            keys = sorted({k for d in docs for k in d})
            return [(k, "field", False, k == "_id") for k in keys]
        return []

    def list_indexes(self, table):
        t = self.kind
        esc = lambda s: s.replace("'", "''")
        _mut18 = os.environ.get("ZC_MUTATE_18") == "1"   # read outside the try: a switch inside a try can be swallowed whole
        try:
            if t == "SQLite":
                out = []
                for r in self.execute('PRAGMA index_list("%s")' % table.replace('"', ''))[1]:
                    cols = [c[2] or "<expr>" for c in self.execute('PRAGMA index_info("%s")' % r[1])[1]]
                    out.append((r[1], ", ".join(cols), bool(r[2])))
                return out
            if t == "PostgreSQL":
                sch, name = self._split_schema(table, "public")
                return [(r[0], r[1], False) for r in self.execute(
                    "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = '%s' AND tablename = '%s'" % (esc(sch), esc(name)))[1]]
            if t == "MySQL":
                return [(r[2], r[4], not r[1]) for r in self.execute('SHOW INDEX FROM `%s`' % table.replace("`", ""))[1]]
            if t == "SQL Server":
                if _mut18:
                    return []          # the row's unproven state: the reader answers nothing
                sch, name = self._split_schema(table, "dbo")
                return [(r[0], r[1], bool(r[2])) for r in self.execute(
                    "SELECT i.name, STRING_AGG(c.name, ', '), i.is_unique FROM sys.indexes i "
                    "JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id "
                    "JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id "
                    "WHERE i.object_id = OBJECT_ID('%s') AND i.name IS NOT NULL GROUP BY i.name, i.is_unique"
                    % esc(qtable("SQL Server", "%s.%s" % (sch, name))))[1]]
            if t == "MongoDB":
                # row 413: a Mongo collection fell through to `return []` below, so the Indexes
                # tab was empty on a server that had indexes. The server's own list, in the same
                # (name, detail, unique) shape the SQL backends return.
                coll = self._db[self.cfg.get("db") or "test"][table]
                out = []
                for name, info in coll.index_information().items():
                    keys = info.get("key") or []
                    cols = ", ".join("%s %s" % (k, v) for k, v in keys) if keys else "<expr>"
                    out.append((name, cols, bool(info.get("unique"))))
                return out
        except Exception:
            pass
        return []

    # ---------- triggers ----------
    def list_triggers(self, table=None):
        """[(trigger_name, table, detail)] - for one table or the whole database."""
        t = self.kind
        esc = lambda s: s.replace("'", "''")
        if t == "SQLite":
            q = "SELECT name, tbl_name, '' FROM sqlite_master WHERE type = 'trigger'"
            if table:
                q += " AND tbl_name = '%s'" % esc(table)
            return [tuple(r) for r in self.execute(q)[1]]
        if t == "SQL Server":
            q = ("SELECT s.name + '.' + tr.name, OBJECT_SCHEMA_NAME(tr.parent_id) + '.' + OBJECT_NAME(tr.parent_id), "
                 "CASE WHEN tr.is_disabled = 1 THEN 'disabled' ELSE 'enabled' END "
                 "FROM sys.triggers tr JOIN sys.objects o ON o.object_id = tr.object_id "
                 "JOIN sys.schemas s ON s.schema_id = o.schema_id WHERE tr.parent_class = 1")
            if table:
                sch, name = self._split_schema(table, "dbo")
                q += " AND tr.parent_id = OBJECT_ID('%s')" % esc(qtable("SQL Server", "%s.%s" % (sch, name)))
            return [tuple(r) for r in self.execute(q)[1]]
        if t == "MySQL":
            rows = self.execute("SHOW TRIGGERS")[1]
            return [(r[0], r[2], "%s %s" % (r[4], r[1])) for r in rows if not table or r[2] == table]
        if t == "PostgreSQL":
            q = ("SELECT trigger_name, event_object_schema || '.' || event_object_table, action_timing || ' ' || event_manipulation "
                 "FROM information_schema.triggers")
            rows = [tuple(r) for r in self.execute(q)[1]]
            if table:
                full = table if "." in table else "public." + table
                rows = [r for r in rows if r[1] == full]
            return rows
        return []

    def trigger_definition(self, name, table=None):
        t = self.kind
        esc = lambda s: s.replace("'", "''")
        if t == "SQLite":
            r = self.execute("SELECT sql FROM sqlite_master WHERE type = 'trigger' AND name = '%s'" % esc(name))[1]
            return r[0][0] if r else ""
        if t == "SQL Server":
            r = self.execute("SELECT OBJECT_DEFINITION(OBJECT_ID('%s'))" % esc(qtable("SQL Server", name)))[1]
            return (r[0][0] or "") if r else ""
        if t == "MySQL":
            r = self.execute("SHOW CREATE TRIGGER `%s`" % name.replace("`", ""))[1]
            return r[0][2] if r else ""
        if t == "PostgreSQL":
            tbl = (table or "")
            r = self.execute("SELECT pg_get_triggerdef(t.oid) FROM pg_trigger t WHERE t.tgname = '%s' AND NOT t.tgisinternal" % esc(name))[1]
            return r[0][0] if r else ""
        return ""

    def drop_trigger_sql(self, name, table=None):
        if self.kind == "SQL Server":
            return "DROP TRIGGER %s;" % qtable("SQL Server", name)
        if self.kind == "PostgreSQL":
            return "DROP TRIGGER %s ON %s;" % (qident("PostgreSQL", name), qtable("PostgreSQL", table or ""))
        return "DROP TRIGGER %s;" % qident(self.kind, name)

    def explain(self, query):
        t = self.kind
        if t == "SQLite":
            return self.execute("EXPLAIN QUERY PLAN " + query)
        if t == "PostgreSQL":
            return self.execute("EXPLAIN " + query)
        if t == "MySQL":
            return self.execute("EXPLAIN " + query)
        if t == "SQL Server":
            if os.environ.get("ZC_MUTATE_24P") == "1":
                return [], [], "EXPLAIN not supported for SQL Server"
            return self._explain_mssql(query)
        if t == "MongoDB":
            # 3.88.0: real explain of the find() JSON against the server
            from . import dbstudio
            cols, rows = dbstudio.explain_mongo(self, query)
            return cols, rows, ""
        return [], [], "EXPLAIN غير مدعوم هنا | EXPLAIN not supported for " + t

    def _explain_mssql(self, query):
        """SQL Server's own plan, as rows: SET SHOWPLAN_ALL ON, run the statement, read the
        plan it returns instead of its results, and always turn the switch back off - a
        session left with SHOWPLAN on stops running statements (row 24, 19 Dec)."""
        cur = self._db.cursor()
        try:
            cur.execute("SET SHOWPLAN_ALL ON")
            cur.execute(query)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
        finally:
            try:
                cur.execute("SET SHOWPLAN_ALL OFF")
            except Exception:
                pass
        return cols, rows, ""

    def primary_keys(self, table):
        return [c[0] for c in self.list_columns(table) if c[3]]

    # ---------- row editing (originals-based, rowcount-checked) ----------
    def _ph(self):
        return "?" if self.kind == "SQLite" else "%s"

    def _where(self, where):
        parts, params = [], []
        for c, v in where:
            if v is None:
                parts.append("%s IS NULL" % qident(self.kind, c))
            else:
                parts.append("%s = %s" % (qident(self.kind, c), self._ph()))
                params.append(v)
        return " AND ".join(parts), params

    def update_cells(self, table, changes, where):
        """UPDATE table SET changes WHERE where. changes: [(col, val)], where: [(col, original)].
        Commits only when exactly one row matched; otherwise rolls back. Returns rowcount."""
        ph = self._ph()
        sets = ", ".join("%s = %s" % (qident(self.kind, c), ph) for c, _ in changes)
        w, wp = self._where(where)
        sql = "UPDATE %s SET %s WHERE %s" % (qtable(self.kind, table), sets, w)
        cur = self._db.cursor()
        cur.execute(sql, [v for _, v in changes] + wp)
        n = cur.rowcount
        if n == 1:
            self._db.commit()
        else:
            self._db.rollback()
        return n

    def update_row(self, table, pk_cols, pk_vals, col, new_val):
        return self.update_cells(table, [(col, new_val)], list(zip(pk_cols, pk_vals)))

    def select_where(self, table, where, limit=1):
        """Read back the row an UPDATE just wrote. where: [(col, value)].
        Returns (cols, rows); rows is empty when the row no longer matches."""
        ph = self._ph()
        w, wp = self._where(where)
        if self.kind == "SQL Server":
            sql = "SELECT TOP %d * FROM %s WHERE %s" % (limit, qtable(self.kind, table), w)
        else:
            sql = "SELECT * FROM %s WHERE %s LIMIT %d" % (qtable(self.kind, table), w, limit)
        cur = self._db.cursor()
        cur.execute(sql, wp)
        cols = [d[0] for d in cur.description]
        return cols, cur.fetchall()

    def insert_row(self, table, cols, vals):
        ph = self._ph()
        sql = "INSERT INTO %s (%s) VALUES (%s)" % (
            qtable(self.kind, table), ", ".join(qident(self.kind, c) for c in cols), ", ".join([ph] * len(vals)))
        # an added row can be taken back too: the journal gets the DELETE that removes exactly
        # the row this statement inserts, matched on every value it was given
        from zcode import dbundo, dbstudio
        try:
            lit = " AND ".join("%s = %s" % (qident(self.kind, c), dbundo._literal(v))
                               for c, v in zip(cols, vals))
            dbstudio._journal({"what": "new row in %s | صف جديد في %s" % (table, table),
                               "inverse": ["DELETE FROM %s WHERE %s" % (qtable(self.kind, table), lit)]})
            dbundo.claim(sql)
        except Exception:
            pass
        cur = self._db.cursor()
        cur.execute(sql, list(vals))
        self._db.commit()
        return cur.rowcount

    def delete_row(self, table, pk_cols, pk_vals):
        w, wp = self._where(list(zip(pk_cols, pk_vals)))
        sql = "DELETE FROM %s WHERE %s" % (qtable(self.kind, table), w)
        # the row goes through the one door: its own values are read first, so the undo tab can
        # put the row back instead of the delete being a one-way door
        from zcode import dbundo, dbstudio
        try:
            # capture() reads the row back by itself, so its WHERE must carry values, not
            # placeholders — the delete's own WHERE has %s and nothing to fill them with there
            lit = " AND ".join("%s = %s" % (qident(self.kind, c), dbundo._literal(v))
                               for c, v in zip(pk_cols, pk_vals))
            entry = dbundo.capture(self, "DELETE FROM %s WHERE %s" % (qtable(self.kind, table), lit))
            if entry and entry.get("inverse"):
                dbstudio._journal({"what": "row in %s | صف في %s" % (table, table),
                                   "inverse": list(entry["inverse"])})
            elif entry is not None:
                dbstudio._journal({"what": "row in %s | صف في %s" % (table, table),
                                   "inverse": [],
                                   "irreversible": "the row was gone before it could be read "
                                                   "| الصف كان راح قبل ما يتقرا"})
        except Exception:
            pass
        dbundo.claim(sql)          # the line recorded above is what allows this statement
        cur = self._db.cursor()
        cur.execute(sql, wp)
        n = cur.rowcount
        if n == 1:
            self._db.commit()
        else:
            self._db.rollback()
        return n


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


SNIP_FILE = os.path.expanduser("~/.zcode/db_snippets.json")

_SQL_KEYWORDS = (
    "SELECT", "FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET", "AS",
    "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN", "JOIN", "ON",
    "UNION ALL", "UNION", "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM", "RETURNING",
    "CREATE TABLE", "ALTER TABLE", "DROP TABLE", "CREATE INDEX", "DISTINCT", "AND", "OR", "NOT",
    "NULL", "IS", "IN", "LIKE", "BETWEEN", "EXISTS", "ASC", "DESC", "COUNT", "SUM", "AVG",
    "MIN", "MAX", "CASE", "WHEN", "THEN", "ELSE", "END", "LEFT", "RIGHT", "INNER", "OUTER",
    "PRIMARY KEY", "FOREIGN KEY", "REFERENCES", "DEFAULT", "WITH", "RECURSIVE", "EXPLAIN",
)
_SQL_LINES = ("SELECT", "FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET",
              "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN", "JOIN",
              "UNION ALL", "UNION", "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM",
              "RETURNING", "CREATE TABLE", "ALTER TABLE", "DROP TABLE", "WITH")


class SortItem(QTableWidgetItem):
    """A grid cell that sorts by what it holds, not by how it reads.

    Rows 363/364 (owner, 02:05): the grid sorted the cell's text, so a total column came out
    95.00, 890.00, 75.25, 640.00 ... 1500.00 - 1500 landed below 95 because "1" < "9". For a
    database tool that is a wrong answer that looks authoritative. Numbers now compare as
    numbers, dates as dates, text as text, and an empty cell sorts as the smallest value
    (first ascending, last descending) - one defined place, not a guess per column.
    """

    _DATE_FORMS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M")

    @classmethod
    def key(cls, text):
        t = (text or "").strip()
        if t == "":
            return (0, float("-inf"), "")
        try:
            return (0, float(t.replace(",", "")), "")
        except ValueError:
            pass
        for form in cls._DATE_FORMS:
            try:
                return (1, time.mktime(time.strptime(t[:19], form)), "")
            except Exception:
                continue
        return (2, 0.0, t.lower())

    # no __lt__: QTableWidget::sortItems calls back into Python for every comparison, and on a
    # text column that killed the process with no traceback (measured 16 Dec 02:21, plain
    # QTableWidgetItem on the same grid sorted fine). The sort runs in _typed_sort instead,
    # which keeps this class as the key function only.


def _typed_sort(grid, column, order):
    """Sort the rows by what the cells mean, in Python.

    Handing Qt a Python comparator crashes on a text column, so the rows are taken out, sorted
    with SortItem.key, and put back. Sorting is switched off for the move so Qt cannot re-sort
    the grid underneath it, and every cell keeps its own item, so the row payload that Save
    writes (Qt.UserRole on column 0) travels with the row.
    """
    if column < 0 or grid.rowCount() < 2:
        return
    # no setSortingEnabled(False) here: it is already off for good, and calling it also hides
    # the header's arrow, which then reads as "not sorted" right after a sort
    rows = []
    for i in range(grid.rowCount()):
        rows.append([grid.takeItem(i, j) for j in range(grid.columnCount())])
    rev = order == Qt.DescendingOrder
    rows.sort(key=lambda r: SortItem.key(r[column].text() if r[column] is not None else ""),
              reverse=rev)
    for i, r in enumerate(rows):
        for j, it in enumerate(r):
            if it is not None:
                grid.setItem(i, j, it)
    # Row 367: the row filter hides by INDEX, so after the rows move every hidden index points
    # at a different row and the visible set becomes whatever happens to sit there. The filter
    # has to run again on the new order, or "filtered and sorted" is a wrong answer that looks
    # right - two November rows shown as December matches, two December rows hidden.
    hook = getattr(grid, "after_sort", None)
    if hook is not None:
        hook()
    # sorting stays OFF: switching it back on lets Qt re-sort the rows with its text comparator
    # the moment the indicator is set, which undoes the typed order that was just written


class TypedSortGrid(QTableWidget):
    """A grid whose sortByColumn sorts by what the cells mean, and whose arrow is honest.

    Qt's own sort is off: it compares the cell text, and handing it a Python comparator to fix
    that killed the process on a text column (16 Dec 02:21). A header click and a programmatic
    sortByColumn both land here, so there is one sort in the app, not two.
    """

    def sortByColumn(self, column, order=Qt.AscendingOrder):
        hdr = self.horizontalHeader()
        hdr.blockSignals(True)
        hdr.setSortIndicator(column, order)
        hdr.setSortIndicatorShown(True)
        hdr.blockSignals(False)
        _typed_sort(self, column, order)

    def _header_clicked(self, column):
        hdr = self.horizontalHeader()
        order = Qt.DescendingOrder if (hdr.sortIndicatorSection() == column
                                      and hdr.sortIndicatorOrder() == Qt.AscendingOrder) else Qt.AscendingOrder
        self.sortByColumn(column, order)


def _fill_width(grid):
    """Row 386: content-sized columns, with the leftover width given to the last column.

    Measured 18 Dec 11:05: at a 1254 px viewport the four columns held [70, 70, 98, 103] and
    left a 913 px hole on the right. The fix is one setting, but it has to be re-applied after
    every reload, because setSectionResizeMode resets the stretch.
    """
    hdr = grid.horizontalHeader()
    hdr.setSectionResizeMode(QHeaderView.ResizeToContents)
    hdr.setStretchLastSection(True)
    hdr.setMinimumSectionSize(24)


def _neutral_sort_arrow(grid):
    """No arrow until the user picks a column.

    Rows 363/364: the header showed its arrow on a column the rows were not sorted by, so the
    arrow claimed an order that did not exist. The indicator is hidden on load and comes back
    the first time a header is clicked, which is the moment it starts being true.
    """
    grid.setSortingEnabled(False)
    hdr = grid.horizontalHeader()
    hdr.setSortIndicatorShown(False)
    if not getattr(grid, "_arrow_wired", False):
        grid._arrow_wired = True
        # a click and a programmatic sortByColumn both make the arrow true, so both bring it back
        if isinstance(grid, TypedSortGrid):
            hdr.sectionClicked.connect(grid._header_clicked)
        else:
            hdr.sectionClicked.connect(lambda _c: hdr.setSortIndicatorShown(True))


def format_sql(text):
    """A small, predictable SQL formatter: upper-cases keywords, one clause per
    line, AND/OR indented. It never reorders or rewrites tokens, and string
    literals are left exactly as typed."""
    s = " ".join(str(text or "").split())
    if not s:
        return s
    holes = []

    def _hide(m):
        holes.append(m.group(0))
        return "\x00%d\x00" % (len(holes) - 1)

    s = re.sub(r"'(?:[^']|'')*'", _hide, s)
    for kw in sorted(_SQL_KEYWORDS, key=len, reverse=True):
        s = re.sub(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(kw), kw, s, flags=re.I)
    for cl in sorted(_SQL_LINES, key=len, reverse=True):
        s = re.sub(r"\s+(%s)\b" % re.escape(cl), lambda m: "\n" + m.group(1), s)
    s = re.sub(r"\s+(AND|OR)\s+", lambda m: "\n  " + m.group(1) + " ", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: holes[int(m.group(1))], s)
    return s.strip()


def json_value(v):
    """A cell as JSON should carry it (row 10): numbers stay numbers, NULL stays null, and only
    what JSON cannot hold is converted. The JSON view did this and the JSON export did not - it
    stringified every cell - so the same result exported as {"id": "1"} what the view showed as 1.
    """
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).decode("utf-8", "replace")
    try:
        import decimal
        if isinstance(v, decimal.Decimal):
            return float(v)
    except Exception:
        pass
    return str(v)


def write_xlsx(path, cols, rows):
    """A minimal .xlsx (one sheet, header row, numbers kept numeric). Written
    with the standard library only: no third-party Excel package to install."""
    import zipfile
    from xml.sax.saxutils import escape

    def colname(i):
        out = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            out = chr(65 + r) + out
        return out

    def serial(v):
        """Excel's day number: days since 1899-12-30, plus the time as a fraction."""
        import datetime as _dt
        base = _dt.datetime(1899, 12, 30)
        if isinstance(v, _dt.datetime):
            d = v.replace(tzinfo=None) if v.tzinfo is not None else v
        else:
            d = _dt.datetime(v.year, v.month, v.day)
        delta = d - base
        return delta.days + (delta.seconds + delta.microseconds / 1e6) / 86400.0

    def cell(ref, v):
        if v is None:
            return '<c r="%s"/>' % ref
        import datetime as _dt
        if isinstance(v, _dt.datetime):
            return '<c r="%s" s="2"><v>%s</v></c>' % (ref, serial(v))
        if isinstance(v, _dt.date):
            return '<c r="%s" s="1"><v>%s</v></c>' % (ref, serial(v))
        if isinstance(v, bool):
            return '<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (ref, "TRUE" if v else "FALSE")
        if isinstance(v, (int, float)):
            return '<c r="%s"><v>%s</v></c>' % (ref, v)
        try:
            import decimal
            if isinstance(v, decimal.Decimal):     # a DECIMAL column stays a number
                return '<c r="%s"><v>%s</v></c>' % (ref, v)
        except Exception:
            pass
        return ('<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>'
                % (ref, escape(str(v))))

    body = []
    for ri, row in enumerate([list(cols)] + [list(r) for r in rows], start=1):
        body.append('<row r="%d">%s</row>' % (ri, "".join(
            cell("%s%d" % (colname(ci), ri), v) for ci, v in enumerate(row))))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetData>%s</sheetData></worksheet>' % "".join(body))
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
          'officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-'
          'officedocument.spreadsheetml.worksheet+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="result" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
              'relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<numFmts count="2">'
              '<numFmt numFmtId="164" formatCode="yyyy-mm-dd"/>'
              '<numFmt numFmtId="165" formatCode="yyyy-mm-dd hh:mm:ss"/>'
              '</numFmts>'
              '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
              '<borders count="1"><border/></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="3">'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
              '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
              '</cellXfs>'
              '</styleSheet>')
    ct = ct.replace('</Types>',
                    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-'
                    'officedocument.spreadsheetml.styles+xml"/></Types>')
    wbrels = wbrels.replace('</Relationships>',
                            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/'
                            'officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", styles)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return path


def _split_literals(sql):
    """[(is_literal, text)] so a placeholder inside '...' is never mistaken for one."""
    out, buf, i, n = [], "", 0, len(sql)
    while i < n:
        c = sql[i]
        # row 9: a comment or a dollar-quoted body is not code either. A ":a" in a commented-out
        # line used to make the dialog ask for a value that has nothing to do with the statement,
        # and a "$$ ... $$" body would have had its text substituted.
        if c == "-" and sql[i:i + 2] == "--":
            if buf:
                out.append((False, buf)); buf = ""
            j = sql.find("\n", i)
            j = n if j < 0 else j
            out.append((True, sql[i:j])); i = j
            continue
        if c == "/" and sql[i:i + 2] == "/*":
            if buf:
                out.append((False, buf)); buf = ""
            j = sql.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append((True, sql[i:j])); i = j
            continue
        if c == "$":
            m = re.match(r"\$(\w*)\$", sql[i:])
            if m:
                tag = m.group(0)
                j = sql.find(tag, i + len(tag))
                if j >= 0:
                    if buf:
                        out.append((False, buf)); buf = ""
                    out.append((True, sql[i:j + len(tag)])); i = j + len(tag)
                    continue
        if c == "'":
            if buf:
                out.append((False, buf)); buf = ""
            j = i + 1
            while j < n:
                if sql[j] == "'" and j + 1 < n and sql[j + 1] == "'":
                    j += 2; continue
                if sql[j] == "'":
                    j += 1; break
                j += 1
            out.append((True, sql[i:j])); i = j
        else:
            buf += c; i += 1
    if buf:
        out.append((False, buf))
    return out


def find_params(sql):
    """Names of :placeholders in a statement, in order of appearance."""
    seen, out = set(), []
    for is_lit, chunk in _split_literals(str(sql or "")):
        if is_lit:
            continue
        chunk = re.sub(r"::\w+", "", chunk)          # PostgreSQL cast, not a parameter
        for m in re.finditer(r"(?<![:\w]):([A-Za-z_]\w*)", chunk):
            name = m.group(1)
            if name not in seen:
                seen.add(name); out.append(name)
    return out


def bind_params(sql, values, kind):
    """Replace :name with the driver's own placeholder and return (sql, args).
    The values travel as driver parameters, never pasted into the statement text."""
    ph = "?" if kind == "SQLite" else "%s"
    args, pieces = [], []
    for is_lit, chunk in _split_literals(str(sql or "")):
        if is_lit:
            pieces.append(chunk); continue
        chunk = re.sub(r"::\w+", "", chunk)

        def _sub(m):
            name = m.group(1)
            if name not in values:
                return m.group(0)
            args.append(values[name])
            return ph
        pieces.append(re.sub(r"(?<![:\w]):([A-Za-z_]\w*)", _sub, chunk))
    return "".join(pieces), args


def param_value(text):
    """A typed parameter value: empty means NULL, digits mean a number."""
    t = (text or "").strip()
    if t == "":
        return None
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        pass
    return t


class _ParamsDialog(QDialog):
    """Ask for the :placeholders in the statement before it runs."""

    def __init__(self, names, values=None, parent=None):
        super().__init__(parent)
        self.values = {}
        values = values or {}
        self.setWindowTitle(T("قيم المعاملات | parameter values"))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("الاستعلام يحتوي على معاملات. اكتب قيمة كل واحد. اتركه فارغًا لـ NULL | "
                               "the statement has parameters. Fill each one. Empty means NULL")))
        form = QFormLayout()
        self.edits = {}
        for n in names:
            e = QLineEdit("" if values.get(n) is None else str(values.get(n)))
            e.setPlaceholderText("NULL")
            form.addRow(":" + n, e)
            self.edits[n] = e
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(520, 160 + 34 * len(names))

    def _ok(self):
        for n, e in self.edits.items():
            self.values[n] = param_value(e.text())
        self.accept()


class _Bg(QThread):
    """Run one blocking database call off the GUI thread, so the window keeps
    painting (and the cancel button keeps working) while a slow statement runs."""
    done = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(("ok", self.fn()))
        except Exception as e:      # a driver error is the normal path for a bad query
            self.done.emit(("err", str(e)))


def run_statements(b, stmts, one_transaction=True):
    """Run a script on backend b. One transaction by default (row 406); one_transaction=False
    keeps the old statement-by-statement behaviour, and the query tab shows which is on.
    Returns (sets, failed); failed is (index, total, exception, one_transaction) or None."""
    with b._lock:
        return _run_statements_locked(b, stmts, one_transaction)


def _run_statements_locked(b, stmts, one_transaction=True):
    """Run the whole script as ONE transaction (row 406, decided 16 Dec 18:12).

    Until now every statement was committed on its own, so a script was never atomic and a
    BEGIN / ROLLBACK the user typed was silently defeated: the row was still there after
    ROLLBACK. Now the statements run in one transaction and only a clean run commits; any
    failure rolls the whole script back and the error says that nothing was saved.
    """
    sets = []
    n = 0
    failed = None
    b._in_script = True
    try:
        for k, stmt in enumerate(stmts):
            try:
                cur = b._db.cursor()
                if isinstance(stmt, (tuple, list)):
                    _sql, _args = stmt
                    if _args:
                        cur.execute(_sql, _args)
                    else:
                        cur.execute(_sql)
                else:
                    cur.execute(stmt)
                while True:
                    if cur.description:
                        cols = [d[0] for d in cur.description]
                        rows = cur.fetchmany(1000)
                        sets.append(("نتيجة %d | result %d" % (n + 1, n + 1), cols, rows))
                    else:
                        sets.append(("متأثر | affected", ["rows"], [(cur.rowcount,)]))
                    n += 1
                    # psycopg2 HAS nextset() and it raises "not supported by
                    # PostgreSQL", which used to land as a fake error result.
                    _nxt = getattr(cur, "nextset", None)
                    _more = False
                    if _nxt is not None:
                        try:
                            _more = bool(_nxt())
                        except Exception:
                            _more = False
                    if not _more:
                        break
                if not one_transaction:
                    b._db.commit()
            except Exception as ex:
                try:
                    b._db.rollback()
                except Exception:
                    pass
                failed = (k + 1, len(stmts), ex, one_transaction)
                break
        if failed is None:
            b._db.commit()
    finally:
        b._in_script = False
    return sets, failed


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
        self._theme_sql()
        self._apis = QsciAPIs(lex)
        for kw in ("SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "GROUP BY",
                   "ORDER BY", "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM",
                   "CREATE TABLE", "ALTER TABLE", "DROP TABLE", "LIMIT", "HAVING", "DISTINCT",
                   "COUNT", "SUM", "AVG", "MAX", "MIN", "EXPLAIN"):
            self._apis.add(kw)
        self._apis.prepare()
        # 3.90.4: own context-aware completion (sqlcomplete.py) drives Scintilla's popup:
        # tables after FROM/JOIN, columns after "alias." and in SELECT/WHERE, keywords, functions.
        self.sql.setAutoCompletionSource(QsciScintilla.AcsNone)
        self.sql.setAutoCompletionCaseSensitivity(False)
        self.sql.setAutoCompletionFillupsEnabled(False)
        self.sql.SendScintilla(self.sql.SCI_AUTOCSETIGNORECASE, 1)
        self.sql.SendScintilla(self.sql.SCI_AUTOCSETSEPARATOR, ord("\n"))
        self.sql.SendScintilla(self.sql.SCI_AUTOCSETMAXHEIGHT, 10)
        self.sql.SendScintilla(self.sql.SCI_AUTOCSETAUTOHIDE, 1)
        self.sql.SCN_CHARADDED.connect(self._char_added)
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence
        _sc = QShortcut(QKeySequence("Ctrl+Space"), self.sql)
        _sc.setContext(Qt.WidgetShortcut)
        _sc.activated.connect(lambda: self.complete_now(True))
        self._schema_cache = None
        self._schema_at = 0.0
        self.sql.setMarginLineNumbers(0, True)
        self.sql.setMarginWidth(0, "000")
        self.sql.setFolding(QsciScintilla.NoFoldStyle)
        self.sql.setMinimumHeight(80)
        self.sql.setMaximumHeight(200)
        lay.addWidget(self.sql)
        row = QHBoxLayout()
        run = QPushButton("▶ تشغيل | Run  Ctrl+Enter")
        run.setObjectName("accent")
        run.clicked.connect(lambda: panel.run_query(self))
        row.addWidget(run)
        self.run_b = run
        self.stop_b = QPushButton("■ إيقاف | cancel")
        self.stop_b.setEnabled(False)
        self.stop_b.setToolTip("أوقف الاستعلام الذي يعمل الآن، والنافذة تبقى مستجيبة | "
                               "stop the statement that is running now; the window stays responsive")
        self.stop_b.clicked.connect(lambda: panel.cancel_query(self))
        row.addWidget(self.stop_b)
        fmt_b = QPushButton(T("نسّق | format"))
        fmt_b.setToolTip(T("رتّب الاستعلام: كلمات مفتاحية كبيرة وسطر لكل جملة | "
                           "tidy the statement: upper-case keywords, one clause per line"))
        fmt_b.clicked.connect(self.format_now)
        row.addWidget(fmt_b)
        snip = QToolButton()
        snip.setText(T("مقتطفات | snippets"))
        snip.setPopupMode(QToolButton.InstantPopup)
        self.snip_menu = QMenu(snip)
        self.snip_menu.aboutToShow.connect(self._fill_snippets)
        snip.setMenu(self.snip_menu)
        snip.setToolTip(T("أدخل مقتطفًا محفوظًا أو احفظ هذا الاستعلام | "
                          "insert a saved snippet or save this query"))
        row.addWidget(snip)
        self._bg = None
        ex = QPushButton("Explain | اشرح")
        ex.clicked.connect(lambda: panel.explain_query(self))
        row.addWidget(ex)
        save = QPushButton("حفظ الاستعلام | save query")
        save.clicked.connect(lambda: panel.save_query(self))
        row.addWidget(save)
        # One export button instead of five: the row of nine buttons was wider
        # than its pane at 1000 px and pushed the page into a scrollbar.
        exp = QToolButton()
        exp.setText(T("تصدير | export"))
        exp.setPopupMode(QToolButton.InstantPopup)
        em = QMenu(exp)
        em.addAction("CSV", lambda: panel.export(self, "csv"))
        em.addAction("JSON", lambda: panel.export(self, "json"))
        em.addAction(T("شجرة الخطة | plan tree"), lambda: panel.plan_tree(self))
        em.addAction(T("Excel (.xlsx)"), lambda: panel.export(self, "xlsx"))
        em.addAction("SQL", lambda: panel.export(self, "sql"))
        em.addSeparator()
        em.addAction(T("اعرض النتيجة كـ JSON | view result as JSON"), self.show_json_view)
        em.addSeparator()
        em.addAction("افتح سكربت SQL | open .sql", self.open_sql_file)
        em.addAction("احفظ كسكربت SQL | save as .sql", lambda: self.save_sql_file(True))
        exp.setMenu(em)
        exp.setToolTip("تصدير النتائج أو حفظ الاستعلام كملف | "
                       "export the results or save the query to a file")
        row.addWidget(exp)
        # 406: the script's transaction mode, stated on screen, one transaction by default
        self.one_txn = QCheckBox(T("معاملة واحدة | one transaction"))
        self.one_txn.setChecked(True)
        self.one_txn.setToolTip(T("السكربت كله معاملة واحدة: أي جملة تفشل ترجّع الكل. "
                                  "شيل العلامة يبقى جملة بجملة | the whole script is one "
                                  "transaction; unchecked commits statement by statement"))
        self.one_txn.toggled.connect(
            lambda on: set_textT(self.one_txn,
                                 "معاملة واحدة | one transaction" if on
                                 else "جملة بجملة | statement by statement"))
        row.addWidget(self.one_txn)
        self.count = QLabel("")
        row.addWidget(self.count, 1)
        # The query toolbar used to set the right pane's minimum width, which capped how wide the
        # object tree could be dragged. Inside a horizontal scroll area the row can shrink instead
        # of pushing the pane, so the splitter is free in both directions.
        # 359: the row asked for 992 px of buttons while the query tab gets the pane width
        # minus the schema side (645 px at a 1200 px pane), so no pane width laid it out and
        # the last buttons sat past the tab's edge behind a horizontal scrollbar. The row now
        # wraps the way the schema buttons already do (_ReflowRow, the row-360 fix): every
        # button keeps its own text width and the extras move to a second line.
        row.setContentsMargins(0, 0, 0, 0)
        _items = []
        while row.count():
            _it = row.takeAt(0)
            if _it.widget() is not None:
                _items.append(_it.widget())
        _bar = _ReflowRow(_items)
        _scroll = QScrollArea()
        _scroll.setWidget(_bar)
        _scroll.setWidgetResizable(True)
        _scroll.setFrameShape(QFrame.NoFrame)
        _scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        _scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        # 358: the row was only capped, never floored, so in a short pane the layout shrank it
        # below its buttons and the scroll area's own horizontal scrollbar landed on top of them.
        def _fit_bar(*_a):
            _scroll.setFixedHeight(_bar.sizeHint().height()
                                   + _scroll.horizontalScrollBar().sizeHint().height() + 2)
        _bar.on_reflow = _fit_bar
        _fit_bar()
        self.actions_bar = _bar
        self.actions_scroll = _scroll
        self._fit_actions_bar = _fit_bar
        lay.addWidget(_scroll)
        self.results = QTabWidget()
        self.results.setTabsClosable(True)
        self.results.tabCloseRequested.connect(self.results.removeTab)
        lay.addWidget(self.results, 1)
        self._last = ([], [])

    _SQL_OPEN_MAX = 20 * 1024 * 1024   # bigger dumps belong in the code editor

    def open_sql_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "فتح | open .sql", "", "SQL (*.sql)")
        if not path:
            return
        try:
            size = os.path.getsize(path)
        except OSError as ex:
            confirm.notice(self, "SQL", T("تعذّرت قراءة الملف | cannot read: ") + str(ex))
            return
        if size > self._SQL_OPEN_MAX:
            confirm.notice(
                self, "SQL",
                "الملف كبير جدًا (%.1f MB) لمحرر الاستعلامات. افتحه في المحرر العادي | "
                "file too large for the query editor (%.1f MB); open it in the code editor"
                % (size / 1048576.0, size / 1048576.0))
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as ex:
            confirm.notice(self, "SQL", T("تعذّرت قراءة الملف | cannot read: ") + str(ex))
            return
        text = None
        for enc in ("utf-8", "utf-8-sig", "cp1256", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except (UnicodeDecodeError, LookupError):
                continue
        if text is None:
            text = raw.decode("utf-8", "replace")
        self.sql.setText(text)
        self.file_path = path
        self.count.setText(T("تم فتح الملف ✓ | loaded: ") + os.path.basename(path))

    def save_sql_file(self, ask=True):
        """Ctrl+S in a query tab: write back to the .sql file it came from or was saved to; ask once
        for a name when it has none (ask=False is the plain Save button path)."""
        path = getattr(self, "file_path", "") if not ask else ""
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "حفظ | save .sql", getattr(self, "file_path", "") or "query.sql", "SQL (*.sql)")
        if not path:
            return
        if not path.lower().endswith(".sql"):
            path += ".sql"
        self.file_path = path
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.sql.text())
        except OSError as ex:
            confirm.notice(self, "SQL", T("الحفظ فشل | save failed: ") + str(ex))
            return
        from .savefeedback import saved
        saved(self, path, status=self.count)
        try:
            self.panel.status.setText(T("تم الحفظ ✓ | saved: ") + path)
        except Exception:
            pass

    def ctrl_s(self):
        """Ctrl+S inside this tab: save to its .sql file (asks for a name the first time)."""
        self.save_sql_file(ask=not getattr(self, "file_path", ""))

    def _theme_sql(self):
        """3.90.4: the SQL editor uses the active theme. Before this, keywords were dark blue on a dark
        background (unreadable) and the margin was light grey, so the editor looked dead."""
        from PyQt5.QtGui import QColor
        from PyQt5.Qsci import QsciLexerSQL as L
        from .theme import ui as _ui
        c = _ui()
        lex, sql = self._lex, self.sql
        try:
            from .editor import _mono_font
            f = _mono_font()
            lex.setFont(f)
            sql.setFont(f)
            sql.setMarginsFont(f)
        except Exception:
            pass
        lex.setPaper(QColor(c["editor_bg"]))
        lex.setColor(QColor(c["text"]))
        styles = {L.Default: c["text"], L.Identifier: c["text"], L.Keyword: c["keyword"],
                  L.KeywordSet6: c["keyword"], L.KeywordSet7: c["keyword"], L.KeywordSet8: c["keyword"],
                  L.Number: c["number"], L.SingleQuotedString: c["string"], L.DoubleQuotedString: c["string"],
                  L.Comment: c["comment"], L.CommentLine: c["comment"], L.CommentDoc: c["comment"],
                  L.CommentLineHash: c["comment"], L.Operator: c["operator"], L.QuotedIdentifier: c["cls"],
                  L.PlusKeyword: c["keyword"], L.PlusPrompt: c["comment"]}
        for st, col in styles.items():
            try:
                lex.setColor(QColor(col), st)
                lex.setPaper(QColor(c["editor_bg"]), st)
            except Exception:
                pass
        sql.setMarginsBackgroundColor(QColor(c["gutter"]))
        sql.setMarginsForegroundColor(QColor(c["dim"]))
        sql.setCaretForegroundColor(QColor(c["caret"]))
        sql.setCaretLineVisible(True)
        sql.setCaretLineBackgroundColor(QColor(c["caret_line"]))
        sql.setSelectionBackgroundColor(QColor(c["sel"]))
        sql.setSelectionForegroundColor(QColor(c["text"]))
        sql.setPaper(QColor(c["editor_bg"]))
        sql.setColor(QColor(c["text"]))
        try:   # the popup uses the same palette
            sql.SendScintilla(sql.SCI_STYLESETBACK, sql.STYLE_CALLTIP, QColor(c["panel2"]))
        except Exception:
            pass

    # ---- completion (3.90.4)
    def schema_for_completion(self):
        """{"tables": [...], "columns": callable} from the live backend; tables cached 30 s, columns
        looked up lazily per table so a big database never blocks typing."""
        import time as _t
        be = None
        try:
            be = self.panel._backends.get(getattr(self, "_conn", None))
        except Exception:
            be = None
        if be is None or not getattr(be, "is_sql", False):
            return {"tables": [], "columns": {}}
        if self._schema_cache is None or _t.time() - self._schema_at > 30:
            try:
                tabs = list(be.list_tables())
            except Exception:
                tabs = []
            self._schema_cache = {"tables": tabs, "cols": {}}
            self._schema_at = _t.time()
        cache = self._schema_cache

        def cols(table):
            k = table.lower()
            if k not in cache["cols"]:
                real = next((t for t in cache["tables"] if t.lower() == k or t.lower().endswith("." + k)), table)
                try:
                    cache["cols"][k] = [c[0] for c in be.list_columns(real)]
                except Exception:
                    cache["cols"][k] = []
            return cache["cols"][k]
        return {"tables": cache["tables"], "columns": cols}

    def _char_added(self, ch):
        try:
            c = chr(ch)
        except ValueError:
            return
        if c.isalnum() or c in "_.":
            if self.sql.isListActive():
                self.sql.SendScintilla(self.sql.SCI_AUTOCCANCEL)   # recompute: the context may have changed
            self.complete_now(False)
        elif self.sql.isListActive():
            self.sql.SendScintilla(self.sql.SCI_AUTOCCANCEL)

    def complete_now(self, force=False):
        from .sqlcomplete import suggest
        text = self.sql.text()
        line, idx = self.sql.getCursorPosition()
        pos = len(self.sql.text(0, line)) if False else self.sql.positionFromLineIndex(line, idx)
        # positionFromLineIndex is in bytes; work on the byte-correct prefix
        raw = text.encode("utf-8")
        upto = raw[:pos].decode("utf-8", "ignore")
        try:
            n, items = suggest(text, len(upto), self.schema_for_completion(), force=force)
        except Exception:
            return
        if not items or (n == 0 and not force and not upto.rstrip().endswith((".", ",", "("))):
            return
        if len(items) == 1 and items[0].lower() == upto[len(upto) - n:].lower() and n:
            return
        items = sorted(items, key=str.lower)
        self.sql.SendScintilla(self.sql.SCI_AUTOCSHOW, n, "\n".join(items).encode("utf-8"))

    def seed_autocomplete(self, words):
        try:
            for w in words:
                self._apis.add(w)
            self._apis.prepare()
        except RuntimeError:
            from PyQt5.Qsci import QsciAPIs   # only needed on this fallback path, and it was never imported
            self._apis = QsciAPIs(self._lex)
            for w in words:
                self._apis.add(w)
            self._apis.prepare()

    def query_text(self):
        """Selected text when there is a selection, otherwise the whole editor."""
        sel = ""
        try:
            if self.sql.hasSelectedText():
                sel = self.sql.selectedText() or ""
        except Exception:
            sel = ""
        return (sel or self.sql.text()).strip()

    # ---------- format / snippets / JSON view (3.92.2) ----------
    def format_now(self):
        txt = self.sql.text()
        if not txt.strip():
            return
        self.sql.setText(format_sql(txt))
        self.count.setText(T("تم التنسيق ✓ | formatted"))

    def _fill_snippets(self):
        self.snip_menu.clear()
        rows = _load_json(SNIP_FILE, [])
        if not isinstance(rows, list):
            rows = []
        for row in rows:
            name = str(row.get("name") or "")
            sql = str(row.get("sql") or "")
            if not name:
                continue
            sub = self.snip_menu.addMenu(name)
            sub.setToolTip(sql[:200])
            sub.addAction(T("أدرج | insert"),
                          lambda _c=False, q=sql: self.insert_snippet(q))
            sub.addAction(T("غيّر الاسم | rename…"),
                          lambda _c=False, n=name: self.rename_snippet(n))
            sub.addAction(T("احذف | delete…"),
                          lambda _c=False, n=name: self.delete_snippet(n))
        if rows:
            self.snip_menu.addSeparator()
        self.snip_menu.addAction(T("احفظ هذا الاستعلام كمقتطف | save this query as a snippet"),
                                 self.save_snippet)

    def insert_snippet(self, sql):
        cur = self.sql.getCursorPosition()
        text = self.sql.text()
        self.sql.setText((text[:0] if not text else text) + ("" if not text else "\n") + sql)
        self.sql.setCursorPosition(cur[0], cur[1])
        self.count.setText(T("أُدرج المقتطف | snippet inserted"))

    def save_snippet(self):
        sql = self.sql.text().strip()
        if not sql:
            return
        name, ok = QInputDialog.getText(self, T("مقتطف جديد | new snippet"),
                                        T("اسم المقتطف | snippet name") + ":")
        if not ok or not name.strip():
            return
        rows = _load_json(SNIP_FILE, [])
        if not isinstance(rows, list):
            rows = []
        rows = [r for r in rows if str(r.get("name")) != name.strip()]
        rows.append({"name": name.strip(), "sql": sql})
        _save_json(SNIP_FILE, rows)
        self.count.setText(T("حُفظ المقتطف ✓ | snippet saved"))

    def rename_snippet(self, old_name):
        rows = _load_json(SNIP_FILE, [])
        if not isinstance(rows, list):
            return
        new_name, ok = QInputDialog.getText(self, T("غيّر اسم المقتطف | rename snippet"),
                                           T("الاسم الجديد | new name") + ":", text=old_name)
        new_name = (new_name or "").strip()
        if not ok or not new_name or new_name == old_name:
            return
        if any(str(r.get("name")) == new_name for r in rows):
            self.count.setText(T("الاسم موجود بالفعل | that name already exists"))
            return
        for r in rows:
            if str(r.get("name")) == old_name:
                r["name"] = new_name
        _save_json(SNIP_FILE, rows)
        self.count.setText(T("تمت إعادة التسمية ✓ | renamed"))

    def delete_snippet(self, name):
        rows = _load_json(SNIP_FILE, [])
        if not isinstance(rows, list):
            return
        if not any(str(r.get("name")) == name for r in rows):
            return
        if not confirm.ask(
                self, T("حذف مقتطف | delete snippet"),
                T("سيُحذف المقتطف «%s» نهائيًا. لن يكون هناك تراجع. | "
                  "the snippet «%s» is deleted permanently. there is no undo." % (name, name))):
            return
        rows = [r for r in rows if str(r.get("name")) != name]
        _save_json(SNIP_FILE, rows)
        self.count.setText(T("اتحذف المقتطف | snippet deleted"))

    def show_json_view(self):
        cols, rows = self._last
        if not cols:
            self.count.setText(T("لا توجد نتائج | no results"))
            return
        data = [dict(zip([str(c) for c in cols], [json_value(v) for v in r])) for r in rows]
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        self.results.addTab(view, T("JSON"))
        self.results.setCurrentWidget(view)

    def show_result_sets(self, sets, msg=""):
        """sets: [(title, cols, rows)]."""
        self.results.clear()
        total = 0
        for title, cols, rows in sets:
            grid = TypedSortGrid()
            grid.setAlternatingRowColors(True)
            grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
            # 24 px rows: a 15-row grid has to fit in the height the results
            # pane gets at 1280x860 (Qt's 30 px default gave 12)
            grid.verticalHeader().setDefaultSectionSize(24)
            grid.verticalHeader().setMinimumSectionSize(18)
            if cols:
                grid.setColumnCount(len(cols))
                grid.setHorizontalHeaderLabels([str(c) for c in cols])
                grid.setRowCount(min(len(rows), 1000))
                for i, r in enumerate(rows[:1000]):
                    for j, v in enumerate(r):
                        it = SortItem("" if v is None else str(v))
                        grid.setItem(i, j, it)
                grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            _neutral_sort_arrow(grid)
            self.results.addTab(grid, T(title))
            total += len(rows)
            if self._last == ([], []) and cols:
                self._last = (cols, rows)
        # the Arabic count is Arabic grammar for the Arabic line; printing it next to the English
        # one read "3 rows · 3 صفوف" in English mode, which is the same two-language slip row 366
        # fixed in the headers (guide, 02:41)
        _cnt = rows_ar(total) if current_lang() == "ar" else (T("%d rows | صفوف %d") % total)
        self.count.setText(msg or _cnt)

    def show_result(self, cols, rows, msg):
        self._last = (cols, rows)
        self.show_result_sets([("نتيجة | result", cols, rows)], msg)


def binary_edit_bytes(orig, text):
    """What a BLOB cell's edited text must be written back as (row 3).

    cell_text shows bytes that decode as text as that text, and anything else as hex. Encoding
    the hex back as utf-8 turned b"\xff\x00" into the four ASCII bytes b"ff00" - the cell lost
    its value on the first edit. So: an edit of a cell that was shown as hex is read as hex, and
    an edit of a cell that was shown as text is read as that text.
    """
    if isinstance(orig, (bytes, bytearray)):
        try:
            bytes(orig).decode("utf-8")
            was_text = True
        except Exception:
            was_text = False
    else:
        was_text = True
    if not was_text:
        try:
            return bytes.fromhex("".join(str(text).split()))
        except Exception:
            pass
    return str(text).encode("utf-8")


def cell_text(v):
    """What a grid cell shows for a database value: text stays text, bytes are
    shown as their text (hex when they are not text), NULL as empty."""
    if v is None:
        return ""
    if isinstance(v, (bytes, bytearray)):
        try:
            return bytes(v).decode("utf-8")
        except Exception:
            return bytes(v).hex()
    return str(v)



# ---- row 207: the undo history belongs to the connection and the table ----------------
# It used to live only in the tab widget, so closing the tab threw away a change the user
# could still have undone. It is kept here, in memory only, keyed by what identifies the
# table: never on disk, and never with the password, because the records carry row values.
_HISTORY = {}


def _hist_key(backend, table):
    cfg = getattr(backend, "cfg", {}) or {}
    return (getattr(backend, "kind", ""), str(cfg.get("host", "")), str(cfg.get("path", "")),
            str(cfg.get("database", cfg.get("db", ""))), str(table or ""))


def _hist_get(key):
    h = _HISTORY.get(key) or {}
    return list(h.get("undo", [])), list(h.get("redo", []))


def _hist_put(key, undo, redo):
    if not key:
        return
    _HISTORY[key] = {"undo": list(undo), "redo": list(redo)}


def _localise(widget):
    """Run the language pass over a tab that was built after start-up.

    Row 366 (owner, 02:13): the table-data tab opened from the tree showed
    "table: customers | الجدول: customers" and "تحديث | refresh" on its buttons, because
    apply_language() runs once at start-up and a tab created later never goes through it.
    The page-level panel already does this for itself; every tab it opens needs the same.
    """
    try:
        from .i18n import apply_language, current_lang
        apply_language(widget, current_lang())
        for _row in widget.findChildren(_ReflowRow):
            _row.refresh()
    except Exception:
        pass



class DataTab(QWidget):
    """Editable table data grid: double-click cell, edit, Save writes UPDATEs by PK."""
    def __init__(self, panel, backend, table):
        super().__init__()
        self.panel, self.backend, self.table = panel, backend, table
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        # the table name is data; the word in front of it is UI text and has to follow
        # the chosen language like everything else (i18n audit, 10 Dec 08:03)
        self.title_lb = QLabel("table: %s | الجدول: %s" % (table, table))
        rf = QPushButton("تحديث | refresh")
        rf.clicked.connect(self.reload)
        add = QPushButton("+ صف | row")
        add.clicked.connect(self.add_row)
        dele = QPushButton("− حذف الصف | delete")
        dele.clicked.connect(self.delete_row)
        sv = QPushButton("حفظ التعديلات | save  Ctrl+S")
        sv.setObjectName("accent")
        sv.clicked.connect(self.save_edits)
        # undo of the last Save (row 207): the old cell values are kept at write time
        self.undo_b = QPushButton("تراجع | undo last change")
        self.undo_b.setToolTip("يرجّع آخر صف حذفته، أو القيم التي كتب فوقها آخر حفظ | "
                               "puts back the last row you deleted, or the values the last save overwrote")
        self.undo_b.setEnabled(False)
        self.undo_b.clicked.connect(self.undo_last_edit)
        # row 207: undo had no way back; the redo sits next to it and is armed only after an undo
        self.redo_b = QPushButton("إعادة | redo")
        self.redo_b.setToolTip("يرجّع التعديل الذي أُلغي بالتراجع | re-applies the change "
                               "the last undo took away")
        self.redo_b.setEnabled(False)
        self.redo_b.clicked.connect(self.redo_last_undo)
        # row 207: loaded from the connection's history, so reopening the tab keeps it
        self._hist_key = _hist_key(backend, table)
        self._undo_hist, self._redo_hist = _hist_get(self._hist_key)
        self.undo_b.setEnabled(self._undo is not None)
        self.redo_b.setEnabled(self._redo is not None)
        self.reload_b, self.add_b, self.del_b, self.save_b = rf, add, dele, sv
        self.msg = QLabel("")
        # Row 365 (owner, 02:13): at a 430 px pane this row wrapped but every button in the first
        # line was clipped to a sliver, because a QHBoxLayout squeezes instead of stacking. The
        # title and the status line keep their own line and the buttons wrap like the query
        # toolbar does (_ReflowRow), one per line when the pane is too narrow for two.
        head = QHBoxLayout()
        head.addWidget(self.title_lb)
        head.addWidget(self.msg, 1)
        lay.addLayout(head)
        self.top_row = _ReflowRow([rf, add, dele, sv, self.undo_b, self.redo_b])
        lay.addWidget(self.top_row)
        # find / replace inside the grid (3.92.2)
        # row filter: hides rows that do not match. It never reorders the grid, so the
        # row index still points at the same database row when Save writes.
        fl = QHBoxLayout()
        self.filter_e = QLineEdit()
        self.filter_e.setPlaceholderText("رشّح الصفوف | filter rows")
        self.filter_e.setClearButtonEnabled(True)
        self.filter_e.textChanged.connect(self.apply_filter)
        fl.addWidget(self.filter_e)
        lay.addLayout(fl)
        self.find_e = QLineEdit()
        self.find_e.setPlaceholderText("ابحث في الشبكة | find in the grid")
        self.find_e.returnPressed.connect(self.find_next)
        nxt = QPushButton(T("التالي | next"))
        nxt.clicked.connect(self.find_next)
        self.repl_e = QLineEdit()
        self.repl_e.setPlaceholderText("استبدل بـ | replace with")
        allb = QPushButton(T("استبدل الكل | replace all"))
        allb.clicked.connect(self.replace_all)
        # the same wrap as the buttons above: at 430 px "next" used to sit on the edge
        self.find_row = _ReflowRow([self.find_e, nxt, self.repl_e, allb])
        lay.addWidget(self.find_row)
        self.grid = TypedSortGrid()
        self.grid.after_sort = self.apply_filter      # keep the filter true after the rows move
        self.grid.setAlternatingRowColors(True)
        self.grid.itemChanged.connect(self._mark)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._cell_menu)
        lay.addWidget(self.grid, 1)
        self._dirty = set()
        self._pk = []
        self._fks = None
        self._bg = None
        self.conn_name = ""
        self.reload()

    # ---------- background work (3.92.2): the grid never blocks the window ----------
    def _bg_run(self, work, done):
        if self._bg is not None:
            self.msg.setText(T("عملية أخرى ما زالت تعمل | another operation is still running"))
            return
        for b in (self.reload_b, self.add_b, self.del_b, self.save_b, self.undo_b, self.redo_b):
            b.setEnabled(False)
        w = _Bg(work, self)
        self._bg = w

        def _fin(payload):
            self._bg = None
            for b in (self.reload_b, self.add_b, self.del_b, self.save_b):
                b.setEnabled(True)
            self.undo_b.setEnabled(self._undo is not None)
            self.redo_b.setEnabled(self._redo is not None)
            done(payload[0], payload[1])

        w.done.connect(_fin)
        w.start()

    def reload(self):
        if os.environ.get("ZC_MUTATE_7") == "1":
            return  # the state before 613c3e0: the button existed, the grid was never refilled
        self._dirty = set()
        b = self.backend

        def work():
            with b._lock:
                try:
                    pk = b.primary_keys(self.table)
                except Exception:
                    pk = []
                sql = select_sql(b.kind, self.table, 500).rstrip(";")
                if pk:
                    # order by the key so a reload after Save does not shuffle the rows
                    order = ", ".join(qident(b.kind, c) for c in pk)
                    if " LIMIT " in sql:
                        head, tail = sql.rsplit(" LIMIT ", 1)
                        sql = head + " ORDER BY " + order + " LIMIT " + tail
                    else:
                        sql = sql + " ORDER BY " + order
                cols, rows, _m = b.execute(sql)
            return cols, rows, pk

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            self._fill(*data)

        self._bg_run(work, done)

    def _fill(self, cols, rows, pk):
        self._cols = [str(c) for c in cols]
        self._pk = pk
        # originals are remembered so Save matches the row as it WAS read (PK edits and no-PK tables work)
        self._orig = [tuple(r) for r in rows]
        self.grid.blockSignals(True)
        self.grid.setColumnCount(len(self._cols))
        self.grid.setHorizontalHeaderLabels(
            [c + (" [PK]" if c in self._pk else "") for c in self._cols])
        self.grid.setRowCount(len(rows))
        self._binary_cols = set()
        for j in range(len(self._cols)):
            if any(isinstance(r[j], (bytes, bytearray)) for r in rows):
                self._binary_cols.add(j)
        # sorting is on, so each row carries the database row it was read from:
        # the save then writes that row no matter where the view moved it.
        self.grid.setSortingEnabled(False)
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                item = SortItem(cell_text(v))
                if j == 0:
                    item.setData(Qt.UserRole, tuple(r))
                self.grid.setItem(i, j, item)
        self.grid.blockSignals(False)
        _neutral_sort_arrow(self.grid)
        # Row 386: every column is sized to its content, and the width left over goes to the
        # last one. ResizeToContents on its own left a 440 px hole on the right once the page
        # was detached into a wide window - nothing ever asked a column to take the rest.
        _fill_width(self.grid)
        # Row 367, second half: the reload puts the rows back in primary-key order, so the
        # hidden flags (which are indices) point at different rows again - the same defect as
        # the sort, one step later. Re-apply the filter on the new order.
        try:
            self.apply_filter()
        except Exception:
            pass
        _pk_en = ", ".join(self._pk) or "none, matching on all columns"
        _pk_ar = ", ".join(self._pk) or "لا يوجد: تتم المطابقة بكل الأعمدة"
        self.msg.setText(T("%d rows — PK: %s | الصفوف: %d — PK: %s" % (len(rows), _pk_en, len(rows), _pk_ar)))
        # the line about the save/undo that caused this reload goes LAST: it used to be
        # written first and then overwritten by the row count, so a save said nothing
        if getattr(self, "_pending_msg", ""):
            self.msg.setText(self._pending_msg)
            self._pending_msg = ""

    def _row_orig(self, row):
        it = self.grid.item(row, 0)
        if it is None:
            return None
        return it.data(Qt.UserRole)

    def _row_of_orig(self, orig):
        for r in range(self.grid.rowCount()):
            if self._row_orig(r) == orig:
                return r
        return -1

    def _mark(self, item):
        orig = self._row_orig(item.row())
        if orig is not None:
            self._dirty.add(orig)
        self.msg.setText(T("تعديلات غير محفوظة | unsaved edits"))

    def _where_for(self, row):
        orig = self._orig[row] if row < len(self._orig) else None
        if orig is None:
            return None
        keys = self._pk or self._cols
        return [(c, orig[self._cols.index(c)]) for c in keys]

    def _pk_vals(self, row):
        orig = self._orig[row] if row < len(self._orig) else ()
        return [orig[self._cols.index(c)] for c in self._pk]

    def save_edits(self):
        # a cell still open in its editor (typed, Enter not pressed yet) is committed first
        try:
            from PyQt5.QtWidgets import QApplication, QAbstractItemDelegate
            fw = QApplication.focusWidget()
            if fw is not None and fw is not self.grid and self.grid.isAncestorOf(fw):
                self.grid.commitData(fw)
                self.grid.closeEditor(fw, QAbstractItemDelegate.NoHint)
        except Exception:
            pass
        plan = []
        for orig in list(self._dirty):
            row = self._row_of_orig(orig)
            if row < 0:
                continue
            changes = []
            for j, c in enumerate(self._cols):
                it = self.grid.item(row, j)
                if it is None:
                    continue
                old = cell_text(orig[j])
                if it.text() != old:
                    val = it.text()
                    if j in getattr(self, "_binary_cols", set()):
                        val = binary_edit_bytes(orig[j], val)   # a BLOB column goes back as bytes
                    changes.append((c, val))
            if not changes:
                continue
            keys = self._pk or self._cols
            where = [(c, orig[self._cols.index(c)]) for c in keys]
            olds = [(c, orig[self._cols.index(c)]) for c, _ in changes]
            plan.append((row, changes, where, olds))
        if not plan:
            self.msg.setText(T("لا توجد تعديلات | nothing to save"))
            return
        b = self.backend

        def work():
            ok_n, fail = 0, []
            back = []                     # rows read back from the server after a no-PK write
            applied = []                  # (where, old values, changes) of the rows that really wrote
            with b._lock:
                for row, changes, where, olds in plan:
                    try:
                        n = b.update_cells(self.table, changes, where)
                        if n == 1 and not self._pk:
                            try:
                                cols, rows = b.select_where(self.table, where)
                                if rows:
                                    back.append((row, cols, rows[0]))
                            except Exception:
                                pass
                    except Exception as e:
                        fail.append("صف %d | row %d: %s" % (row + 1, row + 1, e))
                        try:
                            b._db.rollback()
                        except Exception:
                            pass
                        continue
                    if n == 1:
                        ok_n += 1
                        applied.append((where, olds, changes))
                    elif n == 0:
                        fail.append(T("row %d: not changed (row no longer matches) | "
                                      "صف %d: لم يتغير (تغيّر الصف في قاعدة البيانات)") % (row + 1,))
                    else:
                        fail.append(T("row %d: cancelled, would touch %d rows | "
                                      "صف %d: أُلغي، عدد الصفوف المتأثرة: %d") % (row + 1, n))
            return ok_n, fail, back, applied

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            ok_n, fail, back, applied = data
            if applied:
                self._undo = {"rows": applied}
                self.undo_b.setEnabled(True)
            if fail:
                self.msg.setText(T("تم حفظ %d وفشل %d | saved %d, failed %d — %s"
                                   % (ok_n, len(fail), ok_n, len(fail), fail[0])))
                self._dirty = set()
                return
            self._pending_msg = (T("تم الحفظ ✓ الصفوف: %d | saved %d row(s)" % (ok_n, ok_n))
                                 if ok_n else T("لا توجد تعديلات | nothing to save"))
            if not self._pk:
                # a table with no primary key cannot be re-read in a stable order, so a
                # reload would shuffle the rows under the user's hands. Instead each saved
                # row is read back by the same WHERE it was written with and only that row
                # is updated, in place - so the grid shows what the server holds (triggers
                # and defaults included) without anything moving.
                self._dirty = set()
                self.grid.blockSignals(True)
                try:
                    for row, cols, vals in back:
                        for j, c in enumerate(self._cols):
                            if c not in cols:
                                continue
                            it = self.grid.item(row, j)
                            if it is None:
                                continue
                            txt = cell_text(vals[cols.index(c)])
                            if it.text() != txt:
                                it.setText(txt)
                finally:
                    self.grid.blockSignals(False)
                missed = max(0, ok_n - len(back))
                if missed:
                    self.msg.setText(T("تم الحفظ ✓ الصفوف: %d — %s لم يُقرأ مرة أخرى، "
                                       "والمعروض هو ما كُتب؛ اضغط تحديث | saved %d — %d row(s) "
                                       "could not be read back, shown is what was written; "
                                       "press refresh" % (ok_n, rows_ar(missed), ok_n, missed)))
                else:
                    self.msg.setText(self._pending_msg)
                if ok_n:
                    self.panel.record_history("-- edit %s" % self.table)
                return
            self.reload()
            if ok_n:
                self.panel.record_history("-- edit %s" % self.table)

        self._bg_run(work, done)

    def _undo_where(self, where, changes):
        """The WHERE that still finds the row: a key column that was edited is matched on
        its new value, every other key on the value the row had when it was read."""
        new = dict(changes)
        return [(c, new[c] if c in new else v) for c, v in where]

    def _undo_deleted(self, rec):
        """Insert the row that was deleted back with the values it had."""
        cols, vals = rec["deleted"]
        b, table = self.backend, self.table

        def work():
            with b._lock:
                return b.insert_row(table, cols, vals)

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            self._undo = None
            self.undo_b.setEnabled(self._undo is not None)
            self.panel.record_history("-- undo delete %s" % table)
            # the status line belongs to what the user just pressed, not to the row
            # counter: _fill puts this back once the reload has finished
            self._pending_msg = T("تم الرجوع ✓ الصف رجع | row restored")
            self.reload()

        self._bg_run(work, done)

    def _undo_inserted(self, rec):
        """Delete the row this tab inserted, matched on the key the add dialog asked for."""
        cols, vals = rec["inserted"]
        b, table = self.backend, self.table

        def work():
            with b._lock:
                return b.delete_row(table, list(cols), list(vals))

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            self._undo = None
            self.undo_b.setEnabled(self._undo is not None)
            if data == 1:
                self.panel.record_history("-- undo insert %s" % table)
                self._pending_msg = T("تم الرجوع ✓ الصف اتشال تاني | added row removed again")
            else:
                # a key the server filled in (serial/identity) cannot be matched here, and
                # saying so is better than a silent success that removed nothing
                self._pending_msg = T("الصف المضاف غير موجود بهذا المفتاح (%d) | "
                                      "the added row was not found by that key (%d)" % (data, data))
            self.reload()

        self._bg_run(work, done)

    @property
    def _undo(self):
        """The newest undoable record. The stack behind it is what makes undo multi-level:
        using one record pops it and the previous edit becomes the next thing to undo."""
        return self._undo_hist[-1] if self._undo_hist else None

    @_undo.setter
    def _undo(self, rec):
        if rec is None:
            if self._undo_hist:
                self._undo_hist.pop()
        else:
            self._undo_hist.append(rec)
            self._redo_hist.clear()     # a new edit makes the old redo chain wrong
        _hist_put(getattr(self, "_hist_key", None), self._undo_hist, self._redo_hist)

    @property
    def _redo(self):
        return self._redo_hist[-1] if self._redo_hist else None

    @_redo.setter
    def _redo(self, rec):
        if rec is None:
            if self._redo_hist:
                self._redo_hist.pop()
        else:
            self._redo_hist.append(rec)
        _hist_put(getattr(self, "_hist_key", None), self._undo_hist, self._redo_hist)

    def undo_last_edit(self):
        """Put back the cell values the last Save wrote over. One level: the record is
        dropped once it is used, and it covers cell edits saved from this tab only."""
        rec = self._undo
        if rec and rec.get("inserted"):
            return self._undo_inserted(rec)
        if rec and rec.get("deleted"):
            return self._undo_deleted(rec)
        if not rec or not rec.get("rows"):
            self.msg.setText(T("لا يوجد تعديل محفوظ للتراجع عنه | nothing saved to undo"))
            return
        b = self.backend
        table = self.table
        jobs = [(self._undo_where(where, changes), olds)
                for where, olds, changes in rec["rows"]]

        def work():
            ok_n, fail = 0, []
            with b._lock:
                for where, olds in jobs:
                    try:
                        n = b.update_cells(table, olds, where)
                    except Exception as e:
                        fail.append(str(e))
                        try:
                            b._db.rollback()
                        except Exception:
                            pass
                        continue
                    if n == 1:
                        ok_n += 1
                    else:
                        fail.append(T("صف لم يرجع: %s مطابق من %d | row not restored: %s of %d") % (rows_ar(n), n))
            return ok_n, fail

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            ok_n, fail = data
            # row 207: what was just put back is exactly what a redo has to write over again
            self._redo = {"rows": rec["rows"], "table": table} if ok_n else None
            if getattr(self, "redo_b", None) is not None:
                self.redo_b.setEnabled(self._redo is not None)
            self._undo = None
            self.undo_b.setEnabled(self._undo is not None)
            if ok_n:
                self.panel.record_history("-- undo edit %s" % table)
            self._pending_msg = (
                T("تم التراجع ✓ الصفوف: %d | undone %d row(s)" % (ok_n, ok_n)) if not fail else
                T("تم التراجع عن %d وفشل %d | undone %d, failed %d — %s"
                  % (ok_n, len(fail), ok_n, len(fail), fail[0])))
            self.reload()

        self._bg_run(work, done)

    def redo_last_undo(self):
        """Put back what the last undo took away (row 207).

        The undo record is gone by then, so the redo keeps the jobs it reversed: writing the
        new values again reproduces the state the user had before pressing undo, and the undo
        record is rebuilt so Ctrl+Z works again on the same edit.
        """
        rec = self._redo
        if not rec or not rec.get("rows"):
            self.msg.setText(T("لا يوجد تراجع لإعادته | nothing undone to redo"))
            return
        b, table = self.backend, rec["table"]

        def work():
            ok_n = 0
            with b._lock:
                for where, olds, changes in rec["rows"]:
                    # the row now holds the values undo restored, so that is what finds it
                    old_map = dict(olds)
                    where_now = [(c, old_map.get(c, v)) for c, v in where]
                    try:
                        n = b.update_cells(table, changes, where_now)
                    except Exception:
                        try:
                            b._db.rollback()
                        except Exception:
                            pass
                        continue
                    if n == 1:
                        ok_n += 1
            return ok_n

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            self._redo = None
            self._undo = {"rows": rec["rows"]}
            self.undo_b.setEnabled(True)
            if getattr(self, "redo_b", None) is not None:
                self.redo_b.setEnabled(False)
            if data:
                self.panel.record_history("-- redo edit %s" % table)
            self._pending_msg = T("تمت الإعادة ✓ الصفوف: %d | redone %d row(s)" % (data, data))
            self.reload()

        self._bg_run(work, done)

    def add_row(self):
        vals = {}
        for c in self._cols:
            v, ok = QInputDialog.getText(self, "صف جديد | new row", c + ":")
            if not ok:
                return
            vals[c] = v
        b = self.backend

        def work():
            with b._lock:
                return b.insert_row(self.table, list(vals), list(vals.values()))

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            # row 207: an added row was the one write with no way back. The add dialog asks
            # for every column, so the key values the user typed are the row's identity and
            # undo can delete exactly that row again.
            keys = list(self._pk or self._cols)
            self._undo = {"inserted": (keys, [vals.get(k) for k in keys])}
            self._redo = None
            self.undo_b.setEnabled(True)
            if getattr(self, "redo_b", None) is not None:
                self.redo_b.setEnabled(False)
            self.reload()

        self._bg_run(work, done)

    def delete_row(self):
        row = self.grid.currentRow()
        if row < 0:
            return
        orig = self._row_orig(row)          # the row it was read from, wherever sorting put it
        if orig is None:
            return
        keys = self._pk or self._cols
        where = [(c, orig[self._cols.index(c)]) for c in keys]
        b = self.backend

        def work():
            with b._lock:
                return b.delete_row(self.table, [c for c, _ in where], [v for _, v in where])

        def done(kind, data):
            if kind == "err":
                self.msg.setText(T("خطأ | error: %s" % data))
                return
            if data != 1:
                self.msg.setText(T("لم يُحذف | not deleted (%d rows matched)" % data))
                return
            # the removed row is kept whole -- every column as it was read -- so one
            # press of undo can insert it back exactly (row 41)
            self._undo = {"deleted": (list(self._cols), list(orig))}
            self.undo_b.setEnabled(True)
            self.reload()

        self._bg_run(work, done)


    # ---------- find / replace / cell tools / FK navigation (3.92.2) ----------
    def _cell_at(self, row, col):
        return self.grid.item(row, col)

    def apply_filter(self):
        """Show only the rows that contain the typed text. Rows keep their index,
        so a save still writes the row it was read from."""
        needle = self.filter_e.text().strip().lower()
        shown = 0
        for r in range(self.grid.rowCount()):
            hit = not needle
            if needle:
                for c in range(self.grid.columnCount()):
                    it = self.grid.item(r, c)
                    if it is not None and needle in it.text().lower():
                        hit = True
                        break
            self.grid.setRowHidden(r, not hit)
            if hit:
                shown += 1
        if needle:
            self.msg.setText(T("ظاهر %d من %s | showing %d of %d rows"
                               % (shown, rows_ar(self.grid.rowCount()), shown, self.grid.rowCount())))

    def find_next(self):
        needle = self.find_e.text()
        if not needle:
            return
        rows, cols = self.grid.rowCount(), self.grid.columnCount()
        start = self.grid.currentRow() * cols + max(self.grid.currentColumn(), 0)
        total = rows * cols
        for k in range(1, total + 1):
            idx = (start + k) % total
            r, c = divmod(idx, cols)
            it = self.grid.item(r, c)
            if it is not None and needle.lower() in it.text().lower():
                self.grid.setCurrentCell(r, c)
                self.grid.scrollToItem(it)
                self.msg.setText(T("موجود في الصف %d والعمود %s | found at row %d, column %s"
                                   % (r + 1, self._cols[c], r + 1, self._cols[c])))
                return
        self.msg.setText(T("لا يوجد «%s» في هذه الشبكة | no match for that in this grid" % needle))

    def replace_all(self):
        needle, repl = self.find_e.text(), self.repl_e.text()
        if not needle:
            return
        n = 0
        for r in range(self.grid.rowCount()):
            for c in range(self.grid.columnCount()):
                it = self.grid.item(r, c)
                if it is not None and needle in it.text():
                    it.setText(it.text().replace(needle, repl))
                    n += 1
        self.msg.setText(T("استُبدل في %d خانة — اضغط حفظ لكتابتها | replaced in %d cell(s) - press save to write them" % (n, n))
                         if n else T("لا يوجد ما يُستبدل | nothing to replace"))

    def _cell_menu(self, pos):
        it = self.grid.itemAt(pos)
        if it is None:
            return
        self._build_cell_menu(it.row(), it.column()).exec_(
            self.grid.viewport().mapToGlobal(pos))

    def _build_cell_menu(self, row, col):
        """Row 162: built here, shown by _cell_menu. A rig that goes through exec_ waits for a
        click nobody makes, so the actions have to exist before the menu is on screen."""
        colname = self._cols[col]
        if self._fks is None:
            try:
                from . import dbstudio
                self._fks = dbstudio.list_fks(self.backend, None)
            except Exception:
                self._fks = []
        menu = QMenu(self)
        menu.addAction(T("اعرض القيمة كاملة | view the full value"),
                       lambda: self.view_value(row, col))
        tname = str(self.table).split(".")[-1]
        for t, c, rt, rc in self._fks:
            if c == colname and str(t).lower() == tname.lower():
                menu.addAction(T("اذهب إلى %s | go to %s" % (rt, rt)),
                               lambda rt=rt, rc=rc, row=row, col=col: self.goto_ref(rt, rc, row, col))
        for t, c, rt, rc in self._fks:
            if str(rt).lower() == tname.lower() and rc == colname:
                menu.addAction(T("اعرض صفوف %s المرتبطة | show related rows in %s" % (t, t)),
                               lambda t=t, c=c, row=row, col=col: self.goto_ref(t, c, row, col))
        return menu

    def view_value(self, row, col):
        it = self.grid.item(row, col)
        if it is None:
            return
        text = it.text()
        shown = text
        if len(text) > 2 and text[0] == "b" and text[1] in "'\"":
            try:                       # a BLOB cell: show the bytes as text, not as a repr
                import ast
                shown = ast.literal_eval(text)
                if isinstance(shown, (bytes, bytearray)):
                    shown = bytes(shown).decode("utf-8", "replace")
            except Exception:
                shown = text
        try:
            shown = json.dumps(json.loads(shown), indent=2, ensure_ascii=False)
        except Exception:
            pass
        dlg = _SqlTextDialog(_pair_suffix("القيمة | value", " - %s[%d]" % (self._cols[col], row + 1)), shown, self)
        dlg.exec_()

    def goto_ref(self, table, column, row, col):
        """Open the referenced table filtered to this cell's value, through the
        same :parameter binding the editor uses (so the value cannot become SQL)."""
        it = self.grid.item(row, col)
        if it is None:
            return
        k = self.backend.kind
        sql = "SELECT * FROM %s WHERE %s = :p" % (qtable(k, table), qident(k, column))
        tab = self.panel.open_query(self.conn_name or "", sql)
        if tab is None:
            return
        tab._param_values = {"p": param_value(it.text())}
        self.panel.run_query(tab)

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
        with open(_real(path), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    path = _real(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.chmod(path, 0o600)


class _SqlTextDialog(QDialog):
    """Read-only SQL text with a copy button: object definitions, DDL."""

    def __init__(self, title, text, parent=None):
        super().__init__(parent)
        self._i18n_title = title
        self.setWindowTitle(T(title))
        self.resize(820, 560)
        lay = QVBoxLayout(self)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        f = QFont("DejaVu Sans Mono")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.view.setFont(f)
        self.view.setPlainText(text or "")
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        cp = QPushButton()
        set_textT(cp, "نسخ | copy")
        cp.clicked.connect(self._copy)
        row.addWidget(cp)
        row.addStretch(1)
        close = QPushButton()
        set_textT(close, "إغلاق | close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

    def _copy(self):
        from PyQt5.QtWidgets import QApplication as _A
        _A.clipboard().setText(self.view.toPlainText())
        self.setWindowTitle(self.windowTitle().split("  [")[0] + T("  [اتنسخ ✓] |   [copied ✓]"))


class _TableDialog(QDialog):
    """A read-only result table with a note line: server status, slow queries."""

    def __init__(self, title, cols, rows, note="", parent=None):
        super().__init__(parent)
        self._i18n_title = title
        self.setWindowTitle(T(title))
        self.resize(860, 520)
        lay = QVBoxLayout(self)
        self.note = QLabel(note or "")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        t = QTableWidget(len(rows), len(cols))
        t.setHorizontalHeaderLabels([str(c) for c in cols])
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                t.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
        t.resizeColumnsToContents()
        if t.columnWidth(0) < 190:
            t.setColumnWidth(0, 190)      # long labels like Threads_connected must not be cut
        t.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(t, 1)
        bb = QDialogButtonBox()
        self._bb_close = bb.addButton(QDialogButtonBox.Close)
        set_textT(self._bb_close, "إغلاق | close")
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class _CompareDialog(QDialog):
    """Compare two connected databases: schema, rows, a sync script that can be run,
    and snapshots that can be diffed later without either server."""

    def __init__(self, backends, parent=None):
        super().__init__(parent)
        self.backends = backends
        self._i18n_title = "مقارنة قاعدتي بيانات | compare two databases"
        self.setWindowTitle(T(self._i18n_title))
        self.resize(980, 660)
        self._diffs = None
        self._left = None
        lay = QVBoxLayout(self)
        pick = QHBoxLayout()
        _l = QLabel(); set_textT(_l, "الأول | left"); pick.addWidget(_l)
        self.lb = QComboBox(); pick.addWidget(self.lb, 1)
        _l = QLabel(); set_textT(_l, "الثاني | right"); pick.addWidget(_l)
        self.rb = QComboBox(); pick.addWidget(self.rb, 1)
        _l = QLabel(); set_textT(_l, "الجدول | table"); pick.addWidget(_l)
        self.tb = QComboBox(); pick.addWidget(self.tb, 1)
        lay.addLayout(pick)
        names = sorted(backends.keys())
        self.lb.addItems(names); self.rb.addItems(names)
        if len(names) > 1:
            self.rb.setCurrentIndex(1)
        self.lb.currentTextChanged.connect(self.fill_tables)
        self.fill_tables()
        row = QHBoxLayout()
        for text, fn in (("قارن المخطط | compare schema", self.do_schema),
                         ("قارن البيانات | compare data", self.do_data),
                         ("نص المزامنة | sync script", self.show_sync),
                         ("شغّل المزامنة | run sync", self.run_sync),
                         ("احفظ السكربت | save script", self.save_script),
                         ("احفظ لقطة | save snapshot", self.save_snapshot),
                         ("قارن لقطتين | diff snapshots", self.diff_files)):
            b = QPushButton()
            set_textT(b, text)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)
        bb = QDialogButtonBox()
        self._bb_close = bb.addButton(QDialogButtonBox.Close)
        set_textT(self._bb_close, "إغلاق | close")
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    # ---------- helpers ----------
    def _pair(self):
        a = self.backends.get(self.lb.currentText())
        b = self.backends.get(self.rb.currentText())
        if a is None or b is None:
            self.out.setPlainText(T("-- اتصل بقاعدتين أولًا | -- connect both databases first"))
            return None, None
        if a is b:
            self.out.setPlainText(T("-- اختر قاعدتين مختلفتين | -- pick two different databases"))
            return None, None
        return a, b

    def fill_tables(self, *_):
        self.tb.clear()
        a = self.backends.get(self.lb.currentText())
        if a is None:
            return
        try:
            self.tb.addItems([str(t) for t in list(a.list_tables())[:500]])
        except Exception:
            pass

    def do_schema(self):
        from . import dbstudio as S
        a, b = self._pair()
        if a is None:
            return
        try:
            self._left = S.schema_snapshot(a)
            right = S.schema_snapshot(b)
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
            return
        self._diffs = S.diff_snapshots(self._left, right)
        lines = ["%s -> %s" % (self.lb.currentText(), self.rb.currentText()),
                 T("الاختلافات: %d | %d difference(s)" % (len(self._diffs), len(self._diffs))), ""]
        for k, t, d in self._diffs:
            lines.append("  %-16s %-24s %s" % (k, t, d))
        self.out.setPlainText("\n".join(lines))

    def do_data(self):
        from . import dbstudio as S
        a, b = self._pair()
        if a is None:
            return
        table = self.tb.currentText().strip()
        if not table:
            return
        try:
            cols, rows, note = S.compare_data(a, b, table)
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
            return
        lines = [note, ""]
        for r in rows[:200]:
            lines.append("  %-12s %-14s %s" % (r[0], r[1], r[2]))
        self.out.setPlainText("\n".join(lines))

    def _snap_left(self):
        from . import dbstudio as S
        a, b = self._pair()
        if a is None:
            return None, None, None
        if self._left is None:
            self._left = S.schema_snapshot(a)
        if self._diffs is None:
            self._diffs = S.diff_snapshots(self._left, S.schema_snapshot(b))
        return a, b, self._left

    def show_sync(self):
        from . import dbstudio as S
        a, b, left = self._snap_left()
        if a is None:
            return
        self.out.setPlainText(S.sync_sql(self._diffs, b.kind, left,
                                         ddl_of=lambda t: S.object_ddl(a, "table", t)))

    def run_sync(self):
        from . import dbstudio as S
        a, b, left = self._snap_left()
        if a is None:
            return
        from .danger import ask
        target = self.rb.currentText()
        if not ask(self, T("تشغيل المزامنة | run sync"),
                   T("ستكتب المزامنة على قاعدة «%s» التي على اليمين. راجع «نص المزامنة» أولًا؛ وما يظهر تحت «review (not run)» لن يُنفّذ. | This writes to the right-hand database \"%s\". Read the sync script first; anything under \"review (not run)\" is not executed." % (target, target))):
            return
        ran, failed = S.apply_sync(b, self._diffs, b.kind, left,
                                   ddl_of=lambda t: S.object_ddl(a, "table", t))
        again = S.diff_snapshots(left, S.schema_snapshot(b))
        lines = [T("نُفّذت %d عبارة، فشلت %d | %d statement(s) ran, %d failed"
                   % (len(ran), len(failed), len(ran), len(failed)))]
        for st in ran:
            lines.append(T("  ok  |  موافق  ") + st.splitlines()[0][:90])
        for st, err in failed:
            lines.append(T("  ERR %s -> %s |  خطأ %s -> %s") % (st.splitlines()[0][:60], err))
        lines.append("")
        lines.append(T("بعد المزامنة: %d اختلافًا | after sync: %d difference(s)"
                       % (len(again), len(again))))
        for k, t, d in again:
            lines.append("  %-16s %-24s %s" % (k, t, d))
        self.out.setPlainText("\n".join(lines))

    def save_script(self):
        """The sync script, saved the way every other save in Z Code ends."""
        text = self.out.toPlainText().strip()
        if not text:
            self.out.setPlainText(T("-- لا يوجد سكربت للحفظ: اضغط «نص المزامنة» أولاً | -- nothing to save yet: press 'sync script' first"))
            return
        p, _ = QFileDialog.getSaveFileName(self, T("احفظ السكربت | save script"), "sync.sql", "SQL (*.sql)")
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError as e:
            self.out.setPlainText("-- could not save to %s: %s" % (p, e))
            return
        from .savefeedback import saved
        saved(self, p, what=T("تم حفظ سكربت المزامنة | sync script saved"))

    def save_snapshot(self):
        from . import dbstudio as S
        a, b = self._pair()
        if a is None:
            return
        name, ok = QInputDialog.getText(self, T("لقطة | snapshot"),
                                        T("اسم اللقطة | snapshot name"),
                                        text=self.lb.currentText().replace(" ", "_"))
        if not ok or not name.strip():
            return
        try:
            path = S.snapshot_save(name.strip(), S.schema_snapshot(a))
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
            return
        self.out.setPlainText(T("حُفظت اللقطة | snapshot saved: %s" % path))
        from .savefeedback import saved
        saved(self, path, what=T("snapshot saved | حُفظت اللقطة"))

    def diff_files(self):
        from . import dbstudio as S
        f1, _ = QFileDialog.getOpenFileName(self, T("اللقطة الأولى | first snapshot"),
                                            S.SNAP_DIR, "JSON (*.json)")
        if not f1:
            return
        f2, _ = QFileDialog.getOpenFileName(self, T("اللقطة الثانية | second snapshot"),
                                            S.SNAP_DIR, "JSON (*.json)")
        if not f2:
            return
        try:
            diffs = S.diff_snapshots(S.snapshot_load(f1), S.snapshot_load(f2))
        except Exception as e:
            self.out.setPlainText("-- %s" % e)
            return
        lines = [os.path.basename(f1) + "  ->  " + os.path.basename(f2),
                 T("اختلافًا: %d | %d difference(s)" % (len(diffs), len(diffs))), ""]
        for k, t, d in diffs:
            lines.append("  %-16s %-24s %s" % (k, t, d))
        self.out.setPlainText("\n".join(lines))


class _ConnLabel(QLabel):
    """The «connections» label above the tree search box (10 Dec, row 237).

    Measured on the real window: the label's ink started 13 px further from the
    panel edge than the search box's ink, so two rows one under the other did not
    share a leading edge. The label carries Arabic too, so in an Arabic session
    the text runs right to left and the inset has to follow the direction.
    """

    # 15 Dec 01:07, row 237 measured again on a real display: the label's ink started 17 px from
    # the panel edge against the search text's 4 (19 vs 5 in Arabic). The label already carries a
    # 4 px bearing of its own, so the 13 px inset was adding the very offset the row was opened
    # about. At 0 the two rows share a leading edge: 4 vs 4 English, 6 vs 5 Arabic.
    INSET = 0
    # 11 Dec, row 251: at the panel's own 12 pt the Arabic teeth run together and a reader
    # at full resolution read «الاتصالات» as a different word. One point more and a little
    # letter spacing is enough for the letters to separate: measured 65 px wide before,
    # 75 px after, and the ink height 21 px -> 23 px.
    #
    # 15 Dec, row 334: that "+1 point" was measured against whatever font the label
    # inherited, and the inherited font is not the same everywhere. Measured on the real
    # display: the app font is 9 pt, so the label came out at 10 pt and the ink was
    # 57 x 17 px again - the same illegibility row 251 was opened about. Under the
    # offscreen platform the app font is 12 pt, so the same code gave 13 pt / 73 x 22 and
    # every check passed. The size is now absolute, so the label reads the same on every
    # platform: at 13 pt with 0.6 px tracking the ink is 73 x 22 px on xcb and offscreen
    # alike (measured both). A bold 11 pt reaches the same width but only 18 px high, and
    # size +2 with tracking reaches 72 x 21 - both short of the height the Arabic needs.
    ABS_PT = 13.0
    TRACKING = 0.6

    def __init__(self, text):
        super().__init__(text)
        self.setAlignment(Qt.AlignLeading | Qt.AlignVCenter)
        if os.environ.get("CONNLABEL_MUTATION") != "old":
            f = self.font()
            f.setPointSizeF(self.ABS_PT)
            f.setLetterSpacing(QFont.AbsoluteSpacing, self.TRACKING)
            self.setFont(f)
        self._conn_inset()

    def _conn_inset(self):
        m = self.contentsMargins()
        if self.layoutDirection() == Qt.RightToLeft:
            self.setContentsMargins(0, m.top(), self.INSET, m.bottom())
        else:
            self.setContentsMargins(self.INSET, m.top(), 0, m.bottom())

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QEvent.LayoutDirectionChange:
            self._conn_inset()


# the plan statement per engine, in one place: the dialog reads the same JSON shape from both
PLAN_SQL = {"MariaDB": "EXPLAIN FORMAT=JSON ", "PostgreSQL": "EXPLAIN (FORMAT JSON) "}
# ANALYZE really runs the statement, so it is only used for a SELECT: an UPDATE analysed by
# accident would change the user's data. MariaDB spells it ANALYZE FORMAT=JSON, not EXPLAIN.
PLAN_SQL_ANALYZE = {"MariaDB": "ANALYZE FORMAT=JSON ", "PostgreSQL": "EXPLAIN (ANALYZE, FORMAT JSON) "}


class _ReflowRow(QWidget):
    """Buttons that wrap onto a second line instead of clipping their labels.

    Row 360: the connection buttons sat in a fixed 3-column QGridLayout with an
    Expanding policy, so in a narrow panel every cell got less width than its text
    needed and Qt cut the first and last letters ("connect" drew as "onnect").
    Here each button keeps its own text width and the row wraps when it cannot fit.
    """

    def __init__(self, items, parent=None):
        super().__init__(parent)
        from PyQt5.QtWidgets import QGridLayout
        self._grid = QGridLayout(self)
        self._grid.setSpacing(4)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._btns = []
        # Row 359: the query toolbar already builds its own widgets (two of them are
        # QToolButtons with menus, one is a status label), so an item may be a widget as
        # well as a (label, tip, slot) triple. Either way every item keeps the width its
        # own text needs; that is what makes wrapping honest instead of squeezing.
        for item in items:
            if isinstance(item, QWidget):
                b = item
                b.setSizePolicy(QSizePolicy.Minimum, b.sizePolicy().verticalPolicy())
                b.setMinimumWidth(b.sizeHint().width())
            else:
                label, tip, fn = item
                b = QPushButton(label)
                b.setToolTip(tip)
                b.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
                b.setMinimumWidth(b.sizeHint().width())
                b.clicked.connect(fn)
            self._btns.append(b)
        self._placed = -1
        # Called with the number of items per line whenever the wrap changes, so an owner
        # that sizes itself from this row (the query toolbar's scroll area) can follow.
        self.on_reflow = None
        self._reflow(self.width())

    def _per_row(self, width):
        need = max([b.sizeHint().width() for b in self._btns] or [60]) + self._grid.spacing()
        return max(1, int(max(width, need) // need))

    def _reflow(self, width):
        per = self._per_row(width)
        if per == self._placed:
            return
        self._placed = per
        for b in self._btns:
            self._grid.removeWidget(b)
        for i, b in enumerate(self._btns):
            self._grid.addWidget(b, i // per, i % per)
        if getattr(self, "on_reflow", None) is not None:
            self.on_reflow(per)

    def refresh(self):
        """Re-measure after the labels changed language.

        A language switch rewrites every button's text, so each one's natural width changes;
        the minimum widths taken at construction then no longer match and the grid can overlap.
        Row 366's own test caught this: the table-data row overlapped and "save" left the pane
        as soon as the tab was localised after it was built.
        """
        for b in self._btns:
            b.setMinimumWidth(b.sizeHint().width())
        self._placed = -1
        self._reflow(self.width())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._reflow(self.width())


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
        head = QHBoxLayout()
        head.setSpacing(4)
        self.conn_label = _ConnLabel("الاتصالات | connections")
        head.addWidget(self.conn_label, 1)
        self.hide_sys = QCheckBox("بدون النظام | hide system")
        self.hide_sys.setChecked(True)
        self.hide_sys.setToolTip("اخفِ information_schema و pg_catalog و mysql و sys | "
                                 "hide information_schema, pg_catalog, mysql and sys")
        head.addWidget(self.hide_sys, 0)
        sl.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("بحث في الشجرة | search the tree")
        self.search.setClearButtonEnabled(True)
        sl.addWidget(self.search)
        from .dbtree import DBTree
        self.tree = DBTree()
        self.tree.set_connector(self._fresh_backend)
        self.tree.open_table.connect(lambda c, t: self.open_table(c, t))
        self.tree.open_object.connect(self._open_object)
        self.tree.note.connect(lambda t: set_textT(self.status, t))
        self.tree.itemDoubleClicked.connect(lambda it, _c=0: self._connect_item(it))
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.search.textChanged.connect(self.tree.set_filter)
        self.hide_sys.toggled.connect(self.tree.set_hide_system)
        sl.addWidget(self.tree, 1)
        # 360: a fixed 3-column grid of Expanding buttons clipped their labels in a narrow
        # panel ("connect" drew as "onnect", "open .db" as "pen db"). The row wraps now and
        # every button keeps the width its own text needs.
        sl.addWidget(_ReflowRow((
            ("+ جديد | add", "أضف اتصالًا جديدًا | add a connection", self._add),
            ("✕", "امسح الاتصال المحدد | remove the selected connection", self._remove),
            ("اتصال | connect", "اتصل بقاعدة البيانات المحددة | connect to the selected database",
             self._connect_sel),
            ("open .db | فتح .db", "افتح ملف SQLite | open a .db file", self._open_db),
            ("جدول جديد | new table", "افتح مصمّم الجداول | open the table designer", self._designer),
        )))
        self.left_tabs.addTab(schema_w, T("مخطط | Schema"))
        hist_w = QWidget()
        hl = QVBoxLayout(hist_w)
        self.hist_list = QTreeWidget()
        self.hist_list.setHeaderLabels(["Query | الاستعلام"])
        self.hist_list.itemDoubleClicked.connect(self._hist_reuse)
        hl.addWidget(self.hist_list)
        self.left_tabs.addTab(hist_w, T("السجل | History"))
        saved_w = QWidget()
        svl = QVBoxLayout(saved_w)
        self.saved_list = QTreeWidget()
        self.saved_list.setHeaderLabels(["Name | الاسم", "Query | الاستعلام"])
        self.saved_list.itemDoubleClicked.connect(self._saved_reuse)
        svl.addWidget(self.saved_list)
        self.left_tabs.addTab(saved_w, T("محفوظة | Saved"))
        # A destructive statement in this window records what it removed (dbstudio.UNDO_LOG),
        # and this tab is the way back: every entry it holds, newest first, one press to undo.
        undo_w = QWidget()
        ul = QVBoxLayout(undo_w)
        self.undo_list = QTreeWidget()
        ul.addWidget(self.undo_list)
        urow = QHBoxLayout()
        self.undo_btn = QPushButton(T("undo | تراجع"))
        self.undo_btn.clicked.connect(self._undo_last)
        self.undo_list.itemDoubleClicked.connect(self._undo_details)
        self.undo_note = QLabel("")
        self.undo_note.setWordWrap(True)
        urow.addWidget(self.undo_btn)
        urow.addWidget(self.undo_note, 1)
        ul.addLayout(urow)
        self.left_tabs.addTab(undo_w, T("التراجع | Undo"))
        self.left_tabs.currentChanged.connect(lambda _i: self.refresh_undo())
        ll.addWidget(self.left_tabs, 1)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.tabs.removeTab)
        rl.addWidget(self.tabs, 1)
        # 11 Dec, row 252: with no query tab open the whole right pane was blank,
        # which reads as a panel that failed to draw rather than a panel waiting.
        self.empty_state = self._build_empty_state()
        rl.addWidget(self.empty_state, 1)
        self.tabs.currentChanged.connect(lambda *_: self._sync_empty_state())
        self._sync_empty_state()
        self.status = QLabel("انقر مرتين على اتصال | double-click a connection")
        self.status.setWordWrap(True)
        rl.addWidget(self.status)
        # 15 Dec, row 337: in a popped-out window the user can drag the panel down to
        # 430 px. Measured there: the tree keeps its 230 px minimum, the splitter gave the
        # right pane what was left, and the empty-state message collapsed into a 104 px
        # column with one letter per line (603 px tall). The right pane now has a floor of
        # its own, so the splitter cannot squeeze it below a readable column: the window's
        # own minimum grows instead (measured: 470 px wide -> the label is 240 px and the
        # message reads as a paragraph, not a column).
        right.setMinimumWidth(240)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        self.split = split
        # 3.92.7: the tree stopped at 420 px, which is narrower than a full
        # column line in the object tree, and the row that measured it also
        # blamed the query toolbar's minimum width - that part is gone since
        # the export button became one menu, so the cap was the only thing
        # left stopping a wide window from giving the tree its room.
        left.setMaximumWidth(560)
        left.setMinimumWidth(230)
        self._reload()
        self._reload_hist()
        self._reload_saved()

    def _build_empty_state(self):
        """What the right pane says when no query tab is open (row 252)."""
        # one pair per widget, each side holding its own two lines: a newline inside a
        # joined string splits it into three parts and both languages survive the pick
        # (measured on r139, which read Arabic and English in the same sentence)
        pair = ("لا يوجد تاب استعلام مفتوح\n"
                "افتح تاب من الشجرة: دوس مرتين على اتصال أو على جدول، أو افتح ملف .db"
                " | "
                "no query tab is open\n"
                "open one from the tree: double-click a connection or a table, or open a .db file")
        lab = QLabel(pair)
        lab.setAlignment(Qt.AlignCenter)
        lab.setWordWrap(True)
        lab.setObjectName("query_empty_state")
        lab.setStyleSheet("QLabel#query_empty_state { color: #6b6b6b; padding: 18px; }")
        if os.environ.get("QPANEL_MUTATION") == "old":
            lab.setText("")
        elif os.environ.get("QPANEL_MUTATION") == "joined":
            # the defect r139 showed, supplied by the test so no leaking literal sits in
            # the shipped source (row 253 sweeps for exactly this shape)
            lab.setText(os.environ.get("QPANEL_MUTATION_TEXT", ""))
        return lab

    def _sync_empty_state(self):
        """The empty state shows exactly while the tab strip is empty (row 252)."""
        lab = getattr(self, "empty_state", None)
        if lab is None:
            return
        empty = self.tabs.count() == 0 and bool(lab.text().strip())
        # the strip hides while it is empty so the message owns the whole pane and
        # centres in it, instead of sitting as a footer under a blank area
        self.tabs.setVisible(not empty)
        lab.setVisible(empty)

    def widen_tree(self, width=380):
        """In a wide window the object tree gets room for a full column line."""
        try:
            total = self.split.width() or 900
            self.split.setSizes([max(240, width), max(240, total - width)])
        except Exception:
            pass

    # ---------- connections ----------
    def reload(self):
        """The tool-strip reload: re-read the saved connections and refresh every
        connection node that is open, without dropping live connections."""
        try:
            self._reload()
        except Exception:
            pass
        for name in list(self._backends.keys()):
            it = self.tree.connection_item(name)
            if it is not None:
                self._populate_schema(it, name)
        self.status.setText(T("تم إعادة التحميل ✓ | reloaded"))

    def _reload(self):
        self.tree.set_connections(load_conns())
        try:
            self.conns_changed()
        except Exception:
            pass

    def _fresh_backend(self, name):
        """A short-lived connection for one tree load: the worker thread never
        shares a driver connection with a running query."""
        cfg = None
        for c in load_conns():
            if c.get("name") == name:
                cfg = c
                break
        if cfg is None:
            return None
        b = DBBackend(cfg, self._passwords.get(name, ""))
        return b.connect()

    def _open_object(self, conn, kind, name, table=""):
        """A leaf in the tree was opened: show that object, not just its list."""
        if kind == "trigger":
            self.edit_trigger(conn, name, table or None)
        elif kind in ("routine", "function"):
            self.open_routines(conn)
        elif kind in ("view", "matview"):
            self.open_views(conn)
        elif kind == "role":
            self.open_users(conn)
        elif kind == "extension":
            # what this extension actually put in the database, from pg_depend
            sql = ("SELECT d.classid::regclass::text AS object_kind, d.objid::regclass::text AS object\n"
                   "FROM pg_depend d\n"
                   "WHERE d.refclassid = 'pg_extension'::regclass\n"
                   "  AND d.refobjid = (SELECT oid FROM pg_extension WHERE extname = '%s')\n"
                   "  AND d.deptype = 'e'\n"
                   "ORDER BY 1, 2" % str(name).replace("'", "''"))
            self.open_query(conn, sql)
        elif kind == "event":
            self.open_events(conn)
        elif kind == "sequence":
            self.open_seqtypes(conn)
        elif kind == "type":
            self.open_seqtypes(conn)

    def _add(self):
        d = QDialog(self)
        d.setWindowTitle(T("اتصال جديد | new connection"))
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
        ssh_host = QLineEdit()
        ssh_user = QLineEdit()
        ssh_port = QLineEdit("22")
        ssh_key = QLineEdit()
        kpick = QPushButton("…")
        kpick.clicked.connect(lambda: ssh_key.setText(
            QFileDialog.getOpenFileName(d, "SSH private key", os.path.expanduser("~/.ssh"))[0] or ssh_key.text()))
        krow = QHBoxLayout()
        krow.addWidget(ssh_key, 1)
        krow.addWidget(kpick)
        kw = QWidget()
        kw.setLayout(krow)
        f.addRow("SSH tunnel host (optional) | مضيف نفق SSH (اختياري)", ssh_host)
        f.addRow("SSH user", ssh_user)
        f.addRow("SSH port", ssh_port)
        f.addRow("SSH key (key file) | مفتاح SSH (ملف المفتاح)", kw)
        ssl_on = QCheckBox("SSL/TLS | تشفير SSL/TLS")
        ssl_ca = QLineEdit()
        apick = QPushButton("…")
        apick.clicked.connect(lambda: ssl_ca.setText(
            QFileDialog.getOpenFileName(d, T("CA certificate | شهادة CA"))[0] or ssl_ca.text()))
        arow = QHBoxLayout()
        arow.addWidget(ssl_ca, 1)
        arow.addWidget(apick)
        aw = QWidget()
        aw.setLayout(arow)
        ssl_note = QLabel("بدون CA: الاتصال مشفّر لكن الشهادة لا يتم التحقق منها | without a CA the link is encrypted but the certificate is NOT verified")
        ssl_note.setWordWrap(True)
        f.addRow(ssl_on)
        f.addRow("CA file (optional) | ملف CA (اختياري)", aw)
        f.addRow(ssl_note)
        res = QLabel("")
        res.setWordWrap(True)
        f.addRow(res)

        def cfg():
            return {"name": name.text() or (path.text() or host.text()),
                    "type": typ.currentText(), "host": host.text(),
                    "port": port.text(), "user": user.text(),
                    "db": db.text(), "path": path.text(),
                    "ssh_host": ssh_host.text().strip(), "ssh_user": ssh_user.text().strip(),
                    "ssh_port": ssh_port.text().strip() or "22", "ssh_key": ssh_key.text().strip(),
                    "ssl": "1" if ssl_on.isChecked() else "", "ssl_ca": ssl_ca.text().strip()}

        def test():
            miss = driver_missing(typ.currentText())
            if miss:
                res.setText(T("الدرايفر ناقص | driver missing: ") + miss)
                return
            pwrd = ""
            if typ.currentText() != "SQLite":
                pwrd, ok = QInputDialog.getText(d, "password | كلمة المرور",
                                                "password (never saved): | كلمة المرور (لا تُحفظ):",
                                                QLineEdit.Password)
                if not ok:
                    return
            try:
                b = DBBackend(cfg(), pwrd).connect()
                b.close()
                res.setText(T("✓ الاتصال يعمل | connection works"))
            except Exception as e:
                res.setText("✗ %s" % e)

        tb = QPushButton("اختبار | test")
        tb.clicked.connect(test)
        f.addRow(tb)
        csb = QPushButton("Connection string | سلسلة الاتصال")
        csb.clicked.connect(lambda: self.show_connection_strings(cfg()))
        f.addRow(csb)

        def on_type(tn):
            dp = DEFAULT_PORTS.get(tn)
            port.setPlaceholderText(str(dp) if dp else "")
            res.setText(T("SQL Server: يُستخدم SQL login فقط (مصادقة Windows غير مدعومة) | SQL login only, Windows auth unsupported")
                        if tn == "SQL Server" else "")
        typ.currentTextChanged.connect(on_type)
        on_type(typ.currentText())
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec_():
            rows = load_conns()
            new = cfg()
            rows = [r for r in rows if r.get("name") != new.get("name")] + [new]
            try:
                save_conns(rows)
            except Exception as ex:
                confirm.notice(self, "Save failed | فشل الحفظ", "%s" % ex)
                return
            self._reload()
            # select the new connection so Connect works right away
            for i in range(self.tree.topLevelItemCount()):
                it = self.tree.topLevelItem(i)
                if (it.data(0, Qt.UserRole) or {}).get("name") == new.get("name"):
                    self.tree.setCurrentItem(it)
            try:
                self.conns_changed()
            except Exception:
                pass

    def conns_changed(self):
        pass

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
        data = item.data(0, Qt.UserRole) or {}
        if item.parent() or data.get("kind") != "connection":
            self.tree.activate(item)
            return
        self._connect_root(item)

    def _connect_root(self, item):
        data = item.data(0, Qt.UserRole) or {}
        cfg = data.get("cfg")
        if cfg is None:
            cfg = data
        if not isinstance(cfg, dict):
            return
        name = cfg.get("name", "?")
        miss = driver_missing(cfg.get("type", "SQLite"))
        if miss:
            self.status.setText(T("الدرايفر ناقص | driver missing: ") + miss)
            return
        if name in self._backends:
            self._populate_schema(item, name)
            return
        pwrd = ""
        if cfg.get("type") != "SQLite":
            pwrd, ok = QInputDialog.getText(self, "password | كلمة المرور",
                                            name + " password (never saved): | كلمة المرور (لا تُحفظ):",
                                            QLineEdit.Password)
            if not ok:
                return
        from .busy import busy
        try:
            with busy(self, "الاتصال بـ %s | connecting to %s" % (name, name)):
                b = DBBackend(cfg, pwrd).connect()
        except Exception as e:
            self.status.setText(T("فشل الاتصال | connect failed: %s" % e))
            return
        self._passwords[name] = pwrd  # memory only
        self._backends[name] = b
        self._populate_schema(item, name)
        self.open_query(name)
        self.status.setText(T("connected: | متصل ✓") + " " + name)

    def _note_item(self, text, kind="note"):
        it = QTreeWidgetItem([text])
        it.setData(0, Qt.UserRole, {"leaf": True, kind: True})
        return it

    def _populate_schema(self, conn_item, name):
        """Open (or re-open) one connection node in the object tree."""
        it = conn_item if conn_item is not None else self.tree.connection_item(name)
        if it is not None:
            it.setExpanded(True)
            self.tree.refresh_node(it)
        self.status.setText(T("connected: | متصل ✓") + " " + name)

    def _use_database(self, conn_item, name, database):
        b = self._backends[name]
        try:
            b.execute("USE `%s`" % database.replace("`", "``"))
            b._current_db = database
            b._pick_db = False
        except Exception as e:
            set_textT(self.status, "USE failed: %s | فشل USE: %s" % (e, e))
            return
        self._populate_schema(conn_item, name)

    def _expand_item(self, item):
        data = item.data(0, Qt.UserRole)
        if isinstance(data, dict) and data.get("node_group"):
            self.tree.refresh_node(item)
            return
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
        self._build_tree_menu(item).exec_(self.tree.viewport().mapToGlobal(pos))

    def _build_tree_menu(self, item):
        """Build the tree's context menu and hand it back without showing it.

        Split out of _tree_menu so a rig can drive the real actions the menu
        carries (build the menu, find the action, action.trigger()) instead of
        hanging forever on QMenu.exec_ waiting for a click nobody makes (row 162).
        """
        menu = QMenu(self)
        data = item.data(0, Qt.UserRole) if item else None
        if isinstance(data, dict) and data.get("kind") == "table":
            menu.addAction(T("فتح البيانات | open data"),
                           lambda: self.open_table(data["conn"], data["table"]))
            k = self._backends[data["conn"]].kind if data["conn"] in self._backends else "SQLite"
            menu.addAction("SELECT top 100",
                           lambda: self.run_snippet(data["conn"], select_sql(k, data["table"], 100)))
            menu.addAction(T("عدد الصفوف | count rows"),
                           lambda: self.run_snippet(data["conn"],
                               "SELECT COUNT(*) FROM %s;" % qtable(k, data["table"])))
            menu.addAction(T("Triggers | المشغّلات"),
                           lambda: self.show_triggers(data["conn"], data["table"]))
            menu.addAction(T("Trigger جديد | new trigger (template)"),
                           lambda: self.open_query(data["conn"], trigger_template(k, data["table"])))
            menu.addAction(T("إضافة عمود | add column"),
                           lambda: self._alter_add_column(data["conn"], data["table"]))
            if k in SQL_KINDS:
                menu.addAction(T("تصميم / تعديل الجدول | design / edit table"),
                               lambda: self.design_table(data["conn"], data["table"]))
                menu.addAction(T("تفريغ الجدول | truncate table"),
                               lambda: self.migrate_table(data["conn"], data["table"], "truncate"))
                menu.addAction(T("حذف الجدول | drop table"),
                               lambda: self.migrate_table(data["conn"], data["table"], "drop"))
                menu.addAction(T("استيراد ملف إلى هذا الجدول | import file into this table"),
                               lambda: self.import_file(data["conn"], data["table"]))
                menu.addAction(T("نقل إلى اتصال آخر | transfer to another connection"),
                               lambda: self.transfer_table_dialog(data["conn"], data["table"]))
        if isinstance(data, dict) and data.get("kind") in ("table", "index", "view", "routine",
                                                           "function", "event", "trigger"):
            ctx = self._node_ctx(item)
            if data.get("kind") == "table":
                menu.addAction(T("عرض التعريف (DDL) | show definition (DDL)"),
                               lambda: self.show_definition(data.get("conn"), "table",
                                                            data.get("table"), ctx))
                menu.addAction(T("تحليل الجدول (إحصاءات) | analyze table (statistics)"),
                               lambda: self.run_maintenance(data.get("conn"), data.get("table"), "analyze"))
                menu.addAction(T("تحسين الجدول | optimize / vacuum table"),
                               lambda: self.run_maintenance(data.get("conn"), data.get("table"), "optimize"))
                menu.addAction(T("التبعيات | dependencies"),
                               lambda: self.show_dependencies(data.get("conn"), data.get("table"),
                                                              ctx.get("schema") or ""))
            elif data.get("kind") == "index":
                menu.addAction(T("عرض تعريف الفهرس | show index DDL"),
                               lambda: self.show_definition(data.get("conn"), "index",
                                                            data.get("name"), ctx))
            else:
                menu.addAction(T("عرض التعريف (DDL) | show definition (DDL)"),
                               lambda: self.show_definition(data.get("conn"), data.get("kind"),
                                                            data.get("name"), ctx))
        if isinstance(data, dict) and data.get("trigger"):
            menu.addAction(T("عرض التعريف | show definition"),
                           lambda: self.open_query(data["conn"], data.get("sql") or "-- (empty)"))
            # 3.89.0: edit the trigger in place on the server
            menu.addAction(T("تعديل Trigger | edit trigger"),
                           lambda: self.edit_trigger(data["conn"], data["trigger"], data.get("table")))
            menu.addAction(T("حذف Trigger | drop trigger"),
                           lambda: self.open_query(data["conn"], self._backends[data["conn"]].drop_trigger_sql(data["trigger"], data.get("table"))))
        if item is not None and not item.parent():
            cfg = data if isinstance(data, dict) else {}
            if cfg.get("type") in SQL_KINDS:
                menu.addAction(T("جدول جديد عبر المصمّم | new table (designer)"),
                               lambda: self.new_table_designer(cfg.get("name")))
                menu.addAction(T("استيراد ملف (CSV / JSON) كجدول جديد | import file (CSV / JSON) as a new table"),
                               lambda: self.import_file(cfg.get("name"), None))
            if cfg.get("name") in self._backends:
                menu.addAction(T("تحديث | refresh"),
                               lambda: self._populate_schema(item, cfg.get("name")))
            menu.addAction(T("Connection string | سلسلة الاتصال"),
                           lambda: self.show_connection_strings(cfg))
            menu.addAction(T("كل Triggers | all triggers"),
                           lambda: self.show_triggers(cfg.get("name"), None))
            # 3.88.0: server admin (sessions, users, backup/restore, routines)
            if cfg.get("name") in self._backends:
                menu.addAction(T("الجلسات | sessions"),
                               lambda: self.open_sessions(cfg.get("name")))
                menu.addAction(T("حالة الخادم | server status"),
                               lambda: self.show_server_status(cfg.get("name")))
                menu.addAction(T("استعلامات بطيئة | slow queries"),
                               lambda: self.show_slow_queries(cfg.get("name")))
                menu.addAction(T("مقارنة قاعدتي بيانات | compare databases"),
                               lambda: self.open_compare())
                menu.addAction(T("المستخدمون والأدوار | users & roles"),
                               lambda: self.open_users(cfg.get("name")))
                menu.addAction(T("نسخ احتياطي | backup"),
                               lambda: self.open_backup(cfg.get("name")))
                menu.addAction(T("استعادة | restore"),
                               lambda: self.open_restore(cfg.get("name")))
                if cfg.get("type") in ("MySQL", "PostgreSQL", "SQL Server"):
                    menu.addAction(T("الإجراءات والدوال | routines"),
                                   lambda: self.open_routines(cfg.get("name")))
                # 3.89.0: the remaining object types
                if cfg.get("type") in SQL_KINDS:
                    menu.addAction(T("Views | العروض"),
                                   lambda: self.open_views(cfg.get("name")))
                if cfg.get("type") == "MySQL":
                    menu.addAction(T("الأحداث المجدولة | events"),
                                   lambda: self.open_events(cfg.get("name")))
                if cfg.get("type") == "PostgreSQL":
                    menu.addAction(T("Sequences والأنواع | sequences & types"),
                                   lambda: self.open_seqtypes(cfg.get("name")))
        return menu

    # ---------- import / transfer (3.86.0) ----------
    def import_file(self, conn_name, table=None):
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b or not b.is_sql:
            self.status.setText(T("اتصل بقاعدة SQL أولًا | connect to a SQL connection first"))
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import | استيراد", "",
                                              "Data (*.csv *.tsv *.json);;All (*)")
        if not path:
            return
        try:
            cols, rows = dbstudio.read_source(path)
        except Exception as e:
            confirm.notice(self, "Import | استيراد", "%s" % e)
            return
        types = dbstudio.infer_types(cols, rows)
        create = table is None
        default = table or re.sub(r"\W+", "_", os.path.splitext(os.path.basename(path))[0]) or "imported"
        name, ok = QInputDialog.getText(
            self, "Import | استيراد",
            "الصفوف: %d، الأعمدة: %d (%s)\nاسم الجدول %s | table name%s:" % (
                len(rows), len(cols), ", ".join("%s %s" % (c, types[c]) for c in cols[:8]),
                "الجديد" if create else "الموجود",
                " (new)" if create else " (existing: rows are appended)"),
            QLineEdit.Normal, default)
        if not ok or not name.strip():
            return
        try:
            n = dbstudio.import_rows(b, name.strip(), cols, rows, create=create, types=types)
        except Exception as e:
            confirm.notice(self, "Import failed | فشل الاستيراد",
                                "%s\n(rolled back, nothing changed) | (تم التراجع عن الكل ولم يتغير شيء)" % e)
            return
        try:
            ci = self._conn_item(conn_name)
            if ci is not None:
                ci.takeChildren()
                self._populate_schema(ci, conn_name)
        except Exception:
            pass
        # after the refresh: _populate_schema writes its own "N tables" line,
        # which used to wipe the import confirmation before the user saw it
        self.status.setText(T("✓ imported %d rows into %s | ✓ تم الاستيراد إلى %s (الصفوف: %d)" % (n, name, name, n)))

    def transfer_table_dialog(self, conn_name, table):
        from . import dbstudio
        src = self._backends.get(conn_name)
        others = [n for n, bk in self._backends.items() if n != conn_name and bk.is_sql]
        if not src or not others:
            confirm.notice(self, "Transfer | نقل",
                                    "اتصل بقاعدة SQL ثانية أولًا | connect to a second SQL connection first")
            return
        dst_name, ok = QInputDialog.getItem(self, "Transfer | نقل", "إلى اتصال | to connection:",
                                            others, 0, False)
        if not ok:
            return
        new_name, ok = QInputDialog.getText(self, "Transfer | نقل",
                                            "اسم الجدول في الهدف | target table name:",
                                            QLineEdit.Normal, table)
        if not ok or not new_name.strip():
            return
        try:
            n = dbstudio.transfer_table(src, self._backends[dst_name], table, dst_table=new_name.strip())
        except Exception as e:
            confirm.notice(self, "Transfer failed | فشل النقل",
                                "%s\n(rolled back) | (تم التراجع عن الكل)" % e)
            return
        self.status.setText(T("✓ transferred %d rows to %s.%s | ✓ تم النقل إلى %s.%s (الصفوف: %d)" % (n, dst_name, new_name, dst_name, new_name, n)))

    # ---------- server admin (3.88.0) ----------
    def _admin_dlg(self, conn_name, cls):
        from . import dbadminui
        b = self._backends.get(conn_name)
        if not b:
            self.status.setText(T("اتصل أولًا | connect first"))
            return
        cls = getattr(dbadminui, cls)
        try:
            d = cls(b, self)
        except Exception as e:
            confirm.notice(self, "Admin | إدارة", "%s" % e)
            return
        try:
            dbadminui.add_export_buttons(d)   # row 183: every admin grid gets its own export
        except Exception:
            pass
        d.exec_()

    def open_sessions(self, conn_name):
        self._admin_dlg(conn_name, "SessionsDialog")

    def open_users(self, conn_name):
        self._admin_dlg(conn_name, "UsersDialog")

    def open_backup(self, conn_name):
        self._admin_dlg(conn_name, "BackupDialog")

    def open_restore(self, conn_name):
        self._admin_dlg(conn_name, "RestoreDialog")

    def open_routines(self, conn_name):
        self._admin_dlg(conn_name, "RoutinesDialog")

    def open_views(self, conn_name):
        self._admin_dlg(conn_name, "ViewsDialog")

    def open_events(self, conn_name):
        self._admin_dlg(conn_name, "EventsDialog")

    def open_seqtypes(self, conn_name):
        self._admin_dlg(conn_name, "SequencesTypesDialog")

    def edit_trigger(self, conn_name, trigger, table=None):
        from . import dbstudio, dbadminui
        b = self._backends.get(conn_name)
        if not b:
            self.status.setText(T("اتصل أولًا | connect first"))
            return
        try:
            definition = dbstudio.trigger_full_definition(b, trigger, table)
        except Exception as e:
            confirm.notice(self, "Trigger | المشغّل", "%s" % e)
            return
        d = dbadminui.SqlObjectEditDialog(
            b, "trigger %s | %s" % (trigger, b.kind), trigger, definition,
            lambda sql, old_sql=None: dbstudio.trigger_apply(b, trigger, sql, old_sql=old_sql, table=table),
            lambda: b.execute(b.drop_trigger_sql(trigger, table)), self)
        d.exec_()

    # ---------- table designer (3.87.0) ----------
    def new_table_designer(self, conn_name):
        b = self._backends.get(conn_name)
        if not b or not b.is_sql:
            self.status.setText(T("اتصل بقاعدة SQL أولًا | connect to a SQL connection first"))
            return
        from .dbtabledesign import NewTableDialog
        d = NewTableDialog(b, self)
        if d.exec_() and d.created:
            self.status.setText(T("✓ تم إنشاء الجدول %s | created %s" % (d.created[0], d.created[0])))
            try:
                ci = self._conn_item(conn_name)
                if ci is not None:
                    ci.takeChildren()
                    self._populate_schema(ci, conn_name)
            except Exception:
                pass

    def design_table(self, conn_name, table):
        b = self._backends.get(conn_name)
        if not b:
            return
        from .dbtabledesign import EditTableDialog
        d = EditTableDialog(b, table, self)
        d.exec_()
        self._refresh_after_migration(conn_name, table, getattr(d, "dropped", False),
                                      getattr(d, "table", table))

    def _refresh_after_migration(self, conn_name, table, dropped, new_name=None):
        """Re-read the schema after a migration so the tree shows what is
        really on the server, and say so in the status line."""
        try:
            ci = self._conn_item(conn_name)
            if ci is not None:
                ci.takeChildren()
                self._populate_schema(ci, conn_name)
        except Exception:
            pass
        if dropped:
            self.status.setText(T("✓ تم مسح الجدول %s | dropped %s" % (table, table)))
        elif new_name and new_name != table:
            self.status.setText(T("✓ الجدول أصبح %s | table is now %s" % (new_name, new_name)))
        else:
            self.status.setText(T("✓ تم تحديث مخطط %s | schema of %s refreshed" % (table, table)))

    def migrate_table(self, conn_name, table, op):
        """truncate / drop straight from the tree, previewed before it runs."""
        b = self._backends.get(conn_name)
        if not b:
            return
        from . import dbmigrate
        try:
            if op == "truncate":
                st = dbmigrate.sql_truncate(b.kind, table)
                title = "تفريغ %s | truncate %s" % (table, table)
            else:
                st = dbmigrate.sql_drop_table(b.kind, table)
                title = "مسح %s | drop %s" % (table, table)
        except Exception as e:
            self.status.setText("✗ %s" % e)
            return
        if dbmigrate.preview_migration(b, st, self, title=title):
            self._refresh_after_migration(conn_name, table, op == "drop")

    def _node_ctx(self, item):
        """conn / schema / table for a tree node, walking up to its group."""
        d = item.data(0, Qt.UserRole) or {} if item is not None else {}
        out = {"conn": d.get("conn"), "schema": d.get("schema") or "", "table": d.get("table") or ""}
        p = item.parent() if item is not None else None
        while p is not None and (not out["table"] or not out["schema"]):
            pd = p.data(0, Qt.UserRole) or {}
            out["table"] = out["table"] or (pd.get("table") or "")
            out["schema"] = out["schema"] or (pd.get("schema") or "")
            p = p.parent()
        return out

    def show_definition(self, conn_name, kind, name, ctx=None):
        """The object's own DDL, straight from the server catalog, in a read-only
        dialog with a copy button (3.92.2)."""
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b or not name:
            return
        ctx = ctx or {}
        try:
            sql = dbstudio.object_ddl(b, kind, name, table=ctx.get("table") or None,
                                      schema=ctx.get("schema") or "")
        except Exception as e:
            confirm.notice(self, T("التعريف | definition"), "%s" % e)
            return
        dlg = _SqlTextDialog(_pair_suffix("التعريف | definition", " - " + str(name)), sql, self)
        dlg.exec_()

    def show_server_status(self, conn_name):
        """What the connected server says about itself right now (3.92.2)."""
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b:
            return
        try:
            rows = dbstudio.server_status(b)
        except Exception as e:
            confirm.notice(self, T("حالة الخادم | server status"), "%s" % e)
            return
        dlg = _TableDialog(_pair_suffix("حالة الخادم | server status", " - " + str(conn_name)),
                           [T("الخاصية | property"), T("القيمة | value")], rows,
                           T("قُرئت من الخادم الآن | read from the server just now"), self)
        dlg.exec_()

    def open_compare(self):
        """Compare two databases that are both connected right now."""
        if len(self._backends) < 2:
            confirm.notice(self, T("مقارنة قاعدتي بيانات | compare databases"),
                                    T("اتصل بقاعدتين أولًا، ثم افتح المقارنة | "
                                      "connect two databases first, then open the compare"))
            return
        _CompareDialog(self._backends, self).exec_()

    def show_slow_queries(self, conn_name):
        """The heaviest statements the server knows about, or the live list (3.92.2)."""
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b:
            return
        try:
            cols, rows, note = dbstudio.slow_queries(b)
        except Exception as e:
            confirm.notice(self, T("استعلامات بطيئة | slow queries"), "%s" % e)
            return
        dlg = _TableDialog(_pair_suffix("استعلامات بطيئة | slow queries", " - " + str(conn_name)),
                           cols, rows, note, self)
        dlg.exec_()

    def run_maintenance(self, conn_name, table, op):
        """ANALYZE / OPTIMIZE / VACUUM one table, and show the server's answer."""
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b:
            return
        try:
            sql, cols, rows, msg = dbstudio.run_maintenance(b, table, op)
        except Exception as e:
            confirm.notice(self, T("صيانة الجدول | table maintenance"), "%s" % e)
            return
        # decision 10 Dec 21:20: maintenance runs and there is no undo for it anywhere,
        # so the screen says it in the same line instead of letting the user find out
        set_textT(self.status, T("تم ✓ | done: ") + sql
                  + " " + T("— لا رجوع لهذا الأمر | — this command cannot be undone"))
        dlg = _TableDialog(_pair_suffix("صيانة الجدول | table maintenance", " - " + str(table)),
                           cols or ["result"], rows or [(msg or sql,)], sql, self)
        dlg.exec_()

    def show_dependencies(self, conn_name, table, schema=""):
        """Foreign keys in and out, plus views, triggers and routines that name
        this table (3.92.2)."""
        from . import dbstudio
        b = self._backends.get(conn_name)
        if not b or not table:
            return
        try:
            rows = dbstudio.dependencies(b, table, schema)
        except Exception as e:
            confirm.notice(self, T("التبعيات | dependencies"), "%s" % e)
            return
        label = {"out": T("يشير إلى | points to"), "in": T("يشير إليه | pointed at by"),
                 "view": T("عرض | view"), "trigger": T("المشغّل | trigger"),
                 "routine": T("إجراء أو دالة | routine")}
        dlg = QDialog(self)
        dlg.setWindowTitle(T("تبعيات | dependencies") + " - " + str(table))
        dlg.resize(760, 460)
        lay = QVBoxLayout(dlg)
        head = QLabel(T("ما يعتمد على %s وما يعتمد عليه | what %s depends on and what depends on it"
                        % (table, table)))
        lay.addWidget(head)
        t = QTableWidget(len(rows), 3)
        t.setHorizontalHeaderLabels([T("النوع | kind"), T("الاسم | name"), T("التفصيل | detail")])
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        for i, (rel, name, detail) in enumerate(rows):
            t.setItem(i, 0, QTableWidgetItem(label.get(rel, rel)))
            t.setItem(i, 1, QTableWidgetItem(str(name)))
            t.setItem(i, 2, QTableWidgetItem(str(detail)))
        t.resizeColumnsToContents()
        t.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        t.horizontalHeader().setStretchLastSection(True)
        if t.columnWidth(0) < 150:
            t.setColumnWidth(0, 150)
        lay.addWidget(t, 1)
        if not rows:
            lay.addWidget(QLabel(T("لا شيء يعتمد على هذا الجدول ولا هو يعتمد على شيء | "
                                   "nothing depends on this table and it depends on nothing")))
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        bb.accepted.connect(dlg.accept)
        lay.addWidget(bb)
        dlg.exec_()

    def show_triggers(self, conn_name, table):
        b = self._backends.get(conn_name)
        if not b or not b.is_sql:
            self.status.setText(T("Triggers متاحة لـ SQL فقط | triggers are SQL-only"))
            return
        tab = self.open_query(conn_name, "-- triggers%s\n-- right-click a trigger in the tree to view / drop it" % (" on " + table if table else ""))
        try:
            rows = b.list_triggers(table)
            tab.show_result(["trigger", "table", "detail"], rows,
                            "%d trigger(s)" % len(rows) if rows else "لا توجد Triggers | no triggers")
            ci = self._conn_item(conn_name)
            if ci is not None:
                for r in rows:
                    nm = r[0]
                    ti = QTreeWidgetItem(["▸ " + nm])
                    try:
                        sqltxt = b.trigger_definition(nm, r[1])
                    except Exception as e:
                        sqltxt = "-- %s" % e
                    ti.setData(0, Qt.UserRole, {"conn": conn_name, "trigger": nm, "table": r[1], "sql": sqltxt})
                    ci.addChild(ti)
        except Exception as e:
            tab.show_result([], [], "خطأ | error: %s" % e)

    def _conn_item(self, name):
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            d = it.data(0, Qt.UserRole)
            if isinstance(d, dict) and d.get("name") == name:
                return it
        return None

    def show_connection_strings(self, cfg):
        d = QDialog(self)
        d.setWindowTitle(T("Connection strings | سلاسل الاتصال"))
        lay = QVBoxLayout(d)
        lay.addWidget(QLabel("كلمة المرور لا تُخزَّن. استبدل <password> | password is never stored: replace <password>"))
        for label, text in connection_strings(cfg):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            le = QLineEdit(text)
            le.setReadOnly(True)
            le.setMinimumWidth(520)
            row.addWidget(le, 1)
            cp = QPushButton("نسخ | copy")
            cp.clicked.connect(lambda _c=False, t=text: __import__("PyQt5.QtWidgets", fromlist=["QApplication"]).QApplication.clipboard().setText(t))
            row.addWidget(cp)
            lay.addLayout(row)
        d.exec_()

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
        _localise(tab)
        self.tabs.addTab(tab, conn_name + " #" + str(self.tabs.count() + 1))
        self.tabs.setCurrentWidget(tab)
        return tab

    def open_table(self, conn_name, table):
        b = self._backends.get(conn_name)
        if not b:
            return
        if not b.is_sql:
            snip = {"MongoDB": json.dumps({"$collection": table}), "Redis": "GET " + table,
                    "Memcached": "get " + table,
                    "RabbitMQ": "queues/" + (table.split("[")[1].rstrip("]").replace("/", "%2F") if "[" in table else "%2F") + "/" + table.split("  [")[0]}.get(b.kind, "")
            self.run_snippet(conn_name, snip)
            return
        tab = DataTab(self, b, table)
        tab.conn_name = conn_name
        _localise(tab)
        self.tabs.addTab(tab, table)
        self.tabs.setCurrentWidget(tab)
        return tab

    def run_snippet(self, conn_name, sql):
        tab = self.open_query(conn_name, sql)
        self.run_query(tab)

    def run_query(self, tab):
        b = self._backends.get(tab._conn)
        if not b:
            # row 368: this used to return in silence. A tab that says nothing and sends
            # nothing is indistinguishable from a tab that ran and failed, and the user is
            # left reading the previous message as if it were the answer.
            set_textT(self.status, T("الاتصال غير متاح لهذا التبويب | no connection for this tab"))
            return
        if tab._bg is not None:
            set_textT(self.status, "استعلام آخر يعمل في هذا التبويب | another statement is still running in this tab")
            return
        q = tab.query_text()
        if not q:
            set_textT(self.status, T("لا يوجد استعلام في المحرر | no statement in the editor"))
            return
        if not b.is_sql:
            stmts = None
        else:
            stmts = _split_sql(q) if b.kind == "SQLite" else (split_go(q) if b.kind == "SQL Server" else [q])
        vals = None
        names = find_params(q) if b.is_sql else []
        if names:
            known = dict(getattr(tab, "_param_values", {}) or {})
            if [n for n in names if n not in known]:
                dlg = _ParamsDialog(names, known, self)
                if not dlg.exec_():
                    return
                known = dlg.values
            tab._param_values = known
            vals = known
            stmts = [bind_params(st, vals, b.kind) for st in stmts]
            tab.count.setText(T("Parameters: | المعاملات: ") + ", ".join(":%s" % n for n in names))
        _one_txn = True if getattr(tab, "one_txn", None) is None else tab.one_txn.isChecked()
        b._cancelled = False
        tab._run_state = {"cancelled": False}      # per run, not per connection (row 368)
        # row 368: a cancelled statement leaves a psycopg2 connection in an aborted transaction,
        # and the next statement is refused before it is ever sent - the server never sees it and
        # the tab reported the cancel note as if it were the answer. Clearing the transaction
        # before the next run is what makes the statement reach the server again.
        try:
            b._db.rollback()
        except Exception:
            pass

        def work():
            if stmts is None:
                cols, rows, msg = b.execute(q)
                return ([(T("نتيجة | result"), cols, rows)], None, msg)
            sets, failed = run_statements(b, stmts, one_transaction=_one_txn)
            return (sets, failed, "")

        self.record_history(q)
        self._start_bg(tab, b, work)

    def explain_query(self, tab):
        b = self._backends.get(tab._conn)
        if not b:
            return
        if tab._bg is not None:
            set_textT(self.status, "استعلام آخر يعمل في هذا التبويب | another statement is still running in this tab")
            return
        q = tab.query_text()
        if not q:
            return
        b._cancelled = False

        def work():
            cols, rows, msg = b.explain(q)
            return ([(T("خطة | plan"), cols, rows)], None, msg)

        self._start_bg(tab, b, work)

    @staticmethod
    def mariadb_plan(doc):
        """MariaDB/MySQL EXPLAIN FORMAT=JSON -> the same node shape the plan dialog draws.

        MariaDB nests the steps differently from PostgreSQL: a query_block holds a table, a
        nested_loop list, or a wrapper (ordering_operation, grouping_operation, filesort,
        duplicates_removal) that holds the next thing down. This walks that and hands back one
        root node, so the dialog needs no second renderer (row 138).
        """
        WRAP = ("ordering_operation", "grouping_operation", "filesort",
                "duplicates_removal", "union_result", "materialized")

        def table_node(t):
            node = {"Node Type": t.get("access_type") or "table",
                    "Relation Name": t.get("table_name") or "",
                    "Plan Rows": t.get("rows", ""),
                    "Total Cost": t.get("cost", ""),
                    "Plans": []}
            if t.get("key"):
                node["Index Name"] = t.get("key")
            # ANALYZE FORMAT=JSON adds the measured side; the dialog already has a column for
            # it. A table node reports r_table_time_ms and r_other_time_ms rather than one
            # total, so the two are added; the query_block carries its own r_total_time_ms.
            if t.get("r_total_time_ms") is not None:
                node["Actual Total Time"] = t.get("r_total_time_ms")
            elif t.get("r_table_time_ms") is not None or t.get("r_other_time_ms") is not None:
                node["Actual Total Time"] = (float(t.get("r_table_time_ms") or 0)
                                             + float(t.get("r_other_time_ms") or 0))
            if t.get("r_rows") is not None:
                node["Actual Rows"] = t.get("r_rows")
            return node

        def walk(obj, out):
            """Walk whatever MariaDB nested here.

            It is not one shape: a table, a nested_loop list, and wrappers whose names change
            with the plan (ordering_operation, grouping_operation, block-nl-join, ...). Rather
            than list the wrappers - the first version did, and lost the second table of a
            block-nl-join join - any dict below a step becomes a node, and a node with nothing
            under it is dropped so the tree has no empty branches.
            """
            if not isinstance(obj, dict):
                return
            if "table" in obj:
                out["Plans"].append(table_node(obj["table"]))
            for k, v in obj.items():
                if k == "table":
                    continue
                if isinstance(v, dict):
                    child = {"Node Type": k, "Plans": []}
                    walk(v, child)
                    if child["Plans"]:
                        out["Plans"].append(child)
                elif isinstance(v, list) and k == "nested_loop":
                    for step in v:
                        walk(step, out)

        root = {"Node Type": "query_block", "Plans": []}
        qb = doc.get("query_block") if isinstance(doc, dict) else None
        if isinstance(qb, dict):
            if qb.get("cost") is not None:
                root["Total Cost"] = qb.get("cost")
            if qb.get("r_total_time_ms") is not None:
                root["Actual Total Time"] = qb.get("r_total_time_ms")
            walk(qb, root)
        return root

    def plan_tree(self, tab):
        """A drawn plan: EXPLAIN (FORMAT JSON) as a tree, one node per plan step."""
        import threading
        from PyQt5.QtCore import QTimer
        b = self._backends.get(tab._conn)
        if not b:
            return
        q = tab.query_text()
        if not q:
            return
        mariadb = str(b.kind) in ("MySQL", "MariaDB")
        if b.kind != "PostgreSQL" and not mariadb:
            set_textT(self.status, T("شجرة الخطة على PostgreSQL و MariaDB/MySQL | "
                                     "the plan tree is PostgreSQL and MariaDB/MySQL"))
            return
        holder = {}

        def work():
            try:
                with b._lock:
                    engine = "MariaDB" if mariadb else "PostgreSQL"
                    analyse = q.lstrip().lower().startswith(("select", "with"))
                    _c, rows, _m = b.execute(
                        (PLAN_SQL_ANALYZE if analyse else PLAN_SQL)[engine] + q)
                holder["rows"] = rows
            except Exception as e:
                holder["err"] = "%s" % e

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def check():
            if th.is_alive():
                QTimer.singleShot(120, check)
                return
            if holder.get("err"):
                set_textT(tab.count, T("خطأ | error: %s" % holder["err"]))
                return
            try:
                doc = holder["rows"][0][0]
                if isinstance(doc, (str, bytes)):
                    doc = json.loads(doc)
                if mariadb:
                    plan = self.mariadb_plan(doc)
                else:
                    plan = doc[0]["Plan"] if isinstance(doc, list) else doc["Plan"]
            except Exception as e:
                set_textT(tab.count, T("تعذّرت قراءة الخطة | cannot read the plan: %s" % e))
                return
            self._plan_dialog(plan)

        QTimer.singleShot(120, check)

    def _plan_dialog(self, plan):
        d = QDialog(self)
        d.setWindowTitle(T("خطة التنفيذ | execution plan"))
        d.resize(940, 520)
        lay = QVBoxLayout(d)
        tree = QTreeWidget()
        tree.setHeaderLabels([T("الخطوة | step"), "cost", T("صفوف | rows"), "time (ms)"])
        tree.setUniformRowHeights(True)
        lay.addWidget(tree, 1)

        def add(parent, node):
            label = str(node.get("Node Type") or "")
            det = node.get("Join Type") or node.get("Index Name") or node.get("Relation Name") or ""
            if det:
                label += "  [%s]" % det
            cost = "%s..%s" % (node.get("Startup Cost", ""), node.get("Total Cost", ""))
            rows = str(node.get("Plan Rows", ""))
            if "Actual Rows" in node:
                rows += " (%s)" % node.get("Actual Rows")
            tms = ""
            if "Actual Total Time" in node:
                tms = "%.3f" % float(node.get("Actual Total Time") or 0)
            it = QTreeWidgetItem([label, cost, rows, tms])
            if parent is None:
                tree.addTopLevelItem(it)
            else:
                parent.addChild(it)
            for ch in node.get("Plans") or []:
                add(it, ch)
            return it

        add(None, plan)
        tree.expandAll()
        for c in range(4):
            tree.resizeColumnToContents(c)
        hint = QLabel(T("يبقى عمود الوقت فارغًا إلا إذا نُفّذ الاستعلام بـANALYZE (PostgreSQL)، أو من EXPLAIN ANALYZE (MariaDB). الشجرة على PostgreSQL و MariaDB/MySQL. | the time column stays empty unless the statement runs with ANALYZE (PostgreSQL) or EXPLAIN ANALYZE (MariaDB). The tree is PostgreSQL and MariaDB/MySQL."))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        close = QPushButton()
        set_textT(close, "إغلاق | close")
        close.clicked.connect(d.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        d.exec_()

    def cancel_query(self, tab):
        b = self._backends.get(tab._conn)
        if not b or tab._bg is None:
            return
        state = getattr(tab, "_run_state", None)
        if isinstance(state, dict):
            state["cancelled"] = True
        ok, note = b.cancel()
        if ok:
            set_textT(tab.count, "جارٍ الإيقاف… | stopping…")
            set_textT(self.status, "جارٍ الإيقاف… | stopping…")
        else:
            set_textT(self.status, T("تعذر الإيقاف | could not cancel: ") + note)

    def _start_bg(self, tab, b, work):
        """Run a database call off the GUI thread, so the window stays live and
        the cancel button has something to cancel (3.92.2)."""
        tab.run_b.setEnabled(False)
        tab.stop_b.setEnabled(True)
        # row 368: the note about the previous run must not sit in the pane while this one runs -
        # it described a statement that is over, and it read like an answer to this one
        try:
            if tab.results.count() and tab.results.tabText(0).startswith(T("أُلغي | cancelled")):
                tab.results.clear()
        except Exception:
            pass
        set_textT(tab.count, "جارٍ التشغيل… | running…")
        set_textT(self.status, "جارٍ التنفيذ… الإيقاف متاح | running… cancel is available")
        w = _Bg(work, tab)
        tab._bg = w

        def finished(payload):
            tab._bg = None
            tab.run_b.setEnabled(True)
            tab.stop_b.setEnabled(False)
            kind, data = payload
            state = getattr(tab, "_run_state", None)
            was_cancelled = bool(state.get("cancelled")) if isinstance(state, dict) else bool(getattr(b, "_cancelled", False))
            b._cancelled = False
            if was_cancelled:
                # the driver reports an interruption as an error; say plainly that
                # this was the operator's cancel and that the connection survived
                tab.show_result_sets([(T("أُلغي | cancelled"), ["result"],
                                       [(T("أوقفت هذا الاستعلام. هذه الملاحظة تخص الاستعلام الذي أُوقف فقط — "
                                           "ليس دليلًا على أن ما بعده اشتغل. | "
                                           "you stopped this statement. this note is about that statement "
                                           "only; it is not proof the next one ran."),)])], "")
                set_textT(tab.count, T("أُلغي ✓ | cancelled"))
                set_textT(self.status, T("أُلغي الاستعلام | statement cancelled"))
                return
            if kind == "err":
                msg = ("أُلغي | cancelled: %s" % data) if was_cancelled else ("خطأ | error: %s" % data)
                tab.show_result([], [], msg)
                set_textT(self.status, msg)
                return
            sets, failed, note = data
            if failed and failed[1] == 1:
                sets.append(("خطأ | error", ["error"], [("%s -- nothing from this run was saved (rolled back) | "
                                                       "%s -- لم يُحفظ شيء من هذا التشغيل (أُجري rollback)"
                                                       % (failed[2], failed[2]),)]))
            elif failed and len(failed) > 3 and failed[3]:
                sets.append(("خطأ | error", ["error"],
                             [("statement %d of %d failed: %s -- the whole script was rolled back, "
                               "nothing was saved | الجملة %d من %d فشلت: %s -- أُرجِع السكربت كله، "
                               "ولم يُسجَّل شيء"
                               % (failed[0], failed[1], failed[2], failed[0], failed[1], failed[2]),)]))
            elif failed:
                sets.append(("خطأ | error", ["error"], [("statement %d of %d failed: %s | الجملة %d من %d فشلت: %s"
                                                       % (failed[0], failed[1], failed[2], failed[0], failed[1], failed[2]),)]))
                if failed[0] > 1:
                    sets.append(("تم Commit مسبقًا | already committed", ["info"],
                                 [("statements 1-%d were committed | تم إجراء Commit للجمل 1-%d"
                                   % (failed[0] - 1, failed[0] - 1),)]))
            tab.show_result_sets(sets or [("result", [], [])], note or "")
            if was_cancelled:
                set_textT(tab.count, "أُلغي ✓ | cancelled")
                set_textT(self.status, "أُلغي الاستعلام والاتصال سليم | statement cancelled, the connection is fine")
            else:
                set_textT(self.status, "تم ✓ | done")

        w.done.connect(finished)
        w.start()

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
        name, ok = QInputDialog.getText(self, "حفظ الاستعلام | save query", "name:")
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

    def refresh_undo(self):
        """List what this window can still put back."""
        from zcode import dbstudio
        from zcode.i18n import pick as _pick, current_lang as _lang
        # a journal entry keeps the "EN | AR" pair it was written with (the drop happens once,
        # in whatever language was on then); the tab reads it in the language on now
        def _now(v):
            return _pick(str(v), _lang()) if isinstance(v, str) else v
        # the labels are set here, not once at construction: this tab fills after the window
        # is already in Arabic, and a label built at construction keeps the old language
        self.undo_list.setHeaderLabels([T("What was dropped | ما تم حذفه"),
                                        T("State | الحالة")])
        # setHeaderLabels resets the section sizes, so the fit has to run again here or the
        # headers come back cut in the one panel that fills after the language pass
        from zcode.i18n import fit_header
        fit_header(self.undo_list.header())
        # the object name is short and the statement is long: give the first column room to
        # read a whole name and let the statement take the rest, instead of cutting both
        try:
            from PyQt5.QtWidgets import QHeaderView as _HV
            self.undo_list.header().setSectionResizeMode(0, _HV.ResizeToContents)
            self.undo_list.header().setSectionResizeMode(1, _HV.Stretch)
        except Exception:
            pass
        self.undo_list.clear()
        for entry in reversed(dbstudio.UNDO_LOG):
            what = _now(str(entry.get("what", "")))
            full = " ; ".join(str(x) for x in entry.get("inverse", []))
            irr = _now(entry.get("irreversible"))
            state = T("cannot be undone | غير قابل للتراجع") if irr else T("can be undone | قابل للتراجع")
            it = QTreeWidgetItem([what, state])
            it.setToolTip(0, what if not full else "%s\n%s" % (what, full))
            if irr:
                it.setToolTip(1, str(irr))   # why there is no way back, on the state cell
            else:
                it.setToolTip(1, full)       # what pressing undo will run
            it.setData(0, Qt.UserRole, entry)
            self.undo_list.addTopLevelItem(it)
        n = len(dbstudio.UNDO_LOG)
        undoable = sum(1 for e in dbstudio.UNDO_LOG if e.get("inverse"))
        # a journal of nothing-but-irreversible lines must not offer a button that can only fail
        self.undo_btn.setEnabled(undoable > 0)
        self.undo_note.setText(T("nothing dropped here yet | لم يُحذف شيء من هذه النافذة بعد")
                               if n == 0 else
                               T("%d can be undone, %d cannot | قابل للتراجع %d وغير قابل %d"
                                 % (undoable, n - undoable, undoable, n - undoable)))

    def _undo_details(self, item, _col=0):
        """The whole statement, for a row whose column can only show its start."""
        entry = item.data(0, Qt.UserRole) or {}
        from PyQt5.QtWidgets import QDialog, QPlainTextEdit, QDialogButtonBox
        d = QDialog(self)
        d.setWindowTitle(T("what comes back | ما سيرجع"))
        lay = QVBoxLayout(d)
        box = QPlainTextEdit()
        box.setReadOnly(True)
        box.setPlainText("\n\n".join([str(entry.get("what", ""))] + list(entry.get("inverse", []))))
        lay.addWidget(box, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(d.reject)
        bb.clicked.connect(d.reject)
        lay.addWidget(bb)
        d.resize(760, 420)
        d.exec_()

    def _undo_last(self):
        from zcode import dbstudio
        backend = getattr(self, "backend", None) or getattr(self, "conn", None)
        # the newest line may be one that cannot come back: say so instead of pretending
        if dbstudio.UNDO_LOG and not dbstudio.UNDO_LOG[-1].get("inverse"):
            set_textT(self.status, T("the newest line cannot be undone: %s | آخر سطر غير قابل للتراجع: %s"
                                     % (dbstudio.UNDO_LOG[-1].get("irreversible", ""),
                                        dbstudio.UNDO_LOG[-1].get("irreversible", ""))))
            self.refresh_undo()
            return
        try:
            n = dbstudio.undo_last_drop(backend)
            msg = T("restored | رجع") if n else T("nothing to undo | لا يوجد شيء للتراجع عنه")
        except Exception as e:
            msg = T("failed: %s | فشل: %s" % (e, e))
        set_textT(self.status, msg)
        self.refresh_undo()

    def _saved_reuse(self, item, _c=0):
        tab = self.tabs.currentWidget()
        if isinstance(tab, QueryTab):
            saved = _load_json(SAVED_FILE, {})
            tab.sql.setText(saved.get(item.text(0), ""))

    def _open_db(self):
        path, _ = QFileDialog.getOpenFileName(self, "افتح قاعدة | open database", "",
                                              "SQLite (*.db *.sqlite *.sqlite3 *.db3 *.sdb);;All files (*)")
        if not path:
            return
        path = os.path.abspath(path)
        try:
            with open(path, "rb") as f:
                head = f.read(16)
        except OSError as e:
            confirm.notice(self, "open database | افتح قاعدة", "%s" % e)
            return
        if head and head != b"SQLite format 3\x00":
            confirm.notice(self, "open database | افتح قاعدة",
                                "هذا الملف ليس قاعدة SQLite | this file is not an SQLite database: " + os.path.basename(path))
            return
        # the identity of a file database is its PATH: two files named app.db in
        # different folders are two connections (the name gets the folder to tell them apart)
        rows = load_conns()
        name = None
        for r in rows:
            if r.get("type") == "SQLite" and os.path.abspath(r.get("path") or "") == path:
                name = r.get("name")
                break
        if name is None:
            base = os.path.basename(path)
            name = base
            taken = {r.get("name") for r in rows}
            if name in taken:
                name = "%s (%s)" % (base, os.path.basename(os.path.dirname(path)) or "/")
                n = 2
                while name in taken:
                    name = "%s (%s) #%d" % (base, os.path.basename(os.path.dirname(path)) or "/", n)
                    n += 1
            rows.append({"name": name, "type": "SQLite", "path": path})
            save_conns(rows)
        self._reload()
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            cfg = it.data(0, Qt.UserRole)
            if isinstance(cfg, dict) and cfg.get("name") == name:
                self._connect_item(it)
                self.status.setText(T("فتحت | opened: %s  —  %s" % (name, path)))
                return
        self.status.setText(T("تعذّر العثور على الاتصال في القائمة | connection not found in the list: ") + name)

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
            self.status.setText(T("اتصل أولًا | connect first"))
            return
        d = QDialog(self)
        d.setWindowTitle(T("جدول جديد | new table — ") + name)
        f = QFormLayout(d)
        tname = QLineEdit()
        f.addRow("الاسم | name", tname)
        grid = QTableWidget(4, 4)
        grid.setHorizontalHeaderLabels(["Column | العمود", "Type | النوع", "PK", "NOT NULL"])
        f.addRow(grid)
        def _fill_row(r):
            for c in (2, 3):
                if grid.item(r, c) is None:
                    it_ = QTableWidgetItem("")
                    it_.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                    it_.setCheckState(Qt.Unchecked)
                    grid.setItem(r, c, it_)
            if grid.item(r, 1) is None:
                grid.setItem(r, 1, QTableWidgetItem(""))
        for r_ in range(grid.rowCount()):
            _fill_row(r_)

        def _more():
            grid.setRowCount(grid.rowCount() + 1)
            _fill_row(grid.rowCount() - 1)
        more = QPushButton("+ عمود | column")
        more.clicked.connect(_more)
        f.addRow(more)
        res = QLabel("")
        f.addRow(res)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec_():
            if not tname.text().strip():
                confirm.notice(self, "new table | جدول جديد", "اكتب اسم الجدول | type the table name first")
                return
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
                confirm.notice(self, "new table | جدول جديد", "اكتب عمود واحد على الأقل | add at least one column")
                return
            sql = create_table_sql(tname.text().strip(), cols, sqlite_style=(b.kind == "SQLite"))
            try:
                b.execute(sql)
                self.status.setText(T("تم الإنشاء ✓ | created: ") + tname.text())
                top = self.tree.topLevelItem
                for i in range(self.tree.topLevelItemCount()):
                    it = top(i)
                    cfg = it.data(0, Qt.UserRole)
                    if isinstance(cfg, dict) and cfg.get("name") == name:
                        self._populate_schema(it, name)
            except Exception as e:
                self.status.setText(T("خطأ | error: %s" % e))
                confirm.notice(self, "new table | جدول جديد", "%s" % e)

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
            self.status.setText(T("تمت الإضافة ✓ | column added"))
        except Exception as e:
            self.status.setText(T("خطأ | error: %s" % e))

    # ---------- export ----------
    def export(self, tab, fmt):
        cols, rows = tab._last
        if not cols:
            tab.count.setText(T("لا توجد نتائج | no results"))
            return
        if fmt == "csv":
            path, _ = QFileDialog.getSaveFileName(self, "CSV", "result.csv", "CSV (*.csv)")
            if not path:
                return
            try:
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow([str(c) for c in cols])
                    for r in rows:
                        w.writerow(["" if v is None else v for v in r])
            except OSError as ex:
                confirm.notice(self, "CSV", T("الحفظ فشل | save failed: ") + str(ex))
                return
        elif fmt == "json":
            path, _ = QFileDialog.getSaveFileName(self, "JSON", "result.json", "JSON (*.json)")
            if not path:
                return
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump([dict(zip([str(c) for c in cols],
                                        [json_value(v) for v in r])) for r in rows],
                              f, indent=2, ensure_ascii=False, default=str)
            except OSError as ex:
                confirm.notice(self, "JSON", T("الحفظ فشل | save failed: ") + str(ex))
                return
        elif fmt == "xlsx":
            path, _ = QFileDialog.getSaveFileName(self, "Excel", "result.xlsx", "Excel (*.xlsx)")
            if not path:
                return
            try:
                write_xlsx(path, [str(c) for c in cols], rows)
            except Exception as ex:
                confirm.notice(self, "Excel", T("الحفظ فشل | save failed: ") + str(ex))
                return
        else:
            table, ok = QInputDialog.getText(self, "SQL inserts", "table name | اسم الجدول:")
            if not ok or not table.strip():
                return
            path, _ = QFileDialog.getSaveFileName(self, "SQL", "result.sql", "SQL (*.sql)")
            if not path:
                return
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(inserts_sql(table.strip(), [str(c) for c in cols], rows,
                                        sqlite_style=self._backends.get(tab._conn, DBBackend({})).kind == "SQLite"))
            except OSError as ex:
                confirm.notice(self, "SQL", T("الحفظ فشل | save failed: ") + str(ex))
                return
        from .savefeedback import saved
        saved(self, path, status=tab.count)
