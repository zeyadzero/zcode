# -*- coding: utf-8 -*-
"""Row 76, findability: the server-features page is a tab you can find.

The marking already existed, but only as the first sub-tab inside Cloud - so a
user looking for sync, collab or publish had no tab to look in. The page now
also stands on its own in the hub, next to Cloud. This test builds the real
window and asks the tab bar, not the source: is there a top-level tab, is it
next to Cloud, does the label follow the language switch, and is the widget
behind it the same class as the Cloud sub-tab (one implementation, not two)?
"""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="r76tab_")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
from zcode import cloudpanel as C  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1500, 950)
w.show()
w.tools_dock.show()
t0 = time.time()
while time.time() - t0 < 2.5:
    app.processEvents()
    time.sleep(0.05)

tt = w.tools_tabs


def tab_of(name):
    """The tab whose page carries this tool name.

    Tool tabs are lazy since 14 Dec (_defer_tool): the tab bar holds a placeholder that
    carries zc_tool_name, and the real page is swapped in on first open. Asking
    tt.indexOf(getattr(w, name)) therefore looks for an object the tab bar never held.
    """
    for i in range(tt.count()):
        pg = tt.widget(i)
        if getattr(pg, "zc_tool_name", None) == name:
            return i
    return -1


page = getattr(w, "server_features_panel", None)
check("the hub has a server-features page object", page is not None, page)

idx = tab_of("server_features_panel")
check("that page is a top-level tab, not only a sub-tab", idx >= 0, "index %d of %d" % (idx, tt.count()))
check("the tab bar really shows %d tool tabs" % tt.count(), tt.count() >= 58, tt.count())

# one implementation: the standalone tab and the Cloud sub-tab are the same class
sub = getattr(getattr(w, "cloud_panel", None), "server", None)
check("the Cloud sub-tab still exists", sub is not None, sub)
if page is not None and sub is not None:
    check("both are the same class, so they cannot drift", type(page) is type(sub),
          "%s vs %s" % (type(page).__name__, type(sub).__name__))
    check("the standalone page is a ServerFeaturesPage", isinstance(page, C.ServerFeaturesPage),
          type(page).__name__)

# next to Cloud, because that is where someone looks for sync/collab/publish
cloud_idx = tt.indexOf(getattr(w, "cloud_panel", None)) if hasattr(w, "cloud_panel") else -1
check("Cloud is a top-level tab", cloud_idx >= 0, cloud_idx)
if idx >= 0 and cloud_idx >= 0:
    check("the server-features tab sits next to Cloud", abs(idx - cloud_idx) == 1,
          "cloud %d, server %d" % (cloud_idx, idx))

# the label follows the language switch, in the tab bar itself
w.set_language("en")
t0 = time.time()
while time.time() - t0 < 0.8:
    app.processEvents()
    time.sleep(0.05)
idx = tab_of("server_features_panel")
en_label = tt.tabText(idx) if idx >= 0 else ""
check("the English tab says Server features", "Server features" in en_label, en_label)

w.set_language("ar")
t0 = time.time()
while time.time() - t0 < 0.8:
    app.processEvents()
    time.sleep(0.05)
idx = tab_of("server_features_panel")
ar_label = tt.tabText(idx) if idx >= 0 else ""
check("the Arabic tab says ميزات السيرفر", "ميزات السيرفر" in ar_label, ar_label)
check("the English label is gone from the Arabic tab", "Server features" not in ar_label, ar_label)

# selecting the tab alone shows the page - Cloud is not opened on the way
idx = tt.indexOf(page) if page is not None else -1
if idx >= 0:
    tt.setCurrentIndex(idx)
    t0 = time.time()
    while time.time() - t0 < 0.8:
        app.processEvents()
        time.sleep(0.05)
    check("selecting the tab shows that page", tt.currentWidget() is page, type(tt.currentWidget()).__name__)

# and the page it shows is the live page, not a frozen copy: five filled rows,
# and the words change with the language instead of staying in one of them
states = C.server_states()
check("the measurement lists five parts", len(states) == 5, len(states))
rows = getattr(page, "rows", []) if page is not None else []
check("the page carries five rows", len(rows) == 5, len(rows))
if len(rows) == 5:
    ar_names = [name.text() for name, _s, _n in rows]
    ar_states = [st.text() for _n, st, _nd in rows]
    check("every part has a name", all(x.strip() for x in ar_names), ar_names)
    check("every state line is filled", all(x.strip() for x in ar_states), ar_states)
    check("the five parts are distinct", len(set(ar_names)) == 5, ar_names)
    w.set_language("en")
    t0 = time.time()
    while time.time() - t0 < 0.8:
        app.processEvents()
        time.sleep(0.05)
    en_names = [name.text() for name, _s, _n in rows]
    en_states = [st.text() for _n, st, _nd in rows]
    check("the page re-renders in English, not a frozen Arabic copy", en_names != ar_names, en_names)
    check("the state lines follow the language too", en_states != ar_states, en_states[:1])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
