"""Row 114: why the seven zterminal U rows cannot be driven here, made checkable.

The row says zterminal.py stops on its second import with «ValueError: Namespace Vte not
available», and that both 2.91 and 2.90 are missing from the typelib directory. That was a
measurement written in prose; this turns it into a check that fails the day the environment
changes, so the row's reason cannot quietly stop being true.

Green means: the typelib is still absent, the import still fails with exactly that error, and
the app's own second import still stops there.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ZTERM = "/home/sandbox/zterminal/usr/lib/zterminal/zterminal.py"   # the sibling build, where the row measured it

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


# 1. both versions are refused by gi
for v in ("2.91", "2.90"):
    code = ("import gi\n"
            "try:\n"
            "    gi.require_version('Vte', '%s')\n"
            "    print('PRESENT')\n"
            "except ValueError as e:\n"
            "    print('ABSENT:' + str(e))\n" % v)
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    out = (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""
    check("Vte %s is still absent (%s)" % (v, out[:60]), out.startswith("ABSENT:"))

# 2. the typelib directory really has no Vte entry
gir = "/usr/lib/x86_64-linux-gnu/girepository-1.0"
if os.path.isdir(gir):
    entries = [n for n in os.listdir(gir) if n.lower().startswith("vte")]
    check("no Vte typelib in %s (%d entries scanned)" % (gir, len(os.listdir(gir))), entries == [])
else:
    check("the typelib directory exists", False, gir)

# 3. the app's own import stops with that error, not something else
if os.path.exists(ZTERM):
    code = ("import sys\n"
            "sys.argv=['zterminal']\n"
            "try:\n"
            "    g = {'__name__':'notmain', '__file__':%r}\n"
            "    exec(compile(open(%r, encoding='utf-8').read(), 'zterminal.py', 'exec'), g)\n"
            "    print('RAN')\n"
            "except SystemExit:\n"
            "    print('RAN')\n"
            "except Exception as e:\n"
            "    print('STOPPED:' + type(e).__name__ + ':' + str(e))\n" % (ZTERM, ZTERM))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=90)
    out = (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""
    check("zterminal.py still stops on the Vte import (%s)" % out[:70],
          out.startswith("STOPPED:") and "Vte" in out)
else:
    check("zterminal.py is in the tree", False, ZTERM)

print("\nFAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
