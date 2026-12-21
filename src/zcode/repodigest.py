"""Repo to one text digest: the directory tree, then every text file's contents,
with the exclusions a paste-into-an-AI digest needs.

Nothing here uploads anything. A local path is read in place; a public repo URL is
cloned with git into a temp folder and deleted after the digest is built.
"""
import fnmatch
import os
import shutil
import subprocess
import tempfile

from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtGui import QTextBlockFormat, QTextCursor, QTextOption
from PyQt5.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QProgressBar,
                             QTextEdit, QFrame,
                             QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from .i18n import T, set_textT

# Row 202: the token count used to be len(text)//4, which is not a count, it is a guess. A real
# tokenizer is used when it is installed, and when it is not the status line says so instead of
# passing the guess off as a count. The encoder is built once: loading it per digest costs a
# second on a big file.
_ENC = None
_TOKENIZER = None


def tokenizer_name():
    """Which counter the numbers in this digest come from, for the status line."""
    _encoder()
    return _TOKENIZER or "estimate"


def _encoder():
    global _ENC, _TOKENIZER
    if _TOKENIZER is not None:
        return _ENC
    try:
        import tiktoken
        _ENC = tiktoken.get_encoding("cl100k_base")
        _TOKENIZER = "tiktoken/cl100k_base"
    except Exception:
        _ENC = None
        _TOKENIZER = "estimate"
    return _ENC


AUTH_HINTS = ("authentication failed", "could not read username", "could not read password",
              "permission denied (publickey)", "terminal prompts disabled",
              "repository not found", "invalid username or password", "403")


def _git_env():
    """The environment a clone runs in.

    Row 202: a private repo made git ask for a username on a terminal this app does not have,
    and the clone sat there until the 600-second timeout. With prompts disabled it fails at
    once with a reason, and an existing credential helper or ssh-agent still works because
    neither needs a terminal. Z Code stores no credential of its own.
    """
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    return env


def auth_message(err):
    """The line to show for a failed clone, or None when the failure is not about credentials."""
    low = (err or "").lower()
    if any(h in low for h in AUTH_HINTS):
        return ("ريبو خاص: git ليس له بيانات دخول لهذا العنوان. Z Code لا يخزّن أي بيانات — "
                "ظبّط git credential helper أو مفتاح SSH وبعدين جرّب تاني | "
                "private repo: git has no credentials for this URL. Z Code stores none - set up a "
                "git credential helper or an SSH key, then try again")
    return None


def clone_repo(url, dest):
    """Shallow-clone `url` into `dest`, or raise with a message that says what went wrong."""
    r = subprocess.run(["git", "clone", "--depth", "1", "--quiet", url, dest],
                       capture_output=True, text=True, timeout=600, env=_git_env())
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "git clone failed").strip()
        raise RuntimeError(auth_message(err) or err)
    return dest


def count_tokens(text):
    """Tokens in `text`: a real count when a tokenizer is available, else chars/4."""
    enc = _encoder()
    if enc is None:
        return len(text) // 4
    try:
        return len(enc.encode(text, disallowed_special=()))
    except Exception:
        return len(text) // 4

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env",
             ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
             "target", ".idea", ".vscode", ".gradle", ".next", ".nuxt", "coverage",
             ".cache", "vendor", "site-packages", ".eggs"}
SKIP_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock",
              "go.sum", "composer.lock", "Gemfile.lock", "Pipfile.lock", "bun.lockb",
              "npm-shrinkwrap.json", "packages.lock.json"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".svgz", ".pdf",
              ".zip", ".gz", ".bz2", ".xz", ".7z", ".rar", ".tar", ".jar", ".war", ".class",
              ".pyc", ".pyo", ".so", ".dylib", ".dll", ".exe", ".bin", ".o", ".a", ".lib",
              ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".avi", ".mov",
              ".mkv", ".wav", ".flac", ".db", ".sqlite", ".sqlite3", ".deb", ".rpm", ".dmg"}
MAX_FILE = 1_000_000        # one file above this is skipped, and the status says so
MAX_TOTAL = 8_000_000       # the digest stops growing here, and the status says so


def _is_binary(path):
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return True
    return b"\0" in head


def _excluded(rel, patterns):
    """True when the relative path matches one of the user's extra exclusions.

    Patterns are globs, matched against the whole relative path and against the file name, so
    "*.md" and "docs/*" both do what they look like (row 202: the list was code-only).
    """
    if not patterns:
        return False
    base = rel.rsplit("/", 1)[-1]
    for pat in patterns:
        pat = pat.strip()
        if not pat:
            continue
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(base, pat):
            return True
        if pat.endswith("/") and rel.startswith(pat):
            return True
    return False


