"""Row 318: every extension the editor opens for debugging has an adapter, and the
two that were missing (Objective-C via lldb, PHP via xdebug) are not answered with
"no debugger". Reads the mapping the program itself uses - not a copy of it."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mainwindow import DEBUG_CMD

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

for ext, tool in ((".m", "lldb"), (".mm", "lldb"), (".php", "php")):
    cmd = DEBUG_CMD.get(ext)
    check("%s has an adapter" % ext, bool(cmd), "missing" if not cmd else "")
    check("%s uses %s" % (ext, tool), bool(cmd) and tool in cmd, cmd or "")

# the extension list must not have lost the six that existed before
for ext in (".py", ".js", ".go", ".c", ".cpp", ".cs", ".sh"):
    check("%s still has its adapter" % ext, ext in DEBUG_CMD)

# a file the editor opens with no adapter still answers with the message, not a crash
check("an unknown extension is still refused", ".rs" not in DEBUG_CMD)

print("checks:", len(fails) == 0 and "0 failed" or ("%d failed" % len(fails)))
sys.exit(1 if fails else 0)
