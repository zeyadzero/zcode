"""Language-server registry: which server serves which Z Code language, where its
binary is looked for, and how to install it into a per-user folder (no root).

One record per server. A server is "found" when its binary is in the Z Code
LSP folder (~/.local/share/zcode/lsp) or on PATH. install() runs the real
package manager (npm, pip, go install, or a release download) and streams the
real output to a callback; it never uses sudo. Servers that only apt can give
are reported with the apt command, for the tool installer to run through the
terminal's sudo prompt."""
import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

from .drivers import child_env
from .i18n import T


def lsp_home():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "zcode", "lsp")


def bin_dirs():
    h = lsp_home()
    return [os.path.join(h, "node_modules", ".bin"), os.path.join(h, "go", "bin"),
            os.path.join(h, "bin")]


def which(name):
    p = shutil.which(name, path=os.pathsep.join(bin_dirs()))
    return p or shutil.which(name)


# key -> record. langs maps a Z Code language id to its LSP languageId.
SERVERS = {
    "python": dict(name="Python (pylsp)", langs={"python": "python"}, bin="pylsp",
                   argv=lambda: [sys.executable, "-m", "pylsp"], bundled=True,
                   install=("pip", ["python-lsp-server"]), hint="bundled with Z Code"),
    "js": dict(name="JavaScript / TypeScript", langs={"js": "javascript"}, bin="typescript-language-server",
               argv=lambda: [which("typescript-language-server"), "--stdio"],
               install=("npm", ["typescript@5", "typescript-language-server"]),
               hint="npm install typescript@5 typescript-language-server"),
    "yaml": dict(name="YAML", langs={"yaml": "yaml"}, bin="yaml-language-server",
                 argv=lambda: [which("yaml-language-server"), "--stdio"],
                 install=("npm", ["yaml-language-server"]), hint="npm install yaml-language-server"),
    "ansible": dict(name="Ansible", langs={"yaml": "ansible"}, bin="ansible-language-server",
                    argv=lambda: [which("ansible-language-server"), "--stdio"],
                    install=("npm", ["@ansible/ansible-language-server"]),
                    when="ansible", hint="npm install @ansible/ansible-language-server"),
    "dockerfile": dict(name="Dockerfile", langs={"dockerfile": "dockerfile"}, bin="docker-langserver",
                       argv=lambda: [which("docker-langserver"), "--stdio"],
                       install=("npm", ["dockerfile-language-server-nodejs"]),
                       hint="npm install dockerfile-language-server-nodejs"),
    "bash": dict(name="Bash", langs={"bash": "shellscript"}, bin="bash-language-server",
                 argv=lambda: [which("bash-language-server"), "start"],
                 install=("npm", ["bash-language-server"]), hint="npm install bash-language-server"),
    "json": dict(name="JSON", langs={"json": "json", "jsonc": "jsonc"}, bin="vscode-json-language-server",
                 argv=lambda: [which("vscode-json-language-server"), "--stdio"],
                 install=("npm", ["vscode-langservers-extracted"]),
                 hint="npm install vscode-langservers-extracted"),
    "go": dict(name="Go (gopls)", langs={"go": "go"}, bin="gopls",
               argv=lambda: [which("gopls")],
               install=("go", ["golang.org/x/tools/gopls@latest"]),
               hint="go install golang.org/x/tools/gopls@latest"),
    "rust": dict(name="Rust (rust-analyzer)", langs={"rust": "rust"}, bin="rust-analyzer",
                 argv=lambda: [which("rust-analyzer")],
                 install=("url_gz", "https://github.com/rust-lang/rust-analyzer/releases/latest/download/"
                          "rust-analyzer-x86_64-unknown-linux-gnu.gz"),
                 hint="rustup component add rust-analyzer"),
    "cpp": dict(name="C / C++ (clangd)", langs={"cpp": "cpp"}, bin="clangd",
                argv=lambda: [which("clangd")],
                install=("github_zip", "clangd/clangd", "clangd-linux-", "clangd"),
                apt="clangd", hint="sudo apt install clangd"),
    "terraform": dict(name="Terraform (terraform-ls)", langs={"terraform": "terraform", "hcl": "terraform"},
                      bin="terraform-ls", argv=lambda: [which("terraform-ls"), "serve"],
                      install=("hashicorp", "terraform-ls"),
                      hint="download terraform-ls from releases.hashicorp.com"),
    "java": dict(name="Java (jdtls)", langs={"java": "java"}, bin="jdtls",
                 argv=lambda: [which("jdtls"), "-data", os.path.join(lsp_home(), "jdtls-data")],
                 install=("jdtls",), hint="download jdtls from download.eclipse.org/jdtls (needs Java 17+)"),
}

