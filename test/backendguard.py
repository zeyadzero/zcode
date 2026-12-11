"""A test that claims a backend proves it before it runs anything (11 Dec).

Twice tonight a check passed on the wrong engine: a config written with "dbtype"
instead of "type" made DBBackend fall back to SQLite while the test's own name said
PostgreSQL. A silent fallback is invisible to every assertion that follows it, so the
claim is asserted first and the run stops with a non-zero code when it is false.
"""
import sys

ALIASES = {
    "PostgreSQL": ("PostgreSQL", "postgres", "postgresql", "pg"),
    "SQLite": ("SQLite", "sqlite", "sqlite3"),
    "MySQL": ("MySQL", "mysql", "mariadb", "MariaDB"),
}


def require(backend, claimed):
    """Stop the run unless `backend.kind` really is `claimed`."""
    got = getattr(backend, "kind", None)
    ok = set(ALIASES.get(claimed, (claimed,))) & set(ALIASES.get(got, (got,)))
    print("engine: claimed %s, got %r -> %s" % (claimed, got, "OK" if ok else "MISMATCH"))
    if not ok:
        print("REFUSING: this test claims %s and the backend is %r, so nothing it says "
              "about %s would be true" % (claimed, got, claimed))
        sys.exit(2)
    return backend
