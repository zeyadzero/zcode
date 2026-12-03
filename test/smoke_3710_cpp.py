"""3.71.0: C/C++ first-class support regression. Drives the real UI:
every C/C++ extension maps to the cpp language with a real lexer and
auto-close pairs; the custom completion popup opens on a keyword prefix;
live lint flags broken code; Format Document runs the real (bundled)
clang-format; the official logos resolve per extension."""
import os, sys, tempfile, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode import langregistry, livelint, formatter, logos

d = tempfile.mkdtemp()
w = MainWindow(d)
w.resize(1200, 800)
w.show()
for _ in range(20):
    app.processEvents()

EXTS = [".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh"]
for ext in EXTS:
    rec = langregistry.lang_for_path("/x/demo" + ext)
    chk("extension %s maps to cpp" % ext, rec == "cpp", str(rec))
for ext, want in ((".c", "c"), (".h", "c"), (".cpp", "cplusplus"), (".cc", "cplusplus"),
                  (".cxx", "cplusplus"), (".hpp", "cplusplus"), (".hh", "cplusplus")):
    got = logos.stem_for_file("demo" + ext, ext, "cpp")
    chk("official logo %s -> %s" % (ext, want), got == want, str(got))

src = os.path.join(d, "demo.cpp")
open(src, "w").write('#include <iostream>\n\nint main() {\n    std::cout << "hi" << std::endl;\n    return 0;\n}\n')
w.open_path(src)
for _ in range(30):
    app.processEvents()
ed = w.tabs.currentWidget()
chk("lang is cpp", getattr(ed, "lang", None) == "cpp", str(getattr(ed, "lang", None)))
chk("lexer attaches", ed.lexer() is not None and "CPP" in type(ed.lexer()).__name__, type(ed.lexer()).__name__ if ed.lexer() else "None")
chk("auto-close pairs set", getattr(ed, "PAIRS", {}).get("{") == "}")
chk("tab icon present", not w.tabs.tabIcon(w.tabs.currentIndex()).isNull())

ed.setCursorPosition(ed.lines() - 1, ed.lineLength(ed.lines() - 1))
ed.SendScintilla(ed.SCI_NEWLINE)
for ch in "vec":
    QTest.keyClicks(ed, ch)
    app.processEvents()
time.sleep(0.4)
app.processEvents()
chk("completion popup opens on keyword prefix", ed.has_active_completion())
ed._popup.hide_popup()

bad = "int main() {\n  int x = ;\n  if (x > 0 {\n  return x;\n"
lints = livelint.lint_text("cpp", bad, src)
chk("live lint flags broken cpp", bool(lints), str(lints)[:80])
lints_c = livelint.lint_text("cpp", "int f( {\n", os.path.join(d, "x.c"))
chk("live lint flags broken c", bool(lints_c), str(lints_c)[:80])

messy = "int main( ){int x=1;if(x>0){x++;}return x;}"
ed.setText(messy)
app.processEvents()
new, note = formatter.format_text(messy, src)
chk("format uses clang-format", note == "clang-format", note)
chk("clang-format fixes brace style", "int main() {" in new and "if (x > 0) {" in new, repr(new[:60]))
new2, note2 = formatter.format_text(messy, os.path.join(d, "x.c"))
chk("clang-format also for .c", note2 == "clang-format" and "int main() {" in new2, note2)
binp = formatter._clang_format_bin()
chk("clang-format binary available (bundled or system)", binp is not None, str(binp))

print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
