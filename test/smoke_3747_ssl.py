#!/usr/bin/env python3
"""smoke_3747: TLS options (3.86.0) against REAL TLS servers: MariaDB 3308 and
MongoDB 27019 (requireTLS), self-signed cert /tmp/srv/ssl.crt (bash /tmp/srv/start.sh).
ssl=1 alone = encrypted, certificate NOT verified; ssl=1 + ssl_ca = verified."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from zcode.dbclient import DBBackend
CA, WRONG = "/tmp/srv/ssl.crt", "/etc/ssl/certs/ca-certificates.crt"
def conn(cfg):
    try:
        return DBBackend(cfg, "").connect()
    except Exception as e:
        return None
my = {"type": "MySQL", "host": "127.0.0.1", "port": "3308", "user": "root", "db": ""}
b = conn(dict(my, ssl="1"))
check("MySQL ssl (no CA): connects", b is not None)
if b:
    c = b._db.cursor(); c.execute("show session status like 'Ssl_cipher'")
    check("MySQL ssl: session reports a TLS cipher", bool(c.fetchall()[0][1])); b.close()
b = conn(dict(my, ssl="1", ssl_ca=CA)); check("MySQL ssl + correct CA connects", b is not None); b and b.close()
check("MySQL ssl + wrong CA is refused", conn(dict(my, ssl="1", ssl_ca=WRONG)) is None)
mg = {"type": "MongoDB", "host": "127.0.0.1", "port": "27019", "db": "test"}
b = conn(dict(mg, ssl="1")); check("Mongo tls (no CA) connects", b is not None and "admin" in b.list_databases()); b and b.close()
b = conn(dict(mg, ssl="1", ssl_ca=CA)); check("Mongo tls + correct CA connects", b is not None); b and b.close()
check("Mongo without tls is refused by requireTLS server", conn(mg) is None)
check("Mongo tls + wrong CA is refused", conn(dict(mg, ssl="1", ssl_ca=WRONG)) is None)
print()
if FAIL: print("FAILURES:", FAIL); sys.exit(1)
print("ALL CHECKS PASSED")
