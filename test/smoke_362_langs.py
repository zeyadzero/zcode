"""3.62.0: Java and PHP are real languages in the editor (lexer, comment key), and Ctrl+F5 knows how to run them."""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode import langregistry as L
from zcode.mainwindow import RUN_CMD, MainWindow
from PyQt5.QtWidgets import QApplication
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
for f, lang in (("A.java", "java"), ("a.php", "php"), ("a.ts", "js"), ("a.cxx", "cpp"), ("a.cjs", "js")):
    chk("%s -> %s" % (f, lang), L.lang_for_path(f) == lang)
for ext in (".java", ".php", ".ts", ".cxx", ".cjs"):
    chk("run command exists for " + ext, ext in RUN_CMD)
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1200, 800); w.show(); app.processEvents()
d = tempfile.mkdtemp()
jp = os.path.join(d, "Hi.java"); open(jp, "w").write('public class Hi {\n  public static void main(String[] a) {\n    System.out.println("hi java");\n  }\n}\n')
w.open_path(jp); app.processEvents()
ed = w.current_editor()
chk("java file gets a syntax lexer", ed.lexer() is not None)
chk("java language label is java", ed.lang == "java")
pp = os.path.join(d, "a.php"); open(pp, "w").write('<?php\n// note\necho "hi";\n')
w.open_path(pp); app.processEvents()
chk("php file gets a syntax lexer", w.current_editor().lexer() is not None)
# the run commands really run
r = subprocess.run(RUN_CMD[".java"].format(f=jp), shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
chk("java run command prints", b"hi java" in r.stdout)
if shutil.which("tsc") and shutil.which("node"):
    tp = os.path.join(d, "t.ts"); open(tp, "w").write("const n: number = 41;\nconsole.log('ts ' + (n + 1));\n")
    r = subprocess.run(RUN_CMD[".ts"].format(f=tp), shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    chk("ts run command prints", b"ts 42" in r.stdout)
if shutil.which("php"):
    r = subprocess.run(RUN_CMD[".php"].format(f=pp), shell=True, stdout=subprocess.PIPE, timeout=30)
    chk("php run command prints", b"hi" in r.stdout)
else:
    print("note: php not installed here - php run command not executed")
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
