# -*- coding: utf-8 -*-
"""Row 217: «up ✓ | شغّال ✓» and «down ✗ | واقف ✗» on screen, from a real TCP probe.

The pair is produced by MultiServerPanel._ping_all, which shells out to a real
`</dev/tcp/host/port` probe. This listens on a real local port for the up row and points
the down row at a closed one, then reads the cell text in both languages.
"""
import os
import socket
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.multiserver import MultiServerPanel
from zcode.i18n import apply_language


def clean(t):
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c"):
        t = t.replace(m, "")
    return t


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


listener = socket.socket()
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", 0))
listener.listen(5)
up_port = listener.getsockname()[1]
dead_port = free_port()          # bound then closed: nothing listens there


def drive(lang):
    panel = MultiServerPanel()
    apply_language(panel, lang, app)
    panel.resize(800, 300)
    panel.show()
    app.processEvents()
    panel.table.setRowCount(0)
    panel._append_row({"name": "live", "host": "127.0.0.1", "user": "u", "port": up_port})
    panel._append_row({"name": "dead", "host": "127.0.0.1", "user": "u", "port": dead_port})
    app.processEvents()
    panel._ping_all()
    deadline = time.time() + 20
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.05)
        cells = [panel.table.item(r, 4).text() for r in (0, 1)]
        if all(c.strip() not in ("", "?", "…") for c in cells):
            break
    app.processEvents()
    cells = [clean(panel.table.item(r, 4).text()) for r in (0, 1)]
    panel.close()
    return cells


AR_UP, AR_DOWN, EN_UP, EN_DOWN = "شغّال ✓", "واقف ✗", "up ✓", "down ✗"

for lang in ("ar", "en"):
    up, down = drive(lang)
    print("   %s: live row -> %r   dead row -> %r" % (lang, up, down))
    if lang == "ar":
        check("ar: a listening port reads شغّال ✓", AR_UP in up, up)
        check("ar: a closed port reads واقف ✗", AR_DOWN in down, down)
        check("ar: the English half is not on screen in Arabic mode",
              "up ✓" not in up and "down ✗" not in down, (up, down))
    else:
        check("en: a listening port reads up ✓", EN_UP in up, up)
        check("en: a closed port reads down ✗", EN_DOWN in down, down)
        check("en: the Arabic half is not on screen in English mode",
              AR_UP not in up and AR_DOWN not in down, (up, down))

listener.close()
print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
