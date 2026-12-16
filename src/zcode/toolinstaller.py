"""Tool installer: one list of the developer tools Z Code works with, their installed state and
version, search, and install / remove with the real output.

Backends:
  apt   : `sudo apt-get install -y PKG` typed into a Terminal tab, so the real sudo prompt and the real
          apt output are what the user sees. Nothing is stored; no password passes through Z Code.
          The result is read back from the exit code file and from the tool itself, never assumed.
  user  : download from the vendor into ~/.local/bin (kubectl, helm, terraform) or rustup into ~/.cargo.
          Runs in a worker thread, real output goes to the log pane, no root needed.
A tool that cannot be installed either way says so in its row."""
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import threading
import urllib.request
import zipfile

LOCAL_BIN = os.path.join(os.path.expanduser("~"), ".local", "bin")
CARGO_BIN = os.path.join(os.path.expanduser("~"), ".cargo", "bin")
STATE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "zcode", "installs")


def _path():
    from .envpath import path_value
    return path_value()


def which(b):
    return shutil.which(b, path=_path())


# id, label, binary, version argv (after the binary), apt packages, user backend id or None, search words
TOOLS = [
    ("git", "Git", "git", ["--version"], ["git"], None, "vcs source"),
    ("node", "Node.js", "node", ["--version"], ["nodejs"], None, "javascript runtime"),
    ("npm", "npm", "npm", ["--version"], ["npm"], None, "node package manager"),
    ("python3", "Python 3", "python3", ["--version"], ["python3"], None, "python interpreter"),
    ("pip", "pip", "pip3", ["--version"], ["python3-pip"], None, "python packages"),
    ("docker", "Docker", "docker", ["--version"], ["docker.io"], None, "containers"),
    ("kubectl", "kubectl", "kubectl", ["version", "--client"], [], "kubectl", "kubernetes"),
    ("helm", "Helm", "helm", ["version", "--short"], [], "helm", "kubernetes charts"),
    ("terraform", "Terraform", "terraform", ["version"], [], "terraform", "infrastructure iac"),
    ("ansible", "Ansible", "ansible", ["--version"], ["ansible"], None, "automation playbook"),
    ("java", "Java (JDK)", "java", ["-version"], ["default-jdk"], None, "jdk maven"),
    ("gcc", "gcc", "gcc", ["--version"], ["gcc"], None, "c compiler"),
    ("gxx", "g++", "g++", ["--version"], ["g++"], None, "c++ compiler"),
    ("make", "make", "make", ["--version"], ["make"], None, "build"),
    ("cmake", "CMake", "cmake", ["--version"], ["cmake"], None, "build c++"),
    ("rust", "Rust (cargo)", "cargo", ["--version"], ["cargo", "rustc"], "rustup", "rustc cargo"),
    ("go", "Go", "go", ["version"], ["golang-go"], None, "golang"),
    ("php", "PHP", "php", ["--version"], ["php-cli"], None, "laravel"),
    ("psql", "PostgreSQL client (psql)", "psql", ["--version"], ["postgresql-client"], None, "database postgres"),
    ("redis", "Redis", "redis-server", ["--version"], ["redis-server"], None, "cache database"),
    ("nginx", "nginx", "nginx", ["-v"], ["nginx"], None, "web server proxy"),
    ("dotnet", ".NET SDK", "dotnet", ["--version"], ["dotnet-sdk-8.0"], None, "dotnet csharp csproj"),
    ("javac", "javac (JDK compiler)", "javac", ["-version"], ["default-jdk"], None, "jdk compile java"),
    ("ruby", "Ruby", "ruby", ["--version"], ["ruby"], None, "ruby gem"),
    ("perl", "Perl", "perl", ["-v"], ["perl"], None, "perl script"),
    ("clang", "clang", "clang", ["--version"], ["clang"], None, "c c++ llvm"),
    ("sqlite3", "SQLite 3", "sqlite3", ["-version"], ["sqlite3"], None, "database sqlite"),
    ("mvn", "Maven", "mvn", ["-v"], ["maven"], None, "jdk build maven"),
    ("gradle", "Gradle", "gradle", ["--version"], ["gradle"], None, "jdk build gradle"),
]
BY_ID = {t[0]: t for t in TOOLS}
VER_RE = re.compile(r"\d+\.\d+(?:\.\d+)*")


