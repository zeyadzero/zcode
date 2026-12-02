import os, sys, string
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.pwwidget import PasswordWidget, strength, entropy_bits
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
w = PasswordWidget()
pw = w.out.text()
chk(len(pw) == 16, "default length 16")
chk(any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw) and any(c in "!@#$%^&*()-_=+[]{}" for c in pw), "has all 4 chosen types")
w.len.setValue(40); chk(len(w.out.text()) == 40, "length 40")
w.c_sym.setChecked(False); w.c_avoid.setChecked(True)
ok = True
for _ in range(60):
    w.do_generate(); t = w.out.text()
    if any(c in "Il1O0o" for c in t) or any(c in "!@#$%^&*()-_=+[]{}" for c in t): ok = False
chk(ok, "avoid look-alikes and no symbols respected (60 runs)")
for c in (w.c_lower, w.c_upper, w.c_dig): c.setChecked(False)
chk(w.out.text() == "" and w.bar.value() == 0, "no types -> empty, bar 0")
w.c_lower.setChecked(True); w.c_avoid.setChecked(False); w.len.setValue(16)
chk("Entropy" in w.lab.text() and "bits" in w.lab.text(), "label shows entropy bits: " + w.lab.text())
chk(strength("password")[2] <= 10 and strength("Xk9#mQ2$vL7!pR4&zT")[1].startswith("Very strong"), "weak vs very strong")
chk(strength("aaaaaaaaaaaa")[1].startswith(("Very weak", "Weak")), "repeated chars weak")
w.chk_in.setText("correct-Horse-9"); chk(w.chk_bar.value() > 0 and "bits" in w.chk_lab.text(), "checker tab works: " + w.chk_lab.text())
w.chk_show.setChecked(True); chk(w.chk_in.echoMode() == 0, "show toggle")
w.copy_btn.click(); chk(QApplication.clipboard().text() == w.out.text(), "copy")
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
