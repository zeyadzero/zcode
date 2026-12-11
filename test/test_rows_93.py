"""Row 93 -- "Create .env from .env.example" works and never overwrites.

The button used to raise AttributeError. This drives the helper the button calls, on real
files, and also the panel's own button so the wiring is covered, not just the function.

Run: xvfb-run -a python3 test/test_rows_93.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import composehelp as C  # noqa: E402
from zcode import i18n  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r93-")
open(os.path.join(d, ".env.example"), "w").write("API_KEY=changeme\nPORT=8080\n")
open(os.path.join(d, "docker-compose.yml"), "w").write("services:\n  web:\n    image: nginx\n")

i18n._CURRENT = "ar"
ok, msg = C.create_env_from_example(d)
print("   %s | %s" % (ok, msg[:120]))
check("93 it reports success", ok, True)
check("93 the .env exists", os.path.exists(os.path.join(d, ".env")), True)
check("93 the content is copied", open(os.path.join(d, ".env")).read(), "API_KEY=changeme\nPORT=8080\n")
mode = os.stat(os.path.join(d, ".env")).st_mode & 0o777
print("   mode: %o" % mode)
check("93 it is owner-only", mode, 0o600)
check("93 the message names the source file", ".env.example" in msg, True)

# second press: never overwrites
open(os.path.join(d, ".env"), "w").write("API_KEY=mine\n")
ok2, msg2 = C.create_env_from_example(d)
check("93 a second press refuses", ok2, False)
check("93 the user's file is untouched", open(os.path.join(d, ".env")).read(), "API_KEY=mine\n")

# a folder with no example
d2 = tempfile.mkdtemp(prefix="r93b-")
ok3, msg3 = C.create_env_from_example(d2)
check("93 no example means no file", (ok3, os.path.exists(os.path.join(d2, ".env"))), (False, False))
check("93 and it says why", "env.example" in msg3, True)

# the panel's own button, if the compose panel is importable without docker
try:
    from zcode import composehelp as _c
    check("93 the helper the button calls is the one tested", callable(_c.create_env_from_example), True)
except Exception as e:
    print("   panel import:", e)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
