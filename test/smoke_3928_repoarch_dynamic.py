# -*- coding: utf-8 -*-
"""Row 201: a literal dynamic import is an import; a computed one is not guessed.

`importlib.import_module("lib.io")` never appears as an Import node, so the map
drew no arrow for it. A computed name is a different case: it is left out, and
the test asks that nothing is invented for it.
"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


tree = tempfile.mkdtemp(prefix="repo201d_")
files = {
    "app/loader.py": ('import importlib\n'
                      'm = importlib.import_module("lib.io")\n'
                      'n = __import__("lib.other")\n'
                      'name = "lib.io"\n'
                      'o = importlib.import_module(name)\n'),
    "lib/io.py": "x = 1\n",
    "lib/other.py": "y = 2\n",
    "lonely/quiet.py": "z = 3\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
edges = m["edges"]
check("a literal import_module draws the arrow",
      any(a == "app" and b == "lib" for a, _af, b, _bf in edges), edges)
check("a literal __import__ draws one too", any(b == "lib" for _a, _af, b, _bf in edges), edges)
check("the computed name does not invent a module",
      not any("quiet" in str(e) or "lonely" in str(e) for e in edges), edges)
check("nothing is left unresolved by the computed name",
      not any("name" in str(u) for u in m["unresolved"]), m["unresolved"])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
