# -*- coding: utf-8 -*-
"""Row 201: the map reads Java as well as the other four languages."""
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


tree = tempfile.mkdtemp(prefix="repo201j_")
files = {
    "app/Main.java": "package app;\nimport lib.Store;\nimport static util.Util.help;\n",
    "lib/Store.java": "package lib;\npublic class Store {}\n",
    "util/Util.java": "package util;\npublic class Util { public static void help(){} }\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
mods = [n for n, _c in m["modules"]]
check("the Java folders become modules", sorted(mods) == ["app", "lib", "util"], mods)
edges = m["edges"]
check("a plain import draws the arrow",
      any(a == "app" and b == "lib" for a, _af, b, _bf in edges), edges)
check("a static import resolves to the class it lives in",
      any(a == "app" and b == "util" and _bf == "Util.java" for a, _af, b, _bf in edges), edges)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
