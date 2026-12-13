#!/usr/bin/env python3
"""smoke_3737: auto-update core (3.82.0). Serves a fake GitHub release over a
local HTTP server: version parsing/comparison, latest-release fetch, deb +
sha256 asset discovery, download, checksum verify, corrupt-package refusal.
No real GitHub calls."""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


from zcode import updater  # noqa: E402
from PyQt5.QtCore import QSettings  # noqa: E402

# version parsing / comparison
check("parse v3.82.0", updater.parse_version("v3.82.0") == (3, 82, 0))
check("parse bare", updater.parse_version("3.81.0") == (3, 81, 0))
check("parse garbage -> None", updater.parse_version("beta") is None)
check("3.82.0 newer than 3.81.0", updater.is_newer("v3.82.0", "3.81.0"))
check("same not newer", not updater.is_newer("v3.81.0", "3.81.0"))
check("older not newer", not updater.is_newer("v3.80.0", "3.81.0"))

# fake GitHub release server
tmp = tempfile.mkdtemp()
DEB_NAME = "z-code_3.82.0_all.deb"
deb_bytes = b"fake-deb-payload" * 100
deb_sha = hashlib.sha256(deb_bytes).hexdigest()
release = {
    "tag_name": "v3.82.0",
    "body": "release notes here",
    "html_url": "http://example.invalid/release",
    "assets": [
        {"name": DEB_NAME, "browser_download_url": "BASE/" + DEB_NAME},
        {"name": DEB_NAME + ".sha256",
         "browser_download_url": "BASE/" + DEB_NAME + ".sha256"},
        {"name": "unrelated.txt", "browser_download_url": "BASE/unrelated.txt"},
    ],
}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/release.json":
            body = json.dumps(release).encode()
        elif p == "/" + DEB_NAME:
            body = deb_bytes
        elif p == "/" + DEB_NAME + ".sha256":
            body = ("%s  %s" % (deb_sha, DEB_NAME)).encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
for a in release["assets"]:
    a["browser_download_url"] = a["browser_download_url"].replace("BASE", "http://127.0.0.1:%d" % port)

api = "http://127.0.0.1:%d/release.json" % port  # ignores {repo} formatting

info = updater.check_for_update("owner/name", "3.81.0", api_template=api + "?{repo}")
check("update detected", info["latest"] is False and info["tag"] == "v3.82.0")
check("notes carried", info["notes"] == "release notes here")
check("deb asset found", info["deb_asset"] and info["deb_asset"]["name"] == DEB_NAME)
check("sha asset found", info["sha_asset"] and info["sha_asset"]["name"] == DEB_NAME + ".sha256")

info2 = updater.check_for_update("owner/name", "3.82.0", api_template=api + "?{repo}")
check("same version -> latest", info2["latest"] is True)

dest = os.path.join(tmp, "dl")
path = updater.download_update(info, dest)
check("downloaded + verified deb", os.path.isfile(path))
check("content intact", open(path, "rb").read() == deb_bytes)

# corrupt download must be refused and deleted
class H2(H):
    def do_GET(self):
        if self.path.split("?")[0] == "/" + DEB_NAME:
            self.send_response(200)
            bad = b"corrupted"
            self.send_header("Content-Length", str(len(bad)))
            self.end_headers()
            self.wfile.write(bad)
            return
        H.do_GET(self)


srv2 = http.server.HTTPServer(("127.0.0.1", 0), H2)
port2 = srv2.server_address[1]
threading.Thread(target=srv2.serve_forever, daemon=True).start()
for a in release["assets"]:
    a["browser_download_url"] = a["browser_download_url"].replace("127.0.0.1:%d" % port, "127.0.0.1:%d" % port2)
info_bad = updater.check_for_update("owner/name", "3.81.0", api_template=api + "?{repo}")
try:
    updater.download_update(info_bad, os.path.join(tmp, "dl2"))
    check("corrupt package refused", False)
except RuntimeError as e:
    check("corrupt package refused", "checksum" in str(e))
check("corrupt file deleted", not os.path.exists(os.path.join(tmp, "dl2", DEB_NAME)))

# missing sha asset -> refuse
info3 = dict(info)
info3["sha_asset"] = None
try:
    updater.download_update(info3, os.path.join(tmp, "dl3"))
    check("unverified package refused", False)
except RuntimeError as e:
    check("unverified package refused", "sha256" in str(e))

# the feed ships pointed at Zeyad's releases repo, and the setting still wins:
# a fresh install must find the releases without being configured by hand
_st = QSettings("Zeyad", "Z Code")
_st.remove(updater.REPO_KEY)
check("a fresh install reads the releases repo",
      updater.get_repo(_st) == "zeyadzero/zcode-releases")
updater.set_repo(_st, "someone/else")
check("the setting still wins over the default",
      updater.get_repo(_st) == "someone/else")
_st.remove(updater.REPO_KEY)

srv.shutdown()
srv2.shutdown()
print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