def detect(tool_id, timeout=8):
    """-> (installed: bool, version: str, path: str). Version is '' when the tool does not print one."""
    _id, _lab, binary, vargv, _apt, _user, _w = BY_ID[tool_id]
    exe = which(binary)
    if not exe:
        return False, "", ""
    try:
        out = subprocess.run([exe] + vargv, capture_output=True, text=True, timeout=timeout,
                             env=dict(os.environ, PATH=_path()))
        m = VER_RE.search((out.stdout or "") + "\n" + (out.stderr or ""))
        return True, (m.group(0) if m else ""), exe
    except Exception:
        return True, "", exe


def apt_candidates(pkgs, timeout=15):
    """-> {pkg: candidate version or ''} from apt-cache. Empty candidate = this machine's apt cannot install it."""
    out = {}
    for p in pkgs:
        try:
            r = subprocess.run(["apt-cache", "policy", p], capture_output=True, text=True, timeout=timeout)
            m = re.search(r"Candidate:\s*(\S+)", r.stdout)
            out[p] = "" if (not m or m.group(1) == "(none)") else m.group(1)
        except Exception:
            out[p] = ""
    return out


def have_apt():
    return bool(shutil.which("apt-get"))


def sudo_prefix():
    return "" if os.geteuid() == 0 else "sudo "


def apt_command(action, pkgs, rc_file):
    """The exact line typed into the terminal. The exit code is written to rc_file so the panel knows
    how it ended; apt's own output stays on screen."""
    verb = "install -y" if action == "install" else "remove -y"
    return "%sapt-get %s %s; echo $? > '%s'" % (sudo_prefix(), verb, " ".join(pkgs), rc_file)


def rc_path(tool_id, action):
    os.makedirs(STATE_DIR, exist_ok=True)
    return os.path.join(STATE_DIR, "%s.%s.rc" % (tool_id, action))


def read_rc(path):
    """None while running or not started, else the exit code."""
    try:
        s = open(path).read().strip()
        return int(s) if s else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- user (no root) installers
def _get(url, log, timeout=240):
    log("GET " + url)
    req = urllib.request.Request(url, headers={"User-Agent": "zcode-tool-installer"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    log("   %d bytes" % len(data))
    return data


def _put(data, name, log):
    os.makedirs(LOCAL_BIN, exist_ok=True)
    p = os.path.join(LOCAL_BIN, name)
    with open(p, "wb") as f:
        f.write(data)
    os.chmod(p, 0o755)
    log(T("installed | تم تثبيت ") + p)


def _arch():
    import platform
    m = platform.machine().lower()
    return "arm64" if m in ("aarch64", "arm64") else "amd64"


def user_install(kind, log):
    """-> (ok, message)."""
    try:
        a = _arch()
        if kind == "kubectl":
            ver = _get("https://dl.k8s.io/release/stable.txt", log).decode().strip()
            _put(_get("https://dl.k8s.io/release/%s/bin/linux/%s/kubectl" % (ver, a), log), "kubectl", log)
        elif kind == "helm":
            # latest v3 from the Helm release index
            ver = json.loads(_get("https://api.github.com/repos/helm/helm/releases/latest", log))["tag_name"]
            blob = _get("https://get.helm.sh/helm-%s-linux-%s.tar.gz" % (ver, a), log)
            tf = tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz")
            _put(tf.extractfile("linux-%s/helm" % a).read(), "helm", log)
        elif kind == "terraform":
            idx = json.loads(_get("https://releases.hashicorp.com/terraform/index.json", log))
            vers = [v for v in idx["versions"] if re.fullmatch(r"\d+\.\d+\.\d+", v)]
            ver = sorted(vers, key=lambda v: [int(x) for x in v.split(".")])[-1]
            b = next(x for x in idx["versions"][ver]["builds"] if x["os"] == "linux" and x["arch"] == a)
            z = zipfile.ZipFile(io.BytesIO(_get(b["url"], log)))
            _put(z.read("terraform"), "terraform", log)
        elif kind == "rustup":
            script = _get("https://sh.rustup.rs", log)
            sp = os.path.join(STATE_DIR, "rustup-init.sh")
            os.makedirs(STATE_DIR, exist_ok=True)
            open(sp, "wb").write(script)
            # Row 305: a bounded call, not a stream. The old loop read stdout until
            # EOF, so an installer that hung held this thread forever with no ceiling.
            p = subprocess.run(["sh", sp, "-y", "--no-modify-path"], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, timeout=900)
            for line in (p.stdout or "").splitlines():
                log(line.rstrip())
            if p.returncode != 0:
                return False, "rustup exited with code %d" % p.returncode
        else:
            return False, T("no installer for | لا يوجد مثبّت لـ ") + kind
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return True, "installed"


def user_remove(kind, log):
    try:
        if kind == "rustup":
            exe = which("rustup")
            if not exe:
                return False, "rustup not found"
            p = subprocess.run([exe, "self", "uninstall", "-y"], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, timeout=300)
            for line in (p.stdout or "").splitlines():
                log(line.rstrip())
            return p.returncode == 0, "removed"
        for name in {"kubectl": ["kubectl"], "helm": ["helm"], "terraform": ["terraform"]}[kind]:
            p = os.path.join(LOCAL_BIN, name)
            if os.path.lexists(p):
                os.remove(p)
                # the English side had no trailing space, so the log read "removed/tmp/..."
                log(T("removed | أُزيل") + " " + p)
            else:
                log("%s is not in %s (installed another way: remove it with its own package manager)" % (name, LOCAL_BIN))
        return True, "removed"
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)


# ================================================================= panel
from PyQt5.QtCore import Qt, QTimer, QObject, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QLineEdit,
                             QPushButton, QPlainTextEdit, QLabel, QHeaderView, QAbstractItemView)
