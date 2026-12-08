#!/usr/bin/env python3
"""smoke_3908: flags offered while typing a shell command come from the machine's own page (row 212)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import completion as C
F = []
def check(n, c, extra=""):
    print(("ok  " if c else "FAIL") + " " + n + ("  " + extra if extra else ""))
    if not c: F.append(n)
flags = [s.insert for s in C.shell_flag_suggestions("tar --e")]
labels = [s.label for s in C.shell_flag_suggestions("tar --e")]
check("a flag prefix after a real command offers that command's flags", bool(flags), str(labels[:4]))
check("the offered flags come from tar's own page", any(l.startswith("--exclude") for l in labels), str(labels[:6]))
check("insert is only the rest of the flag", all((not i.startswith("-")) and i for i in flags), str(flags[:4]))
check("a plain word offers nothing from man (no waiting on a page)", C.shell_flag_suggestions("tar file") == [])
check("a lone dash offers nothing", C.shell_flag_suggestions("tar -") == [])
check("an unknown command is quiet, not an exception", C.shell_flag_suggestions("nosuchcmd_zz --e") == [])
check("a second command after a pipe still resolves", bool(C.shell_flag_suggestions("ls | grep --c")), str([s.label for s in C.shell_flag_suggestions("ls | grep --c")][:3]))
# the editor's own entry point still works for shell and for other languages
check("code_suggestions(bash) returns the flags for a flag prefix",
      any(getattr(s, "kind", "") == "flag" for s in C.code_suggestions("bash", "tar --e", set())))
check("code_suggestions(python) is untouched by this",
      not any(getattr(s, "kind", "") == "flag" for s in C.code_suggestions("python", "import o", set())))
print("FAILURES:" if F else "ALL CHECKS PASSED", F or "")
sys.exit(1 if F else 0)
