import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import logos, langregistry as lr, dap, bashadapter
from zcode.fileicons import file_icon
f = 0
def ok(c, m):
    global f
    print(("ok  " if c else "FAIL"), m); f += (not c)
for stem in ("c", "cplusplus", "csharp", "python", "go", "rust", "git", "docker"):
    ok(logos.path_for(stem) is not None, "logo " + stem)
ok(open(logos.path_for("c")).read() != open(logos.path_for("cplusplus")).read(), "c != cpp")
ok(open(logos.path_for("csharp")).read() != open(logos.path_for("cplusplus")).read(), "cs != cpp")
for lic in ("LICENSE-devicon.txt", "LICENSE-simple-icons.md", "manifest.json"):
    ok(os.path.isfile(os.path.join(os.path.dirname(logos._dir()), lic)), "ships " + lic)
for n in ("a.py", "a.c", "a.cpp", "a.cs", "a.rs", "a.go", "a.zeroshell", "Dockerfile"):
    ic = file_icon(n, False, "Z Dark", 16)
    ok(not ic.isNull(), "icon " + n)
ok(lr.lang_for_path("x.zeroshell") == "bash", "zeroshell is bash lexer")
ok(".zeroshell" in dap.BASH_EXT and ".zeroshell" in bashadapter.BASH_EXT, "zeroshell debuggable")
print("fails=%d" % f); sys.exit(1 if f else 0)
