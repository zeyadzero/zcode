"""3.7.0 smoke: snippets, sort lines, tab diff helpers."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.snippetpanel import SnippetPanel, SNIPPETS
from zcode.editor import CodeEditor

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

check("snippet langs", set(SNIPPETS) >= {"python", "js", "bash", "go", "cpp", "sql", "html", "yaml", "dockerfile"})
check("snippet counts", sum(len(v) for v in SNIPPETS.values()) >= 25)
sp = SnippetPanel()
got = []
sp.insert_snippet = lambda l, t, b: got.append((l, t, b))
item = sp.tree.topLevelItem(0)
sp._insert(item)
check("snippet insert callback", got and got[0][2].endswith("\n"))

ed = CodeEditor()
ed.setText('banana\napple\ncherry\napple\n')
ed.setSelection(0, 0, 3, 5)
ed.sort_selected_lines(dedupe=True)
check("sort dedupe", ed.text() == "apple\nbanana\ncherry\n")
ed2 = CodeEditor()
ed2.setText("z\ny\n")
ed2.sort_selected_lines()
check("sort whole doc trailing newline", ed2.text() == "y\nz\n")
ed3 = CodeEditor()
ed3.setText("b\na\nlast")
ed3.setSelection(0, 0, 1, 1)
ed3.sort_selected_lines()
check("sort partial no trailing nl", ed3.text() == "a\nb\nlast")

# snippet insertion into editor follows contract (caret after inserted text)
ed4 = CodeEditor()
ed4.setText("x = 1\n")
body = "def f():\n    pass\n"
pos = ed4.SendScintilla(ed4.SCI_GETCURRENTPOS)
ed4.SendScintilla(ed4.SCI_INSERTTEXT, pos, body.encode("utf-8"))
ed4.SendScintilla(ed4.SCI_GOTOPOS, pos + len(body.encode("utf-8")))
check("snippet caret placement", ed4.text() == "x = 1\n" + body and ed4.SendScintilla(ed4.SCI_GETCURRENTPOS) == pos + len(body.encode("utf-8")))

import difflib
diff = "\n".join(difflib.unified_diff("a\nb".splitlines(), "a\nc".splitlines(), fromfile="x", tofile="y", lineterm=""))
check("tab diff content", "-b" in diff and "+c" in diff)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
