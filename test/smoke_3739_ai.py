#!/usr/bin/env python3
"""smoke_3739: AI assistant core (3.83.0). Local fake provider server:
openai-compatible + anthropic request shapes, reply parsing, honest errors,
and set_api_key() keeping the key in memory only - the settings dialog's
Save is the one path that stores it, and that path has its own test."""
import json
import http.server
import os
import sys
import tempfile
import threading

tmp_home = tempfile.mkdtemp()
os.environ["HOME"] = tmp_home  # isolate QSettings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


seen = []


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        hdr = {k.lower(): v for k, v in self.headers.items()}
        seen.append((self.path, hdr, body))
        if self.path == "/v1/chat/completions":
            out = {"choices": [{"message": {"role": "assistant",
                                            "content": "hello from openai"}}]}
        elif self.path == "/v1/messages":
            out = {"content": [{"type": "text", "text": "hello from anthropic"}]}
        else:
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'{"error":"bad key"}')
            return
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

from PyQt5.QtCore import QSettings  # noqa: E402
from zcode import ai  # noqa: E402

st = QSettings("Zeyad", "Z Code")
base = "http://127.0.0.1:%d" % port

# 1. openai-compatible request shape + reply parse
ai.set_provider(st, "custom")
ai.set_base_url(st, base)
ai.set_model(st, "test-model")
ai.set_api_key("sekrit-123")
seen.clear()
reply = ai.chat([{"role": "system", "content": "sys"},
                 {"role": "user", "content": "hi"}], st)
check("openai reply parsed", reply == "hello from openai")
path, headers, body = seen[0]
check("openai path", path == "/v1/chat/completions")
check("openai auth header", headers.get("authorization") == "Bearer sekrit-123")
check("openai model + messages", body.get("model") == "test-model" and
      body["messages"][-1]["content"] == "hi" and
      body["messages"][0]["role"] == "system")

# 2. anthropic request shape: system extracted, x-api-key header
ai.set_provider(st, "anthropic")
ai.set_base_url(st, base)
ai.set_model(st, "claude-test")
seen.clear()
reply = ai.chat([{"role": "system", "content": "sys"},
                 {"role": "user", "content": "hi"}], st)
check("anthropic reply parsed", reply == "hello from anthropic")
path, headers, body = seen[0]
check("anthropic path", path == "/v1/messages")
check("anthropic key header", headers.get("x-api-key") == "sekrit-123")
check("anthropic version header", headers.get("anthropic-version") == "2023-06-01")
check("anthropic system extracted",
      body.get("system") == "sys" and
      all(m["role"] != "system" for m in body["messages"]))

# 3. honest HTTP error
ai.set_provider(st, "custom")
ai.set_base_url(st, base + "/nope")
try:
    ai.chat([{"role": "user", "content": "hi"}], st)
    check("HTTP error raises", False)
except ai.AIError as e:
    check("HTTP error raises", "HTTP 401" in str(e) and "bad key" in str(e))

# 4. missing key is a clear error, no request made
ai.clear_api_key()
ai.set_base_url(st, base)
seen.clear()
try:
    ai.chat([{"role": "user", "content": "hi"}], st)
    check("missing key raises", False)
except ai.AIError as e:
    check("missing key raises", "API key" in str(e))
check("missing key -> no request", not seen)

# 5. unreachable host is honest
ai.set_api_key("k")
ai.set_base_url(st, "http://127.0.0.1:1")
try:
    ai.chat([{"role": "user", "content": "hi"}], st, timeout=2)
    check("unreachable raises", False)
except ai.AIError as e:
    check("unreachable raises", "Could not reach" in str(e))

# 6. the API key is NEVER persisted to QSettings
ai.set_api_key("sekrit-123")
st.sync()
keys = [st.value(k, "") for k in st.allKeys()]
check("key never persisted",
      all("sekrit-123" not in str(v) for v in keys) and
      not any("key" in k.lower() for k in st.allKeys()))
check("provider prefs persist (not secrets)",
      st.value("ai/provider") in ai.PROVIDERS and bool(st.value("ai/model")))

# 7. ask() builds system + context + prompt
ai.set_base_url(st, base)
seen.clear()
ai.ask("what is this", st, context="file: x.py")
msgs = seen[0][2]["messages"]
check("ask shape", msgs[0]["role"] == "system" and
      msgs[1]["content"] == "file: x.py" and msgs[2]["content"] == "what is this")

srv.shutdown()
print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
