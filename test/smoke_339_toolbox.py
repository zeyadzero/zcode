"""smoke_339: Toolbox tab - time tools, URL, YAML/JSON/TOML convert, validate."""
import os, sys, json, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

FAILS = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)

from zcode import toolbox as tb

# cron_next
runs = tb.cron_next("*/15 9-17 * * 1-5", 3,
                    base=datetime.datetime(2026, 12, 2, 8, 50))  # Wed
check("cron: 3 runs", len(runs) == 3)
check("cron: first at 09:00", runs[0].hour == 9 and runs[0].minute == 0)
check("cron: 15-min steps", (runs[1] - runs[0]).seconds == 900)
try:
    tb.cron_next("61 * * * *")
    check("cron: bad range raises", False)
except ValueError:
    check("cron: bad range raises", True)
try:
    tb.cron_next("* * *")
    check("cron: 3 fields raises", False)
except ValueError:
    check("cron: 3 fields raises", True)

# epoch logic sanity
dt = datetime.datetime(2026, 1, 1, 0, 0)
ts = int(dt.timestamp())
check("epoch roundtrip", datetime.datetime.fromtimestamp(ts) == dt)

# toml mini writer
out = tb.toml_dumps({"name": "z", "n": 3, "ok": True, "tbl": {"a": "x"}})
check("toml: has scalar", "name = " in out and "n = 3" in out)
check("toml: has section", "[tbl]" in out)
check("toml: bool lower", "ok = true" in out)
if tb._toml_loads:
    back = tb._toml_loads(out)
    check("toml: roundtrip", back["name"] == "z" and back["tbl"]["a"] == "x")
else:
    check("toml: roundtrip (no reader, skipped)", True)

# URL encode/decode via page functions (pure urllib)
from urllib.parse import quote, unquote
check("url enc", unquote(quote("a b&c=d", safe="")) == "a b&c=d")

# JSON validate subset via ValidatePage._mini_check (needs QWidget? no - plain fn)
class Fake:  # call unbound without constructing widget
    pass
mini = tb.ValidatePage._mini_check
schema = {"type": "object", "required": ["name"],
          "properties": {"name": {"type": "string"},
                         "tags": {"type": "array", "items": {"type": "integer"}}}}
check("mini: valid doc", mini({"name": "x", "tags": [1, 2]}, schema) == [])
errs = mini({"tags": [1, "no"]}, schema)
check("mini: missing required", any("required" in e for e in errs))
check("mini: bad item type", any("[1]" in e for e in errs))
check("mini: enum", mini("b", {"enum": ["a"]}) != [])

# yaml present?
check("yaml available", tb.yaml is not None)


# ---- GUI: construct panels offscreen and exercise real actions ----
import tempfile, shutil
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
_home = tempfile.mkdtemp()
os.environ["HOME"] = _home
os.environ["XDG_CONFIG_HOME"] = os.path.join(_home, ".config")
app = QApplication.instance() or QApplication([])

from zcode.toolbox import ToolboxPanel
from zcode.diffpanel import DiffPanel, compare_folders
from zcode.snippetpanel import SnippetTabsPanel, TEMPLATES, CHEATSHEET_AR

tp = ToolboxPanel()
check("toolbox: 4 sub-tabs", tp.tabs.count() == 4)
tp.time_page.cron.setText("0 9 * * 1")
tp.time_page.cron_n.setValue(3)
tp.time_page.cron_runs()
out = tp.time_page.out.toPlainText()
check("toolbox: cron UI output", "09:00" in out and out.count("\n") == 2)
tp.url_page.src.setPlainText("a b&c")
tp.url_page.do_enc()
check("toolbox: url encode UI", tp.url_page.dst.toPlainText() == "a%20b%26c")
tp.convert_page.src.setPlainText('{"name": "z", "n": 3}')
tp.convert_page.frm.setCurrentText("JSON")
tp.convert_page.to.setCurrentText("YAML")
tp.convert_page.convert()
check("toolbox: json->yaml UI", "name: z" in tp.convert_page.dst.toPlainText())
tp.convert_page.to.setCurrentText("TOML")
tp.convert_page.convert()
check("toolbox: json->toml UI", 'name = "z"' in tp.convert_page.dst.toPlainText())
tp.validate_page.doc.setPlainText('{"name": 5}')
tp.validate_page.schema.setPlainText('{"type":"object","required":["name"],"properties":{"name":{"type":"string"}}}')
tp.validate_page.validate()
check("toolbox: validate catches type", "valid" != tp.validate_page.out.toPlainText().strip())
tp.validate_page.doc.setPlainText('{"name": "z"}')
tp.validate_page.validate()
check("toolbox: validate passes good doc", tp.validate_page.out.toPlainText().strip() == "valid")

