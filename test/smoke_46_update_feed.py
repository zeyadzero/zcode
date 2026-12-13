"""Row 46: the update flow against a real HTTP release feed.

The row's missing piece is a real GitHub release, which is the owner's to publish.
Everything the code does with a release - read it, pick the deb, download it,
refuse a bad checksum, refuse a release with no sha - can be driven against a
local server that speaks the same JSON. That is what this file does: a real
socket, a real urllib request, no stub in the path under test.
"""
import hashlib
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import updater  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


PAYLOAD = b"not really a deb, but the bytes are what get hashed\n" * 50
GOOD_SHA = hashlib.sha256(PAYLOAD).hexdigest()
STATE = {"sha": GOOD_SHA, "release": None}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.endswith("/releases/latest"):
            body = json.dumps(STATE["release"]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.endswith(".sha256"):
            body = ("%s  z-code_9.9.9_all.deb\n" % STATE["sha"]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.endswith("_all.deb"):
            self.send_response(200)
            self.send_header("Content-Length", str(len(PAYLOAD)))
            self.end_headers()
            self.wfile.write(PAYLOAD)
            return
        self.send_response(404)
        self.end_headers()


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % port
API = BASE + "/repos/me/zcode/releases/latest"
tmp = tempfile.mkdtemp(prefix="updfeed-")
try:
    STATE["release"] = {
        "tag_name": "v9.9.9", "body": "notes", "html_url": BASE + "/rel",
        "assets": [
            {"name": "z-code_9.9.9_all.deb", "browser_download_url": BASE + "/dl/z-code_9.9.9_all.deb"},
            {"name": "z-code_9.9.9_all.deb.sha256",
             "browser_download_url": BASE + "/dl/z-code_9.9.9_all.deb.sha256"},
        ]}
    info = updater.check_for_update("me/zcode", "3.92.28", api_template=API)
    check("a newer release is read off a real HTTP feed",
          info["latest"] is False and info["tag"] == "v9.9.9", str(info.get("tag")))
    check("the deb asset is found", (info["deb_asset"] or {}).get("name") == "z-code_9.9.9_all.deb")
    check("its sha256 asset is found",
          (info["sha_asset"] or {}).get("name") == "z-code_9.9.9_all.deb.sha256")

    path = updater.download_update(info, os.path.join(tmp, "dl"))
    check("the deb downloads and verifies",
          os.path.exists(path) and updater.sha256_of(path) == GOOD_SHA)

    STATE["sha"] = "0" * 64
    bad = os.path.join(tmp, "bad")
    refused = False
    try:
        updater.download_update(info, bad)
    except updater.UpdateError:
        refused = True
    check("a checksum that does not match is refused", refused)
    check("and the file it refused is not left on disk",
          not os.path.exists(os.path.join(bad, "z-code_9.9.9_all.deb")))

    STATE["sha"] = GOOD_SHA
    STATE["release"] = {"tag_name": "v9.9.9", "assets": [
        {"name": "z-code_9.9.9_all.deb", "browser_download_url": BASE + "/dl/z-code_9.9.9_all.deb"}]}
    info2 = updater.check_for_update("me/zcode", "3.92.28", api_template=API)
    check("a release with no sha256 asset is reported as such", info2["sha_asset"] is None)
    refused2 = False
    try:
        updater.download_update(info2, os.path.join(tmp, "nosha"))
    except updater.UpdateError as e:
        refused2 = "sha256" in str(e)
    check("and nothing is installed without one", refused2)

    STATE["release"] = {"tag_name": "v1.0.0", "assets": []}
    info3 = updater.check_for_update("me/zcode", "3.92.28", api_template=API)
    check("an older release is not offered", info3["latest"] is True)

    err = False
    try:
        updater.fetch_latest_release("me/zcode", api_template=BASE + "/nope")
    except Exception:
        err = True
    check("a feed that answers 404 raises instead of pretending", err)
finally:
    srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