from .i18n import T, set_textT, log_text


class _Sig(QObject):
    row = pyqtSignal(str, bool, str, str, object)   # tool id, installed, version, path, apt candidates
    log = pyqtSignal(str)
    done = pyqtSignal(str, bool, str)
    show_path = pyqtSignal(str, bool)               # the file we just put in (or took out of) ~/.local/bin


class ToolInstallerPanel(QWidget):
    def __init__(self, win=None, parent=None):
        super().__init__(parent)
        self.win = win
        self.sig = _Sig()
        self.sig.row.connect(self._row)
        self.sig.log.connect(lambda s: self.log.appendPlainText(s))
        self.sig.done.connect(self._done)
        self.sig.show_path.connect(self._show_saved)
        self.info = {}      # id -> (installed, version, path, cands)
        self.jobs = {}      # id -> dict(kind, action, rc)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(T("Search tools | ابحث عن أداة"))
        self.search.textChanged.connect(self._filter)
        self.btn_refresh = QPushButton("Refresh | تحديث")
        self.btn_refresh.clicked.connect(self.refresh)
        top.addWidget(self.search, 1)
        top.addWidget(self.btn_refresh)
        lay.addLayout(top)
        self.table = QTableWidget(len(TOOLS), 4)
        self._header_pairs = ["Tool | الأداة", "State | الحالة", "Version | الإصدار",
                              "Method | الطريقة"]
        self.table.setHorizontalHeaderLabels([T(p) for p in self._header_pairs])
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        h = self.table.horizontalHeader()
        for c in (0, 1, 2):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        for r, t in enumerate(TOOLS):
            for c in range(4):
                self.table.setItem(r, c, QTableWidgetItem())
            self.table.item(r, 0).setText(t[1])
        self.table.itemSelectionChanged.connect(self._sel)
        lay.addWidget(self.table, 4)
        row = QHBoxLayout()
        self.btn_install = QPushButton("Install | تثبيت")
        self.btn_remove = QPushButton("Remove | إزالة")
        for b, f in ((self.btn_install, self._install), (self.btn_remove, self._remove)):
            b.clicked.connect(f)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 2)
        self.timer = QTimer(self)
        self.timer.setInterval(1500)
        self.timer.timeout.connect(self._poll)
        self._sel()


    def _i18n_retranslate(self, lang):
        """A table header is an item, not a widget, so the language walk cannot swap it."""
        from .i18n import T as _T
        try:
            self.table.setHorizontalHeaderLabels([_T(p) for p in self._header_pairs])
        except Exception:
            pass

    def retranslate(self):
        self.search.setPlaceholderText(T("Search tools | ابحث عن أداة"))
        self._header_pairs = ["Tool | الأداة", "State | الحالة", "Version | الإصدار",
                              "Method | الطريقة"]
        self.table.setHorizontalHeaderLabels([T(p) for p in self._header_pairs])
        for t in TOOLS:
            self._paint(t[0])

    # ------------------------------------------------------------- state
    def refresh(self, only=None):
        ids = [only] if only else [t[0] for t in TOOLS]

        def run():
            for tid in ids:
                inst, ver, path = detect(tid)
                cands = apt_candidates(BY_ID[tid][4]) if (BY_ID[tid][4] and have_apt()) else {}
                try:
                    self.sig.row.emit(tid, inst, ver, path, cands)
                except RuntimeError:
                    return          # the dialog was closed while detection was still running
        threading.Thread(target=run, daemon=True).start()

    def _idx(self, tid):
        return [t[0] for t in TOOLS].index(tid)

    def _method(self, tid):
        """-> (backend or None, short visible text, full sentence for the tooltip)."""
        _i, _l, _b, _v, apt, user, _w = BY_ID[tid]
        cands = self.info.get(tid, (0, 0, 0, {}))[3]
        if user:
            return "user", T("Download | تنزيل"), T("Download from the vendor, no root needed | تنزيل من المصدر بدون الحاجة إلى root")
        if apt and have_apt() and cands and all(cands.get(p) for p in apt):
            return "apt", "apt", T("apt, sudo prompt in the Terminal | apt مع طلب sudo في الطرفية") + T("  (apt-get install -y %s) |  (تثبيت بـapt-get -y %s)" % (" ".join(apt), " ".join(apt)))
        # the reason belongs on a row whose Install button is greyed; on a row that is
        # already installed the method cell has nothing to explain, so it stays "-"
        quiet = "-" if self.info.get(tid, (False,))[0] else None
        if apt and have_apt() and tid in self.info:
            return None, quiet or T("no package | لا توجد حزمة"), T("No apt package found, run apt update first | لا توجد حزمة apt، حدّث apt أولًا")
        if not have_apt():
            return None, quiet or T("no apt | لا يوجد apt"), T("apt is not available on this system | apt غير متاح على هذا النظام")
        return None, quiet or T("no installer | لا يوجد تثبيت"), T("Z Code has no automatic installer for this tool | لا يوجد تثبيت تلقائي لهذه الأداة في Z Code")

    def _row(self, tid, inst, ver, path, cands):
        self.info[tid] = (inst, ver, path, cands)
        self._paint(tid)

    def _paint(self, tid):
        r = self._idx(tid)
        inst, ver, path, _c = self.info.get(tid, (False, "", "", {}))
        job = self.jobs.get(tid)
        if job:
            state = T("Installing | جارٍ التثبيت") if job["action"] == "install" else T("Removing | جارٍ الإزالة")
        else:
            state = T("Installed | مثبّتة") if inst else T("Not installed | غير مثبّت")
        self.table.item(r, 1).setText(state)
        self.table.item(r, 1).setToolTip(path)
        self.table.item(r, 2).setText(ver or "-")
        _k, short, full = self._method(tid)
        self.table.item(r, 3).setText(short)
        self.table.item(r, 3).setToolTip(full)
        self._sel()

    def _filter(self, text):
        q = text.strip().lower()
        for r, t in enumerate(TOOLS):
            hay = " ".join((t[0], t[1], t[2], t[6])).lower()
            self.table.setRowHidden(r, bool(q) and q not in hay)

    def _tid(self):
        r = self.table.currentRow()
        return TOOLS[r][0] if 0 <= r < len(TOOLS) else None

    def _sel(self):
        tid = self._tid()
        if not tid or tid in self.jobs:
            self.btn_install.setEnabled(False)
            self.btn_remove.setEnabled(False)
            return
        inst = self.info.get(tid, (False,))[0]
        self.btn_install.setEnabled(not inst and self._method(tid)[0] is not None)
        self.btn_remove.setEnabled(inst)

    # ------------------------------------------------------------- actions
    def _say(self, s):
        self.sig.log.emit(log_text(s))

    def _install(self):
        self._start(self._tid(), "install")

    def _remove(self):
        self._start(self._tid(), "remove")

    def _start(self, tid, action):
        if not tid or tid in self.jobs:
            return
        _i, label, _b, _v, apt, user, _w = BY_ID[tid]
        kind = None
        if action == "install":
            kind = self._method(tid)[0]
        else:
            # remove by the method that installed it: a ~/.local/bin file is ours, otherwise apt
            path = self.info.get(tid, (0, 0, ""))[2]
            if user and path and (path.startswith(LOCAL_BIN) or path.startswith(CARGO_BIN)):
                kind = "user"
            elif apt and have_apt() and self._dpkg_has(apt):
                kind = "apt"
        if kind is None:
            self._say("%s: %s" % (label, T("not installed by apt or Z Code, remove it with the tool you used to install it | "
                                            "لم يُثبَّت عبر apt أو Z Code، أزِله بالأداة التي ثبّتّه بها")))
            return
        if kind == "user":
            # no root, but it is still a change on his machine: name it before doing it
            from .danger import ask
            if not ask(self, "%s %s | %s %s" % (action, label, action, label),
                       ("%s goes into %s, downloaded from the network, no root needed. | "
                        "%s هيتحط في %s، بينزل من النت، وبدون root." % (label, LOCAL_BIN, label, LOCAL_BIN))
                       if action == "install" else
                       ("%s will be deleted from %s. | %s هيتشال من %s." % (label, LOCAL_BIN, label, LOCAL_BIN))):
                return
            self.jobs[tid] = dict(kind="user", action=action)
            self._paint(tid)
            self._say(T("== %s %s (no root) == | == %s %s (من غير روت) ==" % (action, label, action, label)))

            def run():
                fn = user_install if action == "install" else user_remove
                ok, msg = fn(user, self._say)
                self.sig.done.emit(tid, ok, msg)
            threading.Thread(target=run, daemon=True).start()
        else:
            pkgs = list(apt)
            if action == "install":
                # nodejs from some repos already ships npm: only ask apt for packages it has
                pkgs = [p for p in pkgs if self.info.get(tid, (0, 0, 0, {}))[3].get(p, "x")] or pkgs
            rc = rc_path(tid, action)
            try:
                os.remove(rc)
            except OSError:
                pass
            cmd = apt_command(action, pkgs, rc)
            term = self.win.terminal if self.win else None
            if term is None:
                self._say(T("no terminal available: run this yourself: | لا توجد طرفية متاحة، نفّذ هذا الأمر بنفسك: ") + cmd)
                return
            self.win._focus_terminal()
            t = term.new_tab()
            self.jobs[tid] = dict(kind="apt", action=action, rc=rc)
            self._paint(tid)
            self._say("== %s %s: %s ==" % (action, label, cmd.split(";")[0]))
            self._say(T("The command runs in a new Terminal tab. Type your password there if sudo asks. | "
                        "يعمل الأمر في تبويب طرفية جديد. اكتب كلمة المرور هناك إذا طلبها sudo."))
            QTimer.singleShot(400, lambda: t.run_command(cmd))
            self.timer.start()

    @staticmethod
    def _dpkg_has(pkgs):
        for p in pkgs:
            try:
                r = subprocess.run(["dpkg-query", "-W", "-f=${Status}", p], capture_output=True, text=True, timeout=8)
                if "install ok installed" in r.stdout:
                    return True
            except Exception:
                pass
        return False

    def _poll(self):
        for tid, job in list(self.jobs.items()):
            if job["kind"] != "apt":
                continue
            code = read_rc(job["rc"])
            if code is None:
                continue
            ok = code == 0
            self.sig.done.emit(tid, ok, "apt-get exited with code %d" % code)
        if not any(j["kind"] == "apt" for j in self.jobs.values()):
            self.timer.stop()

    def _show_saved(self, path, installed):
        """Say where the file went, in the shared box, like every other save."""
        from .savefeedback import saved
        saved(self, path,
              what=T("مثبّتة | installed") if installed else T("أُزيلت | removed"),
              note=T("الملف في مجلدك أنت، العملية ما استخدمتش root | "
                     "the file is in your own folder, nothing used root"))

    def _done(self, tid, ok, msg):
        job = self.jobs.pop(tid, None)
        self._paint(tid)
        label = BY_ID[tid][1]
        self._say("%s: %s (%s)" % (label, "OK" if ok else "FAILED", msg))
        self.refresh(tid)
        if job and ok:
            # trust the tool, not the exit code alone
            def verify():
                inst, ver, path = detect(tid)
                want = job["action"] == "install"
                if job.get("kind") == "user" and inst == want and path:
                    self.sig.show_path.emit(path, bool(want))
                if inst != want:
                    self._say("%s: %s" % (label, T(
                        "exit code was 0 but the tool is still missing | انتهى الأمر بالرمز 0 لكن الأداة ما زالت غير موجودة"
                        if want else
                        "exit code was 0 but the tool is still present | انتهى الأمر بالرمز 0 لكن الأداة ما زالت موجودة")))
            threading.Thread(target=verify, daemon=True).start()