def walk_files(root, exclude=None, max_file=None):
    """(kept, skipped). kept is [(rel, size)], skipped is [(rel, reason)]."""
    max_file = MAX_FILE if max_file is None else max_file
    kept, skipped = [], []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(files):
            p = os.path.join(base, name)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if _excluded(rel, exclude):
                skipped.append((rel, "excluded"))
                continue
            if name in SKIP_FILES:
                skipped.append((rel, "lock"))
                continue
            if os.path.splitext(name)[1].lower() in BINARY_EXT:
                skipped.append((rel, "binary"))
                continue
            try:
                size = os.path.getsize(p)
            except OSError:
                skipped.append((rel, "unreadable"))
                continue
            if size > max_file:
                skipped.append((rel, "too big"))
                continue
            if _is_binary(p):
                skipped.append((rel, "binary"))
                continue
            kept.append((rel, size))
    return kept, skipped


def tree_lines(paths):
    """The directory tree as box-drawing lines, built from the kept paths only."""
    root = {}
    for rel in paths:
        node = root
        for part in rel.split("/"):
            node = node.setdefault(part, {})
    out = []

    def walk(node, prefix=""):
        items = sorted(node.items())
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            out.append(prefix + ("└── " if last else "├── ") + name + ("/" if child else ""))
            if child:
                walk(child, prefix + ("    " if last else "│   "))

    walk(root)
    return out


def build_digest(root, name=None, exclude=None, max_file=None, max_total=None):
    """(text, stats). stats: files, skipped, bytes, tokens, reasons, capped, skipped_names."""
    max_total = MAX_TOTAL if max_total is None else max_total
    kept, skipped = walk_files(root, exclude=exclude, max_file=max_file)
    body = []
    total = 0
    included = 0
    capped = 0
    for rel, size in kept:
        if total + size > max_total:
            skipped.append((rel, "size cap"))
            capped += 1
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            skipped.append((rel, "unreadable"))
            continue
        body.append("### " + rel)
        body.append(text.rstrip("\n"))
        body.append("")
        total += len(text.encode("utf-8"))
        included += 1
    name = name or (os.path.basename(os.path.abspath(root.rstrip("/"))) or root)
    head = ["# " + name, "", "## tree", ""] + tree_lines([r for r, _ in kept]) + ["", "## files", ""]
    out = "\n".join(head + body)
    reasons = {}
    for _rel, why in skipped:
        reasons[why] = reasons.get(why, 0) + 1
    return out, {"files": included, "skipped": len(skipped), "bytes": len(out.encode("utf-8")),
                 "tokens": count_tokens(out), "tokenizer": tokenizer_name(),
                 "reasons": reasons, "capped": capped,
                 # the count alone did not say WHICH file went missing (row 202)
                 "skipped_names": [rel for rel, _why in skipped[:12]]}


class StatsBox(QTextEdit):
    """The stats line under the digest.

    Row 431 (measured 17 Dec 18:31): the QLabel drew its lines 22px apart while the font itself is
    23px tall, so a long list of file names came out as lines touching. A QLabel has no line
    height to set, so this is a read-only text box dressed as a label: no frame, no caret, no
    scrollbar, transparent, and exactly as tall as its text.
    """
    LINE_PERCENT = 130

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet("background: transparent; border: none;")
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.document().setDocumentMargin(0)

    def setText(self, text):
        super().setText(text)
        bf = QTextBlockFormat()
        bf.setLineHeight(self.LINE_PERCENT, QTextBlockFormat.ProportionalHeight)
        cur = self.textCursor()
        cur.select(QTextCursor.Document)
        cur.mergeBlockFormat(bf)
        self._fit()

    def _fit(self):
        # setFixedHeight resizes the widget, which lands back here: without this guard the two
        # call each other and the window never finishes building (found 17 Dec 18:40)
        if getattr(self, "_fitting", False):
            return
        self._fitting = True
        try:
            w = self.viewport().width() or self.width()
            if w > 0:
                self.document().setTextWidth(w)
            h = int(self.document().documentLayout().documentSize().height()) + 1
            if h != self.height():
                self.setFixedHeight(h)
        finally:
            self._fitting = False

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()


