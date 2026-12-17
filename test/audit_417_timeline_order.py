"""Row 417: the runbook timeline shows step 1 above step 2, and nothing can re-sort it.

Row 417 came from two frames on 3.92.53 / 7f821a0a: the timeline showed `# 2  df -h /`
above `# 1  uname -a`, and the player under it said "step 2 of 2". The session log was in the
right order (`uname` t=1797440494.1, `df` t=1797440495.6), sorting was off, and the header's
sort indicator was still on Descending - a tree that was sorted once and kept the arrow. The
timeline numbers each row by its position, so any sort makes the number lie about the order.

  a  three steps are listed as 1, 2, 3, in the order they were recorded
  b  asking the tree to sort descending on the # column does not move a row
  c  the header carries no Descending indicator after a fill
  d  the rows themselves are the recorded commands, in order, so a re-order would be visible

    xvfb-run -a python3 test/audit_417_timeline_order.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_417_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt, QEventLoop, QTimer                     # noqa: E402
from PyQt5.QtWidgets import QApplication, QVBoxLayout, QWidget     # noqa: E402

app = QApplication([])
from zcode import zrunbook, runbookpanel                           # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


def settle(ms=60):
    """Let the event loop turn before reading the tree: the guide measured the order flipping
    AFTER show_timeline returned, inside the next event-loop turn (row 418). A test that reads
    the tree on the line after the call proves nothing about what the user sees."""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()
    pump()


CMDS = ["uname -a", "df -h /", "docker ps"]
# the exact two-line session the frames were shot from (20261216-190131), kept as a second case
FRAME_LOG = ('{"t": 1797440494.1242766, "exit": 0, "cwd": "/home/zeyad", "cmd": "uname -a"}\n'
             '{"t": 1797440495.640846, "exit": 0, "cwd": "/home/zeyad", "cmd": "df -h /"}\n')
os.makedirs(zrunbook.SESSIONS, exist_ok=True)
log = os.path.join(zrunbook.SESSIONS, "20261217-0417.jsonl")
t0 = time.time()
with open(log, "w", encoding="utf-8") as f:
    for i, c in enumerate(CMDS, 1):
        f.write(json.dumps({"t": t0 + i, "exit": 0, "cwd": "/home/zeyad", "cmd": c}) + "\n")

# the state the FIRST fill starts from: no sorting and no stale indicator (row 417's frames
# came from a first fill, so a test that only reads the second one proves nothing)
probe = runbookpanel.RunbookPanel(lambda: None, lambda p: None)
hdr = probe.timeline.header()
ck(not probe.timeline.isSortingEnabled(), "a fresh timeline has sorting off")
ck(hdr.sortIndicatorSection() < 0,
   "and carries no stale sort indicator before the first fill",
   "section %d order %d" % (hdr.sortIndicatorSection(), hdr.sortIndicatorOrder()))

host = QWidget()
lay = QVBoxLayout(host)
pan = runbookpanel.RunbookPanel(lambda: None, lambda p: None)
lay.addWidget(pan)
host.resize(1300, 800)
host.show()
pump()
pan.list.setCurrentRow(0)
pump()

tl = pan.timeline
ck(tl.topLevelItemCount() == len(CMDS), "the timeline holds the recorded steps",
   "%d rows for %d steps" % (tl.topLevelItemCount(), len(CMDS)))

settle()
nums = [tl.topLevelItem(i).text(0) for i in range(tl.topLevelItemCount())]
ck(nums == ["1", "2", "3"], "still 1, 2, 3 after the event loop turns", str(nums))
ck(nums == ["1", "2", "3"], "the steps are numbered 1, 2, 3 from the top down", str(nums))

heads = [tl.topLevelItem(i).text(1) for i in range(tl.topLevelItemCount())]
ck(all(CMDS[i] in heads[i] for i in range(len(CMDS))),
   "and each row is the command recorded at that position", str(heads))

ck(tl.header().sortIndicatorOrder() != Qt.DescendingOrder or tl.header().sortIndicatorSection() < 0,
   "the header carries no Descending indicator after a fill",
   "section %d order %d" % (tl.header().sortIndicatorSection(), tl.header().sortIndicatorOrder()))

# the move that produced the frames: a descending sort on the number column
tl.sortItems(0, Qt.DescendingOrder)
pump()
nums2 = [tl.topLevelItem(i).text(0) for i in range(tl.topLevelItemCount())]
ck(nums2 == ["1", "2", "3"], "a descending sort on the # column does not move a row", str(nums2))
ck(nums2[0] == "1" and CMDS[0] in tl.topLevelItem(0).text(1),
   "step 1 stays on top, so the number and the player agree")

# a second fill (a tab re-show or a Refresh), read after the event loop turns
pan.show_timeline()
settle()
nums3 = [tl.topLevelItem(i).text(0) for i in range(tl.topLevelItemCount())]
ck(nums3 == ["1", "2", "3"], "a second fill is still 1, 2, 3 after the event loop turns", str(nums3))
ck(tl.topLevelItem(0).text(1).endswith(CMDS[0]) or CMDS[0] in tl.topLevelItem(0).text(1),
   "and step 1 is still the command recorded first", tl.topLevelItem(0).text(1))

host.close()

# the frames' own session, first fill only: 1 must be on top without any refresh
log2 = os.path.join(zrunbook.SESSIONS, "20261216-190131.jsonl")
open(log2, "w", encoding="utf-8").write(FRAME_LOG)
host2 = QWidget()
lay2 = QVBoxLayout(host2)
pan2 = runbookpanel.RunbookPanel(lambda: None, lambda p: None)
lay2.addWidget(pan2)
host2.resize(1300, 800)
host2.show()
pump()
_row = [i for i in range(pan2.list.count()) if "20261216-190131" in pan2.list.item(i).text()]
ck(bool(_row), "the frames' session is listed by name", str([pan2.list.item(i).text()[:40] for i in range(pan2.list.count())])[:120])
pan2.list.setCurrentRow(_row[0] if _row else 0)
pump()
tl2 = pan2.timeline
settle()
first = [(tl2.topLevelItem(i).text(0), tl2.topLevelItem(i).text(1)) for i in range(tl2.topLevelItemCount())]
ck(len(first) == 2, "the frames' session lists its two steps", str(first))
ck(first and first[0][0] == "1", "on the FIRST fill, step 1 is on top - no refresh needed", str(first))
ck(first and "uname -a" in first[0][1], "and the row on top is the command recorded first", str(first))
pan2.show_timeline()          # the re-show the frames' bug appeared on
settle()
again = [(tl2.topLevelItem(i).text(0), tl2.topLevelItem(i).text(1)) for i in range(tl2.topLevelItemCount())]
ck(again and again[0][0] == "1", "and on a second fill of that session, step 1 is still on top", str(again))
host2.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
