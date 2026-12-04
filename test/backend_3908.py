#!/usr/bin/env python3
"""backend_3908: drive the real DB/SSH code paths against real servers.

Not a GUI test: it proves the engine layer Z Code ships (DBBackend) actually
connects, creates, inserts and reads on a live server, and prints the server
version so the report can name it.

Run with PYTHONUSERBASE=/home/sandbox/.local python3 test/backend_3908.py
"""
import os, sys, json, socket, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode.dbclient import DBBackend

out = []


def note(engine, ok, detail):
    out.append({"engine": engine, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + engine + ": " + detail, flush=True)


def run_sql(engine, cfg, password=""):
    b = DBBackend(cfg, password)
    try:
        b.connect()
    except Exception as e:
        note(engine, False, "connect failed: %s: %s" % (type(e).__name__, e))
        return None
    try:
        vq = "select sqlite_version()" if engine == "SQLite" else "SELECT VERSION()"
        cols, vrows, _m = b.execute(vq)
        ver = vrows[0][0] if vrows else "?"
        try:
            b.execute("DROP TABLE IF EXISTS zc_probe")
            b.execute("CREATE TABLE zc_probe (id INT, name VARCHAR(40))")
            b.execute("INSERT INTO zc_probe VALUES (1, 'zcode')")
            cols, rows, msg = b.execute("SELECT id, name FROM zc_probe")
            b.execute("DROP TABLE zc_probe")
            good = rows and str(rows[0][1]) == "zcode"
            note(engine, bool(good), "version=%s, roundtrip=%s %s" % (ver, rows, msg[:40]))
        except Exception as e:
            note(engine, False, "query failed: %s: %s" % (type(e).__name__, e))
    finally:
        try:
            b.close()
        except Exception:
            pass


def port_open(host, port, timeout=2):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


# ---- SQLite (file engine, no server) ----
p = "/tmp/zc_probe.db"
if os.path.exists(p):
    os.remove(p)
run_sql("SQLite", {"type": "SQLite", "path": p})

# ---- MariaDB ----
if port_open("127.0.0.1", 3307):
    b = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": 3307, "user": "root", "db": ""})
    try:
        b.connect()
        b.execute("CREATE DATABASE IF NOT EXISTS zc_probe")
        b.close()
    except Exception as e:
        note("MariaDB", False, "create db failed: %s: %s" % (type(e).__name__, e))
    run_sql("MariaDB", {"type": "MySQL", "host": "127.0.0.1", "port": 3307, "user": "root", "db": "zc_probe"})
else:
    note("MariaDB", False, "no server on 127.0.0.1:3307 (start /tmp/srv/start.sh)")

# ---- PostgreSQL (pgserver starts a private cluster on demand) ----
try:
    import pgserver  # noqa
    d = "/tmp/pg3908"
    os.makedirs(d, exist_ok=True)
    import pgserver as _pg
    try:
        srv = _pg.get_server(os.path.join(d, "data"))
        uri = srv.get_uri()
        import urllib.parse as _u
        u = _u.urlparse(uri)
        info = srv.get_postmaster_info()
        run_sql("PostgreSQL", {"type": "PostgreSQL",
                               "host": getattr(info, "socket_dir", None) or "/tmp/pg3908/data",
                               "port": getattr(info, "port", 5432) or 5432,
                               "user": "postgres", "db": "postgres"})
    except Exception as e:
        note("PostgreSQL", False, "pgserver failed: %s: %s" % (type(e).__name__, e))
except ImportError:
    note("PostgreSQL", False, "pgserver module not installed")

# ---- SSH (real sshd on 127.0.0.1:2222 with a key) ----
if port_open("127.0.0.1", 2222):
    try:
        cmd = ["ssh", "-i", "/tmp/sshd/clientkey", "-p", "2222",
               "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
               "-o", "BatchMode=yes", "sandbox@127.0.0.1", "echo zc-ssh-ok; uname -s"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        ok = "zc-ssh-ok" in r.stdout
        note("SSH", ok, (r.stdout or r.stderr).strip().replace("\n", " ")[:160])
    except Exception as e:
        note("SSH", False, "%s: %s" % (type(e).__name__, e))
else:
    note("SSH", False, "no sshd on 127.0.0.1:2222")

json.dump(out, open("/downloads/review/backends3908.json", "w"), indent=1)
print("SUMMARY", sum(1 for o in out if o["ok"]), "of", len(out), "engines live")
