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
    ("dbstudio.py", "_sqlite_rebuild"):
        "measured in the function (12 Dec 16:29): one transaction — BEGIN, CREATE tmp, "
        "INSERT INTO tmp SELECT * FROM old (the copy), DROP TABLE old, RENAME tmp, recreate "
        "indexes and triggers, COMMIT; any exception runs ROLLBACK and re-raises. The DROP is "
        "after the copy and inside the same transaction, so a failure in the middle leaves the "
        "original table as it was",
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
        # a journal call counts only for the sites that come after it: a function with two
        # destructive statements and one journal call is half covered, not covered
        journal_lines = [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Call) and
                         ((getattr(n.func, "id", "") or getattr(n.func, "attr", "")) in
                          ("_record_drop", "_record_irreversible", "capture", "run_destructive",
                           "record_then_run", "Journal", "_journal"))]
        for n in ast.walk(fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and getattr(n.func.value, "id", "") == "UNDO_LOG"):
                journal_lines.append(n.lineno)
        hits = []
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            fname = getattr(n.func, "attr", None) or getattr(n.func, "id", None)
            if fname not in ("execute", "executemany", "run"):
                continue
            # dbundo.run(backend, sql) carries the statement in its second argument
            idx = 1 if (fname == "run" and len(n.args) > 1) else 0
            txt = sql_of(n.args[idx], assigns) if len(n.args) > idx else ""
            if txt and DESTRUCTIVE.search(txt):
                hits.append(n.lineno)
        if not hits:
            continue
        # the choke point: a destructive statement runs through dbundo.run(), or through a
        # cursor the function claimed first (a row delete needs the cursor's own rowcount)
        claimed = [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Call) and
                   (getattr(n.func, "attr", "") == "claim" or getattr(n.func, "id", "") == "claim")]
        through_door = []
        for n in ast.walk(fn):
            if isinstance(n, ast.Call):
                f = getattr(n.func, "attr", "") or getattr(n.func, "id", "")
                if f in ("run", "claim"):
                    through_door.append(n.lineno)
        exempt = (name, fn.name) in EXEMPT
        for line in hits:
            total += 1
            if exempt:
                exempted.append((name, line, fn.name))
            elif any(j < line for j in journal_lines) and any(d <= line for d in through_door):
                covered += 1
            else:
                why = ("no journal line before it" if not any(j < line for j in journal_lines)
                       else "runs on the raw executor, not through dbundo.run/claim")
                missing.append((name, line, fn.name, why))

print("destructive execute() sites in the tree: %d" % total)
print("  journal first: %d" % covered)
print("  exempt, with a written reason: %d" % len(exempted))
for name, fn in sorted({(n, f) for n, _l, f in exempted}):
    first = min(l for n, l, f in exempted if (n, f) == (name, fn))
    print("    exempt %s()  %s:%d — %s" % (fn, name, first, EXEMPT[(name, fn)]))
for name, line, fn, why in missing:
    print("  NOT THROUGH THE DOOR  %s:%d  in %s() — %s" % (name, line, fn, why))
print("RESULT: %d journal + %d exempt = %d of %d"
      % (covered, len(exempted), covered + len(exempted), total))
sys.exit(1 if missing else 0)