# diff: real files
tmp = tempfile.mkdtemp()
la = os.path.join(tmp, "a.txt"); lb = os.path.join(tmp, "b.txt")
open(la, "w").write("one\ntwo\nthree\n")
open(lb, "w").write("one\nTWO\nthree\nfour\n")
dp = DiffPanel()
dp.file_page.left.setText(la)
dp.file_page.right.setText(lb)
dp.file_page.diff()
check("diff: unified shows change", "-two" in dp.file_page.unified.toPlainText()
      and "+TWO" in dp.file_page.unified.toPlainText())
check("diff: status counts", "+2" in dp.file_page.status.text())

# folder compare: real hashes
dl = os.path.join(tmp, "L"); dr = os.path.join(tmp, "R")
os.makedirs(os.path.join(dl, "sub")); os.makedirs(os.path.join(dr, "sub"))
open(os.path.join(dl, "same.txt"), "w").write("x")
open(os.path.join(dr, "same.txt"), "w").write("x")
open(os.path.join(dl, "chg.txt"), "w").write("1")
open(os.path.join(dr, "chg.txt"), "w").write("2")
open(os.path.join(dl, "only_l.txt"), "w").write("l")
open(os.path.join(dr, "only_r.txt"), "w").write("r")
only_l, only_r, changed, same = compare_folders(dl, dr)
check("diff: folder compare", only_l == ["only_l.txt"] and only_r == ["only_r.txt"]
      and changed == ["chg.txt"] and same == 1)
dp.folder_page.left.setText(dl)
dp.folder_page.right.setText(dr)
dp.folder_page.compare()
check("diff: folder tree filled", dp.folder_page.tree.topLevelItemCount() == 3)

# snippets: templates scaffold + readme gen + cheatsheet
sp = SnippetTabsPanel()
check("snippets: 4 sub-tabs", sp.tabs.count() == 4)
sp.templates.tree.setCurrentItem(sp.templates.tree.topLevelItem(0))
dest = os.path.join(tmp, "scaf")
os.makedirs(dest)
sp.templates.dest.setText(dest)
sp.templates.scaffold()
key = sorted(TEMPLATES)[0]
check("snippets: scaffold wrote files",
      os.path.exists(os.path.join(dest, "README.md")))
sp.templates.scaffold()  # second run must refuse overwrite
check("snippets: scaffold refuses overwrite", "refused" in sp.templates.status.text())
proj = os.path.join(tmp, "proj")
os.makedirs(proj)
open(os.path.join(proj, "main.py"), "w").write("print(1)\n")
open(os.path.join(proj, "requirements.txt"), "w").write("flask\n")
sp.readme.folder.setText(proj)
sp.readme.generate()
doc = sp.readme.out.toPlainText()
check("snippets: readme has layout", "main.py" in doc and "# proj" in doc)
check("snippets: readme has setup", "pip install -r requirements.txt" in doc)
sp.readme.save()
check("snippets: readme written", os.path.exists(os.path.join(proj, "README.md")))
n_cmds = sum(len(rows) for _g, rows in CHEATSHEET_AR)
check("snippets: cheatsheet has content", n_cmds >= 20)
sp.cheatsheet.filter.setText("stash")
sp.cheatsheet._fill("stash")
top = sp.cheatsheet.tree.topLevelItem(0)
check("snippets: cheatsheet filter", top is not None
      and "stash" in top.child(0).text(0))
# insert_snippet passthrough
got = []
sp.insert_snippet = lambda *a: got.append(a)
sp.library.tree.setCurrentItem(sp.library.tree.topLevelItem(0))
sp.library._insert(sp.library.tree.topLevelItem(0))
check("snippets: insert passthrough", len(got) == 1)

shutil.rmtree(tmp, ignore_errors=True)
print("TOTAL FAILS: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
