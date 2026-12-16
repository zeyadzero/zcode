#!/usr/bin/env python3
"""Z Code vendored Zeyad Runbook engine (1.0.1) - original: Zeyad Runbook - records terminal commands and builds a bilingual (AR/EN) runbook.
Develop By Zeyad Hossam"""
import os, sys, json, time, shlex, subprocess, tempfile, html, datetime, re, shutil

VERSION = "1.0.1"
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
 "ssh": ("Connect to a remote server", "الاتصال بخادم بعيد"),
 "scp": ("Copy files over SSH", "نسخ ملفات عبر SSH"),
 "rsync": ("Sync files", "مزامنة ملفات"),
 "curl": ("Send an HTTP request", "إرسال طلب HTTP"),
 "wget": ("Download a file", "تحميل ملف"),
 "ping": ("Test network reachability", "اختبار الاتصال بالشبكة"),
 "ps": ("List running processes", "عرض العمليات قيد التشغيل"),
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
 "source": ("Load a script into the shell", "تحميل سكربت في shell"),
 "sudo": ("Run a command as administrator", "تنفيذ أمر بصلاحيات الأدمن"),
}
SUBDESC = {
 ("git","clone"): ("Clone a repository","نسخ مستودع Git"),
 ("git","commit"): ("Commit changes","حفظ التغييرات في commit"),
 ("git","push"): ("Push commits to the remote","رفع commits إلى المستودع البعيد"),
 ("git","pull"): ("Pull latest changes","جلب آخر التحديثات"),
 ("git","checkout"): ("Switch or create a branch","التبديل بين الفروع أو إنشاء فرع"),
 ("git","status"): ("Show the working tree state","عرض حالة الملفات"),
 ("git","add"): ("Stage changes","تجهيز التغييرات للـ commit"),
 ("docker","build"): ("Build a Docker image","بناء Docker image"),
 ("docker","run"): ("Start a container","تشغيل container"),
 ("docker","ps"): ("List containers","عرض containers"),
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
 (re.compile(r"\bmkfs\b|\bdd\s+.*of=/dev/"), "Can erase a disk. Confirm the device name.", "قد يمحو بيانات قرص كامل. تحقّق من اسم الجهاز."),
 (re.compile(r"chmod\s+(-R\s+)?777"), "Opens permissions to everyone.", "يفتح الصلاحيات للجميع."),
 (re.compile(r"curl[^|]*\|\s*(sudo\s+)?(ba)?sh"), "Runs a downloaded script directly.", "يشغّل سكربتًا محمّلًا مباشرة."),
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


def _rich(text):
    """HTML for a step title / explanation line (3.67.1): `code` spans become
    <code dir=ltr><bdi>..</bdi></code> (no literal backticks) and the whole
    line is bidi-isolated so mixed Arabic/English text keeps its order."""
    t = html.escape(str(text), quote=False)
    t = re.sub(r"`([^`]+)`", lambda m: "<code dir=ltr><bdi>%s</bdi></code>" % m.group(1), t)
    return "<bdi>%s</bdi>" % t


def mask(text):
    if not isinstance(text, str): return text
    for rx, rep in SECRET_RULES:
        text = rx.sub(rep, text)
    return text

def _private_open(path, mode="a"):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "a" else os.O_TRUNC), 0o600)
    return os.fdopen(fd, mode, encoding="utf-8")

def _private_dir(path):
    os.makedirs(path, exist_ok=True)
    try: os.chmod(path, 0o700)
    except OSError: pass

def log_command(log, ec, cwd, cmd):
    """Mask BEFORE anything touches disk."""
    with _private_open(log, "a") as f:
        f.write(json.dumps({"t": time.time(), "exit": int(ec), "cwd": mask(cwd), "cmd": mask(cmd)}, ensure_ascii=False) + "\n")

