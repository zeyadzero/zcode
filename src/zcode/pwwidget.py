"""Password tool: Generator (length -/+, a-z, A-Z, 0-9, symbols, avoid look-alikes,
strength bar + label + entropy bits, Generate, Copy) and a Strength checker tab."""
import math
import secrets
import string
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QSpinBox,
                             QCheckBox, QLineEdit, QPushButton, QProgressBar, QApplication)
from .i18n import T

SYMBOLS = "!@#$%^&*()-_=+[]{}"
LOOKALIKE = set("Il1O0o")


def build_pool(lower=True, upper=True, digits=True, symbols=True, avoid=False):
    groups = []
    if lower: groups.append(string.ascii_lowercase)
    if upper: groups.append(string.ascii_uppercase)
    if digits: groups.append(string.digits)
    if symbols: groups.append(SYMBOLS)
    if avoid:
        groups = ["".join(c for c in g if c not in LOOKALIKE) for g in groups]
    return [g for g in groups if g]


def generate(length, groups):
    """At least one char from every chosen group; rest random from the union."""
    if not groups:
        return ""
    length = max(length, len(groups))
    pool = "".join(groups)
    chars = [secrets.choice(g) for g in groups] + [secrets.choice(pool) for _ in range(length - len(groups))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def pool_size_of(pw):
    n = 0
    if any(c.islower() for c in pw): n += 26
    if any(c.isupper() for c in pw): n += 26
    if any(c.isdigit() for c in pw): n += 10
    if any(not c.isalnum() for c in pw): n += len(SYMBOLS) + 10
    return n


def entropy_bits(pw):
    n = pool_size_of(pw)
    return round(len(pw) * math.log2(n)) if n and pw else 0


def strength(pw):
    """(percent, EN | AR label, entropy bits). Repeats and common patterns lower the score."""
    bits = entropy_bits(pw)
    if pw and len(set(pw)) <= max(2, len(pw) // 4):
        bits = bits // 2
    if pw.lower() in ("password", "123456", "12345678", "qwerty", "admin", "letmein", "111111"):
        bits = min(bits, 10)
    for lim, lab in ((28, "Very weak | ضعيفة جدا"), (36, "Weak | ضعيفة"), (60, "Fair | متوسطة"),
                     (80, "Strong | قوية")):
        if bits < lim:
            return min(100, int(bits * 100 / 100)), lab, bits
    return min(100, int(bits * 100 / 100)), "Very strong | قوية جدا", bits


class PasswordWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        tabs = QTabWidget(); lay.addWidget(tabs)
        tabs.addTab(self._gen_tab(), "Generator | مولّد")
        tabs.addTab(self._check_tab(), "Strength checker | مقياس القوة")

    def _bar(self):
        b = QProgressBar(); b.setRange(0, 100); b.setTextVisible(False); b.setFixedHeight(8)
        return b

    def _show(self, pw, bar, lab):
        pct, label, bits = strength(pw)
        bar.setValue(pct if pw else 0)
        from .i18n import set_textT, T
        if pw:
            en, ar = label.split(" | ")
            set_textT(lab, "%s - Entropy: %d bits | %s - الإنتروبيا: %d بت" % (en, bits, ar, bits))
        else:
            lab.setText("")

    def _gen_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        info = QLabel("Pick length and character types, press Generate, then Copy. Longer + more types = stronger. | "
                      "اختر الطول وأنواع الحروف، انقر زر توليد، ثم انسخ. كل ما زاد الطول والأنواع زادت القوة.")
        info.setObjectName("hint"); info.setWordWrap(True); lay.addWidget(info)
        row = QHBoxLayout(); row.addWidget(QLabel("Length | الطول"))
        self.len = QSpinBox(); self.len.setRange(4, 128); self.len.setValue(16)
        self.len.setButtonSymbols(QSpinBox.PlusMinus)
        row.addWidget(self.len); row.addStretch(1); lay.addLayout(row)
        self.c_lower = QCheckBox("a-z"); self.c_upper = QCheckBox("A-Z"); self.c_dig = QCheckBox("0-9")
        self.c_sym = QCheckBox("Symbols | رموز"); self.c_avoid = QCheckBox("Avoid look-alike characters (I l 1 O 0) | تجنب الحروف المتشابهة (I l 1 O 0)")
        for c in (self.c_lower, self.c_upper, self.c_dig, self.c_sym):
            c.setChecked(True); lay.addWidget(c)
        lay.addWidget(self.c_avoid)
        self.out = QLineEdit(); self.out.setReadOnly(True)
        f = self.out.font(); f.setFamily("monospace"); f.setPointSize(f.pointSize() + 3); self.out.setFont(f)
        lay.addWidget(self.out)
        self.bar = self._bar(); lay.addWidget(self.bar)
        self.lab = QLabel(""); lay.addWidget(self.lab)
        r2 = QHBoxLayout()
        self.gen_btn = QPushButton("Generate | توليد"); self.gen_btn.setObjectName("accent")
        self.copy_btn = QPushButton("Copy | نسخ")
        r2.addWidget(self.gen_btn); r2.addWidget(self.copy_btn); r2.addStretch(1); lay.addLayout(r2)
        lay.addStretch(1)
        self.gen_btn.clicked.connect(self.do_generate)
        self.copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.out.text()))
        for c in (self.c_lower, self.c_upper, self.c_dig, self.c_sym, self.c_avoid):
            c.toggled.connect(self.do_generate)
        self.len.valueChanged.connect(self.do_generate)
        self.do_generate()
        return w

    def do_generate(self):
        g = build_pool(self.c_lower.isChecked(), self.c_upper.isChecked(), self.c_dig.isChecked(),
                       self.c_sym.isChecked(), self.c_avoid.isChecked())
        pw = generate(self.len.value(), g)
        self.out.setText(pw)
        self.out.setPlaceholderText(T("Pick at least one type | اختر نوعًا واحدًا على الأقل"))
        self._show(pw, self.bar, self.lab)

    def _check_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        info = QLabel("Type any password to see how strong it is. It stays on this screen only. | "
                      "اكتب أي كلمة مرور وشاهد قوتها. لا تُحفظ ولا تُرسل إلى أي مكان.")
        info.setObjectName("hint"); info.setWordWrap(True); lay.addWidget(info)
        self.chk_in = QLineEdit(); self.chk_in.setEchoMode(QLineEdit.Password)
        self.chk_in.setPlaceholderText(T("Password | كلمة المرور"))
        lay.addWidget(self.chk_in)
        self.chk_show = QCheckBox("Show | إظهار"); lay.addWidget(self.chk_show)
        self.chk_bar = self._bar(); lay.addWidget(self.chk_bar)
        self.chk_lab = QLabel(""); lay.addWidget(self.chk_lab)
        lay.addStretch(1)
        self.chk_show.toggled.connect(lambda on: self.chk_in.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        self.chk_in.textChanged.connect(lambda t: self._show(t, self.chk_bar, self.chk_lab))
        return w
