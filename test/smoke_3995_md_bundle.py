"""Row 223 (R37g): a page and the files it points at, out as one zip.

The page goes in under its own name at the top, every asset keeps its path
inside the library, so unzipping gives a folder that reads the same as the
library did. A link to a file that is not there is reported, not silently
dropped; a link that climbs out of the library is not copied."""
import io, os, sys, tempfile, time, zipfile
HOME = tempfile.mkdtemp(prefix="zc_3995_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.vaultui import VaultPage
from zcode.mdvault import Vault
from zcode import pages

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

root = tempfile.mkdtemp(prefix="vault3995_")
v = Vault(root)
os.makedirs(os.path.join(root, "assets"), exist_ok=True)
pic = os.path.join(root, "assets", "شكل.png")
with open(pic, "wb") as fh:
    fh.write(b"\x89PNG\r\n\x1a\n" + b"z" * 100)
out_there = os.path.join(tempfile.mkdtemp(prefix="outside_"), "secret.txt")
open(out_there, "w").write("not mine to copy")
v.write("صفحة.md", "---\ntitle: صفحة\n---\n\n![شكل](assets/شكل.png)\n\n[بعيد](../x.md)\n\n[مش موجود](assets/مفيش.png)\n")

assets = pages.page_assets(v, "صفحة.md")
chk("the picture the page points at is an asset", [a[1] for a in assets] == ["assets/شكل.png"], assets)
dest = os.path.join(tempfile.mkdtemp(prefix="bundle_"), "out.zip")
dest, members, missing = pages.export_bundle(v, "صفحة.md", dest)
chk("the bundle is a real zip", zipfile.is_zipfile(dest), dest)
with zipfile.ZipFile(dest) as z:
    names = z.namelist()
    # a missing member must fail a check, not crash the run: a crash hides
    # which claim broke and prints no failure line at all
    body = z.read("صفحة.md").decode("utf-8") if "صفحة.md" in names else ""
    blob = z.read("assets/شكل.png") if "assets/شكل.png" in names else b""
chk("the page is in it under its own name", "صفحة.md" in names, names)
chk("and the picture keeps its path in the library", "assets/شكل.png" in names, names)
chk("the page text is byte for byte what the library holds", body == v.read("صفحة.md"), body[:60])
chk("the picture bytes are unchanged", blob == open(pic, "rb").read(), len(blob))
chk("a link that climbs out of the library is not copied", not any(".." in n for n in names), names)
chk("a missing file is reported, not dropped silently", missing == ["assets/مفيش.png"], missing)
chk("and nothing else sneaks in", len(names) == 2, names)

# --- through the real page, which ends in saved() like every other save
p = VaultPage(root=root); p.resize(1000, 640); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.3)
p.refresh(); p.open_note("صفحة.md"); app.processEvents(); time.sleep(0.2)
dest2 = os.path.join(tempfile.mkdtemp(prefix="bundle2_"), "من-البرنامج.zip")
got = p.export_bundle_to(dest2)
app.processEvents(); time.sleep(0.2)
chk("the panel writes the bundle", got == dest2 and zipfile.is_zipfile(dest2), got)
chk("and says where it went", dest2 in p.status.text(), p.status.text())
chk("the status line is in one language", " | " not in p.status.text(), p.status.text())
p.grab().save("/downloads/reports/r223-md-bundle.png")

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
