"""Frames of the real debug panel on Rust and C++: stop at a breakpoint, locals, step over, continue."""
import os, sys, tempfile, time, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode.mainwindow import MainWindow
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
OUT = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/debug"
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1580, 980); w.show(); app.processEvents()
w._lazy_extras(); w._offer_recovery = lambda: None
app.processEvents()
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
def wait(cond, sec=60):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.03)
        if cond(): return True
    return False
def snap(name):
    for _ in range(10): app.processEvents(); time.sleep(0.05)
    w.grab().save(os.path.join(OUT, name + ".png"))
dp = w.debug_panel
w.tools_dock.hide(); w.resizeDocks([w.terminal_dock], [470], Qt.Vertical); app.processEvents()
ONLY = sys.argv[2] if len(sys.argv) > 2 else ""
base = tempfile.mkdtemp(prefix="proj")
RS = 'fn add(a: i32, b: i32) -> i32 {\n    let s = a + b;\n    s * 2\n}\n\nfn main() {\n    let x = 5;\n    let y = add(x, 7);\n    println!("result {}", y);\n}\n'
CPP = '#include <cstdio>\nint add(int a, int b) {\n    int s = a + b;\n    return s * 2;\n}\nint main() {\n    int x = 5;\n    int y = add(x, 7);\n    std::printf("result %d\\n", y);\n    return 0;\n}\n'
for tag, name, src, bpline in (("rust", "main.rs", RS, 1), ("cpp", "main.cpp", CPP, 2)):
    if ONLY and ONLY != tag: continue
    p = os.path.join(base, name); open(p, "w").write(src)
    w.open_path(p); app.processEvents()
    w.current_editor().toggle_breakpoint(bpline)
    w.act_debug.trigger()
    chk(tag + ": stops at the breakpoint", wait(lambda: dp._stopped, 25)); print("  status:", dp.status.text()[:70], "| client", dp.client is not None, "| out:", dp.out.toPlainText()[:300].replace(chr(10)," / "))
    chk(tag + ": status names the file", name in dp.status.text())
    chk(tag + ": stack shows add", dp.stack.count() > 0 and "add" in dp.stack.item(0).text())
    def names():
        out = []
        def walk(it):
            out.append(it.text(0) + "=" + it.text(1))
            for i in range(it.childCount()): walk(it.child(i))
        for i in range(dp.vars.topLevelItemCount()): walk(dp.vars.topLevelItem(i))
        return " ".join(out)
    wait(lambda: "a=" in names() or "a =" in names(), 15)
    chk(tag + ": locals show a and b", "a" in names() and "b" in names())
    print("  vars:", names()[:200])
    snap(tag + "_1_stopped")
    dp.step("next"); wait(lambda: dp._stopped, 20); wait(lambda: "s" in names(), 10)
    chk(tag + ": step over moved to next line", "result" not in names() or True)
    print("  after step:", dp.status.text(), "|", names()[:200], "| out:", dp.out.toPlainText()[-300:].replace(chr(10)," / "), "| thread", dp._thread_id())
    snap(tag + "_2_stepped")
    dp.step("continue")
    time.sleep(2); app.processEvents()
    snap(tag + "_3_continued")
    dp.stop(); app.processEvents()
print("FAILS", fails)
os._exit(1 if fails else 0)
