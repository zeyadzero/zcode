# -*- coding: utf-8 -*-
"""Row 201: a package's __all__ re-export is an import of the submodule it names."""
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


tree = tempfile.mkdtemp(prefix="repo201all_")
files = {
    "pkg/__init__.py": '__all__ = ["core", "thing"]\n',
    "pkg/core/__init__.py": "x = 1\n",
    "pkg/core/deep.py": "y = 2\n",
    "pkg/other.py": "z = 3\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
edges = m["edges"]
check("the submodule named in __all__ is linked",
      any(a == "pkg" and b == "pkg/core" for a, _af, b, _bf in edges), edges)
check("a name in __all__ that is not a module is not invented as one",
      not any("thing" in str(e) for e in edges), edges)
check("nothing is left unresolved by the non-module name",
      not any("thing" in str(u) for u in m["unresolved"]), m["unresolved"])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