JS_IDS = {".ts": "typescript", ".tsx": "typescriptreact", ".jsx": "javascriptreact",
          ".mts": "typescript", ".cts": "typescript", ".js": "javascript", ".mjs": "javascript",
          ".cjs": "javascript"}
CPP_IDS = {".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp"}


def language_id(key, zlang, path=""):
    ext = os.path.splitext(path or "")[1].lower()
    if key == "js":
        return JS_IDS.get(ext, "javascript")
    if key == "cpp":
        return CPP_IDS.get(ext, "cpp")
    return SERVERS[key]["langs"].get(zlang, zlang)


def looks_ansible(path, text):
    p = (path or "").replace("\\", "/").lower()
    if any(s in p for s in ("/playbooks/", "/roles/", "/tasks/", "/handlers/", "playbook")):
        return True
    t = text or ""
    return ("hosts:" in t and ("tasks:" in t or "roles:" in t)) or "ansible.builtin." in t


def installed(key):
    r = SERVERS[key]
    if r.get("bundled"):
        from .drivers import available
        return available("pylsp")
    return bool(which(r["bin"]))


def argv_for(key):
    if not installed(key):
        return None
    a = SERVERS[key]["argv"]()
    return a if a and a[0] else None


def keys_for_language(zlang):
    return [k for k, r in SERVERS.items() if zlang in r["langs"]]


def pick_server(zlang, path="", text=""):
    """Server key for a file: Ansible wins over plain YAML when the file looks like Ansible and its
    server is installed; otherwise the first installed server of the language."""
    ks = keys_for_language(zlang)
    if "ansible" in ks and installed("ansible") and looks_ansible(path, text):
        return "ansible"
    for k in ks:
        if SERVERS[k].get("when"):
            continue
        if installed(k):
            return k
    return None


def init_options(key):
    """initializationOptions a server needs. typescript-language-server must be told where tsserver is when
    typescript lives in the Z Code folder instead of the project."""
    if key == "js":
        ts = os.path.join(lsp_home(), "node_modules", "typescript", "lib")
        if os.path.isdir(ts):
            return {"tsserver": {"path": ts}}
    return {}


def version_of(key):
    """Detected version, or "" when it cannot be told (callers show a dash)."""
    import re
    r = SERVERS[key]
    try:
        if key == "python":
            out = subprocess.run([sys.executable, "-c", "import pylsp;print(pylsp.__version__)"],
                                 capture_output=True, text=True, timeout=10, env=child_env())
            return out.stdout.strip()
        kind = r["install"]
        if kind[0] == "npm":     # the package's own version, no need to start the server
            pkg = kind[1][-1].split("@")[0] if not kind[1][-1].startswith("@") else "@" + kind[1][-1].split("@")[1]
            pj = os.path.join(lsp_home(), "node_modules", pkg, "package.json")
            if os.path.exists(pj):
                return str(json.load(open(pj)).get("version", ""))
        exe = which(r["bin"])
        if not exe:
            return ""
        cmd = [exe, "version"] if key == "go" else [exe, "--version"]
        if key == "java":     # version is in the plugin jar name
            import glob
            for j in glob.glob(os.path.join(lsp_home(), "jdtls", "plugins", "org.eclipse.jdt.ls.core_*.jar")):
                m = re.search(r"core_(\d+\.\d+(?:\.\d+)*)", j)
                if m:
                    return m.group(1)
            return ""
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=8, env=child_env())
        m = re.search(r"\d+\.\d+(?:\.\d+)*", (out.stdout or "") + (out.stderr or ""))
        return m.group(0) if m else ""
    except Exception:
        return ""


# ------------------------------------------------------------------ install
def _run(cmd, log, cwd=None, env=None):
    log("$ " + " ".join(cmd))
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=cwd,
                         env=env or child_env())
    for line in p.stdout:
        log(line.rstrip())
    return p.wait()


