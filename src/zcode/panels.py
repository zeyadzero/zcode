"""Right-dock DevOps panels: Git, Docker, Compose, Kubernetes, SSH, AWS, Tools."""
import json
import os
import shutil
import subprocess
from PyQt5.QtCore import Qt, QProcess, pyqtSignal
from .gitgraph import CommitGraphView, parse_log
from .hint import need, say
from .i18n import set_textT, pick, current_lang, T, plural_pair
from .pathtext import short_path
from . import confirm
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                             QPushButton, QLineEdit, QPlainTextEdit, QComboBox,
                             QListWidget, QListWidgetItem, QTabWidget,
                             QTableWidget, QTableWidgetItem,
                             QHeaderView, QMessageBox, QInputDialog, QSpinBox,
                             QCheckBox, QFormLayout, QDialog, QDialogButtonBox,
                             QApplication)


def _which(name):
    return shutil.which(name) is not None


def no_tool_row(lay, tool, buttons, install=""):
    """A panel's own buttons, drawn but disabled, when its tool is missing (row 400).

    Seven panels returned before building their button row, so a machine without the tool
    showed one sentence and no sign of what the panel does. The row stays, every command
    button in it, each one disabled with the reason on it, and one visible line saying where
    the tool comes from. The reference inside this app is the AWS panel (its command buttons
    disabled plus "Configure in terminal") and cronpanel._no_cron_ui.
    """
    reason = T("Needs %s, which is not installed on this machine. | يحتاج %s وهو غير مثبّت على هذا الجهاز."
               % (tool, tool))
    row = QHBoxLayout()
    made = []
    for label in buttons:
        b = QPushButton(T(label))
        b.setObjectName("noToolBtn")
        b.setEnabled(False)
        b.setToolTip(reason)
        b.setProperty("noToolReason", reason)
        row.addWidget(b)
        made.append(b)
    lay.addLayout(row)
    line = QLabel(T(install or ("Install %s, then reopen this tab. | ثبّت %s ثم أعد فتح هذا التبويب."
                                % (tool, tool))))
    line.setObjectName("hint")
    line.setWordWrap(True)
    lay.addWidget(line)
    return made


def _is_err_line(line):
    low = line.strip().lower()
    return low.startswith(("fatal:", "error:", "warning:"))


_STATUS_WORDS = {"M": "mod", "A": "add", "D": "del", "R": "ren",
                 "C": "cop", "U": "cfl", "T": "typ"}


def _status_label(code):
    """Readable marker for a git porcelain XY code ("new", "mod", "mod+")."""
    if code == "??":
        return "new"
    if code == "!!":
        return "ign"
    word = ""
    for ch in code:
        if ch in _STATUS_WORDS:
            word = _STATUS_WORDS[ch]
            break
    if not word:
        return (code.strip() or "?")[:3]
    if code[:1].strip():          # X column set = staged in the index
        word += "+"
    return word


def _row_code_path(item):
    """(code, path) of a changes-list row; item data first, text as fallback."""
    code = item.data(Qt.UserRole)
    path = item.data(Qt.UserRole + 1)
    if code is None or path is None:
        text = item.text()
        code, path = text[:2], text[3:]
    path = (path or "").strip()
    if " -> " in path:
        path = path.split(" -> ")[-1]
    return code or "", path


def _first_clean_line(out):
    for line in out.splitlines():
        if line.strip() and not _is_err_line(line):
            return line.strip()
    return ""


def QTimer_singleShot_delete(proc):
    from PyQt5.QtCore import QTimer
    QTimer.singleShot(0, proc.deleteLater)


from .textdir import follow_content  # noqa: E402

class CmdRunner(QWidget):
    """Base: run commands async, show output."""
    _live = set()      # every in-flight QProcess, app-wide
    _hooked = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = None
        # once per app: kill in-flight children before Qt tears us down
        if not CmdRunner._hooked:
            app = QApplication.instance()
            if app is not None:
                app.aboutToQuit.connect(CmdRunner.shutdown_all)
                CmdRunner._hooked = True

    @classmethod
    def shutdown_all(cls):
        """Disconnect + kill every in-flight child so no finished callback
        touches torn-down widgets and Qt never warns about live children."""
        for p in list(cls._live):
            try:
                p.disconnect()  # drop signal handlers first
                if p.state() != QProcess.NotRunning:
                    p.kill()
                    p.waitForFinished(1500)
            except RuntimeError:
                pass  # underlying C++ object already gone
        cls._live.clear()

    def run(self, args, cwd=None, on_done=None, input_text=None, replace=False, no_tty=False, env_extra=None):
        # concurrent by default: a refresh often fans out several commands and
        # killing the previous one silently ate their results
        if replace:
            try:
                if self.proc and self.proc.state() != QProcess.NotRunning:
                    self.proc.kill()
            except RuntimeError:
                self.proc = None
        if no_tty and shutil.which("setsid"):
            # 3.67.1: no controlling terminal, so ssh-keygen reads the passphrase from
            # stdin instead of waiting on /dev/tty forever (the 'generating...' hang)
            args = ["setsid", "-w"] + list(args)
        proc = QProcess(self)
        if no_tty:
            # with a display set and no tty, ssh-keygen asks an askpass program instead of
            # reading stdin: it hangs (popup) or silently ignores the passphrase. Never.
            from PyQt5.QtCore import QProcessEnvironment
            env = QProcessEnvironment.systemEnvironment()
            for k in ("DISPLAY", "WAYLAND_DISPLAY", "SSH_ASKPASS"):
                env.remove(k)
            env.insert("SSH_ASKPASS_REQUIRE", "never")
            proc.setProcessEnvironment(env)
        if env_extra:
            from PyQt5.QtCore import QProcessEnvironment
            env = QProcessEnvironment.systemEnvironment()
            for k, v in env_extra.items():
                env.insert(k, v)
            proc.setProcessEnvironment(env)
        self.proc = proc
        CmdRunner._live.add(proc)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        out = []
        def _read(p=proc):
            try:
                out.append(bytes(p.readAllStandardOutput()).decode("utf-8", "replace"))
            except RuntimeError:
                pass
        proc.readyReadStandardOutput.connect(_read)
        if cwd:
            proc.setWorkingDirectory(cwd)
        def _done(code, _status, p=proc):
            CmdRunner._live.discard(p)
            if on_done:
                try:
                    on_done("".join(out), code)
                except RuntimeError:
                    pass
            QTimer_singleShot_delete(p)
        proc.finished.connect(_done)
        proc.start(args[0], args[1:])
        if input_text:
            proc.write(input_text.encode("utf-8"))
            proc.closeWriteChannel()


