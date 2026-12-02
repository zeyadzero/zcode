import os, sys, hashlib
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.b64widget import Base64Widget
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
w = Base64Widget()
w.src.setPlainText("héllo zeyad")
chk(w.out.toPlainText() == "aMOpbGxvIHpleWFk", "encode live")
chk(w.hash_edits["MD5"].text() == hashlib.md5("héllo zeyad".encode()).hexdigest(), "md5 live")
for n, a in (("SHA-1","sha1"),("SHA-256","sha256"),("SHA-512","sha512")):
    chk(w.hash_edits[n].text() == hashlib.new(a, "héllo zeyad".encode()).hexdigest(), n)
w.mode.setCurrentIndex(1); w.src.setPlainText("aMOpbGxvIHpleWFk")
chk(w.out.toPlainText() == "héllo zeyad", "decode")
w.src.setPlainText("aMOpbGxvIHpleWFk\n")  # whitespace tolerated
chk(w.out.toPlainText() == "héllo zeyad", "decode ignores whitespace")
w.src.setPlainText("!!!")
chk(w.err.text().startswith("✗") and w.out.toPlainText() == "", "bad input shows error")
w.copy_btn.click(); w.src.setPlainText("YQ"); chk(w.out.toPlainText() == "a", "missing padding ok")
w.hash_edits  # copy
w.findChildren(type(w.copy_btn))[2].click()
chk(QApplication.clipboard().text() == w.hash_edits["MD5"].text(), "hash Copy button copies")
w.clear_btn.click(); chk(w.src.toPlainText() == "" and w.hash_edits["MD5"].text() == "", "clear empties input and hashes")
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
