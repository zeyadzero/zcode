"""Zeyad Cron inside Z Code: fill the fields, get a cron job.

Matches the original Zeyad Cron tool: 5 fields (minute, hour, day of month,
month, day of week) + command, presets, live expression and a plain-language
meaning, then Add writes it to the user's crontab.
"""
import json
import os
import shutil
import subprocess
import time
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QPushButton, QLineEdit, QTableWidget, QTableWidgetItem,
                             QHeaderView, QComboBox, QMessageBox,
                             QPlainTextEdit)
from .i18n import T, plural_pair, set_textT
from . import confirm

PRESETS = [
    ("مخصص | custom", "* * * * *"),
    ("كل دقيقة | every minute", "* * * * *"),
    ("كل 5 دقائق | every 5 min", "*/5 * * * *"),
    ("كل ساعة | hourly", "0 * * * *"),
    ("كل يوم منتصف الليل | daily midnight", "0 0 * * *"),
    ("كل يوم 3:30 ص | daily 3:30 AM", "30 3 * * *"),
    ("كل أسبوع الحد 2ص | weekly Sun 2AM", "0 2 * * 0"),
    ("أول الشهر | monthly", "0 0 1 * *"),
    ("عند التشغيل | @reboot", "@reboot"),
]

DOW = ["الحد | Sun", "الاتنين | Mon", "التلات | Tue", "الأربع | Wed", "الخميس | Thu", "الجمعة | Fri", "السبت | Sat"]


def humanize(expr):
    """Plain-language meaning of a 5-field cron expression, AR+EN."""
    if expr.startswith("@"):
        names = {"@reboot": "عند تشغيل الجهاز | at boot", "@daily": "كل يوم | daily",
                 "@hourly": "كل ساعة | hourly", "@weekly": "كل أسبوع | weekly",
                 "@monthly": "كل شهر | monthly", "@yearly": "كل سنة | yearly"}
        return names.get(expr, expr)
    parts = expr.split()
    if len(parts) != 5:
        return ""
    m, h, dom, mon, dow = parts
    if expr == "* * * * *":
        return "كل دقيقة | every minute"
    if m.startswith("*/") and h == dom == mon == dow == "*":
        n = int(m[2:])
        if n == 1:
            return "every minute | كل دقيقة"
        en_m, ar_m = plural_pair(n, "minute", oblique=True)
        return "every %s | كل %s" % (en_m, ar_m)
    if m.isdigit() and h == dom == mon == dow == "*":
        return f"كل ساعة عند الدقيقة {m} | hourly at minute {m}"
    if m.isdigit() and h.isdigit() and dom == mon == "*":
        t = f"{int(h):02d}:{int(m):02d}"
        if dow == "*":
            return f"كل يوم الساعة {t} | every day at {t}"
        if "-" in dow and dow.split("-")[0].isdigit():
            return f"الأيام {dow} الساعة {t} | days {dow} at {t}"
        if dow.isdigit():
            d = DOW[int(dow) % 7].split("|")
            return f"يوم {d[0].strip()} الساعة {t} | {d[1].strip()} at {t}"
    if m.isdigit() and h.isdigit() and dom.isdigit() and mon == dow == "*":
        hm = "%02d:%02d" % (int(h), int(m))
        return T("يوم %s من كل شهر الساعة %s | day %s monthly at %s" % (dom, hm, dom, hm))
    return "جدول مخصص | custom schedule"


def valid_field(v, lo, hi):
    if v == "*":
        return True
    for part in v.split(","):
        step = part.split("/")
        if len(step) == 2 and not step[1].isdigit():
            return False
        rng = step[0]
        if rng == "*":
            continue
        if "-" in rng:
            a, b = rng.split("-", 1)
            if not (a.isdigit() and b.isdigit() and lo <= int(a) <= int(b) <= hi):
                return False
        elif not (rng.isdigit() and lo <= int(rng) <= hi):
            return False
    return True


def valid_expr(expr):
    if expr.startswith("@"):
        return expr in ("@reboot", "@daily", "@hourly", "@weekly", "@monthly", "@yearly")
    parts = expr.split()
    if len(parts) != 5:
        return False
    limits = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]
    return all(valid_field(v, lo, hi) for v, (lo, hi) in zip(parts, limits))


# ---------- last-run record (3.92.2) ----------
LAST_RUN = os.path.expanduser("~/.zcode/cron_lastrun.json")


def _run_key(sched, cmd):
    return "%s||%s" % (sched, cmd)


