# -*- coding: utf-8 -*-
"""A saved layout that names a tool that does not exist must not draw it.

The drop handler keys a tool it cannot find by id as "t:" + the tab text, so a tab
whose text was empty when the layout was saved comes back as a tool with nothing
behind it - a phantom entry in the group strip. The loader keeps the keys DEFAULTS
names and drops the rest, saying which ones.
"""
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtCore import QSettings  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import toolgroups as TG  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


real = None
for _i, _l, names in TG.DEFAULTS:
    if names:
        real = names[0]
        break

LAYOUT = json.dumps([
    {"id": "conv", "label": "Converters", "tools": [real, "t:", "no_such_tool"]},
    {"id": "data", "label": "Data", "tools": []},
])
st = QSettings("Zeyad", "Z Code")
st.setValue(TG.SET_LAYOUT, LAYOUT)
st.sync()

w = MainWindow()
w._offer_recovery = lambda: None
tg = w.tool_groups
keys = tg.all_keys()
check("the real tool in the saved layout is kept", real in keys, keys)
check("the phantom key 't:' is gone", "t:" not in keys, keys)
check("an unknown name is gone too", "no_such_tool" not in keys, keys)
check("the loader says what it dropped",
      "t:" in (tg.last_error or "") and "no_such_tool" in (tg.last_error or ""), tg.last_error)
# and the strip draws no empty tab for it
drawn = [tg.bar.tabText(i) for i in range(tg.bar.count())]
check("no group was invented", all(t.strip() for t in drawn), drawn)

st.remove(TG.SET_LAYOUT)
print("\n%d checks, %d failed" % (seen[0], len(fails)))
sys.exit(1 if fails else 0)
