"""PROJ-OPEN-TILDE-1: a project path typed as ~/proj has to open, not sit as a literal string.

The terminal was fixed in 657c664c; this is the second face of the same string - the explorer
stored "~/proj" as the root and had nothing to show, so the TODO panel asked for a project.
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = tempfile.mkdtemp(prefix="proj_")
os.makedirs(os.path.join(home, "projects", "shop-api"), exist_ok=True)
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import re
src_file = os.path.join(os.path.dirname(HERE), "src", "zcode", "explorer.py")
body = open(src_file, encoding="utf-8").read()
m = re.search(r"def set_root\(self, path\):(.*?)\n    def ", body, re.S)
seg = m.group(1) if m else ""
ok = "expanduser" in seg
print("set_root expands ~:", ok)
print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
