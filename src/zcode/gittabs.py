"""3.27.0 Git tab: Repo+graph (existing) plus Conflicts, Hooks, Changelog, PRs, Stash, Worktrees, Blame.

Real git only, no stored credentials, destructive actions behind a confirm that shows the command.
"""
import os
import re
import shutil

from . import confirm
_confirm_mod = confirm   # a parameter called `confirm` shadows the module below
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QTableWidget, QTableWidgetItem,
                             QComboBox, QMessageBox, QCheckBox, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QFileDialog, QInputDialog)
from PyQt5.QtCore import Qt, pyqtSignal

from .panels import CmdRunner, GitPanel
from .i18n import T, plural_pair, set_textT


# ---------- pure helpers (unit-tested) ----------

def parse_conflicts(out):
    """git diff --name-only --diff-filter=U output -> list of paths."""
    return [l.strip() for l in out.splitlines() if l.strip()]


def count_markers(text):
    """Count conflict marker blocks in a file's text."""
    return len(re.findall(r"^<{7} ", text, flags=re.M))


def parse_stash_list(out):
    """git stash list -> [{'ref': 'stash@{0}', 'msg': ...}]"""
    rows = []
    for line in out.splitlines():
        m = re.match(r"(stash@\{\d+\}):\s*(.*)", line.strip())
        if m:
            rows.append({"ref": m.group(1), "msg": m.group(2)})
    return rows


def parse_worktrees(out):
    """git worktree list --porcelain -> [{'path':, 'head':, 'branch':}]"""
    rows, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line.strip():
            if cur.get("path"):
                rows.append(cur)
            cur = {}
            continue
        key, _, val = line.partition(" ")
        if key == "worktree":
            cur["path"] = val
        elif key == "HEAD":
            cur["head"] = val[:10]
        elif key == "branch":
            cur["branch"] = val.replace("refs/heads/", "")
        elif key == "detached":
            cur["branch"] = "(detached) | (منفصل)"
    return rows


def group_commits(out):
    """git log --pretty=%s -> {'feat': [...], 'fix': [...], 'other': [...]} keeping order."""
    groups = {"feat": [], "fix": [], "docs": [], "chore": [], "other": []}
    for line in out.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"(feat|fix|docs|chore|refactor|perf|test|style)(\(.+?\))?(!)?:\s*(.*)", s)
        if m and m.group(1) in ("feat", "fix", "docs", "chore"):
            groups[m.group(1)].append(m.group(4))
        elif m:
            groups["other"].append(s)
        else:
            groups["other"].append(s)
    return groups


def semver_bump(groups, log_out):
    """Suggest major/minor/patch from grouped commits and raw log."""
    if "BREAKING CHANGE" in log_out or re.search(r"^\w+(\(.+?\))?!:", log_out, flags=re.M):
        return "major"
    if groups.get("feat"):
        return "minor"
    if groups.get("fix"):
        return "patch"
    return "patch"


def render_changelog(groups, version, date):
    lines = ["## %s - %s" % (version, date), ""]
    titles = {"feat": "Features | مميزات", "fix": "Fixes | إصلاحات",
              "docs": "Docs | توثيق", "chore": "Chores | صيانة", "other": "Other | تاني"}
    for key in ("feat", "fix", "docs", "chore", "other"):
        if groups.get(key):
            lines.append("### " + titles[key])
            lines += ["- " + c for c in groups[key]]
            lines.append("")
    return "\n".join(lines)


def parse_gh_list(out):
    """gh pr list / issue list / run list plain output -> rows of columns."""
    return [re.split(r"\t", l) for l in out.splitlines() if l.strip()]


# ---------- pages ----------

class _GitPage(CmdRunner):
    """Base: a page that runs git in the project root."""

    def __init__(self, get_cwd, which=shutil.which):
        super().__init__()
        self.get_cwd = get_cwd
        self.which = which

    def git(self, args, on_done):
        self.run(["git"] + args, cwd=self.get_cwd() or None, on_done=on_done)

    def _no_repo(self):
        root = self.get_cwd()
        return not root or not os.path.isdir(os.path.join(root, ".git"))


