"""Row 201: the repo map reads Go too, not only Python and JS/TS.

The row's first open item was "it reads Python and JS/TS only - any other language is counted
as not parsed". This adds Go (single and blocked imports) and checks the three things that
matter: an edge appears for a real import, a file with no imports adds no edge, and a language
that is still unsupported is still reported as not parsed rather than silently dropped.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import repoarch  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


root = tempfile.mkdtemp(prefix="r201go-")
os.makedirs(os.path.join(root, "internal", "db"))
os.makedirs(os.path.join(root, "cmd", "server"))
open(os.path.join(root, "internal", "db", "db.go"), "w").write(
    'package db\n\nimport "fmt"\n\nfunc Open() { fmt.Println("x") }\n')
open(os.path.join(root, "cmd", "server", "main.go"), "w").write(
    'package main\n\nimport (\n\t"fmt"\n\t"example.com/app/internal/db"\n)\n\nfunc main() { db.Open(); fmt.Println("hi") }\n')
open(os.path.join(root, "cmd", "server", "helper.go"), "w").write("package main\n\nfunc helper() {}\n")
open(os.path.join(root, "src", "App.java") if False else os.path.join(root, "App.java"), "w").write(
    "public class App { }\n")

res = repoarch.scan(root)
edges = res["edges"]
check("a Go import inside the repo makes an edge", bool(edges), edges)
if edges:
    e = edges[0]          # (src module, src file, dst module, dst file)
    check("the edge goes from the importing package to the imported one",
          e[0] == "cmd/server", e)
    check("the imported side is the db package", e[2] == "internal/db", e)

check("a Go file with no imports adds no edge of its own",
      all("helper.go" != e[1] for e in edges), edges)

np = res["not_parsed"]
check("Java is still reported as not parsed, not silently dropped",
      any("java" in str(k).lower() for k in np), np)
check("Go is no longer in the not-parsed list",
      not any(str(k).lower().lstrip(".") == "go" for k in np), np)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
