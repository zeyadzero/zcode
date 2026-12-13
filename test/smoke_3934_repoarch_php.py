# -*- coding: utf-8 -*-
"""Row 201: the map reads a PHP require of a relative path."""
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


tree = tempfile.mkdtemp(prefix="repo201php_")
files = {
    "app/index.php": "<?php\nrequire_once __DIR__ . '/x';\ninclude '../lib/io.php';\nrequire 'vendor/autoload.php';\n",
    "lib/io.php": "<?php\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
edges = m["edges"]
check("a relative include draws an arrow to the file",
      any(a == "app" and b == "lib" for a, _af, b, _bf in edges), edges)
check("a path from the include_path is not turned into an edge",
      not any("vendor" in str(e) for e in edges), edges)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
