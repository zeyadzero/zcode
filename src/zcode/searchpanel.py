"""Search & replace across files (Ctrl+Shift+F). grep runs off the UI thread."""
import os
import subprocess
from .hint import need, say
from .i18n import T
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                             QPushButton, QTreeWidget, QTreeWidgetItem, QLabel,
                             QCheckBox, QMessageBox)


class _GrepWorker(QThread):
    done = pyqtSignal(list)

    def __init__(self, root, query, case, parent=None):
        super().__init__(parent)
        self.root = root
        self.query = query
        self.case = case

    def run(self):
        cmd = ["grep", "-rn", "--binary-files=without-match"]
        if not self.case:
            cmd.append("-i")
        cmd += ["--exclude-dir=.git", "--exclude-dir=node_modules",
                "--exclude-dir=__pycache__", "-m", "200", "-e", self.query, self.root]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except Exception:
            self.done.emit([])
            return
        hits = []
        for line in p.stdout.splitlines():
            # path:lineno:text (paths may contain colons on weird names; split twice)
            parts = line.split(":", 2)
            if len(parts) == 3:
                hits.append((parts[0], parts[1], parts[2][:300]))
        self.done.emit(hits)


class SearchPanel(QWidget):
    """Find in files + replace in files, results clickable."""

    def __init__(self, get_root, open_at, parent=None):
        super().__init__(parent)
        self.get_root = get_root
        self.open_at = open_at  # (path, line_no)
        self.worker = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        row1 = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search in files | ابحث في الملفات")
        self.query.returnPressed.connect(self.search)
        self.case = QCheckBox("Aa")
        self.case.setToolTip(T("Case sensitive | تمييز الحروف"))
        go = QPushButton("Search | بحث")
        go.setObjectName("accent")
        go.clicked.connect(self.search)
        row1.addWidget(self.query, 1)
        row1.addWidget(self.case)
        row1.addWidget(go)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        self.repl = QLineEdit()
        self.repl.setPlaceholderText("Replace with | استبدل بـ")
        rep = QPushButton("Replace all | استبدال الكل")
        rep.clicked.connect(self.replace_all)
        row2.addWidget(self.repl, 1)
        row2.addWidget(rep)
        lay.addLayout(row2)

        self.status = QLabel("")
        lay.addWidget(self.status)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(self._jump)
        lay.addWidget(self.tree, 1)

    def search(self):
        q = self.query.text()
        root = self.get_root()
        if not need(self, q.strip() and root,
                    "Type what to search for, and open a folder first. | "
                    "اكتب ما تبحث عنه، وافتح مجلدًا أولًا."):
            return
        try:
            running = bool(self.worker) and self.worker.isRunning()
        except RuntimeError:
            running, self.worker = False, None  # wrapper outlived its QThread
        if running:
            self.worker.terminate()
        self.status.setText("…")
        self.tree.clear()
        self.worker = _GrepWorker(root, q, self.case.isChecked(), self)
        self.worker.done.connect(self._show)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.start()

    def _show(self, hits):
        self.tree.clear()
        by_file = {}
        for path, ln, text in hits:
            by_file.setdefault(path, []).append((ln, text))
        for path, rows in by_file.items():
            top = QTreeWidgetItem([f"{os.path.relpath(path, self.get_root())}  ({len(rows)})"])
            try:
                from .fileicons import file_icon
                top.setIcon(0, file_icon(path, is_dir=False, theme=getattr(self.window(), "mode", "Z Dark")))
            except Exception:
                pass
            self.tree.addTopLevelItem(top)
            for ln, text in rows:
                it = QTreeWidgetItem([f"  {ln}: {text.strip()}"])
                it.setData(0, Qt.UserRole, (path, int(ln)))
                top.addChild(it)
        self.tree.expandAll()
        self.status.setText(T(f"{len(hits)} نتيجة | results") if hits else T("لا توجد نتائج | no results"))

    def _jump(self, item, _col):
        data = item.data(0, Qt.UserRole)
        if data:
            self.open_at(data[0], data[1])

    def replace_all(self):
        q = self.query.text()
        r = self.repl.text()
        root = self.get_root()
        if not need(self, q.strip() and root,
                    "Type what to find, and open a folder first. | "
                    "اكتب الكلمة التي تبحث عنها، وافتح مجلدًا أولًا."):
            return
        # list files with matches, then sed -i on them (fixed-string-ish via python)
        try:
            p = subprocess.run(
                ["grep", "-rl", "--binary-files=without-match", "-e", q, root,
                 "--exclude-dir=.git", "--exclude-dir=node_modules"],
                capture_output=True, text=True, timeout=30)
        except Exception as ex:
            self.status.setText(str(ex))
            return
        files = [f for f in p.stdout.splitlines() if f]
        # read every file first: strict UTF-8 only, so a Latin-1 or binary file is
        # skipped instead of being rewritten with replacement characters
        plan, skipped = [], []
        for f in files:
            try:
                with open(f, "rb") as fh:
                    raw = fh.read()
                body = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                skipped.append(f)
                continue
            n = body.count(q)
            if n:
                plan.append((f, raw, body, n))
        total = sum(x[3] for x in plan)
        if not plan:
            self.status.setText(T("لا شيء للاستبدال | nothing to replace"
                                  + (" (%d skipped) | (تخطّي %d)" % (len(skipped), len(skipped)) if skipped else "")))
            return
        from .danger import ask
        if not ask(self, "replace in files | استبدال في الملفات",
                   "%d occurrences in %d files under %s will be changed. The originals are copied to a backup folder first. | "
                   "سيُغيَّر %d موضعًا في %d ملفًا داخل %s. تُنسخ الأصول إلى مجلد نسخ احتياطي أولًا."
                   % (total, len(plan), root, total, len(plan), root)):
            return
        import time
        bdir = os.path.join(os.path.expanduser("~"), ".local", "share", "zcode", "replace-backup",
                            time.strftime("%Y%m%d-%H%M%S"))
        count, failed = 0, []
        try:
            os.makedirs(bdir, exist_ok=True)
        except OSError as ex:
            self.status.setText(T("خطأ | error: %s" % ex))
            return
        for i, (f, raw, body, n) in enumerate(plan):
            try:
                rel = os.path.relpath(f, root).replace(os.sep, "__")
                with open(os.path.join(bdir, "%03d__%s" % (i, rel)), "wb") as bf:
                    bf.write(raw)
                with open(f, "w", encoding="utf-8", newline="") as fh:
                    fh.write(body.replace(q, r))
                count += n
            except OSError as ex:
                failed.append("%s: %s" % (f, ex))
        msg = T("تم الاستبدال %s في %s ملف | replaced %s in %s files" % (count, len(plan) - len(failed), count, len(plan) - len(failed)))
        msg += T(" - النسخ الاحتياطية في %s | - backups in %s" % (bdir, bdir))
        if failed:
            msg += T(" - فشل %d | - %d failed" % (len(failed), len(failed)))
        self.status.setText(msg)
        if failed:
            QMessageBox.warning(self, "Z Code", "\n".join(failed[:20]))
        # the search that follows rewrites the status line, so the backup folder is
        # also told to the user in the shared box (full path, open folder)
        from .savefeedback import saved
        saved(self, bdir, note=T("النسخ الاحتياطية للملفات قبل الاستبدال | the files as they were before the replace"))
        self.search()
