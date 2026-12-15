"""Search & replace across files (Ctrl+Shift+F). grep runs off the UI thread."""
import os
import subprocess
from .hint import need, say
from .i18n import T, files_ar, sites_ar
from . import confirm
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
        self.undo_btn = QPushButton("Undo last replace | تراجع عن آخر استبدال")
        self.undo_btn.setToolTip(T("أعِد الملفات التي غيّرها آخر استبدال | "
                                   "put back the files the last replace changed"))
        self.undo_btn.clicked.connect(self.undo_last)
        row2.addWidget(self.repl, 1)
        row2.addWidget(rep)
        row2.addWidget(self.undo_btn)
        lay.addLayout(row2)

        self.status = QLabel("")
        lay.addWidget(self.status)

        self.tree = QTreeWidget()
        # one column of "file: line  text": a header would only carry Qt's default column
        # number, which reads as a column called 1
        self.tree.setHeaderHidden(True)
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(self._jump)
        lay.addWidget(self.tree, 1)

    def shutdown(self, ms=3000):
        """Stop a running grep worker. Without this the QThread outlives the window and
        the interpreter aborts at teardown (exit 134) when the app closes mid-search."""
        w = getattr(self, "worker", None)
        if w is None:
            return
        try:
            if w.isRunning():
                w.terminate()
                w.wait(ms)
        except RuntimeError:
            pass
        self.worker = None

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
                   "سيُغيَّر %s في %s داخل %s. تُنسخ الأصول إلى مجلد نسخ احتياطي أولًا."
                   % (total, len(plan), root, sites_ar(total), files_ar(len(plan)), root)):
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
        manifest = []
        for i, (f, raw, body, n) in enumerate(plan):
            try:
                rel = os.path.relpath(f, root).replace(os.sep, "__")
                bname = "%03d__%s" % (i, rel)
                with open(os.path.join(bdir, bname), "wb") as bf:
                    bf.write(raw)
                with open(f, "w", encoding="utf-8", newline="") as fh:
                    fh.write(body.replace(q, r))
                count += n
                manifest.append({"backup": bname, "path": f, "bytes": len(raw)})
            except OSError as ex:
                failed.append("%s: %s" % (f, ex))
        # the backup file names throw the directory structure away, so the way back
        # has to be written down: one manifest, inside the folder, next to the copies
        try:
            import json
            with open(os.path.join(bdir, "manifest.json"), "w", encoding="utf-8") as mf:
                json.dump({"root": root, "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
                           "query": q, "replacement": r, "files": manifest}, mf,
                          ensure_ascii=False, indent=1)
        except OSError as ex:
            failed.append("manifest: %s" % ex)
        msg = T("تم الاستبدال %s في %s ملف | replaced %s in %s files" % (count, len(plan) - len(failed), count, len(plan) - len(failed)))
        msg += T(" - النسخ الاحتياطية في %s | - backups in %s" % (bdir, bdir))
        if failed:
            msg += T(" - فشل %d | - %d failed" % (len(failed), len(failed)))
        self.status.setText(msg)
        if failed:
            confirm.notice(self, "Z Code", "\n".join(failed[:20]))
        # the search that follows rewrites the status line, so the backup folder is
        # also told to the user in the shared box (full path, open folder)
        from .savefeedback import saved
        saved(self, bdir, note=T("النسخ الاحتياطية للملفات قبل الاستبدال | the files as they were before the replace"),
              on_undo=(lambda: self.undo_replace(bdir)) if manifest else None)
        self.search()

    def undo_last(self):
        """Undo the newest replace that has not been undone yet.

        The button on the saved box only lives as long as that box, so this is the
        way back once it is closed: the folders are all still on disk, each with the
        manifest that says which file came from where."""
        base = os.path.join(os.path.expanduser("~"), ".local", "share", "zcode", "replace-backup")
        try:
            ready = sorted(d for d in os.listdir(base)
                           if os.path.isfile(os.path.join(base, d, "manifest.json")))
        except OSError:
            ready = []
        if not ready:
            self.status.setText(T("لا يوجد استبدال سابق للتراجع عنه | no earlier replace left to undo"))
            return 0, 0
        return self.undo_replace(os.path.join(base, ready[-1]))

    def undo_replace(self, bdir):
        """Put every file the last replace touched back exactly as it was.

        The replace is the thing being undone, so this is destructive too: it asks
        first and names how many files go back and where. Anything edited in those
        files after the replace is overwritten - the question says so."""
        import json
        import shutil
        from .danger import ask
        from .savefeedback import saved
        try:
            with open(os.path.join(bdir, "manifest.json"), encoding="utf-8") as mf:
                data = json.load(mf)
        except (OSError, ValueError) as ex:
            done = os.path.join(bdir, "manifest.undone.json")
            if os.path.isfile(done):
                confirm.notice(self, "Z Code", T(
                    "تم التراجع عن هذا الاستبدال من قبل | this replace was already undone"))
            else:
                confirm.notice(self, "Z Code", T(
                    "لا يوجد ملف مانيفست في %s، فلا يمكن إرجاع الملفات إلى مساراتها | "
                    "no manifest in %s, so there is no way back to the original paths" % (bdir, bdir)))
            return 0, 0
        files = data.get("files") or []
        root = data.get("root") or ""
        if not files:
            confirm.notice(self, "Z Code", T("المانيفست فاضي | the manifest is empty"))
            return 0, 0
        shown = [e.get("path", "?") for e in files[:8]]
        note = "\n".join(shown)
        if len(files) > len(shown):
            note += "\n" + T("و%s غيرهم | and %d more" % (len(files) - len(shown), len(files) - len(shown)))
        if not ask(self, "undo the replace | تراجع عن الاستبدال",
                   "%d files under %s go back to how they were before the replace. Anything edited in them since the replace is overwritten. | ستعود الملفات (%d) داخل %s كما كانت قبل الاستبدال. أي تعديل أُجري عليها بعد الاستبدال سيُحذف."
                   % (len(files), root, len(files), root), note=note):
            return 0, 0
        ok, failed = 0, []
        for e in files:
            try:
                shutil.copy2(os.path.join(bdir, e["backup"]), e["path"])
                ok += 1
            except (OSError, KeyError) as ex:
                failed.append("%s: %s" % (e.get("path", "?"), ex))
        if failed:
            confirm.notice(self, "Z Code", "\n".join(failed[:20]))
        if ok:
            # this backup is spent: mark it so the panel's undo button moves on to the
            # next one instead of putting the same files back twice
            try:
                os.replace(os.path.join(bdir, "manifest.json"),
                           os.path.join(bdir, "manifest.undone.json"))
            except OSError:
                pass
        saved(self, root or bdir, what=T("تراجع عن الاستبدال | undo the replace"),
              note=T("عادت الملفات كما كانت: %d%s | %d files are back as they were%s"
                     % (ok, "" if not failed else T("، و%d فشلوا" % len(failed)),
                        ok, "" if not failed else T(", %d failed" % len(failed)))))
        self.search()
        return ok, len(failed)
