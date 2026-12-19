"""Ansible + Terraform runner (10) and visual inventory builder (39)."""
import os
import shutil
from PyQt5.QtCore import QProcess
from PyQt5.QtGui import QColor, QTextCursor
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QPlainTextEdit, QFileDialog,
                             QTableWidget, QTableWidgetItem, QComboBox, QHeaderView,
                             QMessageBox, QInputDialog)

from .i18n import T, rows_ar, set_textT

LEVELS = ((("fatal", "failed", "error", "unreachable"), "#E06C75"),
          (("changed", "warning", "warn"), "#E8B33C"),
          (("ok", "success", "created"), "#28C840"))


def colorize(view, text):
    import html
    parts = []
    for line in text.splitlines():
        low = line.lower()
        color = None
        for keys, c in LEVELS:
            if any(k in low for k in keys):
                color = c
                break
        esc = html.escape(line)
        parts.append(f'<span style="color:{color}">{esc}</span>' if color else esc)
    view.setHtml("<pre style='font-family:monospace'>" + "<br>".join(parts) + "</pre>")


class _Runner(QWidget):
    """Run one external command with colored captured output."""
    def __init__(self, hint):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText(hint)
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        row.addWidget(self.dir, 1)
        row.addWidget(pick)
        lay.addLayout(row)
        self.buttons = QHBoxLayout()
        lay.addLayout(self.buttons)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(5000)
        lay.addWidget(self.out, 1)
        self.proc = None

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "المجلد | directory", self.dir.text() or os.path.expanduser("~"))
        if d:
            self.dir.setText(d)

    def add_action(self, label, cmd_fn):
        b = QPushButton(label)
        b.clicked.connect(lambda: self.start(cmd_fn()))
        self.buttons.addWidget(b)

    def start(self, args):
        if not args:
            return
        if shutil.which(args[0]) is None:
            self.out.setPlainText(T("not installed | %s غير مثبّت — ثبّته أولًا" % args[0]))
            return
        self.out.setPlainText("$ " + " ".join(args) + "\n…")
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.setWorkingDirectory(self.dir.text() or os.path.expanduser("~"))
        buf = []
        self.proc.readyReadStandardOutput.connect(
            lambda: buf.append(bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")))
        def done(code, _s):
            buf_text = "".join(buf)
            colorize(self.out, "$ " + " ".join(args) + "\n" + buf_text +
                     f"\n— exit {code} —")
        self.proc.finished.connect(done)
        self.proc.start(args[0], args[1:])


class IaCPanel(QWidget):
    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        lay.addWidget(tabs)

        ans = _Runner("playbook directory | مجلد الـ playbook")
        ans.add_action("▶ Run playbook | شغّل الـ playbook", lambda: ["ansible-playbook", "playbook.yml"])
        ans.add_action("Check (dry-run) | جرّب من غير تنفيذ", lambda: ["ansible-playbook", "--check", "playbook.yml"])
        ans.add_action("Ping hosts | جرّب الأجهزة", lambda: ["ansible", "all", "-m", "ping"])
        ans.add_action("Role scaffold | اعمل رول", self._role_scaffold)
        ans.add_action("Vault encrypt | شفّر ملف", lambda: self._vault("encrypt"))
        ans.add_action("Vault view | اعرض ملف", lambda: self._vault("view"))
        ans.add_action("Vault decrypt | فك التشفير", lambda: self._vault("decrypt"))
        tabs.addTab(ans, "Ansible")
        self.ansible = ans

        tf = _Runner("مجلد Terraform | terraform directory")
        tf.add_action(T("init | تهيئة"), lambda: ["terraform", "init"])
        tf.add_action(T("plan | خطة"), lambda: ["terraform", "plan", "-no-color"])
        tf.add_action(T("apply | تطبيق"), lambda: ["terraform", "apply", "-no-color", "-auto-approve"])
        tabs.addTab(tf, "Terraform")

        from .iacgen import TerraformGen, AnsibleGen
        self.tf_gen = TerraformGen(); self.ans_gen = AnsibleGen()
        tabs.addTab(self.tf_gen, T("Terraform generate | توليد Terraform"))
        tabs.addTab(self.ans_gen, T("Ansible generate | توليد Ansible"))
        from .galaxykube import GalaxyPage
        self.galaxy = GalaxyPage(run_in_terminal=run_in_terminal, get_cwd=lambda: self.ansible.dir.text() or None)
        tabs.addTab(self.galaxy, T("Galaxy | جالاكسي"))
        tabs.addTab(self._inventory(), T("Inventory | الجرد"))
        tabs.addTab(self._cost(), T("Cost | التكلفة"))

    def _role_scaffold(self):
        """Build a real Ansible role skeleton in the chosen directory."""
        name, ok = QInputDialog.getText(self, "role name | اسم الـ role", "name:")
        name = (name or "").strip()
        if not ok or not name:
            return
        root = os.path.join(self.ansible.dir.text() or os.path.expanduser("~"),
                            "roles", name)
        if os.path.exists(root):
            self.ansible.out.setPlainText(T("refused: %s exists | مرفوض: %s موجود") % root)
            return
        files = {
            "tasks/main.yml": "---\n- name: %s task\n  debug:\n    msg: \"hello from %s\"\n" % (name, name),
            "handlers/main.yml": "---\n# handlers here\n",
            "defaults/main.yml": "---\n# default vars here\n",
            "vars/main.yml": "---\n# role vars here\n",
            "meta/main.yml": "---\ndependencies: []\n",
            "templates/.gitkeep": "",
        }
        written = []
        for rel, content in files.items():
            full = os.path.join(root, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            written.append(rel)
        self.ansible.out.setPlainText(T("اتكتب role | wrote role") + " %s:\n" % name + "\n".join(written))
        from .savefeedback import saved
        saved(self, root)

    def _vault(self, action):
        """ansible-vault runs in the app terminal so the tool itself asks for
        the password - nothing is typed here or stored."""
        if self._term is None:
            return
        f = QFileDialog.getOpenFileName(self, "vault file | ملف الـ vault")[0]
        if f:
            self._term(["ansible-vault", action, f])

    def _cost(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel(
            "Editable reference prices, NOT live quotes - put your provider's real price before trusting the total. | "
            "أسعار مرجعية قابلة للتعديل وليست عروضًا حية - ضع سعر المزوّد الحقيقي قبل الاعتماد على الإجمالي."))
        self.cost_table = QTableWidget(0, 4)
        self.cost_table.setHorizontalHeaderLabels(
            ["item | العنصر", "$/hour | $/ساعة", "count | العدد", "hours/day | ساعات/يوم"])
        self.cost_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.cost_table, 1)
        presets = [
            ("aws t3.medium", 0.0416, 1, 24),
            ("aws t3.large", 0.0832, 1, 24),
            ("aws m5.xlarge", 0.192, 1, 24),
            ("gcp e2-medium", 0.0335, 1, 24),
            ("azure B2s", 0.0416, 1, 24),
            ("EBS gp3 $/GB-month", 0.08 / 730, 100, 24),
            ("VM own server", 0.0, 1, 24),
        ]
        for name, price, cnt, hrs in presets:
            r = self.cost_table.rowCount()
            self.cost_table.insertRow(r)
            self.cost_table.setItem(r, 0, QTableWidgetItem(name))
            self.cost_table.setItem(r, 1, QTableWidgetItem("%.6f" % price))
            self.cost_table.setItem(r, 2, QTableWidgetItem(str(cnt)))
            self.cost_table.setItem(r, 3, QTableWidgetItem(str(hrs)))
        row = QHBoxLayout()
        addb = QPushButton("+ row | صف")
        addb.clicked.connect(lambda: self.cost_table.insertRow(self.cost_table.rowCount()))
        calc = QPushButton("Monthly estimate | التقدير الشهري")
        calc.clicked.connect(self._calc_cost)
        row.addWidget(addb)
        row.addWidget(calc)
        self.cost_out = QLabel("")
        row.addWidget(self.cost_out, 1)
        lay.addLayout(row)
        return w

    def _calc_cost(self):
        total = 0.0
        bad = 0
        for r in range(self.cost_table.rowCount()):
            try:
                price = float(self.cost_table.item(r, 1).text())
                cnt = float(self.cost_table.item(r, 2).text())
                hrs = float(self.cost_table.item(r, 3).text())
                total += price * cnt * hrs * 30.4375
            except (AttributeError, ValueError):
                bad += 1
        # the note lives on each side of the pair, not inside it: a resolved note inside a
        # pair leaves Arabic on both halves, and then T() cannot tell which half to show
        # (it printed both). Fixed at build time, one note per language.
        note_en = " (%d row(s) skipped)" % bad if bad else ""
        note_ar = " (متخطى: %s)" % rows_ar(bad) if bad else ""
        set_textT(self.cost_out,
                  "~$%.2f / month%s | ~$%.2f / شهر%s" % (total, note_en, total, note_ar))

    def _inventory(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        note = QLabel("define your servers and export an inventory file | عرف خوادمك واطلع ملف الجرد")
        lay.addWidget(note)
        self.inv_table = QTableWidget(0, 4)
        self.inv_table.setHorizontalHeaderLabels(["Name | الاسم", "Host/IP | المضيف/العنوان", "User | المستخدم", "Groups (comma) | المجموعات (بفاصلة)"])
        self.inv_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.inv_table, 1)
        row = QHBoxLayout()
        addb = QPushButton("+ خادم | add")
        addb.clicked.connect(lambda: self.inv_table.insertRow(self.inv_table.rowCount()))
        prev = QPushButton("عاين | preview")
        prev.clicked.connect(self._preview_inv)
        saveb = QPushButton("حفظ | save")
        saveb.clicked.connect(self._save_inv)
        for b in (addb, prev, saveb):
            row.addWidget(b)
        lay.addLayout(row)
        self.inv_out = QPlainTextEdit()
        self.inv_out.setReadOnly(True)
        self.inv_out.setMaximumHeight(150)
        lay.addWidget(self.inv_out)
        return w

    def _inv_text(self):
        groups = {}
        for i in range(self.inv_table.rowCount()):
            cells = [self.inv_table.item(i, c) for c in range(4)]
            if not cells[0] or not cells[1]:
                continue
            name, host = cells[0].text().strip(), cells[1].text().strip()
            user = cells[2].text().strip() if cells[2] else ""
            grps = [g.strip() for g in (cells[3].text() if cells[3] else "").split(",") if g.strip()]
            line = f"{name} ansible_host={host}" + (f" ansible_user={user}" if user else "")
            for g in grps or ["all"]:
                groups.setdefault(g, []).append(line)
        out = []
        for g, hosts in groups.items():
            out.append(f"[{g}]")
            out.extend(hosts)
            out.append("")
        return "\n".join(out)

    def _preview_inv(self):
        self.inv_out.setPlainText(self._inv_text() or "أضف خوادم أولًا | add hosts first")

    def _save_inv(self):
        path, _ = QFileDialog.getSaveFileName(self, "احفظ inventory | save", "inventory.ini")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self._inv_text() + "\n")
                from .savefeedback import saved
                saved(self, path, status=self.inv_out)
            except OSError as ex:
                self.inv_out.setPlainText(T("خطأ | error: ") + str(ex))
