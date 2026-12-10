"""3.17.0: LSP client must speak real JSON-RPC (Content-Length framing),
drive a fake server end to end, and the MainWindow must merge LSP
diagnostics into Problems alongside lint rows without breaking when no
language server is installed (graceful degradation)."""
import os
import sys
import threading

sys.path.insert(0, "src")

fails = []

# ---------- Part A: client protocol against the fake server ----------
from zcode.lspclient import LSPClient  # noqa: E402

root = os.path.abspath(".")
got_diags = {}
ev = threading.Event()


def on_diags(uri, diags):
    got_diags[uri] = diags
    ev.set()


client = LSPClient([sys.executable, "tools/fake_lsp.py"], root,
                   on_diagnostics=on_diags)
try:
    caps = client.start()
    caps = caps.get("capabilities", {})
    assert caps.get("hoverProvider") is True, f"missing hoverProvider: {caps}"
    assert caps.get("definitionProvider") is True, "missing definitionProvider"

    uri = "file:///tmp/lsp_demo.py"
    client.did_open(uri, "python", "x = undefined_name\n")
    assert ev.wait(5), "no diagnostics pushed by fake server"
    d = got_diags[uri][0]
    assert d["message"] == "fake error from test server", d
    assert d["range"]["start"]["line"] == 0, d

    client.did_change(uri, "x = 1\n")
    client.did_save(uri, "x = 1\n")

    hov = client.hover(uri, 0, 2)
    assert hov["contents"]["value"] == "fake hover text", hov

    defs = client.definition(uri, 0, 2)
    assert defs and defs[0]["range"]["start"] == {"line": 2, "character": 4}, defs

    client.did_close(uri)
    client.stop()
    assert not client.ready
    print("A  client protocol against fake LSP server: OK")
except AssertionError as e:
    fails.append("client: %s" % e)

# ---------- Part B: MainWindow merge + graceful degradation ----------
os.environ.setdefault("XDG_CONFIG_HOME", "/tmp/zc-lsp-test-config")
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

w = MainWindow()
w.show()
app.processEvents()

# B1: no python LSP server installed in dev env -> must degrade silently
p = "/tmp/lsp_demo.py"
open(p, "w").write("import os\n")
ed = w.open_path(p) or w.current_editor()
try:
    assert ed is not None, "open_path failed"
    if w._lsp_clients.get("python") is False:
        print("B1 graceful degrade (no pylsp installed): OK")
    else:
        # a server IS installed here; must have started or be starting
        assert "python" in w._lsp_starting or w._lsp_clients.get("python")
        w._lsp_shutdown()
        print("B1 real server started and stopped cleanly: OK")
except AssertionError as e:
    fails.append("degrade: %s" % e)

# B2: inject fake diagnostics -> Problems tree shows them with [lsp] tag
try:
    w._lsp_on_diags("file://" + p, [{"range": {"start": {"line": 0, "character": 0},
                                     "end": {"line": 0, "character": 3}},
                                    "severity": 1, "message": "fake lsp issue"}])
    rows = w._lsp_problem_rows(p)
    assert rows == [(1, "[lsp] fake lsp issue")], rows
    # same merge path _lint_done uses: lint rows + lsp rows into the tree
    w._show_problems([(p, 2, "lint row")] + [(p, ln, m) for ln, m in rows],
                     reveal=False)
    found = False
    for i in range(w.problems.topLevelItemCount()):
        item = w.problems.topLevelItem(i)
        if "[lsp] fake lsp issue" in item.text(2):
            found = True
            assert item.text(1) == "1", item.text(1)
    assert found, "lsp row not visible in Problems tree"
    print("B2 diagnostics merged into Problems: OK")
except AssertionError as e:
    fails.append("merge: %s" % e)

# B3: hover with no client must not raise
try:
    ed2 = w.current_editor()
    w._lsp_hover(ed2)
    print("B3 hover with no LSP server: no crash OK")
except Exception as e:
    fails.append("hover: %s" % e)

w._lsp_shutdown()
w.close()

if fails:
    print("FAIL:", fails)
    sys.exit(1)
print("smoke_318_lsp OK")
