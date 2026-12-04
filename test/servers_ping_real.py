"""servers_ping_real: ping all against a real sshd (up), a real http listener (up) and a closed port (down)."""
import os, sys, time, tempfile, json, subprocess
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QPushButton
app = QApplication(sys.argv)
from zcode.multiserver import MultiServerPanel
http = subprocess.Popen([sys.executable, "-m", "http.server", "8766", "--bind", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
p = MultiServerPanel(); p.resize(900, 500); p.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
def add(name, host, port):
    p.name.setText(name); p.host.setText(host); p.port.setText(port); p.user.setText("sandbox")
    [b for b in p.findChildren(QPushButton) if "add" in b.text()][0].click()
res = {}
p.port.setText("abc"); p.host.setText("x"); [b for b in p.findChildren(QPushButton) if "add" in b.text()][0].click()
res["bad_port_says"] = p.status.text()
p.port.setText("9"); pump(.2); res["status_after_valid_port"] = p.status.text(); assert p.status.text() == "", "stale hint"
add("real-sshd", "127.0.0.1", "2222"); add("real-http", "127.0.0.1", "8766"); add("closed", "127.0.0.1", "9")
pump(.3)
[b for b in p.findChildren(QPushButton) if "ping all" in b.text()][0].click()
pump(6)
res["status"] = {p.table.item(r, 0).text(): p.table.item(r, 4).text() for r in range(p.table.rowCount())}
p.grab().save("/downloads/review/fix_shots/servers_ping.png")
http.kill()
json.dump(res, open("/downloads/review/servers_ping.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, ensure_ascii=False), flush=True)
os._exit(0)
