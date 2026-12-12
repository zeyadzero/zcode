"""Row 272: switching the language three times must land on exactly the text it started with.

The defect behind row 272 is that widgets built after the language was applied keep their
first language. The tempting fix - translate on every walk - brings the opposite risk: a text
translated twice, or an English half left behind after ar -> en -> ar. So this measures the
round trip instead of trusting the code: snapshot Arabic, go en, ar, en, ar, and compare.

Data changes on its own (a status line polled every few seconds), so only the texts that were
already stable across two snapshots in the same language are compared. That keeps the test
about the language and not about the clock.
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-272-")

from PyQt5.QtWidgets import (QApplication, QLabel, QAbstractButton, QHeaderView)

app = QApplication([])
from zcode.mainwindow import MainWindow

w = MainWindow(None)
w.resize(1400, 900)
w.show()


def pump(n=20):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


def snapshot():
    """Widget objects themselves, not their ids: a rebuilt panel reuses ids, and comparing
    ids made a fresh widget look like a changed one."""
    seen = []
    for widget in w.findChildren((QLabel, QAbstractButton)):
        seen.append(("text", widget, None, widget.text()))
    for h in w.findChildren(QHeaderView):
        model = h.model()
        if model is None:
            continue
        for i in range(h.count()):
            seen.append(("header", h, i, str(model.headerData(i, h.orientation()) or "")))
    return seen


def alive(entry):
    kind, obj, idx, _ = entry
    try:
        obj.objectName()
    except RuntimeError:
        return False
    return True


pump(50)
w.set_language("ar")
pump(40)
ar1 = snapshot()
pump(20)
ar2 = snapshot()
by_obj = {}
for kind, obj, idx, txt in ar2:
    by_obj[(kind, obj, idx)] = txt
stable = []
for entry in ar1:
    kind, obj, idx, txt = entry
    if txt and by_obj.get((kind, obj, idx)) == txt:
        stable.append(entry)
print("  widgets measured: %d, stable across two Arabic snapshots: %d" % (len(ar1), len(stable)))

for cycle in range(3):
    w.set_language("en")
    pump(25)
    w.set_language("ar")
    pump(25)

final = snapshot()
after = {}
for kind, obj, idx, txt in final:
    after[(kind, obj, idx)] = txt
diffs = []
gone = 0
for kind, obj, idx, txt in stable:
    if not alive((kind, obj, idx, txt)):
        gone += 1
        continue
    now = after.get((kind, obj, idx))
    if now != txt:
        diffs.append((kind, txt, now))
print("  after three ar -> en -> ar round trips: %d differ, %d rebuilt away" % (len(diffs), gone))
for kind, a, b in diffs[:10]:
    print("     %-14s %r -> %r" % (kind, a[:60], (b or "")[:60]))

# the walk itself replaces widgets, so identity is not the question: the question is whether
# any Arabic text the window had before the round trip is gone after it
before = {t for _, _, _, t in ar1 if t} & {t for _, _, _, t in ar2 if t}
after_texts = {t for _, _, _, t in final if t}
missing = sorted(before - after_texts)
print("  Arabic texts before: %d, gone after the round trip: %d" % (len(before), len(missing)))
for t in missing[:10]:
    print("     gone: %r" % t[:70])

# a widget emptied to "" was replaced by the rebuild and its text lives on the new object;
# a widget whose text became a different non-empty text is the real double-translation bug
changed = [d for d in diffs if (d[2] or "").strip()]
rebuilt = len(diffs) - len(changed)
print("  emptied by a rebuild (text lives on a new widget): %d" % rebuilt)

fails = []
if changed:
    fails.append("%d texts came back different" % len(changed))
if missing:
    fails.append("%d Arabic texts vanished" % len(missing))
print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