def _download(url, log, timeout=60):
    log("GET " + url)
    req = urllib.request.Request(url, headers={"User-Agent": "zcode-lsp-installer"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _put_exe(data, name, log):
    d = os.path.join(lsp_home(), "bin")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, "wb") as f:
        f.write(data)
    os.chmod(p, 0o755)
    log(T("installed | تم تثبيت ") + p)
    return p


def install(key, log=print):
    """Install server `key` into the per-user folder. Returns (ok, message). Real output goes to log."""
    r = SERVERS[key]
    kind = r["install"]
    home = lsp_home()
    os.makedirs(home, exist_ok=True)
    try:
        if kind[0] == "npm":
            if not shutil.which("npm"):
                return False, "npm is not installed (install Node.js first)"
            rc = _run(["npm", "install", "--prefix", home, "--no-audit", "--no-fund"] + kind[1], log)
        elif kind[0] == "pip":
            rc = _run([sys.executable, "-m", "pip", "install", "--target", os.path.join(home, "pylib")] + kind[1], log)
        elif kind[0] == "go":
            if not shutil.which("go"):
                return False, "go is not installed"
            rc = _run(["go", "install"] + kind[1], log, env=child_env({"GOPATH": os.path.join(home, "go")}))
        elif kind[0] == "url_gz":
            _put_exe(gzip.decompress(_download(kind[1], log, 180)), r["bin"], log)
            rc = 0
        elif kind[0] == "github_zip":
            repo, prefix, member = kind[1], kind[2], kind[3]
            meta = json.loads(_download("https://api.github.com/repos/%s/releases/latest" % repo, log))
            asset = next(a for a in meta["assets"] if a["name"].startswith(prefix) and a["name"].endswith(".zip"))
            z = zipfile.ZipFile(io.BytesIO(_download(asset["browser_download_url"], log, 240)))
            base = os.path.join(home, "clangd")
            shutil.rmtree(base, ignore_errors=True)
            z.extractall(base)
            top = z.namelist()[0].split("/")[0]
            exe = os.path.join(base, top, "bin", member)
            os.chmod(exe, 0o755)
            os.makedirs(os.path.join(home, "bin"), exist_ok=True)
            link = os.path.join(home, "bin", member)
            if os.path.lexists(link):
                os.remove(link)
            os.symlink(exe, link)
            log(T("installed | تم تثبيت ") + link)
            rc = 0
        elif kind[0] == "hashicorp":
            idx = json.loads(_download("https://releases.hashicorp.com/%s/index.json" % kind[1], log))
            ver = sorted(idx["versions"], key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")])[-1]
            b = next(x for x in idx["versions"][ver]["builds"] if x["os"] == "linux" and x["arch"] == "amd64")
            z = zipfile.ZipFile(io.BytesIO(_download(b["url"], log, 240)))
            _put_exe(z.read(r["bin"]), r["bin"], log)
            rc = 0
        elif kind[0] == "jdtls":
            data = _download("https://download.eclipse.org/jdtls/snapshots/jdt-language-server-latest.tar.gz",
                             log, 300)
            base = os.path.join(home, "jdtls")
            shutil.rmtree(base, ignore_errors=True)
            os.makedirs(base)
            tarfile.open(fileobj=io.BytesIO(data), mode="r:gz").extractall(base)
            os.makedirs(os.path.join(home, "bin"), exist_ok=True)
            wrapper = os.path.join(home, "bin", "jdtls")
            with open(wrapper, "w") as f:
                f.write('#!/bin/sh\nexec python3 "%s/bin/jdtls" "$@"\n' % base)
            os.chmod(wrapper, 0o755)
            log(T("installed | تم تثبيت ") + wrapper)
            rc = 0
        else:
            return False, T("no installer for | لا يوجد مثبّت لـ ") + key
    except Exception as e:  # network, missing asset, disk
        return False, "%s: %s" % (type(e).__name__, e)
    if rc != 0:
        return False, "installer exited with code %d" % rc
    return (True, "installed") if installed(key) else (False, "installed but the binary was not found")


def uninstall(key, log=print):
    r = SERVERS[key]
    kind = r["install"]
    try:
        if kind[0] == "npm":
            return _run(["npm", "uninstall", "--prefix", lsp_home()] + kind[1], log) == 0, "removed"
        for d in bin_dirs():
            p = os.path.join(d, r["bin"])
            if os.path.lexists(p):
                os.remove(p)
                log(T("removed | تم الحذف ") + p)
        return True, "removed"
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)
