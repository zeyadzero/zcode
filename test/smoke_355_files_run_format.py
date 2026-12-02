import os, sys, tempfile, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from zcode.formatter import format_text, format_css, format_html
h, note = format_text('<div><p>a</p><img src="x"></div>', "a.html")
chk(h == '<div>\n  <p>a</p>\n  <img src="x">\n</div>\n', "html indents, void tags don't nest")
c, _ = format_text("a,b{x:1;y:2}", "a.css")
chk(c == "a, b {\n  x: 1;\n  y: 2;\n}\n", "css one rule per line")
chk(format_text('{"a":1}', "a.json")[0] == '{\n  "a": 1\n}\n', "json pretty")
bad, note = format_text("{nope", "a.json")
chk(bad == "{nope" and note.startswith("not formatted"), "bad json left unchanged with reason")
chk(format_text("x  \n\n", "a.sh")[0] == "x\n", "other types: whitespace only")
from PyQt5.QtWidgets import QApplication
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode.mainwindow import MainWindow
proj = tempfile.mkdtemp(); sub = os.path.join(proj, "src"); os.makedirs(sub)
other = tempfile.mkdtemp()
open(sub + "/a.py", "w").write("import os\nprint(os.getcwd())\n")
open(other + "/b.py", "w").write("print(1)\n")
w = MainWindow(proj)
chk(w._run_cwd(sub + "/a.py") == proj, "run cwd = project root for nested file")
chk(w._run_cwd(other + "/b.py") == other, "file outside project runs in its own folder")
n0 = w.terminal.tabs.count()
w.open_folder(other)
w.open_folder(proj)
chk(w.terminal.tabs.count() == n0, "switching projects opens no extra bash tabs")
chk(w.terminal.cwd == proj, "terminal follows the open project")
# explorer actions
ex = w.explorer
f = os.path.join(proj, "x.txt"); open(f, "w").write("l1\nl2\n")
info = ex.file_info(f)
chk(info["lines"] == 2 and info["type"] == "file" and info["size"] == 6, "properties: size/lines/type")
chk(ex.rename(f, "y.txt") == os.path.join(proj, "y.txt") and os.path.exists(proj + "/y.txt"), "rename")
chk(ex.delete(proj + "/y.txt", confirmed=False) is False and os.path.exists(proj + "/y.txt"), "delete declined keeps file")
chk(ex.delete(proj + "/y.txt", confirmed=True) and not os.path.exists(proj + "/y.txt"), "delete confirmed removes")
opened = []
ex.file_open.connect(opened.append)
idx = ex.model.index(sub + "/a.py")
ex.tree.clicked.emit(idx)
chk(opened == [sub + "/a.py"], "single click opens file")
# format document in the editor
p = os.path.join(proj, "page.html"); open(p, "w").write("<div><p>a</p></div>")
w.open_path(p); ed = w.current_editor()
chk(w.format_document() is True and ed.text() == "<div>\n  <p>a</p>\n</div>\n", "format document rewrote buffer")
ed.undo()
chk(ed.text() == "<div><p>a</p></div>", "format is one undo step")
chk("format_doc" in w._shortcut_objs, "Shift+Alt+F registered")
print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
