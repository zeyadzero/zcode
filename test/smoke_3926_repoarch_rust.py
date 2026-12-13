# -*- coding: utf-8 -*-
"""Row 201: the map reads Rust as well as Python, JS/TS and Go.

Rust imports a module path, not a file, so a repo written in Rust drew as a pile
of boxes with no arrows. This test builds a small Rust tree and asks the scan for
the modules, the cross-module edge, and what it could not resolve.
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


tree = tempfile.mkdtemp(prefix="repo201rs_")
files = {
    "app/main.rs": "use crate::lib::io::Writer;\nmod helper;\nfn main() {}\n",
    "app/helper.rs": "pub fn x() {}\n",
    "lib/io.rs": "pub struct Writer;\n",
    "tools/gen.rs": "mod ghost;\npub fn y() {}\n",
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
mods = [n for n, _c in m["modules"]]
check("the Rust folders become modules", sorted(mods) == ["app", "lib", "tools"], mods)
edges = m["edges"]
check("a use crate:: edge is drawn across modules",
      any(a == "app" and b == "lib" for a, _af, b, _bf in edges), edges)
check("mod helper; is not reported as a missing module",
      not any("helper" in str(u) for u in m["unresolved"]), m["unresolved"])
check("a mod with no file next to it is listed, not guessed",
      any("ghost" in str(u) for u in m["unresolved"]), m["unresolved"])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