def log_remote(log, cmd, keys=None, host=None, out=None):
    """A command captured inside an ssh/zssh pane (keystroke-level, no remote
    install). exit code is unknown across the channel: recorded as None.
    keys carries a full-screen episode's raw keystrokes (unicode-escaped)."""
    row = {"t": time.time(), "exit": None, "cwd": "(ssh)", "cmd": mask(cmd), "remote": True}
    if host:
        row["host"] = mask(host)
    if out:
        row["out"] = mask(out)
    if keys is not None:
        row["keys"] = keys[:8000]
    with _private_open(log, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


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
 "curl": {"-s": ("silent", "بدون تقدم"), "-o": ("save to a file", "حفظ في ملف"), "-X": ("HTTP method", "نوع الطلب"), "-H": ("add a header", "إضافة header"), "-d": ("send a request body", "إرسال بيانات"), "-L": ("follow redirects", "تتبع التحويلات"), "-I": ("headers only", "headers فقط")},
 "docker": {"-d": ("run in the background", "يشتغل في الخلفية"), "-p": ("publish a port", "فتح منفذ"), "-v": ("mount a volume", "ربط مجلد"), "--rm": ("remove the container when it exits", "يُحذف container بعد انتهائه"), "-it": ("interactive terminal", "طرفية تفاعلية"), "--name": ("container name", "اسم container"), "-t": ("tag / name the image", "اسم image"), "-f": ("use a specific file", "ملف محدد")},
 "git": {"-m": ("commit message", "رسالة commit"), "-a": ("include all tracked changes", "كل التغييرات المتتبعة"), "-b": ("create a new branch", "إنشاء فرع جديد"), "--force": ("overwrite remote history", "يكتب فوق تاريخ الريبو البعيد")},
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
                        "يمرّر ناتج `%s` إلى `%s`." % (segs[0], "` ثم `".join(segs[1:]))))
    m = re.search(r"(?<![>0-9&])(>>|>)\s*([^\s|;&]+)", cmd)
    if m:
        ap = m.group(1) == ">>"
        out.append((f"{'Appends' if ap else 'Writes (overwrites)'} the output to `{m.group(2)}`.",
                    f"{'يضيف' if ap else 'يكتب (ويستبدل)'} الناتج في `{m.group(2)}`."))
    if "&&" in cmd:
        out.append(("`&&`: the next command runs only if this one succeeds.", "`&&`: الأمر التالي يعمل فقط إذا نجح هذا."))
    if "2>&1" in cmd:
        out.append(("`2>&1`: errors are merged into the normal output.", "`2>&1`: تُدمج الأخطاء مع الناتج العادي."))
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
  { [ -z "$ZR_LOG" ] || [ ! -f "$ZR_LOG.active" ]; } && return $ec
  local line; line=$(HISTTIMEFORMAT= history 1)
  local num=${line%%[![:space:]]*}; line=${line#"$num"}
  local id=${line%%[[:space:]]*}
  local cmd=${line#*[[:space:]]}
  cmd="${cmd#"${cmd%%[![:space:]]*}"}"
  if [ "$id" != "$__zr_last" ] && [ -n "$cmd" ]; then
    __zr_last="$id"
    case "$cmd" in exit|logout|zr-*|"export ZR_LOG="*) return $ec;; esac
    printf '%s' "$cmd" | python3 "$ZR_PY" _log "$ZR_LOG" "$ec" "$PWD"
  fi
  return $ec
}
# keep raw commands out of ~/.bash_history for this recorded shell
PROMPT_COMMAND="__zr_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}"
# the marker redraws per prompt and disappears by itself when recording stops
PS1='$([ -n "$ZR_LOG" ] && [ -f "$ZR_LOG.active" ] && printf "(REC) ")'"$PS1"
'''

def record(title=None):
    _private_dir(DATA); _private_dir(SESSIONS)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 2
    while os.path.exists(os.path.join(SESSIONS, stamp + ".jsonl")):   # 3.90.1: never reuse a stamp
        stamp = "%s-%d" % (datetime.datetime.now().strftime("%Y%m%d-%H%M%S"), n)
        n += 1
    log = os.path.join(SESSIONS, stamp + ".jsonl")
    meta = os.path.join(SESSIONS, stamp + ".meta.json")
    open(log, "a").close()
    json.dump({"title": mask(title or f"Session {stamp}"), "started": time.time()}, _private_open(meta, "w"), ensure_ascii=False)
    rc = tempfile.NamedTemporaryFile("w", suffix=".rc", delete=False)
    rc.write(HOOK); rc.close()
    print(f"[Runbook] Recording started / بدأ التسجيل. Type `exit` to stop / اكتب exit للإيقاف.")
    env = dict(os.environ, ZR_LOG=log, ZR_PY=os.path.abspath(__file__))
    open(log + ".active", "w").close()   # hook gate: recording is on
    # no-timeout: this is the user's own interactive shell for the recording. It
    # ends when they type exit; a ceiling here would kill their session.
    subprocess.call(["bash", "--rcfile", rc.name, "-i"], env=env)
    os.unlink(rc.name)
    try:
        os.unlink(log + ".active")      # hook gate off: hooked shells stop logging at once
    except OSError:
        pass
    _m = json.load(open(meta)); json.dump({**_m, "ended": time.time()}, _private_open(meta, "w"), ensure_ascii=False)
    if os.path.exists(log) and os.path.getsize(log):
        p = build(log)
        print(f"[Runbook] Runbook saved / تم حفظ runbook:\n  {p[0]}\n  {p[1]}")
    else:
        print("[Runbook] No commands were recorded / لم يتم تسجيل أي أمر.")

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

def append_edit(log, path, diff, added, removed, explain=None, t=None):
    """Append an editor-change event to an active session log (the recorder captures edits too)."""
    row = {"type": "edit", "path": mask(path), "t": t or time.time(),
           "added": int(added), "removed": int(removed)}
    if diff:
        row["diff"] = mask(diff)[:8000]
    if explain:
        row["explain"] = {"new_file": bool(explain.get("new_file")), "en": mask(explain["en"]), "ar": mask(explain["ar"]),
                          "points": [[mask(a), mask(b)] for a, b in explain.get("points", [])]}
    with _private_open(log, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def _ec(r):
    """Exit code of a row as int, or None when the row has none (remote rows, full-screen sessions,
    future row types). None is never a failure."""
    try:
        v = r.get("exit")
        return None if v is None else int(v)
    except (TypeError, ValueError):
        return None

def _failed(r):
    ec = _ec(r)
    return ec is not None and ec != 0

def fmt_dur(secs):
    try:
        secs = int(secs)
    except (TypeError, ValueError):
        secs = 0
    return "%ds" % secs if secs < 60 else "%dm %ds" % (secs // 60, secs % 60)

def _tui_title(r):
    prog = r.get("prog") or "program"
    av = [str(a) for a in (r.get("argv") or [])]
    if av and os.path.basename(av[0]) == os.path.basename(prog):
        av = av[1:]                      # the engine stores argv with the program name first
    argv = " ".join(av)
    return (prog + (" " + argv if argv else "")).strip()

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
        elif r.get("type") == "tui":
            # full-screen program (nano, vi, top...) recorded by zterminal's engine: no cmd, no exit
            r["prog"] = mask(str(r.get("prog", ""))); r["cwd"] = mask(r.get("cwd", ""))
            r["argv"] = [mask(str(a)) for a in (r.get("argv") or [])][:8]
            r["cmd"] = _tui_title(r)
            if r.get("screen"): r["screen"] = mask(r["screen"])
            r.pop("keys", None)      # raw keystrokes stay in the .zrunbook events only, never in the readable outputs
        else:
            r["cmd"] = mask(r.get("cmd", "")); r["cwd"] = mask(r.get("cwd", ""))
        steps.append(r)
    # a full-screen program is logged twice: as a tui row by the program and as a plain command row by
    # the shell. Keep the tui step (and its edit rows), drop the shell's duplicate of the same launch.
    drop = set()
    for ti, tr in enumerate(steps):
        if tr.get("type") != "tui":
            continue
        prog = os.path.basename(str(tr.get("prog", "")))
        t0 = float(tr.get("t", 0) or 0); t1 = float(tr.get("end", t0) or t0)
        for k in range(len(steps)):
            c = steps[k]
            if c.get("type") in ("edit", "tui") or k in drop:
                continue
            w = c.get("cmd", "").split()
            ct = float(c.get("t", 0) or 0)
            if w and os.path.basename(w[0]) == prog and t0 - 2 <= ct <= t1 + 8 and (c.get("cwd") == tr.get("cwd") or not c.get("cwd")):
                drop.add(k); break
    steps = [x for k, x in enumerate(steps) if k not in drop]
    out = []
    i = 0
    while i < len(steps):
        r = steps[i]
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
        if r.get("type") == "tui":
            out.append(r)
            i += 1
            continue
        later = [x.get("cmd", "") for x in steps[i+1:i+4] if x.get("type") not in ("edit", "tui")]
        if _failed(r) and not keep_failed:
            first = r.get("cmd", "").split()[0] if r.get("cmd", "").split() else ""
            if any(c.split()[:1] == [first] for c in later):
                i += 1
                continue  # retried: hide the failed attempt
        if r.get("cmd", "").split()[:1] in (["ls"], ["pwd"], ["clear"], ["history"]) and not keep_failed and not r.get("remote"):
            i += 1
            continue  # navigation noise
        out.append(r)
        i += 1
    return out

def _iso(t):
    """One half of a bilingual heading as its own direction island.

    Row 392: on the printed page a step heading is "2. Edit file `path` / تعديل ملف `path`".
    Without islands the bidi put the step number after the English words and split the path
    at its first slash. The number stays outside, each half is isolated as a whole, and the
    line stays one line - splitting the heading in two would double the page.
    """
    return "\u2066" + t + "\u2069"


def build(log, title=None, keep_failed=False, out_dir=None):
    out_dir = out_dir or OUT
    _private_dir(DATA); _private_dir(out_dir)
    base = os.path.basename(log).split(".")[0]
    meta = {}
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    if os.path.exists(mp): meta = json.load(open(mp))
    title = mask(title or meta.get("title") or base)
    steps = clean_steps(load(log), keep_failed)
    date = datetime.datetime.fromtimestamp(steps[0].get("t", time.time()) if steps else time.time()).strftime("%Y-%m-%d %H:%M")
    md = [f"# {title}", "", f"{date}  |  Runbook v{VERSION}", ""]
    hs = [f"<h1>{_rich(title)}</h1><p class=meta>{date} &middot; Runbook v{VERSION}</p>"]
    prev_cwd = None
    prev_host = None
    prev_host_h = None
    n = 0
    for r in steps:
        n += 1
        if r.get("type") == "edit":
            ex = r.get("explain") or {}
            kind_en = "Create file" if ex.get("new_file") else "Edit file"
            kind_ar = "إنشاء ملف" if ex.get("new_file") else "تعديل ملف"
            en = f"{kind_en} `{r['path']}`"
            ar = f"{kind_ar} `{r['path']}`"
            stats = f"+{r.get('added', 0)} / -{r.get('removed', 0)}"
            md += [f"## {n}. {_iso(en)} / {_iso(ar)}", ""]
            if ex:
                md += [f"**Explanation / الشرح:** {ex['en']} / {ex['ar']}", ""]
                for pe, pa in ex.get("points", []):
                    md.append(f"- {pe} / {pa}")
                if ex.get("points"): md.append("")
            md += [f"Lines / أسطر: `{stats}`", ""]
            if r.get("diff"):
                md += ["```diff", r["diff"], "```", ""]
            h = (f"<section><h2>{n}. {_rich(kind_en)} <code>{html.escape(r['path'])}</code><br>"
                 f"<span dir=rtl class=ar>{_rich(kind_ar)} <code>{html.escape(r['path'])}</code></span></h2>")
            if ex:
                h += f"<p class=why><b>Explanation / <span dir=rtl>الشرح:</span></b> {_rich(ex['en'])}<br><span dir=rtl class=ar>{_rich(ex['ar'])}</span></p>"
                if ex.get("points"):
                    h += "<ul>" + "".join(f"<li>{_rich(pe)} / <span dir=rtl>{_rich(pa)}</span></li>" for pe, pa in ex["points"]) + "</ul>"
            h += f"<p class=cwd>Lines / <span dir=rtl>أسطر:</span> <code>{html.escape(stats)}</code></p>"
            if r.get("diff"):
                h += f"<pre dir=ltr><code>{html.escape(r['diff'])}</code></pre>"
            hs.append(h + "</section>")
            continue
        if r.get("type") == "tui":
            title_t = _tui_title(r)
            dur = fmt_dur(r.get("dur") or 0)
            en = f"Full-screen program `{title_t}` ({dur})"
            ar = f"برنامج ملء الشاشة `{title_t}` ({dur})"
            md += [f"## {n}. {_iso(en)} / {_iso(ar)}", ""]
            if r.get("cwd"):
                md += [f"Directory / المجلد: `{r['cwd']}`", ""]
            if r.get("screen"):
                md += ["Last screen / آخر شاشة:", "", "```text", r["screen"], "```", ""]
            else:
                md += ["(no screen text was captured) | (لم يُسجَّل أي نص للشاشة)", ""]
            h = f"<section><h2>{n}. {_rich(en)}<br><span dir=rtl class=ar>{_rich(ar)}</span></h2>"
            if r.get("cwd"):
                h += f"<p class=cwd>Directory / المجلد: <code>{html.escape(r['cwd'])}</code></p>"
            if r.get("screen"):
                h += f"<p class=cwd>Last screen / <span dir=rtl>آخر شاشة:</span></p><pre dir=ltr><code>{html.escape(r['screen'])}</code></pre>"
            hs.append(h + "</section>")
            continue
        en, ar = describe(r["cmd"])
        ws = warnings(r["cmd"])
        det = None
        md += [f"## {n}. {_iso(en)} / {_iso(ar)}", ""]
        if r.get("host") and r.get("host") != prev_host:
            md += [f"Host / الخادم: `{r['host']}`", ""]
            prev_host = r.get("host")
        if r.get("cwd") != prev_cwd:
            md += [f"Directory / المجلد: `{r.get('cwd', '')}`", ""]
        md += ["```bash", r["cmd"], "```", ""]
        if r.get("out"):
            md += ["Output / الناتج:", "", "```text", r["out"], "```", ""]
        det = command_details(r["cmd"])
        md += [f"**Explanation / الشرح:** {en} / {ar}", ""]
        for de, da in det:
            md.append(f"- {de} / {da}")
        if det: md.append("")
        if _failed(r):
            md += [f"> Failed with exit code {_ec(r)} / فشل بكود {_ec(r)}", ""]
        for we, wa in ws:
            md += [f"> WARNING / تحذير: {we} / {wa}", ""]
        h = f"<section><h2>{n}. {_rich(en)}<br><span dir=rtl class=ar>{_rich(ar)}</span></h2>"
        if r.get("host") and r.get("host") != prev_host_h:
            h += f"<p class=cwd>Host / الخادم: <code>{html.escape(r['host'])}</code></p>"
            prev_host_h = r.get("host")
        if r.get("cwd") != prev_cwd:
            h += f"<p class=cwd>Directory / المجلد: <code>{html.escape(r['cwd'])}</code></p>"
        h += f"<pre dir=ltr><code>{html.escape(r['cmd'])}</code></pre>"
        if r.get("out"):
            h += f"<p class=cwd>Output / الناتج:</p><pre dir=ltr><code>{html.escape(r['out'])}</code></pre>"
        if det:
            h += "<ul>" + "".join(f"<li>{_rich(de)} / <span dir=rtl>{_rich(da)}</span></li>" for de, da in det) + "</ul>"
        if _failed(r):
            h += f"<p class=bad>Failed, exit code {_ec(r)} / فشل بكود {_ec(r)}</p>"
        for we, wa in ws:
            h += f"<p class=warn>WARNING / تحذير: {_rich(we)} / <span dir=rtl>{_rich(wa)}</span></p>"
        hs.append(h + "</section>")
        prev_cwd = r.get("cwd")
    if n == 0:
        md.append("No steps. / لا توجد خطوات.")
    # one-file script
    sh = ["#!/usr/bin/env bash", f"# {title} - generated by Runbook", "# Secrets were masked as **** at capture. Replace them before running.", "set -e", ""]
    sn = 0
    for r in steps:
        sn += 1
        if r.get("type") == "edit":
            sh.append(f"# step {sn}: edit {r['path']} (+{r.get('added', 0)} / -{r.get('removed', 0)}) - apply by hand / خطوة تعديل ملف")
            ex = r.get("explain") or {}
            if ex:
                sh.append(f"#   {ex['en']}")
                sh.append(f"#   {ex['ar']}")
                for pe, pa in ex.get("points", []): sh.append(f"#   - {pe} / {pa}")
            sh.append("")
            continue
        if r.get("type") == "tui":
            sh.append(f"# step {sn}: full-screen program {_tui_title(r)} - run it by hand / برنامج ملء الشاشة")
            sh.append("")
            continue
        if _ec(r) == 0:
            sh.append(f"cd {shlex.quote(r.get('cwd', '.'))} 2>/dev/null || true")
            sh.append(f"# step {sn}: {describe(r['cmd'])[0]} / {describe(r['cmd'])[1]}")
            sh.append(r["cmd"]); sh.append("")
    md += []
    css = ("body{font-family:system-ui,'Noto Naskh Arabic',sans-serif;max-width:860px;margin:2em auto;padding:0 1em;background:#0f1419;color:#e6e6e6}"
           "h1{color:#4fc3f7}h2{font-size:1.05em;color:#fff}.ar{color:#9ccc65}.meta,.cwd{color:#90a4ae;font-size:.9em}"
           "section{background:#18202a;border-radius:10px;padding:.8em 1.2em;margin:1em 0}pre{background:#0b0f14;padding:.8em;border-radius:6px;overflow:auto;color:#ffd54f}"
           ".why{color:#cfd8dc}.warn{color:#ff8a65}.bad{color:#ef5350}footer{text-align:center;color:#90a4ae;margin:2em 0}")
    doc = (f"<!doctype html><html lang=en><meta charset=utf-8><title>{html.escape(title)}</title><style>{css}</style><body>"
           + "".join(hs) + "</body></html>")
    pmd = os.path.join(out_dir, base + ".md"); phtml = os.path.join(out_dir, base + ".html"); psh = os.path.join(out_dir, base + ".sh")
    # final pass on md and sh (defense in depth)
    # (html is built only from already-masked fields; re-masking markup would corrupt it)
    for pth, txt in ((pmd, mask("\n".join(md) + "\n")), (phtml, doc), (psh, mask("\n".join(sh) + "\n"))):
        with _private_open(pth, "w") as o: o.write(txt)
    os.chmod(psh, 0o700)
    # portable bundle: .zrunbook is first-class IDE code - reopen it to rebuild/preview
    pzrb = os.path.join(out_dir, base + ".zrunbook")
    bundle = {"format": "zrunbook", "version": VERSION, "title": title,
              "built": time.time(), "events": load(log)}
    with _private_open(pzrb, "w") as o:
        o.write(json.dumps(bundle, ensure_ascii=False, indent=1) + "\n")
    return pmd, phtml, psh, pzrb

def export_markdown(log, dest, title=None, keep_failed=False):
    """Row 392: the runbook's Markdown at the path the user picked.

    Stop + Build writes a folder of files. An export is the same document at a path
    the user chose, in one format, so it builds in a temporary folder and keeps the
    .md - the exported text is the built text, not a second renderer that drifts from
    it the first time either side changes.
    """
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="zc-rb-export-")
    try:
        pmd = build(log, title=title, keep_failed=keep_failed, out_dir=tmp)[0]
        shutil.copyfile(pmd, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def export_pdf(log, dest, title=None, keep_failed=False):
    """Row 392: the runbook as a PDF.

    The page is laid out from the built Markdown by Qt's own Markdown engine, so the
    code blocks keep their own lines and their left-to-right order, and the Arabic
    paragraphs read right-to-left because the direction is set on the document rather
    than left to the HTML. A4, 10pt, 20mm margin: a runbook is read on a screen and
    printed as a page of record.
    """
    import shutil
    import tempfile
    from . import pdfdoc
    tmp = tempfile.mkdtemp(prefix="zc-rb-pdf-")
    try:
        pmd = build(log, title=title, keep_failed=keep_failed, out_dir=tmp)[0]
        text = open(pmd, encoding="utf-8").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    setup = pdfdoc.setup_from_frontmatter({"title": title or "", "dir": "rtl",
                                           "paper": "A4", "font": 10})
    pdfdoc.export_pdf(text, dest, setup)
    return dest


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
    print(f"""Runbook {VERSION}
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
        return log_command(argv[1], argv[2], argv[3], data)
    scrub_all()
    if c == "record": record(" ".join(argv[1:]) or None)
    elif c == "list":
        for s in list_sessions(): print(s)
    elif c == "build":
        keep = "--keep-failed" in argv
        title = argv[argv.index("--title")+1] if "--title" in argv else None
        ids = [a for a in argv[1:] if not a.startswith("--") and a != title]
        sid = ids[0] if ids else (list_sessions() or [None])[0]
        if not sid: sys.exit("No sessions / لا توجد جلسات")
        for p in build(os.path.join(SESSIONS, sid + ".jsonl"), title, keep): print(p)
    elif c == "scrub": print("scrubbed")
    elif c == "gui":
        import gui; gui.run(sys.modules[__name__])
    else: usage()

if __name__ == "__main__":
    main(sys.argv[1:])
