"""One honest summary line for every test in this directory.

0.9.303: several tests printed a number that said nothing about the work they
did. ui_table_test printed "0 missing of 0 English literals" on a clean run
(the denominator counted only the failures), menu_popdown_test printed
"2 green" for a single assertion, and packaging_test printed only the failures
so a run that checked nothing read like a pass.

Every test now ends with:

    NAME: <n> check(s), <m> failed, exit <code>

and a test that performed zero checks exits 1. A gate that examines nothing is
not a pass, it is a broken gate.

usage (inside a test):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _gate
    sys.exit(_gate.finish("ui_table_test", checks, failures))
"""


def finish(name, checks, failures, extra=""):
    checks = int(checks)
    failures = int(failures)
    if checks == 0:
        print("%s: 0 check(s) - NOTHING WAS EXAMINED, so this run cannot pass"
              % name)
        print("%s: 0 check(s), 0 failed, exit 1" % name)
        return 1
    if failures > checks:
        failures = checks
    if extra:
        print(extra)
    print("%s: %d check(s), %d failed, exit %d"
          % (name, checks, failures, 1 if failures else 0))
    return 1 if failures else 0
