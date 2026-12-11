"""Row 251 frame: the «connections» label at readable type, same window and same zoom as r137.

Needs a server: /tmp/pg14/usr/lib/postgresql/14/bin/pg_ctl -D /tmp/pg250 -o "-p 5511 -k /tmp" start
    python3 test/frame_row20_pg_tree.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_pg_tree_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from framekit import _app, shoot               # noqa: E402

APP = _app()
from zcode.dbclient import DBPanel, save_conns, load_conns   # noqa: E402

CFG = {"name": "zprobe", "type": "PostgreSQL", "host": "127.0.0.1", "port": "5511",
       "user": "sandbox", "db": "zprobe", "password": ""}


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        APP.processEvents()
        time.sleep(0.01)


panel = DBPanel()
panel.resize(780, 720)
panel.show()
pump(0.6)
save_conns([CFG])                     # the tree's loader reads the saved list, not the item
panel._passwords["zprobe"] = ""
panel.tree.set_connections(load_conns())
conn = panel.tree.connection_item("zprobe")
conn.setExpanded(True)
pump(2.0)


def find(text, parent=None):
    base = parent if parent is not None else panel.tree.invisibleRootItem()
    stack = [base.child(i) for i in range(base.childCount())]
    while stack:
        it = stack.pop(0)
        if text in it.text(0):
            return it
        stack.extend(it.child(i) for i in range(it.childCount()))
    return None


def expand(text, parent=None, wait=1.6):
    it = find(text, parent)
    if it is None:
        return None
    it.setExpanded(True)
    pump(wait)
    return it


def dump(item, depth=0, out=None):
    out = [] if out is None else out
    for i in range(item.childCount()):
        ch = item.child(i)
        out.append("  " * depth + ch.text(0))
        dump(ch, depth + 1, out)
    return out


def walk(item):
    out = []
    for i in range(item.childCount()):
        ch = item.child(i)
        out.append(ch)
        out.extend(walk(ch))
    return out


# expand everything, level by level, until the tree stops growing
for _round in range(8):
    before = len(walk(panel.tree.invisibleRootItem()))
    for it in walk(panel.tree.invisibleRootItem()):
        if not it.isExpanded() and it.childCount():
            it.setExpanded(True)
    pump(1.2)
    if len(walk(panel.tree.invisibleRootItem())) == before:
        break

# keep only what this frame proves: Sequences and Users & Roles
for label in ("Tables", "Views", "Routines", "Functions", "Triggers", "Types",
              "Materialized views", "Extensions", "Columns", "Keys", "Constraints", "Indexes"):
    for it in walk(panel.tree.invisibleRootItem()):
        if it.text(0).startswith(label) and it.isExpanded():
            it.setExpanded(False)
pump(0.8)
# give the tree the room it needs and put the two groups on screen together
from PyQt5.QtWidgets import QSplitter                # noqa: E402
for sp in panel.findChildren(QSplitter):
    sp.setSizes([560, 600])
pump(0.6)
target = None
for it in walk(panel.tree.invisibleRootItem()):
    if it.text(0).startswith("Sequences"):
        target = it
if target is not None:
    panel.tree.scrollToItem(target)
    panel.tree.setCurrentItem(target)
pump(0.8)

lines = dump(panel.tree.invisibleRootItem())
print("tree:")
for l in lines:
    print("   " + l)
seen = "\n".join(lines)
print("sequence node found: %s" % ("order_seq" in seen))
print("roles found: %s" % (("zreader" in seen) and ("sandbox" in seen)))

geo = panel.frameGeometry()
info = shoot(lambda: panel, "ar", "/downloads/reports/r138-connlabel-legible-ar.png",
             size=(780, 720), title="Z Code - Database Studio: the connections label at readable type")
from PIL import Image                          # noqa: E402
im = Image.open(info["path"])
im.crop((max(0, geo.x()), max(0, geo.y()),
         min(im.width, geo.x() + geo.width()), min(im.height, geo.y() + geo.height()))).save(info["path"])
print("frame %s %s" % (info["capture"], info["path"]))
# the same crop, at the same 7x, as the before picture (r137-connlabel-zoom.png)
from PIL import Image as _I                       # noqa: E402
_im = _I.open(info["path"])
_box = (600, 62, 790, 100)
_c = _im.crop(_box)
_c.resize((_c.width * 7, _c.height * 7), _I.LANCZOS).save("/downloads/reports/r138-connlabel-zoom.png")
print("zoom crop %s at 7x -> r138-connlabel-zoom.png" % (_box,))
sys.exit(0 if ("order_seq" in seen and "zreader" in seen and info["capture"] == "scrot") else 1)
