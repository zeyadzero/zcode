"""Row 231 -- an error raised inside a library says so, instead of reading like our own message.

The row's remaining item: errors coming up from third-party libraries were shown as the library's
raw text with nothing saying where they came from. errors.origin_line() now decides whether any
frame of ours is involved and, when none is, opens the message with a bilingual line naming the
library.

Run: xvfb-run -a python3 test/test_rows_231_external_origin.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


from zcode import errors  # noqa: E402

# 1. an error raised entirely inside a library
d = tempfile.mkdtemp(prefix="r231-")
lib = os.path.join(d, "fakelib.py")
open(lib, "w", encoding="utf-8").write(
    "def boom():\n    raise ValueError('library said no')\n")
sys.path.insert(0, d)
import fakelib  # noqa: E402

try:
    fakelib.boom()
except ValueError as e:
    ext = e
line = errors.origin_line(ext)
print("   external line: %r" % line)
check("231 a library error is named as one", "external library" in line, True)
check("231 and the library is named", "fakelib" in line, True)
check("231 it is bilingual", "|" in line, True)

# 2. an error raised inside our own code is not called external
try:
    errors.parse_errors(123)      # raises inside errors.py: a frame of ours is in the traceback
except Exception as e:
    mine = e
check("231 our own error carries no library line", errors.origin_line(mine), "")
check("231 and no origin either", errors.external_origin(mine), "")

# 3. an exception with no traceback is not guessed at
bare = ValueError("never raised")
check("231 a bare exception is not guessed at", errors.origin_line(bare), "")

# 4. the crash surface really prepends it
src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "main.py"), encoding="utf-8").read()
check("231 the crash message uses it", "origin_line(exc)" in src, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
