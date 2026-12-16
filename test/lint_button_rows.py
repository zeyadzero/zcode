"""A row of four or more buttons must not sit in a plain QHBoxLayout.

Rows 359/365 were the same defect twice: a QHBoxLayout squeezes its children instead of
wrapping, so a row that is wider than its pane clips its buttons to slivers - at every width,
not only the narrow one the guide happened to photograph. The app's answer is _ReflowRow.

This lint reads the UI modules and fails on any function that puts four or more widgets into one
plain QHBoxLayout, so the next row someone adds is caught before it ships instead of after a
frame. QToolBar is not flagged: Qt collapses a toolbar into an extension button by itself.

    python3 test/lint_button_rows.py
"""
import ast
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")
FILES = ("dbclient.py", "mainwindow.py", "hub.py", "panels.py", "datapanel.py", "dbadminui.py")
LIMIT = 4

bad = []
for name in FILES:
    path = os.path.join(SRC, name)
    if not os.path.exists(path):
        continue
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        rows = {}
        for n in ast.walk(node):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                fn = n.value.func
                if getattr(fn, "attr", "") == "QHBoxLayout":
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            rows[t.id] = 0
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "addWidget":
                v = n.func.value
                if isinstance(v, ast.Name) and v.id in rows:
                    rows[v.id] += 1
        for var, count in rows.items():
            if count >= LIMIT:
                bad.append("%s:%s(): %s holds %d widgets in a plain QHBoxLayout"
                           % (name, node.name, var, count))

for line in bad:
    print("FAIL " + line)
print("\n%d row(s) that would clip, in %d file(s) checked" % (len(bad), len(FILES)))
sys.exit(1 if bad else 0)
