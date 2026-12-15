#!/usr/bin/env python3
"""A serial profile must not carry the ssh profile's fields (row 191).

0.9.316 measured: pick an ssh profile (prod-web), switch the type to serial,
type a new name and Save - and ssh.json gets jump, forwards, startup and x11
from the profile before it. "startup" then ran as a command on a serial
connection. The form hid those rows for serial but never cleared them, and
_save wrote them whatever the type was.

Needs a display. Writes into a throwaway HOME.
exit 0 = the serial profile is clean and the ssh profile still saves its own
fields, 1 = one of the two is wrong.
"""
import os
import sys
import tempfile
import time

os.environ["HOME"] = tempfile.mkdtemp(prefix="zt-serial-")
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk  # noqa: E402
import zterminal as ZT  # noqa: E402

fails = 0


def pump(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(2.0)
d = ZT.SSHDialog(app.win)
d.show_all()
pump(0.8)

# an ssh profile, fully filled in
d.ptype.set_active_id("ssh")
pump(0.2)
d.name.set_text("prod-web")
d.host.set_text("root@prod.example")
d.key.set_text("/tmp/id_ed25519")
d.jump.set_text("root@jumphop.example")
d.forwards.set_text("8080:localhost:80")
d.startup.set_text("echo ready")
d.keepalive.set_text("30")
d.x11.set_active(True)

# switch the type: the ssh-only rows have to be emptied, not just hidden
d.ptype.set_active_id("serial")
pump(0.4)
left = [d.key.get_text(), d.jump.get_text(), d.forwards.get_text(),
        d.keepalive.get_text(), d.password.get_text(), d.startup.get_text()]
check(all(x == "" for x in left),
      "switching to serial clears key/jump/forwards/keepalive/password/startup (left: %r)" % (left,))
check(not d.x11.get_active(), "the X11 toggle is off after switching to serial")

d.name.set_text("hand-serial")
d.host.set_text("/dev/ttyUSB0")
d.port.set_text("115200")
d._save(None)
pump(0.4)
p = d.profiles.get("hand-serial") or {}
check(bool(p), "the serial profile was saved (%r)" % (p,))
leaked = [k for k in ("key", "jump", "forwards", "keepalive", "x11",
                      "agent_forward", "agent_forward_trusted", "password")
          if k in p]
check(not leaked, "no ssh-only field leaked into the serial profile (%s)" % leaked)
check("serial_mode" in p, "the serial fields are still saved (%r)" % (p,))

# and an ssh profile still keeps its own fields
d.ptype.set_active_id("ssh")
pump(0.3)
d.name.set_text("prod-2")
d.host.set_text("root@prod2.example")
d.key.set_text("/tmp/id2")
d.jump.set_text("root@hop2")
d.forwards.set_text("9000:localhost:90")
d.keepalive.set_text("15")
d._save(None)
pump(0.4)
q = d.profiles.get("prod-2") or {}
check(q.get("jump") == "root@hop2" and q.get("key") == "/tmp/id2"
      and q.get("forwards") == "9000:localhost:90" and q.get("keepalive") == "15",
      "an ssh profile still saves key/jump/forwards/keepalive (%r)" % (q,))

print("serial_profile: %d check(s), %d failed, exit %d"
      % (6, fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
