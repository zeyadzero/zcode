#!/usr/bin/env python3
"""Zeyad Runbook - records terminal commands and builds a bilingual (AR/EN) runbook.
Develop By Zeyad Hossam"""
import os, sys, json, time, shlex, subprocess, tempfile, html, datetime, re, shutil

VERSION = "1.0.1"
BANNER = "Develop By Zeyad Hossam"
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
    print(f"[Zeyad Runbook] Recording started / بدأ التسجيل. Type `exit` to stop / اكتب exit للإيقاف.\n{BANNER}")
    env = dict(os.environ, ZR_LOG=log, ZR_PY=os.path.abspath(__file__))
    subprocess.call(["bash", "--rcfile", rc.name, "-i"], env=env)
    os.unlink(rc.name)
    _m = json.load(open(meta)); json.dump({**_m, "ended": time.time()}, _private_open(meta, "w"), ensure_ascii=False)
    if os.path.exists(log) and os.path.getsize(log):
        p = build(log)
        print(f"[Zeyad Runbook] Runbook saved / تم حفظ الـ runbook:\n  {p[0]}\n  {p[1]}")
    else:
        print("[Zeyad Runbook] No commands were recorded / لم يتم تسجيل أي أمر.")

# ---------- building ----------
def load(log):
    rows = []
    for l in open(log, encoding="utf-8"):
        l = l.strip()
        if l:
            try: rows.append(json.loads(l))
            except ValueError: pass
    return rows

def clean_steps(rows, keep_failed=False):
    """Drop failed commands that were followed by an identical/retried command; mark remaining failures."""
    steps = []
    for i, r in enumerate(rows):
        r = dict(r); r["cmd"] = mask(r["cmd"]); r["cwd"] = mask(r.get("cwd", ""))
        steps.append(r)
    out = []
    for i, r in enumerate(steps):
        later = [x["cmd"] for x in steps[i+1:i+4]]
        if r["exit"] != 0 and not keep_failed:
            first = r["cmd"].split()[0] if r["cmd"].split() else ""
            if any(c.split()[:1] == [first] for c in later):
                continue  # retried: hide the failed attempt
        if r["cmd"].split()[:1] in (["ls"], ["pwd"], ["clear"], ["history"]) and not keep_failed:
            continue  # navigation noise
        out.append(r)
    return out

def build(log, title=None, keep_failed=False):
    _private_dir(DATA); _private_dir(OUT)
    base = os.path.basename(log).split(".")[0]
    meta = {}
    mp = os.path.join(os.path.dirname(log), base + ".meta.json")
    if os.path.exists(mp): meta = json.load(open(mp))
    title = mask(title or meta.get("title") or base)
    steps = clean_steps(load(log), keep_failed)
    date = datetime.datetime.fromtimestamp(steps[0]["t"] if steps else time.time()).strftime("%Y-%m-%d %H:%M")
    md = [f"# {title}", "", f"{date}  |  Zeyad Runbook v{VERSION}", ""]
    hs = [f"<h1>{_rich(title)}</h1><p class=meta>{date} &middot; Zeyad Runbook v{VERSION}</p>"]
    prev_cwd = None
    n = 0
    for r in steps:
        n += 1
        en, ar = describe(r["cmd"])
        ws = warnings(r["cmd"])
        md += [f"## {n}. {en} / {ar}", ""]
        if r["cwd"] != prev_cwd:
            md += [f"Directory / المجلد: `{r['cwd']}`", ""]
        md += ["```bash", r["cmd"], "```", ""]
        if r["exit"] != 0:
            md += [f"> Failed with exit code {r['exit']} / فشل بكود {r['exit']}", ""]
        for we, wa in ws:
            md += [f"> WARNING / تحذير: {we} / {wa}", ""]
        h = f"<section><h2>{n}. {_rich(en)}<br><span dir=rtl class=ar>{_rich(ar)}</span></h2>"
        if r["cwd"] != prev_cwd:
            h += f"<p class=cwd>Directory / المجلد: <code>{html.escape(r['cwd'])}</code></p>"
        h += f"<pre dir=ltr><code>{html.escape(r['cmd'])}</code></pre>"
        if r["exit"] != 0:
            h += f"<p class=bad>Failed, exit code {r['exit']} / فشل بكود {r['exit']}</p>"
        for we, wa in ws:
            h += f"<p class=warn>WARNING / تحذير: {_rich(we)} / <span dir=rtl>{_rich(wa)}</span></p>"
        hs.append(h + "</section>")
        prev_cwd = r["cwd"]
    if n == 0:
        md.append("No steps. / لا توجد خطوات.")
    # one-file script
    sh = ["#!/usr/bin/env bash", f"# {title} - generated by Zeyad Runbook", "# Secrets were masked as **** at capture. Replace them before running.", "set -e", ""]
    for r in steps:
        if r["exit"] == 0:
            sh.append(f"cd {shlex.quote(r['cwd'])} 2>/dev/null || true")
            sh.append(f"# {describe(r['cmd'])[0]}")
            sh.append(r["cmd"]); sh.append("")
    md += ["---", BANNER]
    css = ("body{font-family:system-ui,'Noto Naskh Arabic',sans-serif;max-width:860px;margin:2em auto;padding:0 1em;background:#0f1419;color:#e6e6e6}"
           "h1{color:#4fc3f7}h2{font-size:1.05em;color:#fff}.ar{color:#9ccc65}.meta,.cwd{color:#90a4ae;font-size:.9em}"
           "section{background:#18202a;border-radius:10px;padding:.8em 1.2em;margin:1em 0}pre{background:#0b0f14;padding:.8em;border-radius:6px;overflow:auto;color:#ffd54f}"
           ".warn{color:#ff8a65}.bad{color:#ef5350}footer{text-align:center;color:#90a4ae;margin:2em 0}")
    doc = (f"<!doctype html><html lang=en><meta charset=utf-8><title>{html.escape(title)}</title><style>{css}</style><body>"
           + "".join(hs) + f"<footer>{BANNER}</footer></body></html>")
    pmd = os.path.join(OUT, base + ".md"); phtml = os.path.join(OUT, base + ".html"); psh = os.path.join(OUT, base + ".sh")
    # final pass on md and sh (defense in depth)
    # (html is built only from already-masked fields; re-masking markup would corrupt it)
    for pth, txt in ((pmd, mask("\n".join(md) + "\n")), (phtml, doc), (psh, mask("\n".join(sh) + "\n"))):
        with _private_open(pth, "w") as o: o.write(txt)
    os.chmod(psh, 0o700)
    return pmd, phtml, psh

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
