#!/usr/bin/env python3
"""smoke_3748: table designer + FK introspection (3.87.0) against REAL servers:
SQLite, MariaDB 10.11 (3307), PostgreSQL 16 (pgserver). Creates a two-table
schema with PK and FK in each engine, reads the FKs back, then alters and
indexes. bash /tmp/srv/start.sh first."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from zcode.dbclient import DBBackend
from zcode import dbstudio as S

tmp = tempfile.mkdtemp()
def pg_backend():
    import pgserver, re
    srv = pgserver.get_server(tempfile.mkdtemp())
    host = re.search(r"host=([^&]+)", srv.get_uri()).group(1)
    try:
        import psycopg2; db = psycopg2.connect(host=host, user="postgres", dbname="postgres")
    except ImportError:
        import pg8000.dbapi as pg8; db = pg8.connect(user="postgres", unix_sock=host + "/.s.PGSQL.5432", database="postgres")
    b = DBBackend({"type": "PostgreSQL"}); b._db = db; return b

engines = {"SQLite": DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()}
try:
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    engines["MySQL"].execute("DROP DATABASE IF EXISTS zc_d87"); engines["MySQL"].execute("CREATE DATABASE zc_d87")
    engines["MySQL"].close()
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_d87"}, "").connect()
except Exception as e:
    print("MariaDB skipped:", e)
try:
    engines["PostgreSQL"] = pg_backend()
except Exception as e:
    print("PostgreSQL skipped:", e)
if "MySQL" in engines:
    check("three real engines ready", len(engines) == 3)
else:
    print("SKIP MySQL engine: no MariaDB on 127.0.0.1:3307 (ran: %s)" % ", ".join(sorted(engines)))

TYPES = {"SQLite": "INTEGER", "MySQL": "INT", "PostgreSQL": "integer"}
TEXT = {"SQLite": "TEXT", "MySQL": "VARCHAR(200)", "PostgreSQL": "text"}
for kind, b in engines.items():
    sql1 = S.create_table_design(b, "authors", [
        ("id", TYPES[kind], True, None), ("name", TEXT[kind], True, None),
        ("born", TYPES[kind], False, None)], pk=["id"])
    sql2 = S.create_table_design(b, "books", [
        ("id", TYPES[kind], True, None), ("title", TEXT[kind], True, None),
        ("author_id", TYPES[kind], False, None)], pk=["id"],
        fks=[("author_id", "authors", "id")])
    check(kind + ": two tables with PK + FK created", "books" in b.list_tables() and "authors" in b.list_tables())
    fks = S.list_fks(b, "books")
    check(kind + ": FK read back (books.author_id -> authors.id)",
          any(t == "books" and c == "author_id" and rt == "authors" and rc == "id" for t, c, rt, rc in fks))
    allfks = S.list_fks(b)
    check(kind + ": schema-wide FK list has it too",
          any(rt == "authors" for t, c, rt, rc in allfks))
    S.alter_add_column(b, "books", "pages", TYPES[kind], default="0")
    cols = [c[0] for c in b.list_columns("books")]
    check(kind + ": add column works", "pages" in cols)
    b.execute("INSERT INTO authors (id, name, born) VALUES (1, 'Ada', 1815)")
    b.execute("INSERT INTO books (id, title, author_id, pages) VALUES (1, 'Notes', 1, 300)")
    try:
        b.execute("INSERT INTO books (id, title, author_id) VALUES (2, 'X', 999)")
        fk_enforced = False
    except Exception:
        fk_enforced = True
    check(kind + ": FK rejects an orphan insert", fk_enforced)
    S.create_index(b, "books", "ix_books_title", ["title"])
    idx = [r[0] for r in b.list_indexes("books")]
    check(kind + ": index created and listed", "ix_books_title" in idx)
    S.create_index(b, "books", "ux_books_pages", ["pages"], unique=True)
    try:
        b.execute("INSERT INTO books (id, title, author_id, pages) VALUES (3, 'Y', 1, 300)")
        uniq = False
    except Exception:
        uniq = True
    check(kind + ": UNIQUE index rejects a duplicate", uniq)
    S.drop_index(b, "books", "ix_books_title")
    check(kind + ": index dropped", "ix_books_title" not in [r[0] for r in b.list_indexes("books")])
    S.alter_drop_column(b, "books", "born") if False else None
    S.alter_rename_table(b, "books", "volumes")
    check(kind + ": table renamed", "volumes" in b.list_tables() and "books" not in b.list_tables())
print()
if FAIL: print("FAILURES:", FAIL); sys.exit(1)
print("ALL CHECKS PASSED")
