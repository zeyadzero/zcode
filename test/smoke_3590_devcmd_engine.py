import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zcode import devcmd_engine as E
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
ref = json.load(open(os.path.join(os.path.dirname(__file__), "data", "devops_command_ref.json"), encoding="utf-8"))
tools = E.load_tools()
cmds = [c for t in tools for c in t["cmds"]]
chk(len(tools) == 27, "27 tools (%d)" % len(tools))
chk(len(cmds) == 1341, "1341 commands (%d)" % len(cmds))
chk(len(E.templates()) == 89, "89 templates (%d)" % len(E.templates()))
mism = []
for c in cmds:
    r = ref[c["id"]]
    fl = set(range(len(c["flags"])))
    a = E.build(c, {"vals": {}, "fl": set()})["plain"]
    b = E.build(c, {"vals": {}, "fl": fl})["plain"]
    d = E.build(c, {"vals": {}, "fl": fl, "sudo": True, "extra": "-x", "pipe": "less", "redir": "o.txt", "bg": True})["plain"]
    dg = 1 if E.is_dangerous(b) else 0
    if [a, b, d, dg] != r:
        mism.append(c["id"])
chk(not mism, "engine output identical to the original for all commands x 3 modes + DANGER: %s" % mism[:5])
t0 = E.templates()[0]
chk("Dockerfile" in t0["f"] and "node" in E.render_template(t0, {"name": "a", "port": "1", "ver": "2"}), "template renders")
print("FAILS:", bad); sys.exit(1 if bad else 0)
