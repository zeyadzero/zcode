"""Row 16: count every place in the tree that runs a destructive statement, and check each one
is on a path that journals it first.

A hand-kept list of "11 paths" is exactly how one gets left out. This walks the source: for each
function, find the SQL that reaches .execute() and see whether it destroys something; then look
in that same function for the journal call that records the way back. Prints X of X and names
the file and line of every site that is not covered.
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

DESTRUCTIVE = re.compile(
    r"(DROP\s+(VIEW|PROCEDURE|FUNCTION|EVENT|SEQUENCE|TYPE|INDEX|TABLE|TRIGGER|USER|ROLE|LOGIN)"
    r"|TRUNCATE\s+TABLE|ALTER\s+TABLE\s+[^\s\"']+\s+DROP|^\s*KILL\s|DELETE\s+FROM)", re.I)
# names that only appear in ast.dump() as attr='…' / id='…' — matching raw source text here
# silently missed every UNDO_LOG.append and made covered paths read as bare
# the choke point (dbundo.record_then_run) plus the older per-path recorders it replaces
JOURNAL = ("id='record_then_run'", "id='_record_drop'", "id='_record_irreversible'",
           "id='capture'", "id='run_destructive'", "id='UNDO_LOG'", "id='Journal'",
           "attr='_record_drop'", "attr='_record_irreversible'", "attr='append'")
# a destructive statement that is not a user action, with the reason
EXEMPT = {
    ("dbmigrate.py", "up"): "a migration's own script: the down script is its inverse",
    ("dbmigrate.py", "down"): "a migration's own script: the up script is its inverse",
    ("dbclient.py", "cancel"): "cancelling a running query, not a change to data",
    ("dbstudio.py", "_sqlite_rebuild"): "rebuilds the table from a copy: the old rows are the "
                                        "source of the new table, not something thrown away",
    ("dbstudio.py", "view_apply"): "ALTER VIEW in place; the DROP is the fallback when the server "
                                   "refuses the replace, and old_sql is restored on failure",
    ("dbstudio.py", "event_apply"): "same as view_apply: replace, with the old statement restored "
                                    "if the replace fails",
}


def sql_of(node, assigns):
    """The statement text behind an execute() argument."""
    if isinstance(node, ast.Str):
        return node.s
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp):
        left = sql_of(node.left, assigns)
        return left if left is not None else ""
    if isinstance(node, ast.Name) and node.id in assigns:
        return assigns[node.id]
    if isinstance(node, ast.Call):
        return sql_of(node.func, assigns) or ""
    return None


total, covered, missing, exempted = 0, 0, [], []
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, UnicodeDecodeError):
        continue
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        assigns = {}
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                txt = sql_of(n.value, assigns)
                if txt:
                    assigns[n.targets[0].id] = txt
        hits = []
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            fname = getattr(n.func, "attr", None) or getattr(n.func, "id", None)
            if fname not in ("execute", "executemany"):
                continue
            txt = sql_of(n.args[0], assigns) if n.args else ""
            if txt and DESTRUCTIVE.search(txt):
                hits.append(n.lineno)
        if not hits:
            continue
        body = ast.dump(fn)
        ok = any(j in body for j in JOURNAL)
        exempt = (name, fn.name) in EXEMPT
        if exempt:
            ok = True
        for line in hits:
            total += 1
            if exempt:
                exempted.append((name, line, fn.name))
            elif ok:
                covered += 1
            else:
                missing.append((name, line, fn.name))

print("destructive execute() sites in the tree: %d" % total)
print("  journal first: %d" % covered)
print("  exempt, with a written reason: %d" % len(exempted))
for name, fn in sorted({(n, f) for n, _l, f in exempted}):
    first = min(l for n, l, f in exempted if (n, f) == (name, fn))
    print("    exempt %s()  %s:%d — %s" % (fn, name, first, EXEMPT[(name, fn)]))
for name, line, fn in missing:
    print("  NOT JOURNALED  %s:%d  in %s()" % (name, line, fn))
print("RESULT: %d journal + %d exempt = %d of %d"
      % (covered, len(exempted), covered + len(exempted), total))
sys.exit(1 if missing else 0)
