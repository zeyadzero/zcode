"""Row 71: the dependency installer plans from real error text and runs for real.

The install half is exercised end to end into a throwaway --target directory,
so the test proves the subprocess path without touching the app's own
environment. The apt half must refuse to run.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import depinstall as D  # noqa: E402

fails = []
ran = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


# 1. a real traceback line
p = D.plan_for("ModuleNotFoundError: No module named 'requests'")
check("traceback -> pip requests", p is not None and p.kind == "pip" and p.package == "requests", repr(p))

# 2. the app's own bilingual hint shape (errors.py)
p = D.plan_for("شغّل: pip install numpy | run: pip install numpy")
check("panel hint -> pip numpy", p is not None and p.package == "numpy", repr(p))

# 3. a dotted submodule installs its top-level package
p = D.plan_for("No module named 'yaml.composer'")
check("submodule -> top-level", p is not None and p.package == "yaml", repr(p))

# 4. apt plans exist but are never run
p = D.plan_for("sudo apt-get install -y graphviz")
check("apt plan parsed", p is not None and p.kind == "apt" and p.needs_root, repr(p))
started = []
real_popen = D.subprocess.Popen
D.subprocess.Popen = lambda *a, **k: started.append(a) or real_popen(*a, **k)
rc, tail = D.run(p)
D.subprocess.Popen = real_popen
check("apt refused, nothing started", rc is None and not started and "sudo apt-get install" in tail, tail)

# 5. nothing to plan
check("garbage -> None", D.plan_for("hello world") is None)

# 6. the real install path, into a throwaway target
target = tempfile.mkdtemp(prefix="depinstall-")
lines = []
try:
    plan = D.plan_pip("six", target=target)
    check("pip command uses this interpreter", plan.command[0] == sys.executable and plan.command[1:4] == ["-m", "pip", "install"], plan.text)
    rc, tail = D.run(plan, on_line=lines.append, timeout=300)
    check("pip rc == 0", rc == 0, tail)
    check("output streamed to on_line", len(lines) > 0, "%d lines" % len(lines))
    check("six landed in the target", os.path.exists(os.path.join(target, "six.py")), target)
    check("verify() sees it from the target", D.verify("six", target=target))
finally:
    shutil.rmtree(target, ignore_errors=True)

# 7. verify() says no for something absent
check("verify() false for absent module", not D.verify("definitely_not_a_real_module_zzz"))

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
