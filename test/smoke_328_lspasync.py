"""LSP sends must never block the caller: a server that never reads stdin used to freeze the UI."""
import os, sys, time, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.lspclient import LSPClient
fails = []
def check(n, c):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
c = LSPClient(["sleep", "30"], "/tmp")        # a server that never reads its stdin
c.proc = subprocess.Popen(c.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
c.ready = True
uri = "file:///tmp/x.py"
c.did_open(uri, "python", "x" * 10)
big = "y = 1\n" * 200000                        # ~1.2 MB, far over the 64 KB pipe
t = time.time()
for i in range(50):
    c.did_change(uri, big + str(i))
dt = time.time() - t
check("50 big didChange calls return fast (%.0f ms)" % (dt * 1000), dt < 1.0)
with c._wcv:
    pending = [k for k, _ in c._wq if k == ("chg", uri)]
check("stale changes coalesced to <=1 queued", len(pending) <= 1)
c.proc.kill()
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