def load_last_run():
    try:
        with open(LAST_RUN, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_last_run(key, rec):
    data = load_last_run()
    data[key] = rec
    try:
        os.makedirs(os.path.dirname(LAST_RUN), exist_ok=True)
        with open(LAST_RUN, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
    except OSError:
        pass


class _CronRunner(QThread):
    """Runs one scheduled command now, off the UI thread, and hands back what happened."""

    done = pyqtSignal(object)

    def __init__(self, cmd, timeout=900):
        super().__init__()
        self.cmd = cmd
        self.timeout = timeout

    def run(self):
        started = time.time()
        rec = {"exit": None, "out": "", "err": "", "secs": 0.0,
               "when": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            p = subprocess.run(["bash", "-lc", self.cmd], capture_output=True,
                               text=True, timeout=self.timeout)
            rec.update({"exit": p.returncode, "out": (p.stdout or "")[-4000:],
                        "err": (p.stderr or "")[-2000:]})
        except subprocess.TimeoutExpired:
            rec["err"] = "timeout after %ss" % self.timeout
        except Exception as e:
            rec["err"] = str(e)
        rec["secs"] = round(time.time() - started, 2)
        self.done.emit(rec)


class CronPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        if not shutil.which("crontab"):
            self._no_cron_ui(lay)
            return

        # presets fill the fields
        prow = QHBoxLayout()
        prow.addWidget(QLabel("جاهز | preset:"))
        self.preset = QComboBox()
        for label, expr in PRESETS:
            self.preset.addItem(label, expr)
        self.preset.setCurrentIndex(2)
        self.preset.activated.connect(self._apply_preset)
        prow.addWidget(self.preset, 1)
        lay.addLayout(prow)

        # the five fields
        form = QFormLayout()
        self.f_min = QLineEdit("*/5")
        self.f_hour = QLineEdit("*")
        self.f_dom = QLineEdit("*")
        self.f_mon = QLineEdit("*")
        self.f_dow = QLineEdit("*")
        form.addRow("الدقيقة | minute (0-59)", self.f_min)
        form.addRow("الساعة | hour (0-23)", self.f_hour)
        form.addRow("يوم الشهر | day of month (1-31)", self.f_dom)
        form.addRow("الشهر | month (1-12)", self.f_mon)
        form.addRow("يوم الأسبوع | weekday (0-7)", self.f_dow)
        lay.addLayout(form)
        for f in (self.f_min, self.f_hour, self.f_dom, self.f_mon, self.f_dow):
            f.textChanged.connect(self._update_preview)

        self.expr_label = QLabel()
        self.expr_label.setStyleSheet("font-weight: 700;")
        self.meaning_label = QLabel()
        self.meaning_label.setWordWrap(True)
        lay.addWidget(self.expr_label)
        lay.addWidget(self.meaning_label)

        row2 = QHBoxLayout()
        self.cmd = QLineEdit()
        self.cmd.setPlaceholderText("الأمر | command — /opt/app/backup.sh")
        b = QPushButton("Add | إضافة")
        b.clicked.connect(self.add_entry)
        row2.addWidget(self.cmd, 1)
        row2.addWidget(b)
        lay.addLayout(row2)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["On", "Schedule", "Command", "Last run | آخر تشغيل"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        row3 = QHBoxLayout()
        for label, fn in (("Run now | شغّل الآن", self.run_now),
                          ("Toggle | بدّل", self.toggle), ("Delete | حذف", self.delete),
                          ("Refresh | تحديث", self.refresh)):
            bb = QPushButton(label)
            bb.clicked.connect(fn)
            row3.addWidget(bb)
        lay.addLayout(row3)
        self._update_preview()
        self.refresh()

    # ---- no crontab binary: still show what is really on the machine ----
    def _no_cron_ui(self, lay):
        """cron is missing. Do not leave an empty panel: read the cron files that
        are on disk, say what this panel will do once cron exists, and hand over
        the install command in a field you can copy."""
        head = QLabel("crontab is not installed on this machine, so Z Code cannot add, run or toggle jobs. What is already on disk is read below. | crontab غير مثبّت على الجهاز، فلن يستطيع Z Code إضافة مهام أو تشغيلها أو إيقافها. وما هو موجود بالفعل على القرص معروض أدناه.")
        head.setWordWrap(True)
        head.setContentsMargins(10, 8, 10, 4)
        lay.addWidget(head)

        row = QHBoxLayout()
        self.install_cmd = QLineEdit("sudo apt install cron && sudo systemctl enable --now cron")
        self.install_cmd.setReadOnly(True)
        self.install_cmd.setObjectName("mono")
        row.addWidget(self.install_cmd, 1)
        cp = QPushButton("Copy | نسخ")
        cp.clicked.connect(self._copy_install)
        row.addWidget(cp)
        lay.addLayout(row)

        self.no_cron_note = QLabel("")
        self.no_cron_note.setWordWrap(True)
        lay.addWidget(self.no_cron_note)

        self.disk_view = QPlainTextEdit()
        self.disk_view.setReadOnly(True)
        self.disk_view.setObjectName("mono")
        lay.addWidget(self.disk_view, 1)

        row2 = QHBoxLayout()
        rf = QPushButton("Refresh | تحديث")
        rf.clicked.connect(self._read_cron_files)
        row2.addWidget(rf)
        row2.addStretch(1)
        lay.addLayout(row2)

        once = QLabel("Once cron is installed this panel builds the five fields, adds the job to "
                      "your crontab, runs it now, toggles it off and on, deletes it, and shows the "
                      "last run of each job. | "
                      "أول ما cron يتسطّب، اللوحة هتكوّن الخمس خانات، تضيف المهمة للـ crontab، "
                      "تشغّلها فورًا، توقفها وتشغّلها، تحذفها، وتوضّح آخر تشغيل لكل مهمة.")
        once.setWordWrap(True)
        once.setObjectName("hint")
        lay.addWidget(once)
        self._read_cron_files()

    def _copy_install(self):
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(self.install_cmd.text())
        self.no_cron_note.setText(T("copied the install command | اتنسخ أمر التركيب"))

    def _read_cron_files(self):
        """Everything cron reads, as it is on disk right now."""
        chunks = []
        for path in ("/etc/crontab",):
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    chunks.append("== %s\n%s" % (path, f.read().rstrip() or "(empty)"))
            except OSError as e:
                chunks.append("== %s\n(%s)" % (path, e.strerror or e))
        for d in ("/etc/cron.d", "/var/spool/cron/crontabs", "/var/spool/cron"):
            try:
                names = sorted(n for n in os.listdir(d) if not n.startswith("."))
            except OSError as e:
                chunks.append("== %s\n(%s)" % (d, e.strerror or e))
                continue
            if not names:
                chunks.append("== %s\n(no files)" % d)
                continue
            for n in names:
                fp = os.path.join(d, n)
                try:
                    with open(fp, encoding="utf-8", errors="replace") as f:
                        body = f.read().rstrip()
                    chunks.append("== %s\n%s" % (fp, body or "(empty)"))
                except OSError as e:
                    chunks.append("== %s\n(%s)" % (fp, e.strerror or e))
        self.disk_view.setPlainText("\n\n".join(chunks))
        live = [c for c in chunks if c.split("\n", 1)[1].strip() not in
                ("", "(empty)", "(no files)") and not c.split("\n", 1)[1].startswith("(")]
        self.no_cron_note.setText(
            T("%d cron file(s) with content on disk | ملف كرون يحتوي على محتوى على القرص: %d"
              % (len(live), len(live))) if live else
            T("no cron files with content on this machine | لا توجد ملفات كرون تحتوي على محتوى على هذا الجهاز"))

    def _apply_preset(self, _i):
        expr = self.preset.currentData()
        if expr.startswith("@"):
            self.f_min.setText(expr)
            for f in (self.f_hour, self.f_dom, self.f_mon, self.f_dow):
                f.setText("")
        else:
            m, h, dom, mon, dow = expr.split()
            self.f_min.setText(m)
            self.f_hour.setText(h)
            self.f_dom.setText(dom)
            self.f_mon.setText(mon)
            self.f_dow.setText(dow)
        self._update_preview()

    def _expr(self):
        if self.f_min.text().strip().startswith("@"):
            return self.f_min.text().strip()
        return " ".join(f.text().strip() or "*" for f in
                        (self.f_min, self.f_hour, self.f_dom, self.f_mon, self.f_dow))

    def _update_preview(self):
        expr = self._expr()
        ok = valid_expr(expr)
        self.expr_label.setText(("✓ " if ok else "✗ ") + "\u200e" + expr + "\u200e")
        self.expr_label.setStyleSheet(
            "font-weight: 700; color: %s;" % ("#7ec699" if ok else "#e06c75"))
        set_textT(self.meaning_label, humanize(expr) if ok else "invalid expression | الصيغة غير صحيحة")

    # ---------- crontab I/O ----------
    def _read(self):
        # Row 305: crontab is an external program and can wait on a lock or a
        # broken spool; a ceiling keeps the panel from taking the window with it.
        try:
            p = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            confirm.notice(self, "Cron", T("crontab did not answer in 10s | crontab ما ردش في 10 ثواني"))
            return []
        lines = []
        for l in (p.stdout or "").splitlines():
            s = l.strip()
            if not s or (s.startswith("#") and not s.startswith("# ZCODE_OFF")):
                continue
            enabled = True
            if s.startswith("# ZCODE_OFF "):
                enabled = False
                s = s[len("# ZCODE_OFF "):]
            if s.startswith("@"):
                parts = s.split(None, 1)
                if len(parts) == 2:
                    lines.append({"on": enabled, "sched": parts[0], "cmd": parts[1]})
                continue
            parts = s.split(None, 5)
            if len(parts) == 6 and all(x for x in parts[:5]):
                lines.append({"on": enabled, "sched": " ".join(parts[:5]), "cmd": parts[5]})
        return lines

    def _write(self, lines):
        out = []
        for l in lines:
            line = f"{l['sched']} {l['cmd']}"
            out.append(line if l["on"] else "# ZCODE_OFF " + line)
        try:
            p = subprocess.run(["crontab", "-"], input="\n".join(out) + "\n",
                               capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            confirm.notice(self, "Cron", T("crontab did not answer in 10s | crontab ما ردش في 10 ثواني"))
            return
        if p.returncode != 0:
            confirm.notice(self, "Cron", p.stderr)

    def refresh(self):
        self._lines = self._read()
        last = load_last_run()
        self.table.setRowCount(len(self._lines))
        for i, l in enumerate(self._lines):
            on = QTableWidgetItem("✓" if l["on"] else "✗")
            on.setForeground(Qt.darkGreen if l["on"] else Qt.gray)
            self.table.setItem(i, 0, on)
            self.table.setItem(i, 1, QTableWidgetItem(l["sched"]))
            self.table.setItem(i, 2, QTableWidgetItem(l["cmd"]))
            rec = last.get(_run_key(l["sched"], l["cmd"]))
            if rec:
                mark = "\u2713" if rec.get("exit") == 0 else ("\u2717" if rec.get("exit") else "\u2026")
                cell = QTableWidgetItem("%s %s  %ss" % (mark, str(rec.get("when", ""))[-8:], rec.get("secs", "")))
                cell.setToolTip("exit %s\n%s\n%s" % (rec.get("exit"), rec.get("out", ""), rec.get("err", "")))
                if rec.get("exit") not in (0, None):
                    cell.setForeground(Qt.red)
            else:
                cell = QTableWidgetItem("\u2014")
                cell.setForeground(Qt.gray)
            self.table.setItem(i, 3, cell)
        self.table.resizeColumnToContents(3)
        if self.table.columnWidth(3) < 160:
            self.table.setColumnWidth(3, 160)

    def add_entry(self):
        sched = self._expr()
        cmd = self.cmd.text().strip()
        if not valid_expr(sched):
            confirm.notice(self, "Cron", T("الجدول غير صحيح | invalid schedule: ") + sched)
            return
        if not cmd:
            confirm.notice(self, "Cron", "اكتب الأمر | enter a command")
            return
        lines = self._read()
        lines.append({"on": True, "sched": sched, "cmd": cmd})
        self._write(lines)
        self.cmd.clear()
        self.refresh()

    def _sel(self):
        r = self.table.currentRow()
        return r if 0 <= r < len(self._lines) else None

    def run_now(self):
        """Run the selected entry's command right now and record what it did."""
        r = self._sel()
        if r is None:
            confirm.notice(self, "Cron", T("اختر سطرًا أولًا | pick an entry first"))
            return
        if getattr(self, "_runner", None) is not None:
            return
        line = self._lines[r]
        cmd = line["cmd"]
        if not confirm.ask(
                self, T("تشغيل الآن | run now"),
                T("سيُشغَّل هذا الأمر الآن بالحرف:\n%s\n\nCommand to run now:\n%s" % (cmd, cmd))):
            return
        self._runner = _CronRunner(cmd)
        self._runner.done.connect(lambda rec: self._ran(line, rec))
        self._runner.start()

    def _ran(self, line, rec):
        save_last_run(_run_key(line["sched"], line["cmd"]), rec)
        self._runner = None
        self.refresh()
        confirm.notice(
            self, T("نتيجة التشغيل | run result"),
            T("خرج بكود %s بعد %s ثانية\n\n%s\n%s"
              % (rec.get("exit"), rec.get("secs"), (rec.get("out") or "")[-800:],
                 (rec.get("err") or "")[-400:])))

    def toggle(self):
        r = self._sel()
        if r is None:
            return
        lines = self._read()
        lines[r]["on"] = not lines[r]["on"]
        self._write(lines)
        self.refresh()

    def delete(self):
        r = self._sel()
        if r is None:
            return
        lines = self._read()
        del lines[r]
        self._write(lines)
        self.refresh()
