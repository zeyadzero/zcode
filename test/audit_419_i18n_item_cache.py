"""Row 419: a tree that is cleared and refilled keeps its own texts when the language is applied.

Row 418's cause was here, not in the runbook panel. apply_language() cached each tree item's
original text in a dict keyed by id(item). PyQt hands a newly built item the address of a freed
one, so after clear() + refill the new rows found the OLD rows' texts under their own addresses
and were rewritten with them - two rows swapped their contents, with no model signal and no sort,
~32ms after the fill, on the first event-loop turn. It looked like a timeline that reorders
itself, and any probe added to the panel changed the address layout and hid it.

  a  two rows with different texts keep their own texts after the language is applied twice
  b  after clear() + two NEW rows with different texts, each row shows its own text, not the
     text of the row that used to live at its address
  c  the same holds for a list widget (the path that was already keyed by row)
  d  switching language and back returns every row to its own original text

    xvfb-run -a python3 test/audit_419_i18n_item_cache.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_419_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import (QApplication, QTreeWidget, QTreeWidgetItem, QListWidget,  # noqa: E402
                             QListWidgetItem, QWidget, QVBoxLayout)

app = QApplication([])
from zcode import i18n                                                # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def texts(tw):
    return [tw.topLevelItem(i).text(0) for i in range(tw.topLevelItemCount())]


tw = QTreeWidget()
tw.setColumnCount(2)
tw.setHeaderLabels(["#", "step"])
for num, cmd in (("1", "uname -a"), ("2", "df -h /")):
    tw.addTopLevelItem(QTreeWidgetItem([num, cmd]))
host = QWidget()
hl = QVBoxLayout(host)
hl.addWidget(tw)
host.show()
app.processEvents()

i18n.apply_language(host, "en", app, walk_tops=False)
app.processEvents()
ck(texts(tw) == ["1", "2"], "two rows keep their own texts after one language pass", str(texts(tw)))
i18n.apply_language(host, "en", app, walk_tops=False)
app.processEvents()
ck(texts(tw) == ["1", "2"], "and after a second pass", str(texts(tw)))

# the move that produced row 418: clear the tree and build NEW rows with different texts
tw.clear()
for num, cmd in (("1", "free -m"), ("2", "docker ps")):
    tw.addTopLevelItem(QTreeWidgetItem([num, cmd]))
app.processEvents()
ck(texts(tw) == ["1", "2"], "the new rows start with their own texts", str(texts(tw)))

i18n.apply_language(host, "en", app, walk_tops=False)
app.processEvents()
second = [tw.topLevelItem(i).text(1) for i in range(tw.topLevelItemCount())]
ck(second == ["free -m", "docker ps"],
   "after clear + refill, each row still shows its OWN text, not the freed row's", str(second))

# d) a round trip must come back to the same texts
i18n.apply_language(host, "ar", app, walk_tops=False)
app.processEvents()
i18n.apply_language(host, "en", app, walk_tops=False)
app.processEvents()
round_trip = [tw.topLevelItem(i).text(1) for i in range(tw.topLevelItemCount())]
ck(round_trip == ["free -m", "docker ps"], "a language round trip returns every row to its own text",
   str(round_trip))

# the mechanism itself, deterministically: the originals live on the items, not in a dict keyed
# by a memory address. The swap needs PyQt to reuse a freed address, which this harness cannot
# force on every run - so the mechanism is asserted, and the behaviour above guards it.
ck(not hasattr(tw, "_i18n_items"),
   "the tree carries no id()-keyed text cache any more")
_role = getattr(i18n, "_ORIG_ROLE", -99999)
role_ok = all(tw.topLevelItem(i).data(c, _role) is not None
              for i in range(tw.topLevelItemCount()) for c in range(tw.topLevelItem(i).columnCount()))
ck(role_ok, "each row keeps its own original text on the item, column by column")

# the same cycle many times: the collision needs PyQt to hand a new item the address of a freed
# one, which does not happen on every pass - so one pass proves nothing
swapped = []
for k in range(40):
    tw.clear()
    for num, cmd in (("1", "cmd-a-%d" % k), ("2", "cmd-b-%d" % k)):
        tw.addTopLevelItem(QTreeWidgetItem([num, cmd]))
    app.processEvents()
    i18n.apply_language(host, "en", app, walk_tops=False)
    app.processEvents()
    got = [tw.topLevelItem(i).text(1) for i in range(tw.topLevelItemCount())]
    if got != ["cmd-a-%d" % k, "cmd-b-%d" % k]:
        swapped.append((k, got))
ck(not swapped, "40 clear-and-refill cycles, every row keeps its own text", str(swapped[:3]))

# c) the list widget path
lw = QListWidget()
for t in ("alpha", "beta"):
    lw.addItem(QListWidgetItem(t))
lhost = QWidget()
ll = QVBoxLayout(lhost)
ll.addWidget(lw)
lhost.show()
app.processEvents()
i18n.apply_language(lhost, "en", app, walk_tops=False)
lw.clear()
for t in ("gamma", "delta"):
    lw.addItem(QListWidgetItem(t))
app.processEvents()
i18n.apply_language(lhost, "en", app, walk_tops=False)
app.processEvents()
lst = [lw.item(i).text() for i in range(lw.count())]
ck(lst == ["gamma", "delta"], "a refilled list keeps its own texts too", str(lst))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
