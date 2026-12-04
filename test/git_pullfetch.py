"""git_pullfetch: Fetch/Pull/Push in the Git panel must SHOW git's output (real repo, real remote)."""
import os, sys, time, tempfile, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QPushButton
app = QApplication(sys.argv)
from zcode.gittabs import GitTabsPanel
p = GitTabsPanel(lambda: "/tmp/zc_clone_b")
p.resize(1200, 700); p.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(2.5)
def click(label):
    b = [x for x in p.findChildren(QPushButton) if x.text().replace("&", "").strip().startswith(label)][0]
    b.click(); pump(4)
    return p.out.toPlainText()
res = {}
res["fetch"] = click("Fetch")
p.grab().save("/downloads/review/fix_shots/git_fetch.png")
res["pull"] = click("Pull")
p.grab().save("/downloads/review/fix_shots/git_pull.png")
res["push"] = click("Push")
res["file_after_pull"] = open("/tmp/zc_clone_b/a.txt").read()
json.dump(res, open("/downloads/review/git_pullfetch.json", "w"), indent=1)
for k, v in res.items(): print(k, "=>", v.replace("\n", " / ")[:200])
os._exit(0)
