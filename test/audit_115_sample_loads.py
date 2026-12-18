#!/usr/bin/env python3
"""Row 115: "Create a sample" really loads the sample, in the same session.

The old button wrote hello_plugin.py and left it dormant: the tab only appeared after a
disable/enable toggle or a restart, and the text on the screen said "restart Z Code to load
it". The text was not the bug - the behaviour was. _sample() now writes the file and loads it
through the same _enable path the bundled install uses.

    xvfb-run -a python3 test/audit_115_sample_loads.py
    ZC_MUTATE_115=1 xvfb-run -a python3 test/audit_115_sample_loads.py    # must go red

The mutation writes the file and stops there, which is exactly the code before the fix.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc_115_")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QTabWidget       # noqa: E402

app = QApplication([])

from zcode import plugins                                   # noqa: E402

MUT = os.environ.get("ZC_MUTATE_115", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    # before the fix: write the file, load nothing
    def _sample_old(self):
        path = os.path.join(plugins.PLUGIN_DIR, "hello_plugin.py")
        if not os.path.exists(path):
            plugins.write_sample()
            self._msg_text = "sample created: hello_plugin.py"
        self.rebuild()
    plugins.PluginManagerWidget._sample = _sample_old

SAMPLE = os.path.join(plugins.PLUGIN_DIR, "hello_plugin.py")
api = plugins.PluginAPI("")
api.entries = {}
strip = QTabWidget()
w = plugins.PluginManagerWidget(api, [], tools_tabs=strip)
app.processEvents()

before = strip.count()
w._sample()
app.processEvents()

# 1. the file is there
ck(os.path.exists(SAMPLE), "1 the sample file was written", SAMPLE)

# 2. it is loaded in this session: the api has its tab and the strip shows it
ck(bool(api.entries.get("hello_plugin.py")), "2 the plugin is loaded into the api",
   "entries=%r" % (list(api.entries.get("hello_plugin.py") or []),))
ck(strip.count() > before, "3 the tab strip gained the sample's tab",
   "tabs %d -> %d" % (before, strip.count()))
titles = [strip.tabText(i) for i in range(strip.count())]
ck(any(("Hello" in t) or ("مثال" in t) for t in titles), "3b the tab carries the sample's title",
   "; ".join(titles))

# 4. no error was recorded, and the message says loaded rather than "restart"
ck(not w.errors, "4 the sample loaded without errors", "%r" % (w.errors,))
ck("loaded" in w._msg_text or "حُمّلت" in w._msg_text or "حمّلت" in w._msg_text,
   "4b the message says it loaded", w._msg_text[:80])

# 5. a second press does not add the tab again
count_once = strip.count()
w._sample()
app.processEvents()
ck(strip.count() == count_once, "5 a second press adds no duplicate tab",
   "%d -> %d" % (count_once, strip.count()))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
