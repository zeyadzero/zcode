"""Row 71: the run path says an install offer is waiting, and only when one is.

The error panel already shows the offer with no click, but someone watching the
run output has no way to know. The announcement must appear exactly where an
install is really on offer - a plain failed run stays quiet, or the panel turns
into noise people stop reading.
"""
import ast, io, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import errors

fails = 0


def check(cond, msg):
    global fails
    if not cond:
        print("FAIL " + msg)
        fails += 1


def run(code):
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    return r.stderr


missing = run("import requests_missing_for_demo")
plain = run("def f(:\n    pass")

errs = errors.parse_errors(missing)
check(bool(errs), "a real failing import produced no parsed errors at all")
offer = getattr(errors, "install_offer", None)
check(offer is not None, "errors has no install_offer(), so the run path cannot announce anything")
if offer is not None:
    check(offer(errs) == "requests_missing_for_demo",
          "offer for a missing module is %r, expected the module name" % (offer(errs),))
    plain_errs = errors.parse_errors(plain)
    check(bool(plain_errs), "the plain failure produced no parsed errors, so this check proves nothing")
    check(offer(plain_errs) == "",
          "a plain syntax failure still announces an install: %r" % (offer(plain_errs),))
    check(offer([]) == "", "an empty error list still announces an install")

# the run path must actually call it, and only inside the branch that has errors
src = io.open(os.path.join(ROOT, "src", "zcode", "mainwindow.py"), encoding="utf-8").read()
tree = ast.parse(src)
called = False
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == "_run_capture_done":
        called = any(isinstance(n, ast.Attribute) and n.attr == "install_offer" for n in ast.walk(node))
check(called, "_run_capture_done never calls errmod.install_offer, so nothing is announced")

print("%d checks, %d failed" % (7, fails))
sys.exit(1 if fails else 0)
