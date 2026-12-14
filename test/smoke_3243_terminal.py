"""Real programs inside the emulator over a real PTY: bash, vim, htop, less, nano."""
import os
import sys, time, tempfile
home = tempfile.mkdtemp(prefix="zc-term-")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = home + "/.config"
open(home + "/.bashrc", "w").write("PS1='$ '\n")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.terminal import PtyTerminal
from zcode.theme import THEMES
fails = []
def chk(c, m):
    if not c: fails.append(m); print("FAIL", m)
def pump(s=.3, cond=None, limit=8):
    t = time.time()
    while time.time() - t < (limit if cond else s):
        app.processEvents(); time.sleep(0.01)
        if cond and cond(): return True
    return cond() if cond else True
t = PtyTerminal(cwd=home, shell="bash", shell_path="/bin/bash")
t.resize(900, 500); t.show(); pump(1)
v = t.view
txt = v.toPlainText
def typ(s): t.write(s.encode())
def run(cmd, wait=None, limit=8):
    typ(cmd + "\r")
    return pump(.5, (lambda: wait in txt()) if wait else None, limit)
chk(pump(.5, lambda: "$" in txt(), 8), "prompt appears")
run("echo $((6*7))", "42")
chk("42" in txt(), "bash arithmetic")
run("printf '\\033[31mRED\\033[0m \\033[1;32mBOLDGREEN\\033[0m \\033[38;2;10;20;30mTRUE\\033[0m\\n'", "RED BOLDGREEN")
rows = [v._line(r) for r in range(v._total())]
found = {}
for ln in rows:
    s = "".join(ln[x].data for x in range(v.cols) if x in ln)
    if "RED BOLD" in s:
        i = s.index("RED"); found["red"] = ln[i].fg; j = s.index("BOLDGREEN"); found["g"] = (ln[j].fg, ln[j].bold)
        k = s.index("TRUE"); found["t"] = ln[k].fg
chk(found.get("red") == "red", "SGR red: %s" % found)
chk(found.get("g") == ("green", True), "SGR bold green: %s" % found)
chk(found.get("t") == "0a141e", "truecolor: %s" % found)
run("echo 'مرحبا ✓ héllo'", "héllo")
chk("مرحبا" in txt() and "✓" in txt(), "unicode")
# size reporting
run("stty size", "%d %d" % (v.rows, v.cols))
chk("%d %d" % (v.rows, v.cols) in txt(), "stty size matches view %dx%d" % (v.cols, v.rows))
t.resize(700, 330); pump(.8)
run("stty size", "%d %d\n" % (v.rows, v.cols)); pump(.5)
chk(txt().count("%d %d" % (v.rows, v.cols)) >= 1, "resize reaches the shell %dx%d" % (v.cols, v.rows))
# history + completion
run("echo AAA111", "AAA111"); typ("\x1b[A"); pump(.4); typ("\r"); pump(.6)
chk(txt().count("AAA111") >= 3, "Up-arrow recalls the last command (%d)" % txt().count("AAA111"))
typ("ls /usr/shar\t"); pump(.8)
chk("ls /usr/share/" in txt(), "Tab completion"); typ("\x03"); pump(.4)
# Ctrl+C
typ("sleep 30\r"); pump(.5); typ("\x03"); pump(.6)
run("echo AFTERINT", "AFTERINT"); chk("AFTERINT" in txt(), "Ctrl+C interrupts sleep")
# bracketed paste
chk(v.screen.bracketed, "readline enabled bracketed paste")
before = txt().count("PASTED77")
v._paste_text("echo PASTED77"); pump(.5)
chk(txt().count("PASTED77") == before + 1, "paste is not executed until Enter")
typ("\r"); pump(.6); chk(txt().count("PASTED77") >= before + 2, "then runs on Enter")
# scrollback
run("seq 1 300", "300"); pump(.5)
chk(len(v._hist()) > 100, "scrollback kept (%d)" % len(v._hist()))
v.scroll = 50; v.update(); pump(.1); chk(v._top_row() < v._total() - v.rows, "scrolled back"); v.scroll = 0
# selection + copy
v.sel = ((0, 0), (0, 5)); chk(isinstance(v.selected_text(), str), "selection text")
# vim: alternate screen, editing, restore
main_marker = "MARK_BEFORE_VIM"
run("echo " + main_marker, main_marker)
f = home + "/t.txt"
run("vim -u NONE -N %s" % f, None); chk(pump(.5, lambda: v.screen.alt, 6), "vim enters alternate screen")
pump(.8); chk("~" in txt() or "t.txt" in txt(), "vim draws its UI")
typ("ihello vim\x1b"); pump(.5); chk("hello vim" in txt(), "vim shows typed text")
typ(":wq\r"); chk(pump(.5, lambda: not v.screen.alt, 6), "vim leaves alternate screen")
chk(main_marker in txt(), "screen restored after vim")
chk(os.path.isfile(f) and "hello vim" in open(f).read(), "vim saved the file")
# less
run("seq 1 200 > %s/n.txt; less %s/n.txt" % (home, home), None); chk(pump(.5, lambda: v.screen.alt, 6), "less alt screen")
typ(" "); pump(.5); chk("21" in txt() or "40" in txt(), "less pages with space"); typ("q"); chk(pump(.5, lambda: not v.screen.alt, 6), "less exits")
# htop
run("htop", None); chk(pump(.5, lambda: v.screen.alt, 8), "htop alt screen"); pump(1.5)
chk("PID" in txt() or "CPU" in txt() or "Mem" in txt(), "htop draws: " + txt()[:60].replace("\n", " "))
typ("q"); chk(pump(.5, lambda: not v.screen.alt, 8), "htop quits")
# nano
run("nano -I %s/nn.txt" % home, None); chk(pump(.5, lambda: v.screen.alt, 6), "nano alt screen"); pump(.8)
chk("GNU nano" in txt() or "^X" in txt(), "nano draws"); typ("\x18"); pump(.8)
chk(not v.screen.alt, "nano exits with Ctrl+X")
# theme colours
for th in ("Z Dark", "Nord", "Z Light"):
    t.set_colors(th); chk(v.bg.name().lower() == THEMES[th]["term_bg"].lower(), "bg follows " + th)
# shell exit leaves the tab usable
typ("exit\r"); pump(1); chk(t.master_fd is None, "exit closes the PTY, tab stays")
t.shutdown()
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail: the runner reads the exit
# code, so a broken terminal would have counted as a pass forever
sys.exit(1 if fails else 0)
