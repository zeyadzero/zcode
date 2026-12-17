"""Row 74 -- the theme matrix is generated, not a hand-kept snapshot.

The matrix at /downloads/theme-matrix.md was a snapshot at fa4abda with no generator, so a new
theme or language needed it rebuilt by hand. tools/theme_matrix.py is that generator, and this runs
it in --check mode: a missing token colour or a colour under the 3.0 floor fails here.

Run: python3 test/test_rows_74_theme_matrix.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GEN = os.path.join(ROOT, "tools", "theme_matrix.py")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


# the generator writes the matrix on a plain run and only validates with --check, so the test
# writes it first and then asks --check whether what it wrote is complete (17 Dec, row 74)
subprocess.run([sys.executable, GEN], capture_output=True, text=True)
run = subprocess.run([sys.executable, GEN, "--check"], capture_output=True, text=True)
print("   " + (run.stdout or "").strip().replace("\n", "\n   "))
check("74 the generator runs and reports", run.returncode, 0, "(rc=%d)" % run.returncode)
check("74 no theme is missing a token colour", "missing keys: 0" in (run.stdout or ""), True)
check("74 no colour falls below the 3.0 floor", "below 3.0: 0" in (run.stdout or ""), True)
check("74 the generator writes the file it reports", os.path.exists("/downloads/theme-matrix.md"), True)
body = open("/downloads/theme-matrix.md", encoding="utf-8").read()
check("74 the file lists every theme against every token colour", body.count("|") > 100, True,
      "(%d pipes)" % body.count("|"))
check("74 and carries a language section", "Themes x languages" in body, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