class OutputBox(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        # row 73: a tool's output is code when it is code and prose when the tool
        # is reporting a sentence - the widget takes the direction of each line
        # instead of the left-to-right every text widget is forced into
        follow_content(self)


class ActsOnBar(QWidget):
    """Top strip on resource tools: says clearly WHAT the tool acts on.
    Folder tools show the current project folder, a Change button and an
    empty state when no folder is open; `what` covers non-folder tools."""
    def __init__(self, get_cwd=None, pick_dir=None, what="", parent=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self.pick_dir = pick_dir
        self._what = what
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        self.lbl = QLabel()
        self.lbl.setObjectName("hint")
        self.lbl.setWordWrap(True)
        self.lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.lbl, 1)
        if pick_dir is not None:
            b = QPushButton("Change… | تغيير")
            b.setToolTip(T("pick the folder this tool works on | اختر المجلد الذي تعمل عليه الأداة"))
            b.clicked.connect(self._pick)
            lay.addWidget(b)
        self.refresh()

    def _pick(self):
        if self.pick_dir:
            self.pick_dir()
        self.refresh()

    def showEvent(self, ev):
        self.refresh()
        super().showEvent(ev)

    def refresh(self):
        if self._what == "docker":
            set_textT(self.lbl,
                      "Acts on: the Docker daemon of this machine (images and containers here, not a folder) | "
                      "يعمل على: Docker الخاص بهذا الجهاز (صور وحاويات الجهاز، وليس مجلدًا)")
            return
        cwd = self.get_cwd() if self.get_cwd else None
        if cwd:
            set_textT(self.lbl,
                      "Project: %s — every button below runs in this folder | "
                      "المشروع: %s. كل زر بالأسفل يعمل داخل هذا المجلد"
                      % (short_path(cwd), short_path(cwd)))
        else:
            set_textT(self.lbl,
                      "No project folder open. Open a folder (File > Open Folder or Change…) and this tool works on it. | "
                      "لا يوجد مجلد مشروع مفتوح. افتح مجلدًا (من قائمة File أو زر تغيير) وستعمل الأداة عليه.")


class GitPanel(CmdRunner):
    def __init__(self, get_cwd, pick_dir=None):
        super().__init__()
        self.get_cwd = get_cwd
        self.open_diff = None   # callable set by MainWindow
        lay = QVBoxLayout(self)
        self.acts = ActsOnBar(get_cwd, pick_dir)
        lay.addWidget(self.acts)
        self.branch = QLabel("no repository | لا مستودع")
        self.branch.setStyleSheet("font-weight:700;")
        lay.addWidget(self.branch)
        # its own status line: a hint ("pick a changed file first") must never
        # overwrite the git output pane
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        brow = QHBoxLayout()
        self.branch_combo = QComboBox()
        self.branch_combo.activated.connect(self.git_checkout)
        newb = QPushButton("+ Branch | فرع")
        newb.clicked.connect(self.git_new_branch)
        diffb = QPushButton("Diff | فروقات")
        diffb.clicked.connect(self.git_diff_selected)
        brow.addWidget(self.branch_combo, 1)
        brow.addWidget(newb)
        brow.addWidget(diffb)
        lay.addLayout(brow)
        # 4 columns, every action button the same width: separate HBoxes made the
        # last row (3 buttons) wider than the rows above it.
        top = QGridLayout()
        top.setSpacing(6)
        for i, (label, fn) in enumerate((("Init | بدء", self.git_init),
                                         ("Add all | ضيف الكل", self.git_add),
                                         ("Pull | سحب", self.git_pull),
                                         ("Push | رفع", self.git_push))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            top.addWidget(b, 0, i)
        lay.addLayout(top)
        crow = QHBoxLayout()
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("commit message | رسالة Commit")
        cb = QPushButton("Commit | الالتزام")
        cb.clicked.connect(self.git_commit)
        crow.addWidget(self.msg, 1)
        crow.addWidget(cb)
        lay.addLayout(crow)
        grid = QGridLayout()
        grid.setSpacing(6)
        acts = (("Refresh | تحديث", self.refresh),
                ("Fetch | جلب", lambda: self._git_then_refresh(["fetch"])),
                ("Stash changes | خزّن", self.git_stash),
                ("Stash pop | استرجاع", self.git_stash_pop),
                ("Del branch | حذف الفرع", self.git_del_branch),
                ("Checkout… | انتقل", self.git_checkout_ask),
                ("Switch… | بدّل", self.git_switch_ask),
                ("Merge… | ادمج", self.git_merge),
                ("Tag… | تاج", self.git_tag),
                ("Pull rebase | اسحب ريبيس", self.git_pull_rebase),
                ("Undo commit | تراجع عن Commit", self.git_reset_soft),
                ("Clean | تنظيف", self.git_clean))
        for i, (label, fn) in enumerate(acts):
            b = QPushButton(label)
            b.clicked.connect(fn)
            grid.addWidget(b, i // 4, i % 4)
        lay.addLayout(grid)
        from PyQt5.QtWidgets import QSplitter
        split = QSplitter(Qt.Vertical)
        self.graph = CommitGraphView()
        self.graph.commit_selected.connect(self.show_commit)
        self.graph.run_git = lambda args, done: self._git(args, done)
        self.graph.current_branch = lambda: self.branch.text().replace("⎇ ", "").strip()
        self.graph.refresh = self.refresh
        split.addWidget(self.graph)
        self.status_list = QListWidget()
        self.status_list.setToolTip(
            "double-click: stage/unstage | نقرتان: جهّز / ألغِ التجهيز")
        self.status_list.itemDoubleClicked.connect(self.git_toggle_stage)
        split.addWidget(self.status_list)
        self.out = OutputBox()
        split.addWidget(self.out)
        split.setSizes([220, 180, 220])
        lay.addWidget(split, 1)
        self.refresh()

    def _git(self, args, on_done=None):
        self.run(["git"] + args, cwd=self.get_cwd(),
                 on_done=on_done or (lambda o, c: self.out.setPlainText(o)))

    def refresh(self):
        self.acts.refresh()
        if not _which("git"):
            self.out.setPlainText(T("git not installed | Git غير مثبّت"))
            return
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        live = lambda fn: (lambda o, c, g=gen: g == self._gen and fn(o, c))
        self._git(["rev-parse", "--abbrev-ref", "HEAD"],
                  live(lambda o, c: self.branch.setText("⎇ " + (
                      _first_clean_line(o) if c == 0 and _first_clean_line(o) else "no repo"))))
        self._git(["status", "--porcelain"], live(self._fill_status))
        self._git(["branch", "--format=%(refname:short) %(HEAD)"], live(self._fill_branches))
        self._git(["log", "--all", "--decorate",
                   "--topo-order", "--pretty=format:%H|%h|%P|%D|%s", "-n", "80"],
                  live(self._fill_graph))

    def _fill_branches(self, out, code):
        cur = ""
        names = []
        if code == 0:
            for line in out.splitlines():
                if _is_err_line(line):
                    continue
                parts = line.split()
                if not parts:
                    continue
                names.append(parts[0])
                if len(parts) > 1 and parts[1] == "*":
                    cur = parts[0]
        self._branch_names = list(names)
        self.branch_combo.blockSignals(True)
        self.branch_combo.clear()
        if names:
            self.branch_combo.addItems(names)
            if cur in names:
                self.branch_combo.setCurrentText(cur)
        else:
            # an empty combo is a blank box with a dropdown arrow: say what it is
            self.branch_combo.addItem(T("no branches yet | لا فروع بعد"))
            it = self.branch_combo.model().item(0)
            if it is not None:
                it.setEnabled(False)
        self.branch_combo.blockSignals(False)

    def git_checkout(self, _i):
        name = self.branch_combo.currentText().strip()
        if name and name in getattr(self, "_branch_names", []):
            self._git(["checkout", name], lambda o, c: self.refresh())

    def git_new_branch(self):
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "فرع جديد | new branch", "اسم الفرع | name:")
        if ok and name.strip():
            self._git(["checkout", "-b", name.strip()], lambda o, c: self.refresh())

    def git_diff_selected(self):
        it = self.status_list.currentItem()
        if not need(self, it, "Pick a changed file in the list first. | اختر ملفًا متغيرًا من القائمة أولًا."):
            return
        if not self.open_diff:
            say(self, "No diff viewer is available here. | لا يوجد عارض فروقات متاح هنا.")
            return
        code, path = _row_code_path(it)
        root = self.get_cwd()
        self.open_diff(os.path.join(root, path) if root else path)

    def _fill_status(self, out, code):
        self.status_list.clear()
        if code != 0:
            return
        for line in out.splitlines():
            if _is_err_line(line) or len(line) < 4:
                continue
            code, path = line[:2], line[3:].strip()
            item = QListWidgetItem("%s %s" % (_status_label(code), path))
            item.setData(Qt.UserRole, code)
            item.setData(Qt.UserRole + 1, path)
            item.setToolTip(line)
            self.status_list.addItem(item)

    def git_init(self):
        self._git(["init"], lambda o, c: self.refresh())

    def git_add(self):
        self._git(["add", "-A"], lambda o, c: self.refresh())

    def git_commit(self):
        m = self.msg.text().strip() or "update"
        self._git(["commit", "-m", m], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def _git_then_refresh(self, args):
        """Run git, SHOW what it said, then refresh.

        Pull/Push/Fetch used to pass refresh as the finished handler, so the
        command's own output was thrown away: a failed pull or a rejected push
        looked like a dead button."""
        def done(o, c):
            txt = (o or "").strip()
            self.out.setPlainText(txt or T("git finished with no output | git خلص من غير ناتج"))
            self.refresh()
        self._git(args, done)

    def git_pull(self):
        self._git_then_refresh(["pull"])

    def git_push(self):
        self._git_then_refresh(["push"])

    def _fill_graph(self, out, code):
        if code == 0:
            commits, nlanes, row_of = parse_log(out)
            self.graph.set_rows(commits, nlanes, row_of)
        else:
            self.graph.set_rows([], 1, {})

    def show_commit(self, ghash):
        self._git(["show", "--stat", "--decorate", ghash],
                  lambda o, c: self.out.setPlainText(o))

    def git_toggle_stage(self, item):
        code, path = _row_code_path(item)
        if not path:
            return
        code = (code + "  ")[:2]
        x, y = code[0], code[1]
        if x == "?" or y != " ":
            self._git(["add", "--", path], lambda o, c: self.refresh())
        else:
            self._git(["restore", "--staged", "--", path], lambda o, c: self.refresh())

    def git_checkout_ask(self):
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Checkout | انتقال",
                                        "branch or commit | الفرع أو Commit:")
        if ok and name.strip():
            self._git(["checkout", name.strip()], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_switch_ask(self):
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Switch branch | بدّل الفرع",
                                        "branch (new: prefix with +) | الفرع (جديد: ابدأ بـ +):")
        if ok and name.strip():
            n = name.strip()
            if n.startswith("+"):
                self._git(["switch", "-c", n[1:].strip()], lambda o, c: (self.out.setPlainText(o), self.refresh()))
            else:
                self._git(["switch", n], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_merge(self):
        name = self.branch_combo.currentText().strip()
        cur = self.branch.text().replace("⎇ ", "").strip()
        if not name or name == cur:
            self.out.setPlainText(T("Pick another branch to merge | اختر فرعًا آخر للدمج"))
            return
        r = confirm.ask(self, "Merge | دمج",
                                 "This runs: git merge %s | سينفّذ: git merge %s" % (name, name))
        if r:
            self._git(["merge", name], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_tag(self):
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Tag | الوسم", "tag name | اسم التاج:")
        if ok and name.strip():
            self._git(["tag", name.strip()], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_pull_rebase(self):
        self._git(["pull", "--rebase"], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_reset_soft(self):
        r = confirm.ask(
            self, "Undo commit | تراجع عن Commit",
            "This runs: git reset --soft HEAD~1 (last commit undone, changes stay staged) | "
            "سينفّذ: git reset --soft HEAD~1 (يُلغى آخر Commit وتبقى التعديلات في منطقة التجهيز)")
        if r:
            self._git(["reset", "--soft", "HEAD~1"], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_clean(self):
        r = confirm.ask(
            self, "Clean | التنظيف",
            "This runs: git clean -fd - untracked files are DELETED forever | "
            "سينفّذ: git clean -fd. ستُحذف الملفات غير المتتبَّعة نهائيًا")
        if r:
            self._git(["clean", "-fd"], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_stash(self):
        self._git(["stash", "push"], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_stash_pop(self):
        self._git(["stash", "pop"], lambda o, c: (self.out.setPlainText(o), self.refresh()))

    def git_del_branch(self):
        name = self.branch_combo.currentText().strip()
        if not name:
            return
        cur = self.branch.text().replace("⎇ ", "").strip()
        if name == cur:
            self.out.setPlainText(T("cannot delete the current branch | لا يمكن حذف الفرع الحالي"))
            return
        # each side is formatted on its own and then paired: a pair formatted as one string
        # is split by T() and the Arabic side lost the branch name (measured on the frame)
        r = confirm.ask(self, "Del branch | حذف الفرع",
                        pick("Delete branch %s? | تمسح الفرع %s؟" % (name, name), current_lang()))
        if r:
            self._git(["branch", "-d", name], lambda o, c: (self.out.setPlainText(o), self.refresh()))


# row 400: the Docker panel's labels, one place, read by both the real row and the
# missing-tool row so the two can never disagree
_DOCKER_CONTAINER_BUTTONS = ("ps", "Start | تشغيل", "Stop | إيقاف", "Logs | السجلات", "Remove | إزالة")
_DOCKER_IMAGE_BUTTONS = ("Refresh | تحديث", "Remove | إزالة", "Prune | تنظيف")


class DockerPanel(CmdRunner):
    """Zeyad Docker Manager inside Z Code: containers, images, prune."""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._run_in_terminal = run_in_terminal
        lay = QVBoxLayout(self)
        self.acts = ActsOnBar(what="docker")
        lay.addWidget(self.acts)
        if not _which("docker"):
            # row 400: every command button the panel has, drawn and disabled with its reason
            no_tool_row(lay, "docker", list(_DOCKER_CONTAINER_BUTTONS) + list(_DOCKER_IMAGE_BUTTONS),
                        "Install Docker from the Tool Installer tab in the tools dock "
                        "(or Ctrl+Shift+P and type Tool Installer), then this panel manages "
                        "containers and images here. | ثبّت Docker من تبويب «مثبّت الأدوات» داخل "
                        "لوحة الأدوات، وبعدها تدير من هنا الحاويات والصور.")
            lay.addStretch(1)
            return
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)

        # --- containers tab ---
        containers = QWidget()
        cl = QVBoxLayout(containers)
        row = QHBoxLayout()
        for label, fn in zip(_DOCKER_CONTAINER_BUTTONS,
                             (self.refresh, self.start, self.stop, self.logs, self.rm)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        cl.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name | الاسم", "Image | الصورة", "Status | الحالة"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        cl.addWidget(self.table, 1)
        prow = QHBoxLayout()
        self.pull_edit = QLineEdit()
        self.pull_edit.setPlaceholderText("image:tag — e.g. nginx:alpine | مثال: nginx:alpine")
        pb = QPushButton("Pull | سحب")
        pb.clicked.connect(self.pull)
        prow.addWidget(self.pull_edit, 1)
        prow.addWidget(pb)
        cl.addLayout(prow)
        self.out = OutputBox()
        cl.addWidget(self.out, 1)
        self.tabs.addTab(containers, T("Containers | الحاويات"))

        # --- images tab ---
        images = QWidget()
        il = QVBoxLayout(images)
        irow = QHBoxLayout()
        for label, fn in zip(_DOCKER_IMAGE_BUTTONS, (self.img_refresh, self.img_rm, self.img_prune)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            irow.addWidget(b)
        il.addLayout(irow)
        self.img_table = QTableWidget(0, 3)
        self.img_table.setHorizontalHeaderLabels(["Repository | المستودع", "Tag | الوسم", "Size | الحجم"])
        self.img_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.img_table.setSelectionBehavior(QTableWidget.SelectRows)
        il.addWidget(self.img_table, 1)
        self.tabs.addTab(images, T("Images | الصور"))

        # --- layers + registry tabs (3.36.0) ---
        from .dockerx import LayersPage, RegistryPage
        self.layers_page = LayersPage()
        self.tabs.addTab(self.layers_page, T("Layers | الطبقات"))
        self.registry_page = RegistryPage(
            run_pull=lambda img: self.run(["docker", "pull", img],
                                          on_done=lambda o, c: self.out.setPlainText(o)))
        self.tabs.addTab(self.registry_page, T("Registry | السجل"))
        from .registrypanel import RegistriesTabs
        self.registries = RegistriesTabs(run_in_terminal=run_in_terminal)
        self.tabs.addTab(self.registries, T("Registries | السجلات"))

        self.refresh()
        self.img_refresh()

    def _sel_name(self):
        r = self.table.currentRow()
        return self.table.item(r, 0).text() if r >= 0 else None

    def refresh(self):
        self.run(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}"],
                 on_done=self._fill)

    def _fill(self, out, code):
        rows = [l.split("\t") for l in out.splitlines() if "\t" in l]
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, cell in enumerate(r[:3]):
                self.table.setItem(i, j, QTableWidgetItem(cell))

    def start(self):
        n = self._sel_name()
        if n:
            self.run(["docker", "start", n], on_done=lambda o, c: self.refresh())

    def stop(self):
        n = self._sel_name()
        if n:
            self.run(["docker", "stop", n], on_done=lambda o, c: self.refresh())

    def _confirm(self, title, text):
        """A destructive docker action names exactly what goes; إلغاء is the default."""
        from .danger import ask
        return ask(self, title, text)

    def rm(self):
        n = self._sel_name()
        if not n:
            return
        if not self._confirm("حذف حاوية | delete container",
                             "docker rm -f %s removes the container and there is no undo. | "
                             "الأمر docker rm -f %s يحذف الحاوية، ولا رجوع بعدها." % (n, n)):
            return
        self.run(["docker", "rm", "-f", n], on_done=lambda o, c: self.refresh())

    def logs(self):
        n = self._sel_name()
        if n:
            self.run(["docker", "logs", "--tail", "200", n],
                     on_done=lambda o, c: self.out.setPlainText(o))

    def pull(self):
        img = self.pull_edit.text().strip()
        if img:
            self.run(["docker", "pull", img], on_done=lambda o, c: self.out.setPlainText(o))

    def img_refresh(self):
        self.run(["docker", "images", "--format", "{{.Repository}}\t{{.Tag}}\t{{.Size}}"],
                 on_done=self._img_fill)

    def _img_fill(self, out, code):
        rows = [l.split("\t") for l in out.splitlines() if "\t" in l]
        self.img_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, cell in enumerate(r[:3]):
                self.img_table.setItem(i, j, QTableWidgetItem(cell))

    def img_rm(self):
        r = self.img_table.currentRow()
        if r < 0:
            return
        img = self.img_table.item(r, 0).text() + ":" + self.img_table.item(r, 1).text()
        if not self._confirm("حذف صورة | delete image",
                             "docker rmi %s removes the image and there is no undo. | "
                             "الأمر docker rmi %s يحذف الصورة، ولا رجوع بعدها." % (img, img)):
            return
        self.run(["docker", "rmi", img], on_done=lambda o, c: self.img_refresh())

    def img_prune(self):
        n = self.img_table.rowCount()
        if not self._confirm("تنظيف الصور | prune",
                             "docker system prune -af removes every image no running container uses "
                             "(%d listed here) and there is no undo. | "
                             "الأمر docker system prune -af يحذف كل صورة لا تستخدمها حاوية عاملة "
                             "(%d صورة في القائمة)، ولا رجوع بعدها." % (n, n)):
            return
        self.run(["docker", "system", "prune", "-af"],
                 on_done=lambda o, c: (self.out.setPlainText(o), self.img_refresh()))


# the labels the Compose panel draws, in one place: the missing-tool row and the real row
# read the same list, so a button cannot exist in one state and vanish in the other (row 400)
_COMPOSE_CMDS = (("Up -d | تشغيل", ["up", "-d"]), ("Down | إيقاف", ["down"]),
                 ("ps", ["ps"]), ("Logs | السجلات", ["logs", "--tail", "100"]),
                 ("Restart | إعادة تشغيل", ["restart"]), ("Build | بناء", ["build"]))
_COMPOSE_ENV_BUTTONS = ("Check .env | فحص .env", "Create .env from .env.example | إنشاء .env من .env.example")


class ComposePanel(CmdRunner):
    def __init__(self, get_cwd, pick_dir=None):
        super().__init__()
        self.get_cwd = get_cwd
        lay = QVBoxLayout(self)
        self.acts = ActsOnBar(get_cwd, pick_dir)
        lay.addWidget(self.acts)
        info = QLabel(T(
            "Runs docker compose in the project folder above (needs a compose.yaml / docker-compose.yml). "
            "Up -d starts the services, ps lists them (empty = nothing running yet), Logs shows output, Down stops. "
            "If your compose file uses ${VARS}, Z Code checks .env first and tells you what is missing. | "
            "يشغّل Docker في مجلد المشروع بالأعلى (يلزم وجود ملف Compose). زر التشغيل يشغّل الخدمات، وزر العرض يعرضها (فارغ = لا شيء يعمل بعد)، وزر المخرجات يعرض السجل، وزر الإيقاف يوقفها. إن كان في الملف متغيرات نفحص ملف البيئة أولًا ونبيّن الناقص."
            ))
        info.setWordWrap(True)
        info.setObjectName("hint")
        lay.addWidget(info)
        if not _which("docker"):
            # row 400: the buttons stay, disabled and named, so the panel says what it does
            no_tool_row(lay, "docker", [lbl for lbl, _c in _COMPOSE_CMDS] + list(_COMPOSE_ENV_BUTTONS),
                        "Install Docker from the Tool Installer tab in the tools dock "
                        "(or https://docs.docker.com/engine/install/), then these buttons run "
                        "compose in the project folder above. | ثبّت Docker من تبويب «مثبّت الأدوات» "
                        "في لوحة الأدوات، وبعدها تعمل هذه الأزرار على ملف compose في مجلد المشروع بالأعلى.")
            self.out = OutputBox()      # exists even here: no method may find it missing
            lay.addWidget(self.out, 1)
            return
        row = QHBoxLayout()
        for label, cmd in _COMPOSE_CMDS:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: self._run(c))
            row.addWidget(b)
        lay.addLayout(row)
        erow = QHBoxLayout()
        chk = QPushButton("Check .env | فحص .env")
        chk.clicked.connect(self.check_env)
        erow.addWidget(chk)
        mk = QPushButton("Create .env from .env.example | إنشاء .env من .env.example")
        mk.clicked.connect(self.make_env)
        erow.addWidget(mk)
        erow.addStretch(1)
        lay.addLayout(erow)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)

    def _env_report(self, a):
        """Human text for missing variables, or '' when all is fine."""
        from .composehelp import find_compose_file
        if not a["compose"]:
            return T("No compose.yaml / docker-compose.yml in this folder. Pick the project folder above. | "
                     "لا يوجد compose.yaml أو docker-compose.yml في هذا المجلد. اختر مجلد المشروع من الأعلى.")
        if not a["required_missing"] and not a["blank_missing"]:
            return ""
        lines = []
        if a["required_missing"]:
            lines.append(T("Required variables with no value: | متغيرات مطلوبة بلا قيمة:") + " " + ", ".join(a["required_missing"]))
        if a["blank_missing"]:
            lines.append(T("Used but not set (will be blank): | مستخدمة وغير مضبوطة (ستكون فارغة):") + " " + ", ".join(a["blank_missing"]))
        if not a["has_env"]:
            lines.append(T("There is no .env file in this folder. | لا يوجد ملف .env في هذا المجلد."))
        if a["example"] and not a["has_env"]:
            lines.append(T("Press \"Create .env from .env.example\", then open .env and fill the values. | "
                           "انقر زر \"إنشاء .env من .env.example\" ثم افتح .env واملأ القيم."))
        elif not a["example"]:
            lines.append(T("Create a .env file next to the compose file with NAME=value lines. | "
                           "أنشئ ملف .env بجوار ملف compose يحتوي على سطور NAME=value."))
        return "\n".join(lines)

    def check_env(self):
        from .composehelp import analyse
        a = analyse(self.get_cwd() or "")
        rep = self._env_report(a)
        self.out.setPlainText(rep or T(".env OK: every variable the compose file uses has a value. | "
                                       ".env تمام: كل متغير في ملف compose له قيمة."))

    def make_env(self):
        from .composehelp import create_env_from_example
        cwd = self.get_cwd() or ""
        ok, msg = create_env_from_example(cwd)
        from .danger import isolate
        self.out.setPlainText(isolate(T(msg)))
        if ok:
            from .savefeedback import saved
            saved(self, os.path.join(cwd, ".env"))
            self.check_env_after = True
            self.out.appendPlainText("\n" + T("Still empty values will be listed when you press Check .env. | "
                                              "ستظهر القيم الفارغة عند النقر على زر \"فحص .env\"."))

    def _run(self, args):
        from .composehelp import analyse, humanize, is_empty_ps
        cwd = self.get_cwd() or ""
        a = analyse(cwd)
        if not a["compose"]:
            self.out.setPlainText(self._env_report(a))
            return
        if a["required_missing"]:
            self.out.setPlainText(self._env_report(a))
            return
        base = ["docker", "compose"] if _which("docker") else ["docker-compose"]

        def done(o, c, args=args):
            miss = humanize(o)
            if miss:
                self.out.setPlainText(T("Compose could not start: missing variables | Compose تعذّر تشغيله: متغيرات ناقصة")
                                      + " " + ", ".join(miss) + "\n" + (self._env_report(analyse(cwd)) or ""))
                return
            if args == ["ps"] and is_empty_ps(o):
                self.out.setPlainText(T("No containers yet. Press Up -d to start the services. | "
                                        "لا توجد حاويات بعد. انقر Up -d لتشغيل الخدمات."))
                return
            self.out.setPlainText(o or T("(done) | (تم)"))
        self.run(base + args, cwd=cwd, on_done=done)


_K8S_GET_BUTTONS = ("Pods", "Services", "Deployments", "Nodes", "Events")
_K8S_KIND_BUTTONS = ("kind: create", "kind: delete")


class K8sPanel(CmdRunner):
    def __init__(self, get_cwd, pick_dir=None):
        super().__init__()
        self.get_cwd = get_cwd
        lay = QVBoxLayout(self)
        self.acts = ActsOnBar(get_cwd, pick_dir)
        lay.addWidget(self.acts)
        if not _which("kubectl"):
            # row 400: the get/apply/kind buttons stay, disabled, instead of a bare line
            no_tool_row(lay, "kubectl",
                        list(_K8S_GET_BUTTONS) + ["Apply current folder yaml | تطبيق YAML المجلد الحالي"]
                        + list(_K8S_KIND_BUTTONS),
                        "Install kubectl (https://kubernetes.io/docs/tasks/tools/) and point "
                        "KUBECONFIG at a cluster, then this panel reads it and applies YAML from "
                        "the project folder above. | ثبّت kubectl واضبط kubeconfig على عنقود، "
                        "وبعدها تقرأ هذه اللوحة من العنقود وتطبّق ملفات YAML من مجلد المشروع بالأعلى.")
            self.out = OutputBox()
            lay.addWidget(self.out, 1)
            return
        self.ctx = QLabel()
        self.ctx.setObjectName("hint")
        lay.addWidget(self.ctx)
        self.run(["kubectl", "config", "current-context"],
                 on_done=lambda o, c: set_textT(
                     self.ctx, "Cluster context: %s — get/apply act on this cluster | سياق العنقود: %s. تعمل أوامر get/apply على هذا العنقود"
                     % (o.strip() or "(none configured)", o.strip() or "(غير مضبوط بعد)")))
        nsrow = QHBoxLayout()
        nsrow.addWidget(QLabel("namespace:"))
        self.ns = QLineEdit("default")
        nsrow.addWidget(self.ns, 1)
        lay.addLayout(nsrow)
        row = QHBoxLayout()
        for label, res in zip(_K8S_GET_BUTTONS, ("pods", "svc", "deploy", "nodes", "events")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, r=res: self.get(r))
            row.addWidget(b)
        lay.addLayout(row)
        ab = QPushButton("Apply current folder yaml | تطبيق YAML المجلد الحالي")
        ab.clicked.connect(self.apply)
        lay.addWidget(ab)
        krow = QHBoxLayout()
        for label, args in zip(_K8S_KIND_BUTTONS,
                               (["kind", "create", "cluster", "--name", "zeyad"],
                                ["kind", "delete", "cluster", "--name", "zeyad"])):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, a=args: self.run(a, on_done=lambda o, c: self.out.setPlainText(o)))
            krow.addWidget(b)
        lay.addLayout(krow)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)

    def get(self, res):
        self.run(["kubectl", "get", res, "-n", self.ns.text().strip() or "default", "-o", "wide"],
                 on_done=lambda o, c: self.out.setPlainText(o))

    def apply(self):
        self.run(["kubectl", "apply", "-f", self.get_cwd()],
                 on_done=lambda o, c: self.out.setPlainText(o))


class SSHKeyGenDialog(QDialog):
    """Generate an SSH key pair: type/bits/comment/passphrase, saved where the user chooses.
    The passphrase is passed to ssh-keygen over stdin only - never in argv, never stored."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._i18n_title = "Generate SSH key | توليد مفتاح SSH"
        self.setWindowTitle(T(self._i18n_title))
        self.result = None  # (path, type, bits, comment, passphrase)
        lay = QVBoxLayout(self)
        info = QLabel()
        set_textT(info, "The passphrase (optional) goes straight to ssh-keygen and is never stored. | "
                   "عبارة المرور (اختيارية) تُمرَّر إلى ssh-keygen مباشرة ولا تُخزَّن أبدًا.")
        info.setWordWrap(True)
        info.setObjectName("hint")
        lay.addWidget(info)
        form = QFormLayout()
        self.k_type = QComboBox()
        self.k_type.addItems(["ed25519", "rsa", "ecdsa"])
        self.k_type.currentTextChanged.connect(self._type_changed)
        _l = QLabel(); set_textT(_l, "Type | النوع"); form.addRow(_l, self.k_type)
        self.k_bits = QSpinBox()
        self.k_bits.setRange(256, 16384)
        self.k_bits.setValue(4096)
        self.k_bits.setMinimumWidth(120)
        self.k_bits.setEnabled(False)
        _l = QLabel(); set_textT(_l, "Bits | البتات"); form.addRow(_l, self.k_bits)
        prow = QHBoxLayout()
        self.k_path = QLineEdit(os.path.expanduser("~/.ssh/id_ed25519"))
        pb = QPushButton("…")
        pb.setFixedWidth(44)
        pb.clicked.connect(self._pick_path)
        prow.addWidget(self.k_path, 1)
        prow.addWidget(pb)
        pw = QWidget(); pw.setLayout(prow)
        _l = QLabel(); set_textT(_l, "Save as | حفظ باسم"); form.addRow(_l, pw)
        self.k_comment = QLineEdit()
        self.k_comment.setPlaceholderText(T("zeyad@my-server (optional) | تعليق (اختياري)"))
        _l = QLabel(); set_textT(_l, "Comment | تعليق"); form.addRow(_l, self.k_comment)
        self.k_pass = QLineEdit()
        self.k_pass.setEchoMode(QLineEdit.Password)
        _l = QLabel(); set_textT(_l, "Passphrase | الباسفراز"); form.addRow(_l, self.k_pass)
        self.k_pass2 = QLineEdit()
        self.k_pass2.setEchoMode(QLineEdit.Password)
        _l = QLabel(); set_textT(_l, "Again | تاني"); form.addRow(_l, self.k_pass2)
        lay.addLayout(form)
        self.err = QLabel()
        self.err.setWordWrap(True)
        self.err.setObjectName("warn")
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self._bb_ok = bb.button(QDialogButtonBox.Ok)
        self._bb_cancel = bb.button(QDialogButtonBox.Cancel)
        set_textT(self._bb_ok, "Generate | توليد")
        set_textT(self._bb_cancel, "Cancel | إلغاء")
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _type_changed(self, t):
        self.k_bits.setEnabled(t != "ed25519")
        if t == "rsa":
            self.k_bits.setRange(2048, 16384)
            self.k_bits.setValue(4096)
        elif t == "ecdsa":
            self.k_bits.setRange(256, 521)
            self.k_bits.setValue(256)
        p = self.k_path.text()
        for old in ("id_ed25519", "id_rsa", "id_ecdsa"):
            if p.endswith(old):
                self.k_path.setText(p[:-len(old)] + "id_" + t)
                break

    def _pick_path(self):
        from PyQt5.QtWidgets import QFileDialog
        f, _ = QFileDialog.getSaveFileName(self, T("Save private key as | مكان حفظ المفتاح"),
                                           self.k_path.text())
        if f:
            self.k_path.setText(f)

    def _accept(self):
        path = self.k_path.text().strip()
        if not path:
            self.err.setText(T("choose where to save the key | اختر مكان الحفظ أولًا"))
            return
        if self.k_pass.text() != self.k_pass2.text():
            self.err.setText(T("passphrases do not match | عبارتا المرور غير متطابقتين"))
            return
        self.result = (os.path.expanduser(path), self.k_type.currentText(),
                       self.k_bits.value(), self.k_comment.text().strip(), self.k_pass.text())
        self.k_pass.clear()
        self.k_pass2.clear()
        self.accept()


def explain_ssh_error(out):
    """Plain-language reason for an ssh/scp failure (key auth only here). '' when unknown."""
    o = (out or "").lower()
    if "permission denied" in o:
        return T("The server refused your key (or this account has no key set up) - it is not a Z Code permission problem. "
                 "Fix: SSH Keys tab > Copy to server (ssh-copy-id) once, or set the Key field. For a password login use "
                 "\"Run in terminal\" below. | "
                 "رفض الخادم المفتاح (أو لا يوجد مفتاح لهذا الحساب). هذه ليست مشكلة صلاحيات في Z Code. إن كنت تدخل بكلمة مرور فاستخدم \"التشغيل في الطرفية\" بالأسفل."
                 )
    if "host key verification failed" in o:
        return T("Host key not trusted yet. Connect once with the Connect button (answer yes) then retry. | "
                 "لم يتم التحقق من مفتاح المضيف بعد. اتصل مرة بزر Connect (اكتب yes) ثم أعد المحاولة.")
    if "connection timed out" in o or "no route to host" in o or "connection refused" in o or "could not resolve" in o:
        return T("Cannot reach the server: check the host, the port and that sshd is running. | "
                 "تعذّر الوصول إلى الخادم. راجع المضيف والمنفذ وتأكد أن sshd يعمل.")
    return ""


def explain_host(host):
    """(display, warning): display is how ssh will dial the host - for numeric forms the
    parsed IPv4 (ssh/inet_aton reads 192.121.144 as 192.121.0.144); warning is set when a
    numeric host is not a clean 4-octet IPv4, the classic typo source."""
    import re
    h = host.strip()
    if not h:
        return "", ""
    if re.fullmatch(r"[0-9.]+", h):
        parts = h.split(".")
        bad = len(parts) != 4 or any(not x.isdigit() or int(x) > 255 for x in parts if x) or any(x == "" for x in parts)
        try:
            import socket
            parsed = socket.gethostbyname(h)  # local inet_aton parse, no DNS for numeric forms
        except Exception:
            parsed = ""
        if bad:
            return (parsed or h), T("the host %s is not a full IPv4 address - ssh will dial %s instead. Check for a typo | "
                                    "المضيف %s ليس عنوان IPv4 كاملًا، وسيتصل ssh بالعنوان %s. تأكد من عدم وجود خطأ في الكتابة"
                                    % (h, parsed or "?", h, parsed or "?"))
        return parsed, ""
    return h, ""


class SSHPanel(CmdRunner):
    """SSH workbench: connect + saved servers + remote browse/edit (Connect),
    scp upload/download (Transfers), local/remote port forwards (Tunnels),
    ~/.ssh/config import. Passwords are never stored - key auth for transfers/tunnels."""
    state_file = os.path.expanduser("~/.config/z-code/ssh.json")
    open_remote = pyqtSignal(str, str, str)  # conn, path, content
    open_remote_target = pyqtSignal(object, str, str)  # Target, path, content

    def __init__(self):
        super().__init__()
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self._forwards = []  # [{"proc": QProcess, "desc": str, "row": QWidget}]
        self.tabs.addTab(self._build_connect_tab(), "Connect | اتصال")
        self.tabs.addTab(self.browser, T("Files | ملفات"))
        self.tabs.currentChanged.connect(self._tab_changed)
        self.tabs.addTab(self._build_transfer_tab(), "Transfers | نقل")
        self.tabs.addTab(self._build_tunnels_tab(), "Tunnels | الأنفاق")
        self._load()

    # ================= Connect tab =================
    def _build_connect_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        info = QLabel(
            "Connect to a server over SSH: fill the form and press Connect - a terminal opens and ssh asks "
            "for the password THERE (Z Code never stores passwords). With key auth just pick your private key. "
            "Saved entries keep host/user/port/key path only. | "
            "اتصل بخادم عبر SSH: املأ النموذج ثم انقر اتصال، فتُفتح طرفية ويسأل ssh عن كلمة المرور بداخلها (Z Code لا يخزّن كلمات المرور أبدًا). إن كان لديك مفتاح فاختره. المحفوظ هو المضيف والمستخدم والمنفذ ومسار المفتاح فقط."
            )
        info.setWordWrap(True)
        info.setObjectName("hint")
        lay.addWidget(info)

        trow = QHBoxLayout()
        trow.addWidget(QLabel("SSH terminal | طرفية SSH"))
        self.term_mode = QComboBox()
        self.term_mode.addItem("Internal (Z Code terminal) | داخلية (طرفية Z Code)", "internal")
        self.term_mode.addItem("External (system terminal window) | خارجية (نافذة طرفية النظام)", "external")
        from .pinning import ssh_terminal_mode, set_ssh_terminal_mode
        self.term_mode.setCurrentIndex(1 if ssh_terminal_mode() == "external" else 0)
        self.term_mode.currentIndexChanged.connect(lambda _i: set_ssh_terminal_mode(self.term_mode.currentData()))
        trow.addWidget(self.term_mode, 1)
        lay.addLayout(trow)

        import shutil as _sh
        from PyQt5.QtWidgets import QCheckBox
        from .pinning import use_zssh, set_use_zssh
        self.zssh_box = QCheckBox("Use zeroshell on the remote (zssh) | zeroshell على الخادم (zssh)")
        from .pinning import suite_tool as _suite_tool
        if _suite_tool("zssh"):
            self.zssh_box.setChecked(use_zssh())
            self.zssh_box.toggled.connect(lambda on: set_use_zssh(on))
        else:
            self.zssh_box.setChecked(False)
            self.zssh_box.setEnabled(False)
            self.zssh_box.setToolTip(T("zssh is not installed (ships with zeroshell 1.21.0+) | zssh غير مثبّت (يأتي مع zeroshell 1.21.0 أو أحدث)"))
        lay.addWidget(self.zssh_box)

        form = QFormLayout()
        self.f_host = QLineEdit()
        self.f_host.setPlaceholderText("example.com or 192.168.1.10 | example.com أو 192.168.1.10")
        self.f_user = QLineEdit()
        self.f_user.setPlaceholderText("ubuntu or root | ubuntu أو root")
        self.f_port = QSpinBox()
        self.f_port.setRange(1, 65535)
        self.f_port.setValue(22)
        self.f_port.setMinimumWidth(130)  # digits + arrows must never cramp (3.72.0)
        keyrow = QHBoxLayout()
        self.f_key = QLineEdit()
        self.f_key.setPlaceholderText("~/.ssh/id_ed25519 (optional) | ~/.ssh/id_ed25519 (اختياري)")
        kb = QPushButton("…")
        kb.setFixedWidth(44)
        kb.clicked.connect(self._pick_key)
        gb = QPushButton("Generate… | توليد…")
        gb.clicked.connect(self._gen_key)
        keyrow.addWidget(self.f_key, 1)
        keyrow.addWidget(kb)
        keyrow.addWidget(gb)
        kw = QWidget(); kw.setLayout(keyrow)
        form.addRow("Host | المضيف", self.f_host)
        form.addRow("User | المستخدم", self.f_user)
        form.addRow("Port | المنفذ", self.f_port)
        form.addRow("Key | المفتاح", kw)
        lay.addLayout(form)

        brow = QHBoxLayout()
        conn = QPushButton("Connect | اتصال")
        conn.setObjectName("accent")
        conn.clicked.connect(self.connect_now)
        save = QPushButton("Save | حفظ")
        save.clicked.connect(self.save_conn)
        rm = QPushButton("Delete | حذف")
        rm.clicked.connect(self.rm_conn)
        brow.addWidget(conn)
        brow.addWidget(save)
        brow.addWidget(rm)
        lay.addLayout(brow)

        brow2 = QHBoxLayout()
        tst = QPushButton("Test | اختبار")
        tst.clicked.connect(self.test_conn)
        imp = QPushButton("Import ~/.ssh/config | استيراد الإعدادات")
        imp.clicked.connect(self.import_ssh_config)
        brow2.addWidget(tst)
        brow2.addWidget(imp)
        lay.addLayout(brow2)

        self.saved = QListWidget()
        self.saved.itemClicked.connect(self._load_into_form)
        self.saved.itemDoubleClicked.connect(lambda _it: self.connect_now())
        lay.addWidget(self.saved, 1)
        self.saved_empty = QLabel(
            "No saved servers yet - fill the form and press Save. Double-click a saved server to connect. | "
            "لا توجد خوادم محفوظة. املأ النموذج وانقر حفظ، ثم انقر مرتين على أي خادم محفوظ للاتصال.")
        self.saved_empty.setWordWrap(True)
        self.saved_empty.setObjectName("hint")
        lay.addWidget(self.saved_empty)

        self.path = QLineEdit("~")   # kept for ls(); the visible path box is in the Files tab
        # 3.90.4: a real file browser (new file/folder, rename, delete, upload, download, open+save)
        from .remotepanel import SSHBrowser
        self.browser = SSHBrowser()
        self.browser.bind_form(self._target)
        self.browser.open_remote.connect(lambda t, p, c: self.open_remote_target.emit(t, p, c))
        self.browser.setMinimumHeight(260)
        self.list = self.browser.list
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        return w

    # ----- form helpers -----
    def _pick_key(self):
        from PyQt5.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "SSH private key", os.path.expanduser("~/.ssh"))
        if f:
            self.f_key.setText(f)

    def _gen_key(self):
        """Generate a key pair with ssh-keygen and use it in the form. Passphrase over stdin only."""
        dlg = SSHKeyGenDialog(self)
        if not dlg.exec_() or not dlg.result:
            return
        path, ktype, bits, comment, passphrase = dlg.result
        if os.path.exists(path):
            r = confirm.ask(
                self, T("Overwrite? | استبدال؟"),
                T("%s exists - this runs ssh-keygen with OVERWRITE, old key is lost | "
                  "الملف %s موجود وسيُستبدل نهائيًا" % (path, path)))
            if not r:
                return
            os.unlink(path)
            if os.path.exists(path + ".pub"):
                os.unlink(path + ".pub")
        args = ["ssh-keygen", "-q", "-t", ktype, "-f", path]
        if not passphrase:
            args += ["-N", ""]
        if comment:
            args += ["-C", comment]
        if ktype != "ed25519":
            args += ["-b", str(bits)]
        stdin = (passphrase + "\n" + passphrase + "\n") if passphrase else "\n\n"

        def done(o, c):
            if c == 0:
                try:
                    os.chmod(path, 0o600)
                    os.chmod(path + ".pub", 0o644)
                except OSError:
                    pass
                self.f_key.setText(path)
                self.out.setPlainText(T("key generated ✓ | تم إنشاء المفتاح ✓") + " -> " + path + "\n" + o)
            else:
                self.out.setPlainText(T("ssh-keygen failed | فشل ssh-keygen") + ": " + o)
        self.run(args, input_text=stdin, on_done=done, no_tty=True)

    def _tab_changed(self, i):
        if self.tabs.widget(i) is self.browser and self.browser.stale():
            self.browser.connect_here()

    def _target(self):
        host = self.f_host.text().strip().rstrip("/")
        user = self.f_user.text().strip()
        port = str(self.f_port.value())
        key = self.f_key.text().strip()
        return user, host, port, key

    def _conn_label(self):
        user, host, port, _k = self._target()
        return (user + "@" if user else "") + host + ((":" + port) if port != "22" else "")

    def _ssh_base(self):
        user, host, port, key = self._target()
        args = ["ssh", "-p", port]
        if key:
            args += ["-i", os.path.expanduser(key)]
        args.append((user + "@" if user else "") + host)
        return args

    def connect_now(self):
        user, host, port, key = self._target()
        if not host:
            self.out.setPlainText(T("Type the server host first | اكتب مضيف الخادم أولًا"))
            return
        cb = getattr(self, "term_requested", None)
        if not cb:
            self.out.setPlainText(T("internal error: terminal callback not wired | خطأ داخلي: الطرفية غير موصولة"))
            return
        dialed, warn = explain_host(host)
        lines = [T("opening a terminal for %s … | بفتح طرفية لـ %s …" % (self._conn_label(), self._conn_label()))]
        if dialed and dialed != host:
            lines.append(T("connecting to %s (ssh reads %s as this) | سيتصل بـ %s (يفهمه ssh على أنه %s)" % (dialed, host, dialed, host)))
        if warn:
            lines.append("⚠ " + warn)
        self.out.setPlainText("\n".join(lines))
        try:
            cb(user, host, port, key)
        except Exception:
            import traceback
            self.out.setPlainText(T("Connect failed | الاتصال فشل") + ":\n" + traceback.format_exc())

    def test_conn(self):
        """Reachability check with key auth only (BatchMode) - no password prompt possible here."""
        user, host, port, key = self._target()
        if not host:
            self.out.setPlainText(T("Type the server host first | اكتب مضيف الخادم أولًا"))
            return
        args = (self._ssh_base()[:1] + ["-o", "BatchMode=yes", "-o", "ConnectTimeout=6"]
                + self._ssh_base()[1:] + ["echo z-ssh-ok"])
        self.run(args, on_done=self._test_done)
        dialed, warn = explain_host(host)
        head = T("testing… | جارٍ الاختبار…  ") + " ".join(args)
        if warn:
            head = "⚠ " + warn + "\n" + head
        self.out.setPlainText(head)

    def _test_done(self, out, code):
        if code == 0 and "z-ssh-ok" in out:
            self.out.setPlainText(T("reachable ✓ | الخادم متاح ✓"))
        else:
            why = explain_ssh_error(out)
            _d, warn = explain_host(self.f_host.text())
            extra = ("\n⚠ " + warn) if warn else ""
            self.out.setPlainText(T("Test failed | الاختبار فشل") + "\n" + (why + "\n\n" if why else "") + out + extra)

    # ----- saved servers -----
    @staticmethod
    def _norm_conn(c):
        """One saved-server record from any ssh.json schema ever written:
        current dicts, dicts missing keys, legacy "user@host -p 2222" strings,
        label/name-only dicts, int ports. Returns None when no host at all.
        Every label is built from ITS OWN record here - never from the form -
        so rows can never collapse onto the last saved entry."""
        if isinstance(c, str):  # legacy "user@host -p 2222"
            user, port = "", "22"
            cc = c.strip()
            if " -p " in cc:
                cc, port = cc.rsplit(" -p ", 1)
            user, _, host = cc.partition("@")
            return {"user": user, "host": (host or cc).strip(), "port": str(port).strip() or "22", "key": ""}
        if not isinstance(c, dict):
            return None
        host = str(c.get("host") or "").strip()
        user = str(c.get("user") or "").strip()
        port = str(c.get("port") or "22").strip() or "22"
        key = str(c.get("key") or "")
        if not host:
            # older schema: only a label/name like "user@host:port"
            lab = str(c.get("label") or c.get("name") or "").strip()
            if not lab:
                return None
            lab = lab.split("  [key]")[0]
            user, _, rest = lab.partition("@")
            host, _, p = rest.partition(":")
            if p:
                port = p
            if not host:
                return None
        return {"user": user, "host": host, "port": port, "key": key}

    def _load(self):
        try:
            data = json.load(open(self.state_file))
        except Exception:
            data = []
        if isinstance(data, dict):  # wrapped schema {"servers": [...]}
            data = data.get("servers") or data.get("connections") or []
        if not isinstance(data, list):
            data = []
        self._conns = []
        for c in data:
            rec = self._norm_conn(c)
            if rec and rec["host"]:
                self._conns.append(rec)
        self.saved.clear()
        for c in self._conns:
            label = (c["user"] + "@" if c.get("user") else "") + c["host"]
            if str(c.get("port", "22")) != "22":
                label += ":" + str(c["port"])
            if c.get("key"):
                label += "  [key]"
            self.saved.addItem(label)
        self.saved_empty.setVisible(not self._conns)

    def _save_all(self):
        json.dump(self._conns, open(self.state_file, "w"), indent=1)
        self._load()

    def save_conn(self):
        user, host, port, key = self._target()
        if not host:
            self.out.setPlainText(T("Type the server host first | اكتب مضيف الخادم أولًا"))
            return
        rec = {"user": user, "host": host, "port": str(self.f_port.value()), "key": key}
        edited = False
        for i, c in enumerate(self._conns):
            if c.get("host") == host and c.get("user", "") == user and str(c.get("port", "22")) == rec["port"]:
                self._conns[i] = rec  # same server: update key/edits instead of duplicating
                edited = True
                break
        if not edited and rec not in self._conns:
            self._conns.append(rec)
        self._save_all()
        # select the saved row so Delete/double-click act on it right away
        for r in range(self.saved.count()):
            if self._row_matches(self.saved.item(r).text(), rec):
                self.saved.setCurrentRow(r)
                break
        self.out.setPlainText(T(("updated %s | تم تعديل %s") if edited else ("saved %s | تم حفظ %s"))
                              if False else T(("updated %s | تم تعديل %s" if edited else "saved %s | تم حفظ %s") % (self._conn_label(), self._conn_label())))

    @staticmethod
    def _row_matches(label, rec):
        head = label.split("  [key]")[0]
        want = (rec["user"] + "@" if rec.get("user") else "") + rec["host"]
        if str(rec.get("port", "22")) != "22":
            want += ":" + str(rec["port"])
        return head == want

    def rm_conn(self):
        r = self.saved.currentRow()
        if not (0 <= r < len(self._conns)):
            # nothing selected: delete the entry the form describes, if it exists
            user, host, port, _key = self._target()
            for i, c in enumerate(self._conns):
                if host and c.get("host") == host and c.get("user", "") == user and str(c.get("port", "22")) == port:
                    r = i
                    break
        if 0 <= r < len(self._conns):
            gone = self._conns[r]
            del self._conns[r]
            self._save_all()
            label = (gone.get("user", "") + "@" if gone.get("user") else "") + gone.get("host", "")
            self.out.setPlainText(T("deleted %s | تم الحذف %s" % (label, label)))
        else:
            self.out.setPlainText(T("Select a saved server first (or fill the form to match it) | اختر خادمًا محفوظًا أولًا (أو املأ النموذج ببياناته)"))

    def _load_into_form(self, item):
        r = self.saved.row(item)
        if 0 <= r < len(self._conns):
            c = self._conns[r]
            self.f_host.setText(c.get("host", ""))
            self.f_user.setText(c.get("user", ""))
            self.f_port.setValue(int(c.get("port", 22) or 22))
            self.f_key.setText(c.get("key", ""))

    def import_ssh_config(self):
        """Import Host entries from ~/.ssh/config into the saved servers list."""
        cfg = os.path.expanduser("~/.ssh/config")
        if not os.path.exists(cfg):
            self.out.setPlainText(T("no ~/.ssh/config | لا يوجد ملف ~/.ssh/config"))
            return
        added = 0
        try:
            cur = None
            hosts = []
            for line in open(cfg, encoding="utf-8", errors="replace"):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                k, _, v = line.partition(" ")
                k, v = k.lower(), v.strip()
                if k == "host":
                    if cur and cur.get("host"):
                        hosts.append(cur)
                    cur = {"host": v, "user": "", "port": "22", "key": ""} if "*" not in v and "?" not in v else None
                elif cur is not None:
                    if k == "hostname":
                        cur["_hostname"] = v
                    elif k == "user":
                        cur["user"] = v
                    elif k == "port":
                        cur["port"] = v
                    elif k == "identityfile":
                        cur["key"] = v
            if cur and cur.get("host"):
                hosts.append(cur)
            for h in hosts:
                rec = {"user": h.get("user", ""), "host": h.get("_hostname") or h["host"],
                       "port": str(h.get("port", "22")), "key": h.get("key", "")}
                if rec["host"] and rec not in self._conns:
                    self._conns.append(rec)
                    added += 1
            if added:
                self._save_all()
            en_h, ar_h = plural_pair(added, "server", oblique=True)
            self.out.setPlainText(pick("imported %s | تمت إضافة %s" % (en_h, ar_h), current_lang()))
        except OSError as ex:
            self.out.setPlainText(str(ex))

    # ----- remote browsing -----
    def ls(self):
        user, host, port, key = self._target()
        if not host:
            self.out.setPlainText(T("Type the server host first | اكتب مضيف الخادم أولًا"))
            return
        self.tabs.setCurrentWidget(self.browser)
        self.browser.connect_here()

    def _fill(self, out, code):
        self.list.clear()
        if code != 0:
            self.out.setPlainText(out or "ssh failed (key/password?) | فشل ssh (مفتاح/كلمة المرور؟)")
            return
        for line in out.splitlines()[1:]:
            self.list.addItem(line)
        self.out.setPlainText("")

    def _open_item(self, item):
        parts = item.text().split()
        if len(parts) < 9:
            return
        name = " ".join(parts[8:])
        base = self.path.text().strip() or "~"
        p = base.rstrip("/") + "/" + name
        if item.text().startswith("d"):
            self.path.setText(p)
            self.ls()
        else:
            c = self._conn_label()
            self.run(self._ssh_base()[:1] + ["-o", "BatchMode=yes"] + self._ssh_base()[1:]
                     + ["cat " + _q(p)],
                     on_done=lambda o, code: self._opened(c, p, o, code))

    def _opened(self, conn, path, content, code):
        if code == 0:
            self.open_remote.emit(conn, path, content)
        else:
            self.out.setPlainText(content)

    # ================= Transfers tab =================
    def _build_transfer_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        hint = QLabel(
            "Copy files with scp. Key and ssh-agent auth work directly; for a password press Password... once "
            "(kept in memory only, never saved). The exact command is always shown. | "
            "انسخ الملفات عبر scp. المفتاح وssh-agent يعملان مباشرة؛ إن كنت تدخل بكلمة مرور فانقر \"كلمة المرور…\" مرة واحدة (تُحفظ في الذاكرة فقط). الأمر الكامل ظاهر دائمًا."
            )
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)

        upbox = QLabel("Upload - local to server | رفع - من جهازك للخادم:")
        lay.addWidget(upbox)
        urow = QHBoxLayout()
        self.up_local = QLineEdit()
        self.up_local.setPlaceholderText("local file | ملف محلي")
        ub = QPushButton("…")
        ub.setFixedWidth(32)
        ub.clicked.connect(self._pick_upload_file)
        urow.addWidget(self.up_local, 1)
        urow.addWidget(ub)
        lay.addLayout(urow)
        urow2 = QHBoxLayout()
        self.up_remote = QLineEdit("~/")
        urow2.addWidget(self.up_remote, 1)
        up = QPushButton("Upload | رفع")
        up.setObjectName("accent")
        up.clicked.connect(self.do_upload)
        urow2.addWidget(up)
        lay.addLayout(urow2)

        dbox = QLabel("Download - server to local | تنزيل - من الخادم لجهازك:")
        lay.addWidget(dbox)
        drow = QHBoxLayout()
        self.dl_remote = QLineEdit("~/")
        drow.addWidget(self.dl_remote, 1)
        dl = QPushButton("Download | تنزيل")
        dl.setObjectName("accent")
        dl.clicked.connect(self.do_download)
        drow.addWidget(dl)
        lay.addLayout(drow)
        self.dl_dir = QLineEdit(os.path.expanduser("~/Downloads"))
        lay.addWidget(self.dl_dir)

        prow = QHBoxLayout()
        self._scp_password = ""  # memory only, never saved
        self.scp_pw_btn = QPushButton("Password… | كلمة المرور…")
        self.scp_pw_btn.setToolTip(T("Ask once and use password auth for scp (memory only) | كلمة المرور للنقل، في الذاكرة فقط"))
        self.scp_pw_btn.clicked.connect(self.ask_scp_password)
        prow.addWidget(self.scp_pw_btn)
        trm = QPushButton("Run last transfer in terminal | تشغيل آخر نقل في الطرفية")
        trm.clicked.connect(self.scp_in_terminal)
        prow.addWidget(trm, 1)
        lay.addLayout(prow)
        self.tout = OutputBox()
        self.tout.setPlaceholderText(T("The scp command and its result appear here. | يظهر أمر scp ونتيجته هنا."))
        lay.addWidget(self.tout, 1)
        return w

    def scp_in_terminal(self):
        import shlex
        last = getattr(self, "_last_scp", None)
        runner = getattr(self, "run_in_terminal", None)
        if not last:
            self.tout.setPlainText(T("Press Upload or Download first, then use this to retry with a password prompt. | "
                                     "انقر رفع أو تنزيل أولًا، ثم استخدم هذا إن أردت الإعادة بكلمة مرور."))
            return
        if not runner:
            self.tout.setPlainText(T("Terminal not available. | الطرفية غير متاحة."))
            return
        _u, _h, port, key = self._target()
        argv = ["scp", "-P", port] + (["-i", os.path.expanduser(key)] if key else []) + list(last)
        runner(" ".join(shlex.quote(a) if i not in () else a for i, a in enumerate(argv)))

    def _pick_upload_file(self):
        from PyQt5.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Upload file | ملف الرفع")
        if f:
            self.up_local.setText(f)

    def ask_scp_password(self):
        from PyQt5.QtWidgets import QInputDialog, QLineEdit as _LE
        user, host, _p, _k = self._target()
        pw, ok = QInputDialog.getText(self, "scp password | كلمة المرور النقل",
                                      T("Password for %s@%s (memory only, never saved) | كلمة مرور %s@%s (في الذاكرة فقط، لا تُخزَّن)")
                                      % (user, host), _LE.Password)
        if ok:
            self._scp_password = pw
            set_textT(self.scp_pw_btn, "Password ✓ | كلمة المرور ✓" if pw else "Password… | كلمة المرور…")

    def _scp_argv(self, src, dst):
        """scp argv for the current form target; BatchMode unless a session password is set."""
        _user, _host, port, key = self._target()
        args = ["scp", "-o", "ConnectTimeout=8"]
        if not self._scp_password:
            args += ["-o", "BatchMode=yes"]
        args += ["-P", port]
        if key:
            args += ["-i", os.path.expanduser(key)]
        return args + [src, dst]

    def _run_scp(self, args, on_done):
        """Run scp; with a session password, feed it through a throwaway SSH_ASKPASS."""
        if not self._scp_password:
            self.run(args, on_done=on_done)
            return
        from .askpass import Askpass
        ap = Askpass(self._scp_password)
        def done(o, c):
            ap.cleanup()
            on_done(o, c)
        self.run(args, on_done=done,
                 env_extra={"SSH_ASKPASS": ap.script, "SSH_ASKPASS_REQUIRE": "force",
                            "DISPLAY": os.environ.get("DISPLAY", ":0")})

    def do_upload(self):
        user, host, _port, _key = self._target()
        local = self.up_local.text().strip()
        remote = self.up_remote.text().strip() or "~/"
        if not host or not local:
            self.tout.setPlainText(T("Pick host + local file first | اختر المضيف والملف أولًا"))
            return
        dst = (user + "@" if user else "") + host + ":" + remote
        args = self._scp_argv(local, dst)
        self.tout.setPlainText("$ " + " ".join(args))
        self._last_scp = (local, dst)
        self._run_scp(args, lambda o, c: self.tout.setPlainText(
            "$ " + " ".join(args) + ("\n\n" + T("uploaded ✓ | تم الرفع ✓") if c == 0 else "\n\n" + (explain_ssh_error(o) + "\n\n" if explain_ssh_error(o) else "") + o)))

    def do_download(self):
        user, host, _port, _key = self._target()
        remote = self.dl_remote.text().strip()
        localdir = self.dl_dir.text().strip() or os.path.expanduser("~/Downloads")
        if not host or not remote:
            self.tout.setPlainText(T("Type host + remote path first | اكتب المضيف والمسار أولًا"))
            return
        src = (user + "@" if user else "") + host + ":" + remote
        args = self._scp_argv(src, localdir)
        self.tout.setPlainText("$ " + " ".join(args))
        self._last_scp = (src, localdir)
        def _done(o, c):
            self.tout.setPlainText(
                "$ " + " ".join(args) + ("\n\n" + T("downloaded ✓ | تم التنزيل ✓") if c == 0
                                        else "\n\n" + (explain_ssh_error(o) + "\n\n" if explain_ssh_error(o) else "") + o))
            if c == 0:
                from .savefeedback import saved
                saved(self, localdir, note=T("the file landed in this folder | الملف نزل في هذا المجلد"))
        self._run_scp(args, _done)

    # ================= Tunnels tab =================
    def _build_tunnels_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        hint = QLabel(
            "SSH port forwards. Local (-L): a port on YOUR machine forwards to a host the server can reach. "
            "Remote (-R): a port on the SERVER forwards back to your machine. Key auth only (-N: no shell). "
            "Tunnels close when Z Code quits. | "
            "تمرير منافذ SSH. محلي (-L): منفذ على جهازك يصل إلى مضيف يراه الخادم. عكسي (-R): منفذ على الخادم يعود إلى جهازك. بالمفتاح فقط (-N: بلا شل). تُغلق الأنفاق عند إغلاق Z Code."
            )
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)

        form = QFormLayout()
        self.tn_dir = QComboBox()
        self.tn_dir.addItems(["Local -L | محلي", "Remote -R | عكسي"])
        self.tn_lport = QSpinBox(); self.tn_lport.setRange(1, 65535); self.tn_lport.setValue(8080); self.tn_lport.setMinimumWidth(110)
        self.tn_thost = QLineEdit("127.0.0.1")
        self.tn_tport = QSpinBox(); self.tn_tport.setRange(1, 65535); self.tn_tport.setValue(80); self.tn_tport.setMinimumWidth(110)
        form.addRow("Direction | الاتجاه", self.tn_dir)
        form.addRow("Listen port | منفذ الاستماع", self.tn_lport)
        form.addRow("Target host | مضيف الهدف", self.tn_thost)
        form.addRow("Target port | منفذ الهدف", self.tn_tport)
        lay.addLayout(form)
        add = QPushButton("Start tunnel | تشغيل النفق")
        add.setObjectName("accent")
        add.clicked.connect(self.add_tunnel)
        lay.addWidget(add)

        self.tn_list = QVBoxLayout()
        lay.addLayout(self.tn_list, 1)
        self.tn_empty = QLabel("no active tunnels | لا توجد أنفاق تعمل")
        self.tn_empty.setObjectName("hint")
        self.tn_list.addWidget(self.tn_empty)
        self.fout = OutputBox()
        lay.addWidget(self.fout, 1)
        return w

    def _tunnel_argv(self, direction, lport, thost, tport):
        """ssh -N argv for one forward; ExitOnForwardFailure so a bad bind exits loudly."""
        spec = f"{lport}:{thost}:{tport}"
        args = (self._ssh_base()[:1] + ["-N", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes"]
                + self._ssh_base()[1:] + [direction, spec])
        return args

    def add_tunnel(self):
        user, host, _port, _key = self._target()
        if not host:
            self.fout.setPlainText(T("Type the server host first | اكتب مضيف الخادم أولًا"))
            return
        direction = "-L" if self.tn_dir.currentIndex() == 0 else "-R"
        args = self._tunnel_argv(direction, self.tn_lport.value(),
                                 self.tn_thost.text().strip() or "127.0.0.1", self.tn_tport.value())
        desc = f"{direction} {args[-1]}  ->  {self._conn_label()}"
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        entry = {"proc": proc, "desc": desc}
        out = []

        def _read(p=proc, out=out):
            try:
                out.append(bytes(p.readAllStandardOutput()).decode("utf-8", "replace"))
            except RuntimeError:
                pass

        def _done(code, _status, entry=entry, out=out):
            self._remove_tunnel(entry, quiet=True)
            txt = "".join(out).strip()
            if txt or code != 0:
                self.fout.setPlainText(T("tunnel ended | التانل قفل: ") + entry["desc"] + "\n" + txt)

        proc.readyReadStandardOutput.connect(_read)
        proc.finished.connect(_done)
        proc.start(args[0], args[1:])
        self._forwards.append(entry)

        row = QHBoxLayout()
        lab = QLabel("● " + desc)
        lab.setWordWrap(True)
        row.addWidget(lab, 1)
        stop = QPushButton("Stop | إيقاف")
        stop.clicked.connect(lambda _=False, e=entry: self._remove_tunnel(e))
        row.addWidget(stop)
        rw = QWidget()
        rw.setLayout(row)
        entry["row"] = rw
        self.tn_list.addWidget(rw)
        self.tn_empty.setVisible(False)
        self.fout.setPlainText("$ " + " ".join(args))

    def _remove_tunnel(self, entry, quiet=False):
        if entry not in self._forwards:
            return
        self._forwards.remove(entry)
        try:
            if entry["proc"].state() != QProcess.NotRunning:
                entry["proc"].kill()
        except RuntimeError:
            pass
        rw = entry.get("row")
        if rw is not None:
            self.tn_list.removeWidget(rw)
            rw.deleteLater()
            entry["row"] = None
        self.tn_empty.setVisible(not self._forwards)
        if not quiet:
            self.fout.setPlainText(T("stopped | تم الإيقاف: ") + entry["desc"])


def _q(p):
    return "'" + p.replace("'", "'\\''") + "'"


class AWSPanel(CmdRunner):
    REGIONS = ("eu-west-1", "eu-central-1", "us-east-1", "us-east-2", "us-west-1",
               "us-west-2", "me-south-1", "me-central-1", "af-south-1",
               "ap-southeast-1", "ap-southeast-2", "ap-northeast-1", "sa-east-1")

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self.run_in_terminal = run_in_terminal
        lay = QVBoxLayout(self)
        # acts-on bar: which identity and region every command hits
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Acts on | يعمل على:"))
        self.profile = QComboBox()
        self.profile.setEditable(True)
        self.profile.setToolTip(T("aws cli profile (from ~/.aws/credentials) | بروفايل aws cli"))
        self.region = QComboBox()
        self.region.setEditable(True)
        self.region.addItems(self.REGIONS)
        self.region.setToolTip(T("AWS region every command uses | المنطقة التي يستخدمها كل أمر"))
        bar.addWidget(QLabel("profile | بروفايل:"))
        bar.addWidget(self.profile, 1)
        bar.addWidget(QLabel("region | المنطقة:"))
        bar.addWidget(self.region, 1)
        lay.addLayout(bar)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._load_profiles()
        row = QHBoxLayout()
        self._cmd_buttons = []
        for label, args in (("Whoami | مين أنا", ["sts", "get-caller-identity"]),
                            ("EC2", ["ec2", "describe-instances", "--query",
                                     "Reservations[].Instances[].{id:InstanceId,state:State.Name,ip:PublicIpAddress,type:InstanceType}",
                                     "--output", "table"]),
                            ("S3", ["s3", "ls"]),
                            ("Regions | المناطق", ["ec2", "describe-regions", "--output", "table"])):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, a=args: self._aws(a))
            row.addWidget(b)
            self._cmd_buttons.append(b)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        if not _which("aws"):
            set_textT(self.note,
                      "aws cli is not installed on this machine. Install it with: sudo snap install aws-cli --classic "
                      "(on Ubuntu 22.04 and older the archive package still exists: sudo apt install awscli; on 24.04 it does not). "
                      "After that, press Configure to run 'aws configure' in the terminal - credentials stay with the aws cli, "
                      "Z Code never stores them. | aws cli غير مثبّت على هذا الجهاز. ثبّته بالأمر: sudo snap install aws-cli --classic "
                      "(وعلى أوبونتو 22.04 وما قبلها لا تزال حزمة الأرشيف موجودة: sudo apt install awscli، أما في 24.04 فلا). "
                      "بعدها انقر \"الضبط من الطرفية\" ليعمل aws configure داخل الطرفية. تبقى البيانات عند aws cli ولا يخزّن Z Code شيئًا."
                      )
            for b in self._cmd_buttons:
                b.setEnabled(False)
            cb = QPushButton("Configure in terminal | الضبط من الطرفية")
            cb.clicked.connect(self._configure)
            lay.addWidget(cb)
        elif not self._profiles:
            set_textT(self.note,
                      "aws cli is installed but no credentials are configured. Press Configure to run 'aws configure' "
                      "in the terminal; Z Code never sees or stores the keys. | aws cli مثبّت لكن لا توجد بيانات دخول مضبوطة. انقر \"الضبط من الطرفية\" ليعمل aws configure داخل الطرفية؛ لا يرى Z Code المفاتيح ولا يخزّنها."
                      )
            cb = QPushButton("Configure in terminal | الضبط من الطرفية")
            cb.clicked.connect(self._configure)
            lay.addWidget(cb)
        else:
            set_textT(self.note,
                      "Commands run via the real aws cli with the profile and region above; Z Code never stores credentials. | "
                      "تعمل الأوامر عبر aws cli الحقيقي بالـ profile والمنطقة بالأعلى؛ لا يخزّن Z Code أي بيانات دخول.")

    def _load_profiles(self):
        import configparser
        profs = []
        for path, pat in ((os.path.expanduser("~/.aws/credentials"), None),
                          (os.path.expanduser("~/.aws/config"), "profile ")):
            if not os.path.isfile(path):
                continue
            try:
                cp = configparser.ConfigParser()
                cp.read(path)
                for sec in cp.sections():
                    name = sec[len(pat):] if pat and sec.startswith(pat) else (None if pat else sec)
                    if name:
                        profs.append(name)
            except Exception:
                pass
        self._profiles = profs or []
        self.profile.clear()
        self.profile.addItems(self._profiles or ["default"])
        env_region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
        if env_region:
            self.region.setCurrentText(env_region)

    def _configure(self):
        if self.run_in_terminal:
            self.run_in_terminal("aws configure")

    def _aws(self, args):
        cmd = ["aws"] + args
        prof = self.profile.currentText().strip()
        reg = self.region.currentText().strip()
        if prof:
            cmd += ["--profile", prof]
        if reg:
            cmd += ["--region", reg]
        self.out.setPlainText("$ " + " ".join(cmd) + "\n…")
        self.run(cmd, on_done=lambda o, c: self.out.setPlainText("$ " + " ".join(cmd) + "\n" + o))


class ToolsPanel(QWidget):
    """Small utilities: base64, password, cron, subnet, json."""
    def __init__(self):
        super().__init__()
        tabs = QTabWidget(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(tabs)
        tabs.addTab(self._base64_tab(), "Base64")
        tabs.addTab(self._password_tab(), "Password | كلمة المرور")
        tabs.addTab(self._cron_tab(), "Cron")
        tabs.addTab(self._subnet_tab(), "Subnet | شبكات")
        tabs.addTab(self._json_tab(), "JSON")

    def _base64_tab(self):
        from .b64widget import Base64Widget
        return Base64Widget()

    def _password_tab(self):
        from .pwwidget import PasswordWidget
        return PasswordWidget()

    def _cron_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        self.cron_in = QLineEdit(); self.cron_in.setPlaceholderText("*/5 * * * *")
        lay.addWidget(self.cron_in)
        b = QPushButton("Explain | اشرح"); lay.addWidget(b)
        self.cron_out = QPlainTextEdit(); self.cron_out.setReadOnly(True)
        lay.addWidget(self.cron_out, 1)
        b.clicked.connect(self._explain_cron)
        return w

    def _explain_cron(self):
        expr = self.cron_in.text().strip().split()
        names = ["minute (0-59)", "hour (0-23)", "day of month (1-31)",
                 "month (1-12)", "day of week (0-6, Sun=0)"]
        if len(expr) < 5:
            self.cron_out.setPlainText(pick("need 5 fields | اكتب 5 حقول", current_lang()))
            return
        lines = []
        for name, field in zip(names, expr[:5]):
            if field == "*":
                lines.append(f"{name}: every | كل")
            elif field.startswith("*/"):
                lines.append(f"{name}: every {field[2:]} | كل {field[2:]}")
            elif "," in field:
                lines.append(f"{name}: at {field} | عند {field}")
            elif "-" in field:
                lines.append(f"{name}: from {field.replace('-', ' to ')} | من {field.replace('-', ' لـ ')}")
            else:
                lines.append(f"{name}: at {field} | عند {field}")
        cmd = " ".join(expr[5:])
        if cmd:
            lines.append(T("command | الأمر: ") + cmd)
        self.cron_out.setPlainText("\n".join(pick(l, current_lang()) for l in lines))

    def _subnet_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.ip_in = QLineEdit("192.168.1.10")
        self.cidr_in = QSpinBox(); self.cidr_in.setRange(0, 32); self.cidr_in.setValue(24); self.cidr_in.setMinimumWidth(90)
        row.addWidget(self.ip_in, 1)
        row.addWidget(QLabel("/"))
        row.addWidget(self.cidr_in)
        b = QPushButton("Calc | حساب")
        row.addWidget(b)
        lay.addLayout(row)
        from .kvgrid import KVGrid
        self.sub_out = KVGrid()
        lay.addWidget(self.sub_out, 1)
        b.clicked.connect(self._calc_subnet)
        return w

    def _calc_subnet(self):
        import ipaddress
        try:
            net = ipaddress.ip_network(
                f"{self.ip_in.text().strip()}/{self.cidr_in.value()}", strict=False)
            rows = [
                ("Network | الشبكة:", net.network_address),
                ("Broadcast | البثّ:", net.broadcast_address),
                ("Netmask | قناع الشبكة:", net.netmask),
                ("Wildcard | القناع المعاكس:", net.hostmask),
                ("Hosts usable | الأجهزة القابلة للاستخدام:", max(net.num_addresses - 2, 0)),
                ("First host | أول جهاز:", net.network_address + 1 if net.num_addresses > 1 else net.network_address),
                ("Last host | آخر جهاز:", net.broadcast_address - 1 if net.num_addresses > 2 else net.broadcast_address),
                ("Mask binary | القناع بالنظام الثنائي:", ".".join(bin(int(o))[2:].zfill(8) for o in net.netmask.packed)),
            ]
            self.sub_out.set_rows(rows)
        except Exception as ex:
            self.sub_out.set_rows([("error | خطأ", str(ex))])

    def _json_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        self.js_in = QPlainTextEdit(); lay.addWidget(self.js_in, 2)
        row = QHBoxLayout()
        fmt = QPushButton("Format | تنسيق"); val = QPushButton("Validate | تحقق")
        mini = QPushButton("Minify | ضغط")
        row.addWidget(fmt); row.addWidget(val); row.addWidget(mini)
        lay.addLayout(row)
        self.js_out = QPlainTextEdit(); self.js_out.setReadOnly(True)
        lay.addWidget(self.js_out, 2)
        def do_fmt():
            try:
                self.js_out.setPlainText(json.dumps(json.loads(self.js_in.toPlainText()), indent=2, ensure_ascii=False))
            except Exception as ex:
                self.js_out.setPlainText(T("خطأ | error: ") + str(ex))
        def do_val():
            try:
                json.loads(self.js_in.toPlainText())
                self.js_out.setPlainText(T("صالح | valid JSON ✓"))
            except Exception as ex:
                self.js_out.setPlainText(T("غير صالح | invalid: ") + str(ex))
        def do_mini():
            try:
                self.js_out.setPlainText(json.dumps(json.loads(self.js_in.toPlainText()), separators=(",", ":"), ensure_ascii=False))
            except Exception as ex:
                self.js_out.setPlainText(str(ex))
        fmt.clicked.connect(do_fmt); val.clicked.connect(do_val); mini.clicked.connect(do_mini)
        return w
