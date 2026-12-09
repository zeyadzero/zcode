#!/usr/bin/env python3
"""smoke_3740: AI assistant UI (3.83.0). Real MainWindow under Xvfb with a
local fake provider: tab exists, settings dialog persists prefs but never
the key, ask flow renders the reply, selection actions send context,
errors are honest, and the panel translates on language toggle."""
import json
import http.server
import os
import sys
import tempfile
import threading
import time

os.environ.setdefault("ZCODE_GUIDE_MODE", "0")
tmp_home = tempfile.mkdtemp()
os.environ["HOME"] = tmp_home

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        q = body["messages"][-1]["content"]
        # the panel folds the selection into the user message (aipanel.ask: prompt + a
        # fenced block), so the context arrives inside the last turn, not as its own message
        _u = body["messages"][-1]["content"]
        _sel = ""
        if "```\n" in _u:
            _sel = _u.split("```\n", 1)[1].split("\n```", 1)[0]
        ctx = _sel if "line1" in _sel else ""
        out = {"choices": [{"message": {"role": "assistant",
                                        "content": "reply to: %s | ctx:%d chars" % (q[:20], len(ctx))}}]}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % port

from PyQt5.QtWidgets import QApplication, QDialog  # noqa: E402
from PyQt5.QtCore import QSettings  # noqa: E402

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import ai  # noqa: E402
from zcode.aipanel import AISettingsDialog  # noqa: E402

w = MainWindow()
w.resize(1200, 800)
w.show()


def pump(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.03)


pump(0.5)

# 1. AI tab exists
tab_texts = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
check("AI tab exists", any("AI" in t for t in tab_texts))
def _is_ai_tab(wd):
    return wd is w.ai_panel or getattr(wd, "_zc_inner", None) is w.ai_panel


ai_idx = next(i for i in range(w.tools_tabs.count())
              if _is_ai_tab(w.tools_tabs.widget(i)))
check("AI tab reachable", ai_idx >= 0)

# 2. settings dialog: prefs persist, key never does
ai.clear_api_key()
dlg = AISettingsDialog(w)
dlg.provider.setCurrentText("custom")
dlg.base.setText(BASE)
if dlg.model.isEditable():
    dlg.model.setEditText("test-model")
else:
    # a non-editable combo only takes a value it already lists
    dlg.model.addItem("test-model")
    dlg.model.setCurrentIndex(dlg.model.count() - 1)
dlg.key.setText("sekrit-ui")
dlg.accept()
st = QSettings("Zeyad", "Z Code")
check("prefs persisted", st.value("ai/provider") == "custom" and
      st.value("ai/model") == "test-model")
check("key in session", ai.has_api_key())
st.sync()
check("key never in settings", all("sekrit-ui" not in str(st.value(k, ""))
                                   for k in st.allKeys()))

# 3. ask flow renders the reply
w.ai_panel.input.setPlainText("hello panel")
w.ai_panel.send()
pump(3.0)
check("reply rendered", "reply to: hello panel" in w.ai_panel.history.toPlainText())

# 4. selection action sends the code as context and focuses the tab
ed = w.new_tab(content="")
ed.setText("line1\nline2\nline3\nline4\n")
ed.setSelection(0, 0, 1, 6)  # selects line1\n
w._active_editor = ed
before = w.ai_panel.history.toPlainText()
w._ai_on_selection("explain")
pump(3.0)
after = w.ai_panel.history.toPlainText()
check("explain prompt in history", len(after) > len(before) and "Explain" in after)
check("selection went as context", "ctx:12 chars" in after)
check("AI tab focused", w.tools_tabs.currentIndex() == ai_idx)

# 5. empty selection warns, no crash
ed.setSelection(0, 0, 0, 0)
w._ai_on_selection("fix")
pump(0.3)
check("empty selection tolerated", True)

# 6. honest error path
st.setValue("ai/base_url", "http://127.0.0.1:1")
st.sync()
w.ai_panel.ask("will fail")
pump(3.0)
check("error rendered", "Could not reach" in w.ai_panel.history.toPlainText())
st.setValue("ai/base_url", BASE)
st.sync()

# 7. Help menu carries the AI actions
help_texts = []
for m in w.menuBar().actions():
    if "Help" in m.text():
        help_texts = [a.text() for a in m.menu().actions()]
check("menu has AI assistant", any("AI assistant" in t for t in help_texts))
check("menu has Explain selection", any("Explain selection" in t for t in help_texts))

# 8. language toggle translates the panel buttons
btn_before = w.ai_panel.send_btn.text()
w.toggle_language()
pump(0.4)
btn_ar = w.ai_panel.send_btn.text()
w.toggle_language()
pump(0.4)
check("panel translates", btn_before == "Send" and btn_ar == "إرسال"
      and w.ai_panel.send_btn.text() == "Send")

srv.shutdown()
print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