class _Bg(QThread):
    done = pyqtSignal(object, object)

    def __init__(self, work, parent=None):
        super().__init__(parent)
        self.work = work

    def run(self):
        try:
            self.done.emit("ok", self.work())
        except Exception as e:                     # a clone that fails says why
            self.done.emit("err", str(e))


class RepoDigest(QWidget):
    """Point it at a folder or a public repo URL and get one text to paste."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bg = None
        self._text = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        hint = QLabel(
            "ضع مسار مجلد على جهازك، أو رابط ريبو عام: يخرج لك نص واحد يحتوي على شجرة المجلدات ثم محتوى كل ملف نصي، دون الملفات الثنائية، ودون ملفات القفل و node_modules و .git — جاهز للّصق في أي أداة. لا يُرفع أي شيء من الكود الخاص بك. | A local folder or a public repo URL becomes one text: the directory tree, then every text file's contents, without binaries, lock files, node_modules or .git. Nothing of yours is uploaded.")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        self.path_e = QLineEdit()
        self.path_e.setPlaceholderText("مسار مجلد | folder path   ·   https://github.com/user/repo")
        row.addWidget(self.path_e, 1)
        self.browse_b = QPushButton("افتح مجلد | browse")
        self.browse_b.clicked.connect(self.browse)
        row.addWidget(self.browse_b)
        self.build_b = QPushButton("اعمل الدايجست | build digest")
        self.build_b.setObjectName("accent")
        self.build_b.clicked.connect(self.build)
        row.addWidget(self.build_b)
        self.copy_b = QPushButton("نسخ | copy")
        self.copy_b.clicked.connect(self.copy)
        row.addWidget(self.copy_b)
        self.save_b = QPushButton("حفظ | save")
        self.save_b.clicked.connect(self.save)
        row.addWidget(self.save_b)
        lay.addLayout(row)
        # row 202: the exclusions and the two size caps were fixed in code; now they are on screen
        row2 = QHBoxLayout()
        self.excl_e = QLineEdit()
        self.excl_e.setPlaceholderText("استثناءات إضافية، مفصولة بفاصلة: *.md, docs/* | extra excludes, comma separated")
        row2.addWidget(self.excl_e, 1)
        row2.addWidget(QLabel("أقصى ملف KB | max file KB"))
        self.max_file_kb = QSpinBox()
        self.max_file_kb.setRange(1, 100000)
        self.max_file_kb.setValue(1000)
        row2.addWidget(self.max_file_kb)
        row2.addWidget(QLabel("أقصى دايجست KB | max digest KB"))
        self.max_total_kb = QSpinBox()
        self.max_total_kb.setRange(1, 200000)
        self.max_total_kb.setValue(8000)
        row2.addWidget(self.max_total_kb)
        lay.addLayout(row2)
        # row 202: a clone takes a while and the only sign of life was a status line
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)          # indeterminate: nobody knows how long a clone takes
        self.bar.setTextVisible(False)
        self.bar.setVisible(False)
        lay.addWidget(self.bar)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("الدايجست بيظهر هنا | the digest appears here")
        lay.addWidget(self.out, 1)
        self.status = StatsBox()
        self.status.setObjectName("hint")
        # StatsBox already wraps (row 431)
        lay.addWidget(self.status)
        set_textT(self.status, "لا يوجد دايجست بعد | no digest yet")

    # -- actions -------------------------------------------------------
    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "Z Code", os.path.expanduser("~"))
        if d:
            self.path_e.setText(d)

    def _looks_like_url(self, s):
        return s.startswith(("http://", "https://", "git@")) or s.endswith(".git")

    def build(self):
        if self._bg is not None:
            set_textT(self.status, "في عملية شغالة | another job is still running")
            return
        target = self.path_e.text().strip()
        if not target:
            set_textT(self.status, "حط مسار أو رابط الأول | put a path or a URL first")
            return
        if not self._looks_like_url(target) and not os.path.isdir(target):
            set_textT(self.status, "هذا المسار ليس مجلدًا: %s | not a folder: %s" % (target, target))
            return
        for b in (self.build_b, self.browse_b):
            b.setEnabled(False)
        self.bar.setVisible(True)
        excl = [x for x in self.excl_e.text().split(",") if x.strip()]
        cap_file = self.max_file_kb.value() * 1024
        cap_total = self.max_total_kb.value() * 1024
        if self._looks_like_url(target):
            set_textT(self.status, "بينسخ الريبو… | cloning the repo… %s" % target)

            def work():
                tmp = tempfile.mkdtemp(prefix="zcode-repo-")
                try:
                    clone_repo(target, tmp)
                    # the temp folder name is not the repo name: a digest titled
                    # zcode-repo-jrgsuszg says nothing about what it is
                    repo_name = target.rstrip("/").split("/")[-1]
                    if repo_name.endswith(".git"):
                        repo_name = repo_name[:-4]
                    text, stats = build_digest(tmp, name=repo_name, exclude=excl,
                                               max_file=cap_file, max_total=cap_total)
                    stats["cloned"] = True
                    return text, stats
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
        else:
            set_textT(self.status, "بيقرا %s … | reading %s …" % (target, target))

            def work():
                text, stats = build_digest(target, exclude=excl, max_file=cap_file,
                                           max_total=cap_total)
                stats["cloned"] = False
                return text, stats

        w = _Bg(work, self)
        self._bg = w

        def fin(kind, payload):
            self._bg = None
            self.bar.setVisible(False)
            for b in (self.build_b, self.browse_b):
                b.setEnabled(True)
            if kind == "err":
                set_textT(self.status, "فشل: %s | failed: %s" % (payload, payload))
                return
            text, stats = payload
            self._text = text
            self.out.setPlainText(text)
            why = ", ".join("%s %d" % (k, v) for k, v in sorted(stats["reasons"].items()))
            # a 400-byte digest must not read "0 KB, about 0K tokens": show bytes and the
            # exact estimate until the number is big enough to round
            n_bytes = stats["bytes"]
            size_ar = ("%d بايت" % n_bytes) if n_bytes < 1024 else ("%d كيلوبايت" % round(n_bytes / 1024.0))  # arabic-lead-ok: composed after "الملفات:"
            size_en = ("%d bytes" % n_bytes) if n_bytes < 1024 else ("%d KB" % round(n_bytes / 1024.0))
            tok = stats["tokens"]
            # row 202: an estimate is labelled as one - a guess may not read as a count
            est = stats.get("tokenizer") == "estimate"
            tok_ar = ("حوالي %d توكن (تقدير)" % tok) if est else (("%d توكن" % tok) if tok < 1000 else ("حوالي %d ألف توكن" % (tok // 1000)))  # arabic-lead-ok: composed after a word
            tok_en = ("about %d tokens (estimate)" % tok) if est else (("%d tokens" % tok) if tok < 1000 else ("about %dK tokens" % (tok // 1000)))
            cloned = stats.get("cloned")
            cloned_ar = " · من ريبو منسوخ" if cloned else ""
            cloned_en = " · from a clone" if cloned else ""
            names = stats.get("skipped_names") or []
            named = ("" if not names else " · منها: " + ", ".join(names))
            named_en = ("" if not names else " · e.g. " + ", ".join(names))
            set_textT(self.status,
                      "الملفات: %d · المتخطّى: %d (%s)%s · %s · %s%s | "
                      "%d files · %d skipped (%s)%s · %s · %s%s"
                      % (stats["files"], stats["skipped"], why or "-", named, size_ar, tok_ar, cloned_ar,
                         stats["files"], stats["skipped"], why or "-", named_en, size_en, tok_en, cloned_en))

        w.done.connect(fin)
        w.start()

    def copy(self):
        if not self._text:
            set_textT(self.status, "لا يوجد دايجست للنسخ | nothing to copy yet")
            return
        QApplication.clipboard().setText(self._text)
        set_textT(self.status, "الدايجست كله في الكليبورد (%d حرف) | the whole digest is on the clipboard (%d chars)"
                  % (len(self._text), len(self._text)))

    def save(self):
        if not self._text:
            set_textT(self.status, "لا يوجد دايجست للحفظ | nothing to save yet")
            return
        name = os.path.basename(self.path_e.text().strip().rstrip("/")) or "repo"
        dest, _f = QFileDialog.getSaveFileName(self, T("احفظ الدايجست | save the digest"),
                                              os.path.join(os.path.expanduser("~"), name + "-digest.md"),
                                              "Markdown (*.md);;Text (*.txt);;All files (*)")
        if not dest:
            return
        try:
            with open(dest, "w", encoding="utf-8") as fh:
                fh.write(self._text)
        except OSError as e:
            set_textT(self.status, "تعذّرت الكتابة إلى %s: %s | could not write %s: %s"
                      % (dest, e, dest, e))
            return
        from .savefeedback import saved
        saved(self, dest, status=self.status, what=T("تم حفظ الدايجست | digest saved"))
