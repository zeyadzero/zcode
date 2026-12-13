# -*- coding: utf-8 -*-
"""Row 201: the folders the map skips are the owner's to set, not a constant.

The scan used to carry one hard-coded list, so a repo whose third-party code
lives in `extern` or `third_party` was read as part of its architecture. This
test builds a real tree on disk, scans it three ways, and asks the page for the
folders it skipped.
"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


tree = tempfile.mkdtemp(prefix="repo201_")
for rel in ("app/main.py", "app/util.py", "extern/lib.py", "third_party/x.py",
            "node_modules/dep/index.js", ".git/config"):
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write("import app.util\n")

from zcode import repoarch as _RA  # noqa: E402
from zcode.repoarch import scan, scan_target  # noqa: E402

# read defensively: the pre-fix code has no such name, and the test has to fail
# on the missing behaviour, not die at import
DEFAULT_EXCLUDE = getattr(_RA, "DEFAULT_EXCLUDE", None)

base = scan(tree)
base_mods = [n for n, _c in base["modules"]]
check("the defaults still skip node_modules", "node_modules" not in base_mods, base_mods)
check("a dot folder is always skipped", not any(m.startswith(".") for m in base_mods), base_mods)
check("extern is read by default, which is the defect", "extern" in base_mods, base_mods)

try:
    extra = scan(tree, exclude=["extern", "third_party"])
except TypeError:
    extra = scan(tree)
extra_mods = [n for n, _c in extra["modules"]]
check("the owner's folders are skipped when he names them",
      "extern" not in extra_mods and "third_party" not in extra_mods, extra_mods)
check("and the rest of the tree is still read", "app" in extra_mods, extra_mods)

try:
    t2 = scan_target(tree, exclude=["extern"])
except TypeError:
    t2 = scan_target(tree)
check("scan_target passes the list through",
      "extern" not in [n for n, _c in t2["modules"]], [n for n, _c in t2["modules"]])

app = QApplication = None
from PyQt5.QtWidgets import QApplication as _QApp  # noqa: E402
_qapp = _QApp.instance() or _QApp([])
from zcode.repoarchui import RepoArchPage  # noqa: E402

page = RepoArchPage()
check("the page has a field for extra folders", hasattr(page, "skip_e"), dir(page)[:10])
if hasattr(page, "skip_e"):
    page.path_e.setText(tree)
    page.skip_e.setText("extern, third_party")
    ok = page.draw()
    check("the page draws with the owner's list", bool(ok), page.status.text())
    names = list(page.scene.boxes)
    check("no box for the skipped folder",
          not any("extern" in n or "third_party" in n for n in names), names[:8])
    check("the app's own module is drawn", any("app" in n for n in names), names[:8])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
