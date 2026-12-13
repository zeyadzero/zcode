# -*- coding: utf-8 -*-
"""Row 201: the map reads C# too, and does not report the framework as missing."""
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


tree = tempfile.mkdtemp(prefix="repo201cs_")
files = {
    "App/Program.cs": "using System;\nusing Acme.Data;\nusing static Acme.Util;\n",
    "Acme/Data/Repo.cs": "namespace Acme.Data { class Repo {} }\n",
    "Acme/Util/Help.cs": "namespace Acme.Util { class Help {} }\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
mods = [n for n, _c in m["modules"]]
check("the C# folders become modules", len(mods) >= 2, mods)
edges = m["edges"]
check("a namespace import draws an arrow", any(b.startswith("Acme") for _a, _af, b, _bf in edges), edges)
check("System is not reported as a missing repo path",
      not any("System" in str(u) for u in m["unresolved"]), m["unresolved"])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
