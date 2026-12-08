"""The plugins folder must not keep a demo plugin after a suite run.

smoke_31 clicks "Create sample", which writes hello_plugin.py into the real plugins
folder. Left behind, that shows up as a "مثال" tab in Zeyad's tools with no
explanation and he is the one who has to ask what it is. So: this check fails while a
demo plugin is sitting in the folder, and names it. Real plugins are left alone - the
check looks for the demo, not for "any file".
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import zcode.plugins as p

DEMO_MARKERS = ("Hello sample", "عينة: تاب عداد كلمات")
found = []
if os.path.isdir(p.PLUGIN_DIR):
    for f in sorted(os.listdir(p.PLUGIN_DIR)):
        if not f.endswith(".py"):
            continue
        path = os.path.join(p.PLUGIN_DIR, f)
        try:
            head = open(path, encoding="utf-8", errors="replace").read(400)
        except OSError:
            continue
        if f == "hello_plugin.py" or any(m in head for m in DEMO_MARKERS):
            found.append(f)
print("plugins dir:", p.PLUGIN_DIR)
print("demo plugins left behind:", found or "none")
print("FAILS:", found or "none")
sys.exit(1 if found else 0)