class ConflictsPage(_GitPage):
    def __init__(self, get_cwd, open_diff=None, which=shutil.which):
        super().__init__(get_cwd, which)
        self.open_diff = open_diff
        lay = QVBoxLayout(self)
        note = QLabel("Files with unresolved merge conflicts. Open one, fix the markers, then mark it resolved. | "
                      "ملفات بها تعارضات دمج لم تُحل بعد. افتحها، عدّل العلامات، ثم علّمها كمحلولة.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        for label, fn in (("Refresh | تحديث", self.refresh),
                          ("Open diff | افتح الفرق", self._open),
                          ("Mark resolved | علّم متحلولة", self._resolve),
                          ("Abort merge | ألغي الدمج", self._abort)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.refresh()

    def _selected(self):
        it = self.list.currentItem()
        return it.text() if it else None

    def refresh(self):
        self.list.clear()
        if self._no_repo():
            self.status.setText(T("open a git project first | افتح مشروع Git أولًا"))
            return
        self.git(["diff", "--name-only", "--diff-filter=U"], self._got)

    def _got(self, out, code):
        paths = parse_conflicts(out)
        for p in paths:
            self.list.addItem(p)
        if paths:
            self.status.setText(T("%d conflicted file(s) | الملفات المتعارضة: %d" % (len(paths), len(paths))))
        else:
            self.status.setText(T("no conflicts ✓ | لا توجد تعارضات ✓"))

    def _open(self):
        p = self._selected()
        if p and self.open_diff:
            self.open_diff(os.path.join(self.get_cwd() or "", p))

    def _resolve(self):
        p = self._selected()
        if not p:
            return
        self.git(["add", "--", p], lambda o, c: self.refresh())

    def _abort(self):
        r = confirm.ask(self, "Z Code",
                                 "git merge --abort\n\n" + "Abort the merge and lose conflict state? "
                                 "| إلغاء الدمج وضياع حالة التعارض؟")
        if r:
            self.git(["merge", "--abort"], lambda o, c: self.refresh())


class HooksPage(_GitPage):
    SAMPLE = ("#!/bin/sh\n"
              "# pre-commit sample from Z Code | مثال من زد كود\n"
              "echo pre-commit: running checks\n"
              "# python3 -m compileall src\n")

    def __init__(self, get_cwd, open_path=None, which=shutil.which):
        super().__init__(get_cwd, which)
        self.open_path = open_path
        lay = QVBoxLayout(self)
        note = QLabel("Git hooks are scripts in the repository's hidden hooks folder. A hook only runs when its file is executable and the hook is enabled. Toggle, edit, or install a sample pre-commit. | "
                      "خطافات Git سكربتات داخل مجلد مخفي في المستودع. الخطاف لا يعمل إلا إذا كان ملفه قابلًا للتنفيذ وكان الخطاف مفعّلًا. فعّل أو عطّل أو عدّل أو ثبّت نموذج pre-commit.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["hook | الخطاف", "enabled | مفعّل"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        for label, fn in (("Refresh | تحديث", self.refresh),
                          ("Toggle | بدّل", self._toggle),
                          ("Edit | تعديل", self._edit),
                          ("Install pre-commit sample | سطّب مثال", self._install),
                          ("Run pre-commit | تشغيل", self._run)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(500)
        lay.addWidget(self.out, 1)
        self.refresh()

    def _hooks_dir(self):
        return os.path.join(self.get_cwd() or "", ".git", "hooks")

    def refresh(self):
        self.table.setRowCount(0)
        d = self._hooks_dir()
        if not os.path.isdir(d):
            return
        names = sorted(n for n in os.listdir(d) if not n.endswith(".sample"))
        self.table.setRowCount(len(names))
        for i, n in enumerate(names):
            p = os.path.join(d, n)
            en = os.access(p, os.X_OK)
            self.table.setItem(i, 0, QTableWidgetItem(n))
            self.table.setItem(i, 1, QTableWidgetItem("yes | نعم" if en else "no | لا"))

    def _sel(self):
        r = self.table.currentRow()
        if r < 0:
            return None
        return os.path.join(self._hooks_dir(), self.table.item(r, 0).text())

    def _toggle(self):
        p = self._sel()
        if not p:
            return
        mode = os.stat(p).st_mode
        os.chmod(p, mode & ~0o111 if os.access(p, os.X_OK) else mode | 0o755)
        self.refresh()

    def _edit(self):
        p = self._sel()
        if p and self.open_path:
            self.open_path(p)

    def _install(self):
        d = self._hooks_dir()
        if not os.path.isdir(d):
            return
        p = os.path.join(d, "pre-commit")
        if os.path.exists(p):
            from .danger import ask
            if not ask(self, "hook exists | خطاف موجود",
                       "A pre-commit hook already exists. A copy of it is kept as pre-commit.bak before "
                       "this one replaces it. | "
                       "يوجد خطاف pre-commit موجود. تُحفظ منه نسخة باسم pre-commit.bak قبل الاستبدال."):
                return
            try:
                shutil.copy2(p, p + ".bak")
            except OSError:
                pass
        with open(p, "w", encoding="utf-8") as f:
            f.write(self.SAMPLE)
        os.chmod(p, 0o755)
        self.refresh()
        from .savefeedback import saved
        saved(self, p)

    def _run(self):
        p = os.path.join(self._hooks_dir(), "pre-commit")
        if not os.path.exists(p):
            self.out.setPlainText(T("no pre-commit hook | لا يوجد خطاف باسم pre-commit"))
            return
        self.run(["sh", p], cwd=self.get_cwd() or None,
                 on_done=lambda o, c: self.out.setPlainText(o or ("exit %d" % c)))


class ChangelogPage(_GitPage):
    def __init__(self, get_cwd, which=shutil.which):
        super().__init__(get_cwd, which)
        lay = QVBoxLayout(self)
        note = QLabel("Build a changelog from commits since the last tag, grouped by conventional prefixes, with a semver suggestion. | "
                      "أنشئ سجل تغييرات من Commits ما بعد آخر Tag، مجمّعة حسب البادئة، مع اقتراح رقم الإصدار.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        gen = QPushButton("Generate | توليد")
        gen.setObjectName("accent")
        gen.clicked.connect(self.generate)
        row.addWidget(gen)
        self.ver = QLineEdit()
        self.ver.setPlaceholderText("version | الإصدار")
        self.ver.setMaximumWidth(140)
        row.addWidget(self.ver)
        self.bump = QLabel("")
        row.addWidget(self.bump)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        lay.addWidget(self.out, 1)
        row2 = QHBoxLayout()
        wr = QPushButton("Prepend to CHANGELOG.md | إضافته إلى ملف التغييرات")
        wr.clicked.connect(self._write)
        row2.addWidget(wr)
        row2.addStretch(1)
        lay.addLayout(row2)

    def generate(self):
        if self._no_repo():
            self.out.setPlainText(T("open a git project first | افتح مشروع Git أولًا"))
            return
        self.git(["describe", "--tags", "--abbrev=0"], self._got_tag)

    def _got_tag(self, out, code):
        tag = out.strip() if code == 0 and out.strip() else None
        rng = [tag + "..HEAD"] if tag else []
        self._tag = tag
        self.git(["log", "--pretty=%s"] + rng, self._got_log)

    def _got_log(self, out, code):
        if not out.strip():
            self.out.setPlainText(T("no commits in range | لا توجد Commits في هذه المدة"))
            return
        groups = group_commits(out)
        bump = semver_bump(groups, out)
        self.bump.setText(T("suggested bump | الاقتراح: ") + bump)
        import datetime
        ver = self.ver.text().strip() or "vNEXT"
        self._md = render_changelog(groups, ver, datetime.date.today().isoformat())
        self.out.setPlainText(self._md)

    def _write(self):
        md = getattr(self, "_md", "")
        if not md:
            return
        root = self.get_cwd() or os.getcwd()
        p = os.path.join(root, "CHANGELOG.md")
        old = ""
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                old = f.read()
        with open(p, "w", encoding="utf-8") as f:
            f.write(md + "\n" + old)
        from .savefeedback import saved
        saved(self, p)
        self.out.setPlainText(md + "\n\n" + "written to CHANGELOG.md ✓ | تمت الكتابة في CHANGELOG.md ✓")


class PRsPage(_GitPage):
    """GitHub PRs/issues/Actions via the real gh CLI (optional)."""

    def __init__(self, get_cwd, which=shutil.which):
        super().__init__(get_cwd, which)
        lay = QVBoxLayout(self)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setObjectName("hint")
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItems(["prs", "issues", "runs"])
        row.addWidget(self.kind)
        go = QPushButton("Load | تحميل")
        go.clicked.connect(self.load)
        row.addWidget(go)
        row.addStretch(1)
        lay.addLayout(row)
        self.table = QTableWidget(0, 1)
        # one column of pull request titles: a header would only show Qt's default column
        # number ("1"), so the header stays hidden
        self.table.horizontalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        if not self.which("gh"):
            set_textT(self.note, "gh CLI is not installed, so this page is off. Install GitHub CLI and sign in with gh auth login. | "
                              "أداة GitHub غير مثبّتة، لذلك هذه الصفحة معطّلة. ثبّتها وسجّل الدخول من الطرفية.")
        else:
            set_textT(self.note, "Reads via the gh CLI using your own gh login. Nothing is stored here. | "
                              "يقرأ عبر أداة GitHub بحسابك المسجَّل دخوله. لا يُخزَّن شيء هنا.")

    def load(self):
        if not self.which("gh"):
            return
        kind = self.kind.currentText()
        cmd = {"prs": ["gh", "pr", "list", "--limit", "30"],
               "issues": ["gh", "issue", "list", "--limit", "30"],
               "runs": ["gh", "run", "list", "--limit", "30"]}[kind]
        self.run(cmd, cwd=self.get_cwd() or None, on_done=self._got)

    def _got(self, out, code):
        if code != 0:
            self.table.setRowCount(0)
            self.note.setText(T("gh error | خطأ") + ": " + out.strip().splitlines()[0][:120] if out.strip() else T("gh error | خطأ"))
            return
        rows = parse_gh_list(out)
        width = max((len(r) for r in rows), default=0)
        self.table.setColumnCount(max(width, 1))
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j in range(width):
                self.table.setItem(i, j, QTableWidgetItem(r[j] if j < len(r) else ""))
        if not rows:
            self.table.setRowCount(0)


class StashPage(_GitPage):
    def __init__(self, get_cwd, which=shutil.which):
        super().__init__(get_cwd, which)
        lay = QVBoxLayout(self)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("stash message (optional) | رسالة الستاش (اختياري)")
        row.addWidget(self.msg, 1)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        for label, fn in (("Refresh | تحديث", self.refresh),
                          ("Stash now | اعمل ستاش", self._push),
                          ("Apply | تطبيق", lambda: self._act("apply", False)),
                          ("Pop | سحب", lambda: self._act("pop", False)),
                          ("Drop | حذف", lambda: self._act("drop", True))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row2.addWidget(b)
        lay.addLayout(row2)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self.refresh()

    def refresh(self):
        self.list.clear()
        if self._no_repo():
            self.status.setText(T("open a git project first | افتح مشروع Git أولًا"))
            return
        self.git(["stash", "list"], self._got)

    def _got(self, out, code):
        self._rows = parse_stash_list(out)
        for r in self._rows:
            self.list.addItem("%s: %s" % (r["ref"], r["msg"]))
        self.status.setText("" if self._rows else T("no stashes | لا توجد Stash"))

    def _push(self):
        args = ["stash", "push"]
        if self.msg.text().strip():
            args += ["-m", self.msg.text().strip()]
        self.git(args, lambda o, c: self.refresh())

    def _act(self, action, confirm):
        it = self.list.currentItem()
        if not it:
            return
        ref = it.text().split(":", 1)[0]
        if confirm:
            r = _confirm_mod.ask(self, "Z Code",
                                     "git stash %s %s\n\n" % (action, ref) +
                                     "Drop this stash? | حذف Stash هذا؟")
            if not r:
                return
        self.git(["stash", action, ref], lambda o, c: self.refresh())


class WorktreesPage(_GitPage):
    def __init__(self, get_cwd, which=shutil.which):
        super().__init__(get_cwd, which)
        lay = QVBoxLayout(self)
        note = QLabel("Worktrees let you check out several branches at once in separate folders. | "
                      "تتيح لك Worktrees فتح عدة فروع في وقت واحد داخل مجلدات منفصلة.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["path | المسار", "branch | الفرع", "HEAD"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        rf = QPushButton("Refresh | تحديث")
        rf.clicked.connect(self.refresh)
        add = QPushButton("Add | إضافة")
        add.clicked.connect(self._add)
        rm = QPushButton("Remove | إزالة")
        rm.clicked.connect(self._remove)
        row.addWidget(rf)
        row.addWidget(add)
        row.addWidget(rm)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.refresh()

    def refresh(self):
        self.table.setRowCount(0)
        if self._no_repo():
            self.status.setText(T("open a git project first | افتح مشروع Git أولًا"))
            return
        self.git(["worktree", "list", "--porcelain"], self._got)

    def _got(self, out, code):
        rows = parse_worktrees(out)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(r.get("path", "")))
            self.table.setItem(i, 1, QTableWidgetItem(r.get("branch", "")))
            self.table.setItem(i, 2, QTableWidgetItem(r.get("head", "")))

    def _add(self):
        path = QFileDialog.getExistingDirectory(self, "Z Code")
        if not path:
            return
        branch, ok = QInputDialog.getText(self, "Z Code", "branch name | اسم الفرع:")
        if not ok or not branch.strip():
            return
        self.git(["worktree", "add", path, "-b", branch.strip()], self._done)

    def _remove(self):
        r = self.table.currentRow()
        if r < 0:
            return
        path = self.table.item(r, 0).text()
        rr = confirm.ask(self, "Z Code",
                                  "git worktree remove %s\n\n" % path +
                                  "Remove this worktree? | حذف Worktree هذا؟")
        if not rr:
            return
        self.git(["worktree", "remove", path], self._done)

    def _done(self, out, code):
        if code != 0:
            self.status.setText(T("git error | خطأ") + ": " + out.strip()[:150])
        self.refresh()


class BlamePage(_GitPage):
    def __init__(self, get_cwd, which=shutil.which):
        super().__init__(get_cwd, which)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("file path in the repo | مسار الملف داخل المستودع")
        row.addWidget(self.path, 1)
        go = QPushButton("Blame | من كتب")
        go.clicked.connect(self.load)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["line | سطر", "author | الكاتب", "commit | الالتزام", "code | الكود"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def load(self):
        rel = self.path.text().strip()
        if not rel or self._no_repo():
            self.status.setText(T("type a file path first | اكتب مسار الملف أولًا"))
            return
        self.git(["blame", "--line-porcelain", "--", rel], self._got)

    def _got(self, out, code):
        if code != 0:
            self.status.setText(T("git error | خطأ") + ": " + out.strip()[:150])
            return
        rows = parse_blame(out)
        cap = rows[:2000]
        self.table.setRowCount(len(cap))
        for i, r in enumerate(cap):
            for j, v in enumerate(r):
                self.table.setItem(i, j, QTableWidgetItem(v))
        self.status.setText(("%s | %s" % (plural_pair(len(rows),"line")[0], plural_pair(len(rows),"line")[1])) +
                            (T(" (showing first 2000) | (يظهر أول 2000)") if len(rows) > 2000 else ""))


def parse_blame(out):
    """git blame --line-porcelain -> [(lineno, author, short_hash, code)]."""
    rows = []
    cur = {}
    for line in out.splitlines():
        m = re.match(r"^([0-9a-f]{40}) \d+ (\d+)", line)
        if m:
            cur = {"hash": m.group(1)[:8], "line": m.group(2)}
        elif line.startswith("author "):
            cur["author"] = line[7:]
        elif line.startswith("\t"):
            rows.append((cur.get("line", ""), cur.get("author", ""), cur.get("hash", ""), line[1:]))
            cur = {}
    return rows


# ---------- wrapper ----------

class GitTabsPanel(QWidget):
    """The Git tool: flat sub-tabs, no trees."""

    def __init__(self, get_cwd, pick_dir=None, which=shutil.which, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.repo = GitPanel(get_cwd, pick_dir)
        self.conflicts = ConflictsPage(get_cwd, which=which)
        self.hooks = HooksPage(get_cwd, which=which)
        self.changelog = ChangelogPage(get_cwd, which)
        self.prs = PRsPage(get_cwd, which)
        self.stash = StashPage(get_cwd, which)
        self.worktrees = WorktreesPage(get_cwd, which)
        self.blame = BlamePage(get_cwd, which)
        self.tabs.addTab(self.repo, T("Repo | المستودع"))
        self.tabs.addTab(self.conflicts, T("Conflicts | تعارضات"))
        self.tabs.addTab(self.hooks, T("Hooks | الخطافات"))
        self.tabs.addTab(self.changelog, T("Changelog | سجل التغييرات"))
        self.tabs.addTab(self.prs, T("PRs | طلبات"))
        self.tabs.addTab(self.stash, T("Stash | الخزن المؤقت"))
        self.tabs.addTab(self.worktrees, T("Worktrees | أشجار العمل"))
        self.tabs.addTab(self.blame, T("Blame | من كتب"))

    def __getattr__(self, name):
        # Old callers (and tests) poke repo-panel attributes directly on the wrapper.
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self.__dict__.get("repo") or object.__getattribute__(self, "repo"), name)

    # MainWindow talks to the inner repo panel through these.
    @property
    def open_diff(self):
        return self.repo.open_diff

    @open_diff.setter
    def open_diff(self, fn):
        self.repo.open_diff = fn
        self.conflicts.open_diff = fn

    @property
    def open_path(self):
        return self.hooks.open_path

    @open_path.setter
    def open_path(self, fn):
        self.hooks.open_path = fn

    def refresh(self):
        self.repo.refresh()
