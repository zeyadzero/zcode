"""Row 202 -- the digest's exclusions and size caps are on screen, and skipped files are named.

Before this: the exclusion list and both caps were constants in the module, and the status said
only how many files were skipped, never which. Now the panel carries an extra-exclusions box and
two cap spinners, and build_digest names the skipped files.

Run: xvfb-run -a python3 test/test_rows_202_digest_controls.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import repodigest as rd  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


root = tempfile.mkdtemp(prefix="repo202b-")
try:
    os.makedirs(os.path.join(root, "src"))
    os.makedirs(os.path.join(root, "docs"))
    open(os.path.join(root, "README.md"), "w").write("# hi\n")
    open(os.path.join(root, "src", "app.py"), "w").write("print(1)\n")
    open(os.path.join(root, "docs", "guide.md"), "w").write("guide\n")
    open(os.path.join(root, "big.txt"), "w").write("x" * 5000)

    # default: nothing excluded, all four text files in
    text, st = rd.build_digest(root)
    check("202 default keeps every text file", st["files"], 4)
    check("202 default names nothing skipped", st["skipped_names"], [])

    # the user's own exclusion, from the box on screen
    text, st = rd.build_digest(root, exclude=["*.md"])
    check("202 an extra exclusion drops the .md files", st["files"], 2)
    check("202 and the excluded files are named", sorted(st["skipped_names"]),
          ["README.md", "docs/guide.md"])
    check("202 the reason is 'excluded'", st["reasons"].get("excluded"), 2)
    check("202 an excluded file is not in the digest", "README.md" not in text.split("## files")[1], True)

    # a path-shaped pattern
    text, st = rd.build_digest(root, exclude=["docs/*"])
    check("202 a folder pattern drops that folder", st["files"], 3)
    check("202 the folder's file is named", st["skipped_names"], ["docs/guide.md"])

    # the per-file cap, from the spinner (KB -> bytes)
    text, st = rd.build_digest(root, max_file=1024)
    check("202 the per-file cap skips the 5000-byte file", st["files"], 3)
    check("202 the capped file is named", st["skipped_names"], ["big.txt"])
    check("202 the reason says too big", st["reasons"].get("too big"), 1)

    # the digest cap
    text, st = rd.build_digest(root, max_total=1)
    check("202 the digest cap stops at zero files", st["files"], 0)
    check("202 the digest cap counts the rest", st["capped"], 4)

    # the panel really carries the controls
    from zcode.repodigest import RepoDigest
    pan = RepoDigest()
    has = [hasattr(pan, "excl_e"), hasattr(pan, "max_file_kb"), hasattr(pan, "max_total_kb")]
    check("202 the panel has the exclusions box and both caps", has, [True, True, True])
    pan.excl_e.setText("*.md, docs/*")
    check("202 the box reads back what was typed", pan.excl_e.text(), "*.md, docs/*")
    pan.max_file_kb.setValue(2)
    check("202 the file cap is 2 KB on screen", pan.max_file_kb.value(), 2)
    pan.max_total_kb.setValue(64)
    check("202 the digest cap is 64 KB on screen", pan.max_total_kb.value(), 64)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
