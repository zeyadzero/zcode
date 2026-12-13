#!/usr/bin/env python3
"""Zeyad Runbook engine - records terminal commands and builds a bilingual (AR/EN) runbook.
Developed by Eng. Zeyad Hossam"""
import os, sys, json, time, shlex, subprocess, tempfile, html, datetime, re, shutil

# the app version comes from zversion.py (single source of truth); the bundle
# FORMAT version below is the .zrunbook file-format revision, not the app version.
try:
    from zversion import VERSION, BRAND
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from zversion import VERSION, BRAND
FORMAT_VERSION = "1.0.1"
BANNER = BRAND

# 0.9.44: one language per document. The generator used to write every label
# and every explanation as an English half and an Arabic half on one line, so
# a reader in English got Arabic in the middle of the page. The halves are
# unchanged; L() now picks one of them from the interface language.
_LANG = None


def set_lang(code):
    global _LANG
    _LANG = "ar" if str(code).strip().lower() == "ar" else "en"


def lang():
    if _LANG:
        return _LANG
    # a per-process ZS_LANG wins over the saved interface language
    v = (os.environ.get("ZS_LANG") or "").strip().lower()
    if v in ("ar", "en"):
        return v
    try:
        with open(os.path.join(os.path.expanduser("~"),
                               ".config/zeroshell/language"),
                  encoding="utf-8") as f:
            v = f.read().strip().lower()
        if v in ("ar", "en"):
            return v
    except OSError:
        pass
    return "en"


def L(en, ar):
    """The English half or the Arabic half, never both."""
    return ar if lang() == "ar" else en


def RTL():
    return "rtl" if lang() == "ar" else "ltr"
HOME = os.path.expanduser("~")
DATA = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share")), "zeyad-runbook")
SESSIONS = os.path.join(DATA, "sessions")
OUT = os.path.join(DATA, "runbooks")

# command -> (English, Arabic)
DESC = {
 "ls": ("List files in a directory", "عرض الملفات الموجودة في المجلد"),
 "cd": ("Change the current directory", "الانتقال إلى مجلد آخر"),
 "pwd": ("Print the current directory", "عرض المسار الحالي"),
 "cat": ("Print a file's content", "عرض محتوى ملف"),
 "less": ("Page through a file", "تصفح ملف صفحة صفحة"),
 "head": ("Show the first lines of a file", "عرض أول أسطر الملف"),
 "tail": ("Show the last lines of a file (or follow logs)", "عرض آخر أسطر الملف (أو متابعة اللوج)"),
 "grep": ("Search text with a pattern", "البحث عن نص داخل ملفات أو ناتج أمر"),
 "find": ("Find files by name or property", "البحث عن ملفات"),
 "mkdir": ("Create a directory", "إنشاء مجلد"),
 "touch": ("Create an empty file", "إنشاء ملف فارغ"),
 "cp": ("Copy files or directories", "نسخ ملفات أو مجلدات"),
 "mv": ("Move or rename files", "نقل أو إعادة تسمية ملفات"),
 "rm": ("Delete files or directories", "حذف ملفات أو مجلدات"),
 "chmod": ("Change file permissions", "تغيير صلاحيات ملف"),
 "chown": ("Change file owner", "تغيير مالك الملف"),
 "nano": ("Edit a file in nano", "تعديل ملف بمحرر nano"),
 "vim": ("Edit a file in vim", "تعديل ملف بمحرر vim"),
 "vi": ("Edit a file in vi", "تعديل ملف بمحرر vi"),
 "apt": ("Manage packages with apt", "إدارة الحزم بـ apt"),
 "apt-get": ("Manage packages with apt-get", "إدارة الحزم بـ apt-get"),
 "dpkg": ("Manage .deb packages", "إدارة حزم .deb"),
 "systemctl": ("Control a systemd service", "التحكم في خدمة systemd"),
 "journalctl": ("Read systemd logs", "قراءة لوج النظام"),
 "docker": ("Run a Docker command", "تنفيذ أمر Docker"),
 "docker-compose": ("Run a Docker Compose command", "تنفيذ أمر Docker Compose"),
 "kubectl": ("Run a Kubernetes command", "تنفيذ أمر Kubernetes"),
 "git": ("Run a Git command", "تنفيذ أمر Git"),
 "ssh": ("Connect to a remote server", "الاتصال بسيرفر بعيد"),
 "scp": ("Copy files over SSH", "نسخ ملفات عبر SSH"),
 "rsync": ("Sync files", "مزامنة ملفات"),
 "curl": ("Send an HTTP request", "إرسال طلب HTTP"),
 "wget": ("Download a file", "تحميل ملف"),
 "ping": ("Test network reachability", "اختبار الاتصال بالشبكة"),
 "ps": ("List running processes", "عرض العمليات الشغالة"),
 "top": ("Watch system processes", "مراقبة العمليات"),
 "htop": ("Watch system processes", "مراقبة العمليات"),
 "kill": ("Stop a process", "إيقاف عملية"),
 "df": ("Show disk space", "عرض مساحة الأقراص"),
 "du": ("Show space used by files", "عرض المساحة التي تستخدمها الملفات"),
 "free": ("Show memory usage", "عرض استخدام الرام"),
 "tar": ("Create or extract archives", "ضغط أو فك ضغط ملفات"),
 "unzip": ("Extract a zip file", "فك ضغط ملف zip"),
 "zip": ("Create a zip file", "إنشاء ملف zip"),
 "pip": ("Manage Python packages", "إدارة حزم بايثون"),
 "pip3": ("Manage Python packages", "إدارة حزم بايثون"),
 "python3": ("Run a Python script", "تشغيل سكربت بايثون"),
 "python": ("Run a Python script", "تشغيل سكربت بايثون"),
 "npm": ("Run an npm command", "تنفيذ أمر npm"),
 "make": ("Run a Makefile target", "تشغيل هدف من Makefile"),
 "terraform": ("Run a Terraform command", "تنفيذ أمر Terraform"),
 "ansible": ("Run an Ansible command", "تنفيذ أمر Ansible"),
 "ansible-playbook": ("Run an Ansible playbook", "تشغيل Ansible playbook"),
 "nginx": ("Run nginx", "تشغيل nginx"),
 "ufw": ("Manage the firewall", "إدارة الجدار الناري"),
 "useradd": ("Create a user", "إنشاء مستخدم"),
 "export": ("Set an environment variable", "تعريف متغير بيئة"),
 "echo": ("Print text", "طباعة نص"),
 "source": ("Load a script into the shell", "تحميل سكربت في الـ shell"),
 "sudo": ("Run a command as administrator", "تنفيذ أمر بصلاحيات الأدمن"),
}
SUBDESC = {
 ("git","clone"): ("Clone a repository","نسخ مستودع Git"),
 ("git","commit"): ("Commit changes","حفظ التغييرات في commit"),
 ("git","push"): ("Push commits to the remote","رفع الـ commits للمستودع البعيد"),
 ("git","pull"): ("Pull latest changes","جلب آخر التحديثات"),
 ("git","checkout"): ("Switch or create a branch","التبديل بين الفروع أو إنشاء فرع"),
 ("git","status"): ("Show the working tree state","عرض حالة الملفات"),
 ("git","add"): ("Stage changes","تجهيز التغييرات للـ commit"),
 ("docker","build"): ("Build a Docker image","بناء Docker image"),
 ("docker","run"): ("Start a container","تشغيل container"),
 ("docker","ps"): ("List containers","عرض الـ containers"),
 ("docker","push"): ("Push an image to a registry","رفع image للـ registry"),
 ("docker","pull"): ("Download an image","تحميل image"),
 ("docker","logs"): ("Read container logs","قراءة لوج container"),
 ("docker","exec"): ("Run a command inside a container","تنفيذ أمر داخل container"),
 ("docker","compose"): ("Run Docker Compose","تشغيل Docker Compose"),
 ("apt","install"): ("Install a package","تثبيت حزمة"),
 ("apt","update"): ("Refresh the package list","تحديث قائمة الحزم"),
 ("apt","upgrade"): ("Upgrade installed packages","ترقية الحزم المثبتة"),
 ("apt","remove"): ("Remove a package","حذف حزمة"),
 ("apt-get","install"): ("Install a package","تثبيت حزمة"),
 ("apt-get","update"): ("Refresh the package list","تحديث قائمة الحزم"),
 ("systemctl","restart"): ("Restart a service","إعادة تشغيل خدمة"),
 ("systemctl","start"): ("Start a service","تشغيل خدمة"),
 ("systemctl","stop"): ("Stop a service","إيقاف خدمة"),
 ("systemctl","enable"): ("Enable a service at boot","تفعيل الخدمة عند الإقلاع"),
 ("systemctl","status"): ("Check service status","فحص حالة خدمة"),
 ("kubectl","apply"): ("Apply a Kubernetes manifest","تطبيق ملف Kubernetes"),
 ("kubectl","get"): ("List Kubernetes resources","عرض موارد Kubernetes"),
 ("kubectl","logs"): ("Read pod logs","قراءة لوج pod"),
 ("terraform","init"): ("Initialize Terraform","تهيئة Terraform"),
 ("terraform","plan"): ("Preview infrastructure changes","معاينة تغييرات البنية"),
 ("terraform","apply"): ("Apply infrastructure changes","تطبيق تغييرات البنية"),
 ("pip","install"): ("Install a Python package","تثبيت حزمة بايثون"),
 ("pip3","install"): ("Install a Python package","تثبيت حزمة بايثون"),
 ("npm","install"): ("Install Node packages","تثبيت حزم Node"),
}
DANGER = [
 (re.compile(r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)\b"), "Recursive force delete. Double-check the path.", "حذف إجباري متكرر. راجع المسار كويس."),
 (re.compile(r"\bmkfs\b|\bdd\s+.*of=/dev/"), "Can erase a disk. Confirm the device name.", "ممكن يمسح قرص كامل. اتأكد من اسم الجهاز."),
 (re.compile(r"chmod\s+(-R\s+)?777"), "Opens permissions to everyone.", "بيفتح الصلاحيات للكل."),
 (re.compile(r"curl[^|]*\|\s*(sudo\s+)?(ba)?sh"), "Runs a downloaded script directly.", "بيشغل سكربت محمل مباشرة."),
 (re.compile(r":\(\)\s*\{"), "Fork bomb.", "Fork bomb."),
]
MASK = "****"
_Q = r"""(?:"[^"]*"|'[^']*'|[^\s'";|&)]+)"""
_NAME = r"[A-Za-z0-9_.-]*(?:pass(?:word|wd|phrase)?|pwd|token|secret|api[_-]?key|apikey|access[_-]?key|private[_-]?key|credential|auth)[A-Za-z0-9_.-]*"
# (pattern, replacement). Order matters. Every pattern keeps the prefix and replaces only the secret.
SECRET_RULES = [
 # URLs with user:pass@
 (re.compile(r"(?i)([a-z][a-z0-9+.-]*://[^\s:/@'\"]*:)[^\s@'\"/]+(@)"), r"\1" + MASK + r"\2"),
 # Authorization / API-key style headers (curl -H "Authorization: Bearer x", X-Api-Key: x, Cookie)
 (re.compile(r"(?i)((?:proxy-)?authorization\s*[:=]\s*(?:bearer|basic|token|digest)?\s*)[^\s'\"]+"), r"\1" + MASK),
 (re.compile(r"(?i)((?:x-[a-z-]*(?:key|token|secret|auth)[a-z-]*|cookie|set-cookie)\s*:\s*)[^'\"\n]+"), r"\1" + MASK),
 (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), r"\1" + MASK),
 # curl -u user:pass / --user user:pass
 (re.compile(r"((?:^|\s)(?:-u|--user|--proxy-user)(?:\s+|=)[^\s:'\"]+:)" + _Q), r"\1" + MASK),
 # --password x, --password=x, --token x, --api-key x ... (flag forms)
 (re.compile(r"(?i)(--[a-z0-9-]*(?:pass(?:word|wd|phrase)?|token|secret|api-?key|access-?key|credential)[a-z0-9-]*(?:=|\s+))" + _Q), r"\1" + MASK),
 # NAME=value / NAME: value where NAME looks secret (password=, DB_PASS=, AWS_SECRET_ACCESS_KEY=, token:)
 (re.compile(r"(?i)(\b" + _NAME + r"\s*[=:]\s*)" + _Q), r"\1" + MASK),
 # aws configure set aws_secret_access_key VALUE (space form)
 (re.compile(r"(?i)(\bconfigure\s+set\s+" + _NAME + r"\s+)" + _Q), r"\1" + MASK),
 # mysql/mariadb/mysqldump/mysqladmin/psql -pSECRET (attached, no space), sshpass -p x, docker login -p x
 (re.compile(r"(?i)(\b(?:mysql|mysqldump|mysqladmin|mariadb|mariadb-dump|mysqlimport|mysqlcheck)\b[^|;&\n]*?\s-p)(?!\s)" + _Q), r"\1" + MASK),
 (re.compile(r"(?i)(\b(?:sshpass|docker\s+login|podman\s+login|htpasswd)\b[^|;&\n]*?\s-p\s*)" + _Q), r"\1" + MASK),
 # well-known token shapes anywhere
 (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,})\b"), MASK),
]

