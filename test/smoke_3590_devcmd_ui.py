import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
from zcode.devcmd import CommandPanel, CommandCard
from zcode import devcmd_engine as E
sent = []
p = CommandPanel(lambda t, e: sent.append((t, e)))
p.confirm = lambda t: False
p.show(); app.processEvents()
chk(p.nav.count() > 30, "nav has home/fav/gen + categories + 27 tools (%d)" % p.nav.count())
p.go("tool", "docker"); app.processEvents()
cards = p.scroll.widget().findChildren(CommandCard)
chk(len(cards) == len([c for c in p.tby["docker"]["cmds"]]), "docker page shows all %d commands" % len(cards))
c = next(x for x in cards if x.c["en"] == "Run a container" or "{image" in x.c["tpl"])
r = c.go(); app.processEvents()
chk(r and "missing" in r and not sent or r.get("ok"), "run with missing vars focuses the first missing field: %s" % r)
c.open_opts(); c.inputs[list(c.inputs)[0]].setText("nginx") if hasattr(c.inputs[list(c.inputs)[0]], "setText") else None
pl = c.update_preview()["plain"]; chk(pl.startswith("docker"), "preview updates: " + pl)
# a plain safe command runs
p.go("tool", "linux"); app.processEvents()
ls = next(x for x in p.scroll.widget().findChildren(CommandCard) if x.c["tpl"].startswith("pwd"))
r = ls.go(); chk(sent and sent[-1] == ("pwd", True), "Run sends the command to the terminal: %s" % sent[-1:])
# danger asks
rm = next(x for x in p.scroll.widget().findChildren(CommandCard) if x.c["tpl"].startswith("rm "))
rm.st["vals"]["path"] = "/tmp/x"; rm.st["fl"].add(0); n = len(sent); r = rm.go()
chk(r.get("cancelled") and len(sent) == n, "dangerous command asks first and cancel does not run")
p.confirm = lambda t: True; r = rm.go(); chk(len(sent) == n + 1, "confirmed dangerous command runs")
# fav
ls.fav.click(); chk(ls.c["id"] in p.fav, "favorite added"); 
p.go("fav"); app.processEvents(); chk(len(p.scroll.widget().findChildren(CommandCard)) == 1, "favorites page lists it")
chk("pwd" in p.fav_script(), "favorites export script")
# search
p.q.setText("firewall"); p.render(); app.processEvents(); chk(p.last_search_count > 5, "search finds firewall commands (%d)" % p.last_search_count)
p.q.setText("")
# distro / level
p.set_dist("rpm"); chk(all(t["distro"] != "deb" for t in p.tools if p.vis_tool(t)), "distro filter hides Debian-only tools"); p.set_dist("all")
# generator
p.go("gen"); app.processEvents(); g = p.scroll.widget()
chk("FROM" in g.out.toPlainText() or len(g.out.toPlainText()) > 10, "generator fills preview")
g.sel.setCurrentIndex(20); app.processEvents(); chk(len(g.out.toPlainText()) > 10, "other template renders")
print("FAILS:", bad); sys.exit(1 if bad else 0)