def mask(text):
    if not isinstance(text, str): return text
    for rx, rep in SECRET_RULES:
        text = rx.sub(rep, text)
    return text

_IC_RE = re.compile("`([^`]+)`")

def _ic(text):
    """HTML-escape, then render inline `code` spans as bidi-isolated <code>
    so literal backticks never show and Latin runs never disturb Arabic
    word order (Z Code's plain escape left both bugs)."""
    return _IC_RE.sub(lambda m: '<code dir=ltr class=ic><bdi>%s</bdi></code>' % m.group(1),
                      html.escape(text))

def _private_open(path, mode="a"):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "a" else os.O_TRUNC), 0o600)
    return os.fdopen(fd, mode, encoding="utf-8")

def _private_dir(path):
    os.makedirs(path, exist_ok=True)
    try: os.chmod(path, 0o700)
    except OSError: pass

def log_command(log, ec, cwd, cmd, tab=None):
    """Mask BEFORE anything touches disk."""
    row = {"t": time.time(), "exit": int(ec), "cwd": mask(cwd), "cmd": mask(cmd)}
    if tab:
        row["tab"] = mask(str(tab))
    with _private_open(log, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

# full-screen programs whose sessions the recorder tracks (editors first)
TUI_PROGS = {"vi", "vim", "nvim", "view", "vimdiff", "nano", "pico", "emacs",
             "emacsclient", "micro", "zero", "hx", "helix", "kak", "kakoune",
             "joe", "mcedit", "ne", "top", "htop", "btop", "mc", "ranger",
             "yazi", "tig", "less", "more", "man", "mutt", "ncmpcpp"}

def log_tui(log, prog, argv, cwd, t0, t1, tab=None, screen="", keys=""):
    """A finished full-screen (editor) session. Masked + screen capped.
    keys: the keystrokes typed inside the editor (masked, tail 4000)."""
    row = {"type": "tui", "t": t0, "end": t1, "dur": max(0, int(t1 - t0)),
           "prog": mask(prog), "argv": [mask(a) for a in argv][:8],
           "cwd": mask(cwd)}
    if tab:
        row["tab"] = mask(str(tab))
    if screen:
        row["screen"] = mask(screen)[-4000:]
    if keys:
        row["keys"] = mask(keys)[-4000:]
    with _private_open(log, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def fmt_dur(secs):
    secs = int(secs)
    if secs < 60:
        return "%ds" % secs
    return "%dm %ds" % (secs // 60, secs % 60)

def scrub_all():
    """Rewrite any session logs (e.g. recorded by 1.0.0) so they hold no raw secrets."""
    if not os.path.isdir(SESSIONS): return
    for f in os.listdir(SESSIONS):
        fp = os.path.join(SESSIONS, f)
        if not f.endswith((".jsonl", ".meta.json")): continue
        try:
            old = open(fp, encoding="utf-8").read()
            new = mask(old) if f.endswith(".meta.json") else "".join(
                (json.dumps({**r, "cmd": mask(r.get("cmd", "")), "cwd": mask(r.get("cwd", ""))}, ensure_ascii=False) + "\n")
                for r in (json.loads(l) for l in old.splitlines() if l.strip()))
            if new != old:
                with _private_open(fp, "w") as o: o.write(new)
            os.chmod(fp, 0o600)
        except (OSError, ValueError):
            pass

def describe(cmd):
    try: parts = shlex.split(cmd)
    except ValueError: parts = cmd.split()
    pre_sudo = False
    while parts and (parts[0] == "sudo" or "=" in parts[0].split("/")[-1] and not parts[0].startswith("-")):
        if parts[0] == "sudo": pre_sudo = True
        parts = parts[1:]
        while parts and parts[0].startswith("-") and pre_sudo and len(parts[0]) <= 3: parts = parts[1:]
    if not parts:
        return ("Run a command", "تنفيذ أمر")
    prog = os.path.basename(parts[0])
    sub = next((p for p in parts[1:] if not p.startswith("-")), None)
    d = SUBDESC.get((prog, sub)) or DESC.get(prog)
    if not d:
        d = (f"Run `{prog}`", f"تنفيذ الأمر `{prog}`")
    if pre_sudo:
        d = (d[0] + " (as admin)", d[1] + " (بصلاحيات الأدمن)")
    return d

def warnings(cmd):
    return [(en, ar) for rx, en, ar in DANGER if rx.search(cmd)]


# ---------- smart explanations (rule-based, no AI, no network) ----------
FLAGS = {
 "ls": {"-l": ("long listing", "عرض تفصيلي"), "-a": ("include hidden files", "يشمل الملفات المخفية"), "-h": ("human-readable sizes", "أحجام مقروءة")},
 "rm": {"-r": ("recursive (folders too)", "يحذف المجلدات وما بداخلها"), "-f": ("force, no prompts", "إجباري بدون سؤال"), "-rf": ("recursive + force", "حذف إجباري متكرر")},
 "cp": {"-r": ("copy folders recursively", "نسخ المجلدات بما فيها")},
 "mkdir": {"-p": ("create parent folders as needed", "إنشاء المجلدات الأب لو ناقصة")},
 "chmod": {"-R": ("apply to everything inside", "تطبيق على كل ما بداخل المجلد")},
 "tar": {"-x": ("extract", "فك الضغط"), "-c": ("create an archive", "إنشاء أرشيف"), "-z": ("gzip", "ضغط gzip"), "-f": ("archive file name follows", "اسم ملف الأرشيف"), "-v": ("verbose", "عرض التفاصيل"), "-xzf": ("extract a .tar.gz", "فك ملف tar.gz"), "-czf": ("create a .tar.gz", "إنشاء ملف tar.gz")},
 "curl": {"-s": ("silent", "بدون تقدم"), "-o": ("save to a file", "حفظ في ملف"), "-X": ("HTTP method", "نوع الطلب"), "-H": ("add a header", "إضافة header"), "-d": ("send a request body", "إرسال بيانات"), "-L": ("follow redirects", "تتبع التحويلات"), "-I": ("headers only", "الـ headers فقط")},
 "docker": {"-d": ("run in the background", "يشتغل في الخلفية"), "-p": ("publish a port", "فتح بورت"), "-v": ("mount a volume", "ربط مجلد"), "--rm": ("remove the container when it exits", "يتحذف الـ container بعد ما يخلص"), "-it": ("interactive terminal", "طرفية تفاعلية"), "--name": ("container name", "اسم الـ container"), "-t": ("tag / name the image", "اسم الـ image"), "-f": ("use a specific file", "ملف محدد")},
 "git": {"-m": ("commit message", "رسالة الـ commit"), "-a": ("include all tracked changes", "كل التغييرات المتتبعة"), "-b": ("create a new branch", "إنشاء فرع جديد"), "--force": ("overwrite remote history", "يكتب فوق تاريخ الريبو البعيد")},
 "apt": {"-y": ("answer yes automatically", "يوافق تلقائيا")}, "apt-get": {"-y": ("answer yes automatically", "يوافق تلقائيا")},
 "pip": {"-r": ("install from a requirements file", "التثبيت من ملف requirements"), "-U": ("upgrade", "ترقية")},
 "pip3": {"-r": ("install from a requirements file", "التثبيت من ملف requirements"), "-U": ("upgrade", "ترقية")},
 "sed": {"-i": ("edit the file in place", "تعديل الملف مباشرة")},
 "grep": {"-r": ("search folders recursively", "بحث داخل المجلدات"), "-i": ("ignore case", "تجاهل حالة الأحرف"), "-n": ("show line numbers", "عرض أرقام الأسطر")},
}

def command_details(cmd):
    """Extra bilingual notes about flags, pipes and redirects: [(en, ar)]."""
    out = []
    try: parts = shlex.split(cmd)
    except ValueError: parts = cmd.split()
    while parts and parts[0] == "sudo": parts = parts[1:]
    prog = os.path.basename(parts[0]) if parts else ""
    if prog == "cd" and len(parts) > 1:
        out.append((f"Moves into `{parts[1]}` so the next commands run there.", f"ينتقل إلى `{parts[1]}` وباقي الأوامر تشتغل هناك."))
    if prog == "export" and len(parts) > 1 and "=" in parts[1]:
        out.append((f"Sets `{parts[1].split('=')[0]}` for this shell session only.", f"يعرّف `{parts[1].split('=')[0]}` لهذه الجلسة فقط."))
    seen = set()
    for a in parts[1:]:
        for key in (a, a.split("=")[0]):
            d = FLAGS.get(prog, {}).get(key)
            if d and key not in seen:
                seen.add(key)
                out.append((f"`{key}`: {d[0]}", f"`{key}`: {d[1]}"))
    if "|" in cmd:
        segs = [x.strip().split()[0] for x in cmd.split("|") if x.strip().split()]
        if len(segs) > 1:
            out.append(("Pipes the output of `%s` into `%s`." % (segs[0], "` then `".join(segs[1:])),
                        "بيمرر ناتج `%s` إلى `%s`." % (segs[0], "` ثم `".join(segs[1:]))))
    m = re.search(r"(?<![>0-9&])(>>|>)\s*([^\s|;&]+)", cmd)
    if m:
        ap = m.group(1) == ">>"
        out.append((f"{'Appends' if ap else 'Writes (overwrites)'} the output to `{m.group(2)}`.",
                    f"{'يضيف' if ap else 'يكتب (ويستبدل)'} الناتج في `{m.group(2)}`."))
    if "&&" in cmd:
        out.append(("`&&`: the next command runs only if this one succeeds.", "`&&`: الأمر التالي يشتغل فقط لو ده نجح."))
    if "2>&1" in cmd:
        out.append(("`2>&1`: errors are merged into the normal output.", "`2>&1`: الأخطاء بتتدمج مع الناتج العادي."))
    return out

_SYM = {
 ".py": [("function", r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)"), ("class", r"^\s*class\s+([A-Za-z_]\w*)"),
         ("import", r"^\s*from\s+([\w.]+)\s+import|^\s*import\s+([\w.]+)")],
 ".js": [("function", r"\bfunction\s+([A-Za-z_$][\w$]*)|\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>"),
         ("class", r"\bclass\s+([A-Za-z_$][\w$]*)"), ("import", r"\bfrom\s+['\"]([^'\"]+)['\"]|\brequire\(['\"]([^'\"]+)['\"]\)")],
 ".go": [("function", r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)"), ("import", r"^\s*(?:import\s+)?\"([\w./-]+)\"$")],
 ".sh": [("function", r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{?")],
 ".css": [("rule", r"^\s*([^{}@/][^{}]*?)\s*\{")],
 ".yaml": [("setting", r"^([A-Za-z0-9_.-]+)\s*:")],
 ".json": [("setting", r"^\s{0,2}\"([^\"]+)\"\s*:")],
 ".env": [("setting", r"^([A-Za-z_][A-Za-z0-9_]*)\s*=")],
 ".ini": [("setting", r"^([A-Za-z_][\w.-]*)\s*=")],
 ".toml": [("setting", r"^([A-Za-z_][\w.-]*)\s*=")],
 ".html": [("element", r"<(h[1-6]|p|div|section|header|footer|nav|main|form|table|ul|ol|button|a|img|script|link|style)\b")],
}
for _e in (".ts", ".jsx", ".tsx", ".mjs"): _SYM[_e] = _SYM[".js"]
_SYM[".yml"] = _SYM[".yaml"]; _SYM[".bash"] = _SYM[".sh"]; _SYM[".htm"] = _SYM[".html"]
_KIND_AR = {"function": "دالة", "class": "كلاس", "import": "استيراد", "rule": "قاعدة CSS", "setting": "إعداد", "element": "عنصر HTML"}

def _symbols(ext, base, text):
    """[(kind, name, line_index)] from simple per-language patterns."""
    pats = _SYM.get(ext)
    if base == "Dockerfile" or base.startswith("Dockerfile."):
        pats = [("instruction", r"^\s*(FROM|RUN|COPY|ADD|CMD|ENTRYPOINT|ENV|EXPOSE|WORKDIR|ARG|USER|VOLUME)\b")]
    elif base == "Makefile":
        pats = [("target", r"^([A-Za-z0-9_.-]+)\s*:(?!=)")]
    if not pats: return []
    out = []
    for i, line in enumerate(text.splitlines()):
        for kind, rx in pats:
            m = re.search(rx, line)
            if m:
                name = next((g for g in m.groups() if g), "").strip()
                if name: out.append((kind, name[:60], i))
                break
    return out

def explain_edit(path, old, new):
    """Rule-based bilingual explanation of a text change -> dict(new_file, en, ar, points[(en, ar)])."""
    import difflib
    base = os.path.basename(path)
    ext = os.path.splitext(base)[1].lower()
    old_l, new_l = old.splitlines(), new.splitlines()
    sm = difflib.SequenceMatcher(None, old_l, new_l, autojunk=False)
    added = removed = 0
    changed_new = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete"): removed += i2 - i1
        if tag in ("replace", "insert"): added += j2 - j1; changed_new.update(range(j1, j2))
    new_file = not old.strip()
    os_, ns_ = _symbols(ext, base, old), _symbols(ext, base, new)
    okeys, nkeys = {(k, n) for k, n, _ in os_}, {(k, n) for k, n, _ in ns_}
    points = []
    for k, n in sorted(nkeys - okeys):
        points.append((f"Added {k} `{n}`", f"إضافة {_KIND_AR.get(k, k)} `{n}`"))
    for k, n in sorted(okeys - nkeys):
        points.append((f"Removed {k} `{n}`", f"حذف {_KIND_AR.get(k, k)} `{n}`"))
    if not new_file:
        touched = []
        for k, n, i in ns_:
            if k in ("function", "class", "target", "rule") and (k, n) in okeys:
                nxt = min([j for _, _, j in ns_ if j > i] or [len(new_l)])
                if any(i < c < nxt for c in changed_new):
                    touched.append((k, n))
        for k, n in touched[:6]:
            points.append((f"Changed the body of {k} `{n}`", f"تعديل محتوى {_KIND_AR.get(k, k)} `{n}`"))
    cm = sum(1 for j in changed_new if j < len(new_l) and new_l[j].lstrip().startswith(("#", "//", "/*", "--", "<!--")))
    if cm:
        points.append((f"Added {cm} comment line(s)", f"إضافة {cm} سطر تعليق"))
    if len(points) > 12:
        extra = len(points) - 12
        points = points[:12] + [(f"...and {extra} more", f"...و {extra} أخرى")]
    if new_file:
        en = f"Created `{base}` with {len(new_l)} line(s)."
        ar = f"إنشاء الملف `{base}` بعدد {len(new_l)} سطر."
    else:
        en = f"Edited `{base}`: {added} line(s) added, {removed} removed."
        ar = f"تعديل الملف `{base}`: أضيف {added} سطر وحُذف {removed}."
        if not points:
            points.append(("Edits inside existing lines; no new definitions.", "تعديلات داخل أسطر موجودة بدون تعريفات جديدة."))
    return {"new_file": new_file, "en": en, "ar": ar, "points": points, "added": added, "removed": removed}

# ---------- recording ----------
HOOK = r'''
[ -f ~/.bashrc ] && . ~/.bashrc
HISTFILE=/dev/null
export HISTFILE
export ZR_LOG="$ZR_LOG"
__zr_last=""
__zr_hook() {
  local ec=$?
  local line; line=$(HISTTIMEFORMAT= history 1)
  local num=${line%%[![:space:]]*}; line=${line#"$num"}
  local id=${line%%[[:space:]]*}
  local cmd=${line#*[[:space:]]}
  cmd="${cmd#"${cmd%%[![:space:]]*}"}"
  if [ "$id" != "$__zr_last" ] && [ -n "$cmd" ]; then
    __zr_last="$id"
    case "$cmd" in exit|logout|zr-*) return $ec;; esac
    printf '%s' "$cmd" | python3 "$ZR_PY" _log "$ZR_LOG" "$ec" "$PWD"
  fi
  return $ec
}
# keep raw commands out of ~/.bash_history for this recorded shell
PROMPT_COMMAND="__zr_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}"
PS1="(REC) $PS1"
'''

def record(title=None):
    _private_dir(DATA); _private_dir(SESSIONS)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    log = os.path.join(SESSIONS, stamp + ".jsonl")
    meta = os.path.join(SESSIONS, stamp + ".meta.json")
    json.dump({"title": mask(title or f"Session {stamp}"), "started": time.time()}, _private_open(meta, "w"), ensure_ascii=False)
    rc = tempfile.NamedTemporaryFile("w", suffix=".rc", delete=False)
    rc.write(HOOK); rc.close()
    print(L("[Zeyad Runbook] Recording started. Type `exit` to stop.",
            "[Zeyad Runbook] بدأ التسجيل. اكتب exit للإيقاف.") + f"\n{BANNER}")
    env = dict(os.environ, ZR_LOG=log, ZR_PY=os.path.abspath(__file__))
    subprocess.call(["bash", "--rcfile", rc.name, "-i"], env=env)
    os.unlink(rc.name)
    _m = json.load(open(meta)); json.dump({**_m, "ended": time.time()}, _private_open(meta, "w"), ensure_ascii=False)
    if os.path.exists(log) and os.path.getsize(log):
        p = build(log)
        print(f"[Zeyad Runbook] {L('Runbook saved', 'تم حفظ الـ runbook')}:\n  {p[0]}\n  {p[1]}")
    else:
        print(L("[Zeyad Runbook] No commands were recorded.",
                "[Zeyad Runbook] لم يتم تسجيل أي أمر."))

# ---------- building ----------
def load(log):
    rows = []
    for l in open(log, encoding="utf-8"):
        l = l.strip()
        if l:
            try: rows.append(json.loads(l))
            except ValueError: pass
    rows.sort(key=lambda r: r.get("t", 0))  # edits are flushed late; order by when they really happened
    return rows

def append_edit(log, path, diff, added, removed, explain=None, t=None,
                tab=None):
    """Append an editor-change event to an active session log (the recorder captures edits too)."""
    row = {"type": "edit", "path": mask(path), "t": t or time.time(),
           "added": int(added), "removed": int(removed)}
    if tab:
        row["tab"] = tab
    if diff:
        row["diff"] = mask(diff)[:8000]
    if explain:
        row["explain"] = {"new_file": bool(explain.get("new_file")), "en": mask(explain["en"]), "ar": mask(explain["ar"]),
                          "points": [[mask(a), mask(b)] for a, b in explain.get("points", [])]}
    with _private_open(log, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def clean_steps(rows, keep_failed=False):
    """Drop failed commands that were followed by an identical/retried command; mark remaining failures.
    Consecutive edit events for the same file coalesce into one edit step."""
    steps = []
    for r in rows:
        r = dict(r)
        if r.get("type") == "edit":
            r["path"] = mask(r.get("path", ""))
            if r.get("diff"):
                r["diff"] = mask(r["diff"])
        elif r.get("type") == "remote" or (not r.get("type") and r.get("via") in ("ssh-screen", "zssh")):
            r["type"] = "remote"
            r["cmd"] = mask(r.get("cmd", ""))
            r["host"] = mask(r.get("host", "") or "")
            r["exit"] = "unknown"      # a remote exit code is never seen
            r["cwd"] = mask(r.get("cwd", "") or "")
            if r.get("output"):
                r["output"] = mask(r["output"])[-3000:]
        elif r.get("type") == "tui":
            r["prog"] = mask(r.get("prog", ""))
            r["cwd"] = mask(r.get("cwd", ""))
            r["argv"] = [mask(a) for a in r.get("argv", [])]
            if r.get("screen"):
                r["screen"] = mask(r["screen"])
        else:
            r["cmd"] = mask(r.get("cmd", "")); r["cwd"] = mask(r.get("cwd", ""))
        steps.append(r)
    # 0.9.23: a full-screen session is logged twice, once by the poller as a
    # tui row and once by the shell hook as the command that started it
    # ("Editor session zero 99.yaml" + "Run zero 99.yaml"). Keep the tui row.
    tuis = [x for x in steps if x.get("type") == "tui"]
    def _dup_of_tui(c):
        if c.get("type") in ("tui", "edit", "remote") or not tuis:
            return False
        words = (c.get("cmd") or "").split()
        while words and ("=" in words[0] or words[0] in ("sudo", "env", "command", "exec", "time")):
            words.pop(0)
        if not words:
            return False
        prog = os.path.basename(words[0])
        tc = c.get("t")
        if not isinstance(tc, (int, float)):
            return False
        for x in tuis:
            if os.path.basename(str(x.get("prog", ""))) != prog:
                continue
            if x.get("tab") and c.get("tab") and x.get("tab") != c.get("tab"):
                continue
            t0, t1 = x.get("t"), x.get("end", x.get("t"))
            if isinstance(t0, (int, float)) and isinstance(t1, (int, float)) \
                    and t0 - 3 <= tc <= t1 + 5:
                return True
        return False
    steps = [x for x in steps if not _dup_of_tui(x)]
    # 0.9.24: an editor session with typing but no edit row means the file
    # on disk did not change: say so (he quit without saving).
    _EDITORS = {"vi", "vim", "nvim", "view", "vimdiff", "nano", "pico",
                "zero"}
    def _save_signal(prog, keys):
        """True: keys show a save. False: keys show none. None: unknown."""
        if len(keys) >= 3900:
            return None   # key log was cut, the save may be out of view
        low = keys.lower()
        if re.search(r":\s*(w|wq|x|up|update|wa|wqa|xa|saveas|sav|w!|wq!)(\s|<cr>|$)", low) \
                or "ZZ" in keys:
            return True
        if prog in ("nano", "pico", "zero"):
            if "<c-o>" in low:
                return True
            # exit prompt: the answer is typed after <C-x>; "y..." saves
            for m in re.finditer(r"<c-x>", low):
                tail = re.sub(r"<[^<>]{1,20}>", "", low[m.end():m.end() + 12].split("<cr>")[0])
                if tail.startswith("y"):
                    return True
        return False
    _edits = [x for x in steps if x.get("type") == "edit"]
    for x in steps:
        pg = os.path.basename(str(x.get("prog", "")))
        if x.get("type") != "tui" or pg not in _EDITORS:
            continue
        ks = re.sub(r"<[^<>]{1,20}>", "", x.get("keys") or "")
        if not ks.strip():
            continue
        t0, t1 = x.get("t"), x.get("end", x.get("t"))
        if not isinstance(t0, (int, float)) or not isinstance(t1, (int, float)):
            continue
        hit = False
        for e in _edits:
            te = e.get("t")
            if isinstance(te, (int, float)) and t0 - 1 <= te <= t1 + 5 and \
                    (not x.get("tab") or not e.get("tab") or x.get("tab") == e.get("tab")):
                hit = True
                break
        if hit:
            continue
        sig = _save_signal(pg, x.get("keys") or "")
        if sig is False:
            kk = x.get("keys") or ""
            if pg in ("nano", "pico", "zero"):
                # needs text typed before the first ctrl key (a real change)
                if not re.sub(r"<[^<>]{1,20}>", "", re.split(r"<c-[a-z]>", kk, 1, flags=re.I)[0]).strip():
                    continue
            elif not re.search(r":\s*(q!|qa!|cq)", kk.lower()):
                continue   # vim family: only an explicit discard proves it
            x["note"] = {"en": "Quit without saving: no save key was pressed (or the exit prompt was not answered yes), and the file on disk did not change.",
                         "ar": "خرج من غير حفظ: ما اتضغطش مفتاح حفظ (أو ما اتجاوبش بـ y على سؤال الخروج) والملف على القرص ما اتغيرش."}
        elif sig is True:
            x["note"] = {"en": "Saved, but the file's final content is the same as before, so no edit step was recorded.",
                         "ar": "اتحفظ، لكن محتوى الملف النهائي زي ما كان فمفيش خطوة تعديل اتسجلت."}
    out = []
    i = 0
    while i < len(steps):
        r = steps[i]
        if r.get("type") in ("tui", "remote"):
            out.append(r)
            i += 1
            continue
        if r.get("type") == "edit":
            added = removed = 0
            diffs = []
            exps = []
            j = i
            while j < len(steps) and steps[j].get("type") == "edit" and steps[j].get("path") == r.get("path"):
                if steps[j].get("explain"): exps.append(steps[j]["explain"])
                added += int(steps[j].get("added", 0))
                removed += int(steps[j].get("removed", 0))
                if steps[j].get("diff"):
                    diffs.append(steps[j]["diff"])
                j += 1
            r["added"], r["removed"] = added, removed
            if exps:
                pts, seenp = [], set()
                for e in exps:
                    for a, b in e.get("points", []):
                        if a not in seenp: seenp.add(a); pts.append([a, b])
                base_n = os.path.basename(r.get("path", ""))
                nf = bool(exps[0].get("new_file"))
                r["explain"] = {"new_file": nf, "points": pts[:14],
                    "en": (f"Created `{base_n}` and kept editing it: {added} line(s) added, {removed} removed in total." if nf and len(exps) > 1 else exps[0]["en"] if len(exps) == 1 else f"Edited `{base_n}` in {len(exps)} rounds: {added} line(s) added, {removed} removed in total."),
                    "ar": (f"إنشاء `{base_n}` ومواصلة تعديله: أضيف {added} سطر وحُذف {removed} إجمالا." if nf and len(exps) > 1 else exps[0]["ar"] if len(exps) == 1 else f"تعديل `{base_n}` على {len(exps)} مرات: أضيف {added} سطر وحُذف {removed} إجمالا.")}
            else:
                r.pop("explain", None)
            if diffs:
                r["diff"] = "\n".join(diffs)[:8000]
            else:
                r.pop("diff", None)
            out.append(r)
            i = j
            continue
        later = [x.get("cmd", "") for x in steps[i+1:i+4]
                 if x.get("type") not in ("edit", "tui")]
        if r["exit"] != 0 and not keep_failed:
            # 0.9.28: only a GENUINE retry hides the failed attempt - the same
            # command typed again. Matching the first word alone dropped
            # distinct commands (a failed "mkdir a" vanished because
            # "mkdir -p b" came next), so the report looked like nothing
            # ever failed.
            if _same_cmd(r.get("cmd", ""), later):
                i += 1
                continue  # retried: hide the failed attempt
        # 0.9.28: ls / pwd / clear / history are no longer dropped as
        # "navigation noise". The report has to show every command that ran:
        # a report that skips the ls that produced the result reads as if the
        # work happened by itself.
        out.append(r)
        i += 1
    _fill_hosts(out)
    return out

# 0.9.28: what counts as "the same command typed again" for the retry rule
_CMD_WRAPPERS = ("sudo", "env", "command", "exec", "time", "nohup", "doas")


def _cmd_head(cmd):
    """A command with its privilege/env wrappers removed, so a retry of
    "sudo mkdir a" after "mkdir a" still counts as the same command."""
    words = (cmd or "").split()
    while words and ("=" in words[0] or words[0] in _CMD_WRAPPERS):
        words.pop(0)
    return " ".join(words)


def _same_cmd(cmd, later):
    """True when one of the following commands is the same command again."""
    me = _cmd_head(cmd)
    if not me:
        return False
    for c in later:
        if _cmd_head(c) == me:
            return True
    return False


_SSHLIKE = ("ssh", "zssh", "mosh", "telnet", "sftp")

def _host_of(argv):
    """The user@host (or host) of an ssh-like argv; options are already gone."""
    cand = [a for a in (argv or []) if isinstance(a, str) and a]
    for a in cand:
        if "@" in a:
            return a
    for a in reversed(cand):
        if not a.isdigit() and "/" not in a:
            return a
    return ""

def _fill_hosts(steps):
    """A remote step without a host takes it from the ssh session around it."""
    ssh = [x for x in steps if x.get("type") == "tui" and x.get("prog") in _SSHLIKE]
    for x in steps:
        if x.get("type") not in ("remote",) and not (x.get("type") == "tui" and x.get("remote")):
            continue
        if x.get("host"):
            continue
        t = x.get("t")
        for sx in ssh:
            if sx.get("tab") and x.get("tab") and sx["tab"] != x["tab"]:
                continue
            if isinstance(t, (int, float)) and sx.get("t", 0) - 1 <= t <= sx.get("end", sx.get("t", 0)) + 5:
                x["host"] = _host_of(sx.get("argv"))
                break

# ---------- editable explanations (0.9.24) ----------
def step_key(r):
    return "%s:%.3f" % (r.get("type") or "cmd", float(r.get("t") or 0))

def generated_explanation(r):
    """(en, ar) the engine writes by itself for a step."""
    ty = r.get("type")
    if ty == "edit":
        ex = r.get("explain") or {}
        return ex.get("en", ""), ex.get("ar", "")
    if ty == "tui":
        if r.get("remote"):
            return ("Full-screen program `%s` ran inside the SSH session on %s." % (r.get("prog", ""), r.get("host") or "the remote host"),
                    "برنامج بملء الشاشة `%s` اشتغل جوه جلسة SSH على %s." % (r.get("prog", ""), r.get("host") or "الجهاز البعيد"))
        if r.get("note"):
            return r["note"]["en"], r["note"]["ar"]
        if r.get("prog") in _SSHLIKE:
            return ("An SSH session was open to %s." % (_host_of(r.get("argv")) or "a remote host"),
                    "كانت فيه جلسة SSH مفتوحة على %s." % (_host_of(r.get("argv")) or "جهاز بعيد"))
        return ("An editor or full-screen program session.", "جلسة محرر أو برنامج بملء الشاشة.")
    if ty == "remote":
        en, ar = describe(r.get("cmd", ""))
        h = r.get("host") or "the remote host"
        return ("%s (ran on %s, not on this machine)" % (en, h),
                "%s (اتنفذ على %s مش على الجهاز ده)" % (ar, r.get("host") or "الجهاز البعيد"))
    return describe(r.get("cmd", ""))

def load_overrides(log):
    base = os.path.basename(log).split(".")[0]
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    try:
        with open(mp, encoding="utf-8") as f:
            return (json.load(f).get("overrides") or {})
    except Exception:
        return {}

def _write_overrides(log, ov):
    base = os.path.basename(log).split(".")[0]
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    try:
        with open(mp, encoding="utf-8") as f:
            meta = json.load(f)
    except Exception:
        meta = {}
    if ov:
        meta["overrides"] = ov
    else:
        meta.pop("overrides", None)
    tmp = mp + ".tmp"
    with _private_open(tmp, "w") as f:
        json.dump(meta, f, ensure_ascii=False)
    os.replace(tmp, mp)

def set_override(log, key, en, ar):
    """Persist the user's own explanation for one step (masked before disk)."""
    ov = load_overrides(log)
    en, ar = mask((en or "").strip()), mask((ar or "").strip())
    if not en and not ar:
        ov.pop(key, None)
    else:
        ov[key] = {"en": en, "ar": ar}
    _write_overrides(log, ov)

def save_explanation(log, key, en, ar):
    """0.9.302: Save stores an override only when the text really differs.

    Pressing Save without touching the box used to store an override identical
    to the generated explanation, so the step carried [edited] and "edited by
    you" for something nobody edited, and the only way back was Reset. The box
    is compared with generated_explanation() first; when they match nothing is
    written, and an override left from an earlier edit is dropped, so a user who
    types the generated text back gets rid of it by saving.
    Returns True when an override was written."""
    row = None
    for r in clean_steps(load(log)):
        if step_key(r) == key:
            row = r
            break
    if row is not None:
        g = generated_explanation(row)
        same = ((en or "").strip() == (g[0] or "").strip() and
                (ar or "").strip() == (g[1] or "").strip())
        if same:
            if key in load_overrides(log):
                clear_override(log, key)
            return False
    set_override(log, key, en, ar)
    return True

def clear_override(log, key):
    ov = load_overrides(log)
    ov.pop(key, None)
    _write_overrides(log, ov)

def annotated_steps(log, keep_failed=False):
    """Cleaned steps, each with key, gen (en, ar) and edited flag; this is
    what the runbook page edits and what every export prints."""
    ov = load_overrides(log)
    steps = clean_steps(load(log), keep_failed)
    for r in steps:
        k = step_key(r)
        r["key"] = k
        g = generated_explanation(r)
        r["gen"] = {"en": g[0], "ar": g[1]}
        o = ov.get(k)
        if o and (o.get("en") or o.get("ar")):
            r["shown"] = {"en": o.get("en") or g[0], "ar": o.get("ar") or g[1]}
            r["edited"] = True
        else:
            r["shown"] = dict(r["gen"])
            r["edited"] = False
    return steps

def replay_events(log, keep_failed=True):
    """Timed replay script of a recorded session: one event per step with the
    ORIGINAL time offset (seconds from the first step). The recorder keeps
    steps (command, output where it was seen, edits, full-screen sessions),
    not a raw keystroke stream, so this replays step by step with the real
    gaps, not every key press."""
    steps = annotated_steps(log, keep_failed)
    ts = [r.get("t") for r in steps if isinstance(r.get("t"), (int, float))]
    t0 = min(ts) if ts else 0.0
    out, last = [], 0.0
    for r in steps:
        t = r.get("t") if isinstance(r.get("t"), (int, float)) else None
        at = max(last, (t - t0)) if t is not None else last
        last = at
        ty = r.get("type")
        if ty == "tui":
            prog = (r.get("prog", "") + " " + " ".join(r.get("argv", []))).strip()
            head = "[%s%s: %s, %s]" % ("remote " if r.get("remote") else "",
                                      "session", prog, fmt_dur(r.get("dur", 0)))
            body = ("keys: " + r["keys"]) if r.get("keys") else ""
            text = head + ("\n" + body if body else "")
            kind = "tui"
        elif ty == "edit":
            text = "[edited %s  +%s/-%s]" % (r.get("path", ""), r.get("added", 0), r.get("removed", 0))
            if r.get("diff"):
                text += "\n" + r["diff"].rstrip()
            kind = "edit"
        elif ty == "remote":
            text = "[%s]$ %s" % (r.get("host") or "remote", r.get("cmd", ""))
            if r.get("output"):
                text += "\n" + r["output"].rstrip()
            kind = "remote"
        else:
            text = "$ " + r.get("cmd", "")
            if r.get("output"):
                text += "\n" + str(r["output"]).rstrip()
            if r.get("exit") not in (0, None, "0"):
                text += "\n[exit %s]" % r.get("exit")
            kind = "cmd"
        out.append({"at": round(at, 3), "kind": kind, "text": text,
                    "note": (r.get("shown") or {}).get("en", "")})
    return out


def replay_delays(events, speed=1.0, cap=2.0):
    """Seconds to wait BEFORE showing each event: the recorded gap divided by
    the speed, each gap capped (idle time is skipped). speed<=0 = instant."""
    delays, prev = [], 0.0
    for ev in events:
        gap = max(0.0, ev["at"] - prev)
        prev = ev["at"]
        if speed <= 0:
            delays.append(0.0)
        else:
            delays.append(min(gap, cap) / speed if cap else gap / speed)
    return delays


def _lbl(r):
    return (L("Explanation (edited by you)", "الشرح (معدّل)")
            if r.get("edited") else
            L("Explanation (generated)", "الشرح (مولّد)"))

def build(log, title=None, keep_failed=False, out_dir=None):
    out_dir = out_dir or OUT
    _private_dir(DATA); _private_dir(out_dir)
    base = os.path.basename(log).split(".")[0]
    meta = {}
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    if os.path.exists(mp): meta = json.load(open(mp))
    title = mask(title or meta.get("title") or base)
    steps = annotated_steps(log, keep_failed)
    date = datetime.datetime.fromtimestamp((steps[0].get("t") or time.time()) if steps else time.time()).strftime("%Y-%m-%d %H:%M")
    md = [f"# {title}", "", f"{date}  |  Zeyad Runbook v{VERSION}", ""]
    hs = [f"<h1>{html.escape(title)}</h1><p class=meta>{date} &middot; Zeyad Runbook v{VERSION}</p>"]
    prev_cwd = None
    n = 0
    for r in steps:
        n += 1
        if r.get("type") == "tui":
            files = " ".join(r.get("argv", [])) or "(no file)"
            kind = "SSH session" if r["prog"] in ("ssh", "zssh", "mosh",
                                                  "telnet", "sftp") \
                else "Editor session"
            kind_ar = "جلسة SSH" if kind == "SSH session" else "جلسة محرر"
            en = "%s `%s%s`" % (kind, r["prog"],
                                " " + files if r.get("argv") else "")
            ar = "%s `%s%s`" % (kind_ar, r["prog"],
                                " " + files if r.get("argv") else "")
            md += [f"## {n}. {L(en, ar)}", ""]
            md += [f"{L('Duration', 'المدة')}: `{fmt_dur(r.get('dur', 0))}`" +
                   (f"  |  {L('Tab', 'التبويب')}: `{r['tab']}`" if r.get("tab") else ""),
                   ""]
            if r["prog"] in _SSHLIKE and _host_of(r.get("argv")):
                md += [f"{L('Host', 'المضيف')}: `{_host_of(r.get('argv'))}`", ""]
            if r.get("remote") and r.get("host"):
                md += [f"{L('REMOTE on host', 'على جهاز بعيد')}: `{r['host']}`", ""]
            md += [f"**{_lbl(r)}:** {L(r['shown']['en'], r['shown']['ar'])}", ""]
            if r.get("keys"):
                md += [L("Keys", "المفاتيح") + ":", "", "```text",
                       r["keys"], "```", ""]
            if r.get("screen"):
                md += [L("Last screen", "آخر شاشة") + ":", "", "```text",
                       r["screen"], "```", ""]
            h = (f"<section><h2>{n}. {_ic(L(en, ar))}</h2>"
                 f"<p class=cwd>{L('Duration', 'المدة')}: "
                 f"<code>{fmt_dur(r.get('dur', 0))}</code></p>")
            if r["prog"] in _SSHLIKE and _host_of(r.get("argv")):
                h += "<p class=cwd>%s: <code>%s</code></p>" % (L("Host", "المضيف"), html.escape(_host_of(r.get("argv"))))
            if r.get("remote") and r.get("host"):
                h += "<p class=warn>%s: <code>%s</code></p>" % (L("REMOTE on host", "على جهاز بعيد"), html.escape(r["host"]))
            h += ("<p class=%s><b>%s:</b> %s</p>"
                  % ("warn" if r.get("note") else "why", _lbl(r), _ic(L(r["shown"]["en"], r["shown"]["ar"]))))
            if r.get("keys"):
                h += ("<p>%s: <code dir=ltr>%s</code></p>"
                      % (L("Keys", "المفاتيح"), html.escape(r["keys"][:2000])))
            if r.get("screen"):
                h += ("<pre dir=ltr><code>%s</code></pre>"
                      % html.escape(r["screen"]))
            hs.append(h + "</section>")
            continue
        if r.get("type") == "edit":
            ex = r.get("explain") or {}
            kind_en = "Create file" if ex.get("new_file") else "Edit file"
            kind_ar = "إنشاء ملف" if ex.get("new_file") else "تعديل ملف"
            en = f"{kind_en} `{r['path']}`"
            ar = f"{kind_ar} `{r['path']}`"
            stats = f"+{r.get('added', 0)} / -{r.get('removed', 0)}"
            md += [f"## {n}. {en} / {ar}", ""]
            ex = dict(ex, en=r["shown"]["en"], ar=r["shown"]["ar"]) if ex else ex
            if ex:
                md += [f"**{_lbl(r)}:** {ex['en']} / {ex['ar']}", ""]
                for pe, pa in ex.get("points", []):
                    md.append(f"- {L(pe, pa)}")
                if ex.get("points"): md.append("")
            md += [f"{L('Lines', 'أسطر')}: `{stats}`", ""]
            if r.get("diff"):
                md += ["```diff", r["diff"], "```", ""]
            h = (f"<section><h2>{n}. {html.escape(L(kind_en, kind_ar))} <code>{html.escape(r['path'])}</code></h2>")
            if ex:
                h += f"<p class=why><b>{_lbl(r)}:</b> {_ic(L(ex['en'], ex['ar']))}</p>"
                if ex.get("points"):
                    h += "<ul>" + "".join(f"<li><bdi>{_ic(L(pe, pa))}</bdi></li>" for pe, pa in ex["points"]) + "</ul>"
            h += f"<p class=cwd>{L('Lines', 'أسطر')}: <code>{html.escape(stats)}</code></p>"
            if r.get("diff"):
                h += f"<pre dir=ltr><code>{html.escape(r['diff'])}</code></pre>"
            hs.append(h + "</section>")
            continue
        en, ar = describe(r["cmd"])
        ws = warnings(r["cmd"])
        det = None
        if r.get("type") == "remote":
            hz = r.get("host") or "(unknown host)"
            md += [f"## {n}. REMOTE command on `{hz}` / \u0623\u0645\u0631 \u0639\u0644\u0649 \u062c\u0647\u0627\u0632 \u0628\u0639\u064a\u062f `{hz}`", "",
                   f"Host / \u0627\u0644\u0645\u0636\u064a\u0641: `{hz}`  |  Exit code / \u0643\u0648\u062f \u0627\u0644\u062e\u0631\u0648\u062c: `unknown / \u063a\u064a\u0631 \u0645\u0639\u0631\u0648\u0641`", ""]
            md += ["```bash", r["cmd"], "```", ""]
            md += [f"**{_lbl(r)}:** {r['shown']['en']} / {r['shown']['ar']}", ""]
            if r.get("output"):
                md += ["Output / \u0627\u0644\u0646\u0627\u062a\u062c:", "", "```text", r["output"], "```", ""]
            for we, wa in ws:
                md += [f"> WARNING / \u062a\u062d\u0630\u064a\u0631: {we} / {wa}", ""]
            h = (f"<section><h2>{n}. REMOTE command on <code>{html.escape(hz)}</code><br>"
                 f"<span dir=rtl class=ar>\u0623\u0645\u0631 \u0639\u0644\u0649 \u062c\u0647\u0627\u0632 \u0628\u0639\u064a\u062f <code>{html.escape(hz)}</code></span></h2>"
                 f"<p class=cwd>Host / <span dir=rtl>\u0627\u0644\u0645\u0636\u064a\u0641:</span> <code>{html.escape(hz)}</code> &middot; Exit code / <span dir=rtl>\u0643\u0648\u062f \u0627\u0644\u062e\u0631\u0648\u062c:</span> <code>unknown</code> / <span dir=rtl>\u063a\u064a\u0631 \u0645\u0639\u0631\u0648\u0641</span></p>"
                 f"<pre dir=ltr><code>{html.escape(r['cmd'])}</code></pre>"
                 f"<p class=why><b>{_lbl(r)}:</b> {_ic(r['shown']['en'])}<br><span dir=rtl class=ar>{_ic(r['shown']['ar'])}</span></p>")
            if r.get("output"):
                h += f"<p class=cwd>Output / <span dir=rtl>\u0627\u0644\u0646\u0627\u062a\u062c:</span></p><pre dir=ltr><code>{html.escape(r['output'])}</code></pre>"
            for we, wa in ws:
                h += f"<p class=warn>{L('WARNING', 'تحذير')}: <bdi>{_ic(L(we, wa))}</bdi></p>"
            hs.append(h + "</section>")
            continue
        md += [f"## {n}. {L(en, ar)}", ""]
        if r["cwd"] != prev_cwd:
            md += [f"{L('Directory', 'المجلد')}: `{r['cwd']}`", ""]
        if r.get("tab"):
            md += [f"{L('Tab', 'التبويب')}: `{r['tab']}`", ""]
        md += ["```bash", r["cmd"], "```", ""]
        det = command_details(r["cmd"])
        md += [f"**{_lbl(r)}:** {L(r['shown']['en'], r['shown']['ar'])}", ""]
        for de, da in det:
            md.append(f"- {L(de, da)}")
        if det: md.append("")
        if r["exit"] != 0:
            md += [f"> {L('Failed with exit code', 'فشل بكود')} {r['exit']}", ""]
        for we, wa in ws:
            md += [f"> {L('WARNING', 'تحذير')}: {L(we, wa)}", ""]
        h = f"<section><h2>{n}. {_ic(L(en, ar))}</h2>"
        if r["cwd"] != prev_cwd:
            h += f"<p class=cwd>{L('Directory', 'المجلد')}: <code>{html.escape(r['cwd'])}</code></p>"
        h += f"<pre dir=ltr><code>{html.escape(r['cmd'])}</code></pre>"
        h += f"<p class=why><b>{_lbl(r)}:</b> {_ic(L(r['shown']['en'], r['shown']['ar']))}</p>"
        if det:
            h += "<ul>" + "".join(f"<li><bdi>{_ic(L(de, da))}</bdi></li>" for de, da in det) + "</ul>"
        if r["exit"] != 0:
            h += f"<p class=bad>{L('Failed, exit code', 'فشل بكود')} {r['exit']}</p>"
        for we, wa in ws:
            h += f"<p class=warn>{L('WARNING', 'تحذير')}: <bdi>{_ic(L(we, wa))}</bdi></p>"
        hs.append(h + "</section>")
        prev_cwd = r["cwd"]
    if n == 0:
        md.append(L("No steps.", "لا توجد خطوات."))
    # one-file script
    sh = ["#!/usr/bin/env bash", f"# {title} - generated by Zeyad Runbook", f"# {BANNER}", "# Secrets were masked as **** at capture. Replace them before running.", "set -e", ""]
    sn = 0
    for r in steps:
        sn += 1
        if r.get("type") == "tui":
            files = " ".join(r.get("argv", []))
            sh.append("# step %d: editor session %s %s (%s) - not a "
                      + L("reproducible command", "جلسة محرر")
                      % (sn, r["prog"], files, fmt_dur(r.get("dur", 0))))
            if r.get("note"):
                sh.append("#   " + r["note"]["en"])
            continue
        if r.get("type") == "edit":
            sh.append(f"# step {sn}: edit {r['path']} (+{r.get('added', 0)} / -{r.get('removed', 0)}) - "
                       + L("apply by hand", "خطوة تعديل ملف"))
            ex = r.get("explain") or {}
            if ex:
                sh.append(f"#   {ex['en']}")
                sh.append(f"#   {ex['ar']}")
                for pe, pa in ex.get("points", []): sh.append(f"#   - {pe} / {pa}")
            sh.append("")
            continue
        if r.get("type") == "remote":
            sh.append("# step %d: REMOTE on %s (exit unknown) - run it on that host, not here / \u0639\u0644\u0649 \u062c\u0647\u0627\u0632 \u0628\u0639\u064a\u062f" % (sn, r.get("host") or "?"))
            sh.append("#   " + r["cmd"].replace("\n", " "))
            sh.append("")
            continue
        if r["exit"] == 0:
            sh.append(f"cd {shlex.quote(r['cwd'])} 2>/dev/null || true")
            sh.append(f"# step {sn}: {describe(r['cmd'])[0]} / {describe(r['cmd'])[1]}")
            sh.append(r["cmd"]); sh.append("")
    md += ["---", BANNER]
    css = ("body{font-family:system-ui,'Noto Naskh Arabic',sans-serif;max-width:860px;margin:2em auto;padding:0 1em;background:#0f1419;color:#e6e6e6}"
           "h1{color:#4fc3f7}h2{font-size:1.05em;color:#fff}.ar{color:#9ccc65}.meta,.cwd{color:#90a4ae;font-size:.9em}"
           "section{background:#18202a;border-radius:10px;padding:.8em 1.2em;margin:1em 0}pre{background:#0b0f14;padding:.8em;border-radius:6px;overflow:auto;color:#ffd54f}"
           ".why{color:#cfd8dc}.warn{color:#ff8a65}.bad{color:#ef5350}footer{text-align:center;color:#90a4ae;margin:2em 0}"
           "code.ic{background:#0b0f14;color:#ffd54f;padding:0 .35em;border-radius:4px;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.92em}")
    doc = (f"<!doctype html><html lang={lang()} dir={RTL()}><meta charset=utf-8><title>{html.escape(title)}</title><style>{css}</style><body>"
           + "".join(hs) + f"<footer>{BANNER}</footer></body></html>")
    pmd = os.path.join(out_dir, base + ".md"); phtml = os.path.join(out_dir, base + ".html"); psh = os.path.join(out_dir, base + ".sh")
    # final pass on md and sh (defense in depth)
    # (html is built only from already-masked fields; re-masking markup would corrupt it)
    for pth, txt in ((pmd, mask("\n".join(md) + "\n")), (phtml, doc), (psh, mask("\n".join(sh) + "\n"))):
        with _private_open(pth, "w") as o: o.write(txt)
    os.chmod(psh, 0o700)
    # portable bundle: .zrunbook is first-class IDE code - reopen it to rebuild/preview
    pzrb = os.path.join(out_dir, base + ".zrunbook")
    bundle = {"format": "zrunbook", "version": FORMAT_VERSION, "title": title, "brand": BANNER,
              "built": time.time(), "events": load(log)}
    with _private_open(pzrb, "w") as o:
        o.write(json.dumps(bundle, ensure_ascii=False, indent=1) + "\n")
    return pmd, phtml, psh, pzrb

def build_pdf(log, title=None, keep_failed=False, out_dir=None):
    """PDF of the runbook next to the md/html/sh (needs Pango/cairo)."""
    import zpdf
    zpdf.set_lang(lang())
    out_dir = out_dir or OUT
    _private_dir(DATA); _private_dir(out_dir)
    base = os.path.basename(log).split(".")[0]
    meta = {}
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    if os.path.exists(mp):
        try: meta = json.load(open(mp))
        except ValueError: pass
    title = mask(title or meta.get("title") or base)
    steps = annotated_steps(log, keep_failed)
    date = datetime.datetime.fromtimestamp((steps[0].get("t") or time.time()) if steps else time.time()).strftime("%Y-%m-%d %H:%M")
    return zpdf.write_pdf(os.path.join(out_dir, base + ".pdf"), title, date, steps, BANNER, VERSION,
                          lambda r: _lbl(r))

def load_bundle(path):
    """Read a portable .zrunbook bundle -> (title, events)."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d.get("title") or os.path.basename(path), d.get("events") or []

def build_bundle(path, out_dir=None):
    """Rebuild a runbook from a .zrunbook bundle; returns the build paths."""
    title, events = load_bundle(path)
    base = os.path.basename(path).rsplit(".", 1)[0]
    _private_dir(DATA); _private_dir(SESSIONS)
    tmp = os.path.join(SESSIONS, base + ".jsonl")
    with _private_open(tmp, "w") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return build(tmp, title=title, out_dir=out_dir)

def list_sessions():
    if not os.path.isdir(SESSIONS): return []
    return sorted([f[:-6] for f in os.listdir(SESSIONS) if f.endswith(".jsonl")], reverse=True)

def usage():
    print(f"""Zeyad Runbook {VERSION}  |  {BANNER}
  zeyad-runbook gui              open the app / فتح البرنامج
  zeyad-runbook record [title]   record a terminal session / تسجيل جلسة
  zeyad-runbook build [id] [--keep-failed] [--title T]   rebuild a runbook (default: latest)
  zeyad-runbook list             list sessions / عرض الجلسات
Output: {OUT}  (.md .html .sh)""")

def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        return usage()
    c = argv[0]
    if c == "_log":
        data = sys.stdin.read()
        return log_command(argv[1], argv[2], argv[3], data,
                           tab=argv[4] if len(argv) > 4 and argv[4] else None)
    scrub_all()
    if c == "record": record(" ".join(argv[1:]) or None)
    elif c == "list":
        for s in list_sessions(): print(s)
    elif c == "build":
        keep = "--keep-failed" in argv
        title = argv[argv.index("--title")+1] if "--title" in argv else None
        ids = [a for a in argv[1:] if not a.startswith("--") and a != title]
        sid = ids[0] if ids else (list_sessions() or [None])[0]
        if not sid: sys.exit(L("No sessions", "لا توجد جلسات"))
        for p in build(os.path.join(SESSIONS, sid + ".jsonl"), title, keep): print(p)
    elif c == "scrub": print("scrubbed")
    elif c == "gui":
        import gui; gui.run(sys.modules[__name__])
    else: usage()

if __name__ == "__main__":
    main(sys.argv[1:])
