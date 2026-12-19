"""The Windows runtime environments: WSL distros, virtual machines and SSH boxes.

Ziyad's design (13 Dec 13:41-15:29): on Windows the app runs *inside* an environment - a WSL
distro, a virtual machine, or an SSH server - and Windows itself stays for what only Windows
does. Everything this module decides is decided from text the machine prints, so it is testable
on Linux:

  * `wsl.exe -l -v`      -> the distro list, with state, version and which one is the default
  * `wsl.exe --status`   -> the default version and distro
  * /etc/os-release      -> the package kind (deb or rpm), read from ID / ID_LIKE, never the name

Docker Desktop installs its own distros (`docker-desktop`, `docker-desktop-data`). They show up
in `wsl -l -v`, and offering them as somewhere to install into is the mistake row 286 names.
"""
import json

# Every sentence the Windows environment can say, in both languages. The wording is the part
# Ziyad asked to see before it ships (row 288), so it lives here as data, not inline in widgets.
MSG = {
    "no_distro": ("No WSL distro is installed. Install one from Windows and Z Code will find it "
                  "on the next start. | لا توجد توزيعة WSL مثبَّتة. ثبّت واحدة من ويندوز، وسيجدها Z Code "
                  "عند التشغيل التالي."),
    "needs_admin_restart": ("Installing a distro needs an administrator and may need a restart. "
                            "Nothing is installed yet. | تثبيت التوزيعة يتطلب صلاحية مدير وقد "
                            "يحتاج إعادة تشغيل. لم يُثبَّت شيء بعد."),
    "env_unavailable": ("This environment is not available now: open it first, then pick it again. "
                        "| هذه البيئة غير متاحة الآن: افتحها أولًا ثم اخترها مرة أخرى."),
    "docker_desktop_note": ("Docker Desktop is running on WSL, but its distros are Docker's own "
                            "and you cannot install into them. | Docker Desktop يعمل على WSL، لكن "
                            "توزيعاته مملوكة لـDocker نفسه ولا يمكن التثبيت داخلها."),
    "no_vm_program": ("No virtual machine program was found (VirtualBox, VMware or Hyper-V). "
                      "| لا يوجد برنامج أجهزة وهمية مثبَّت (VirtualBox أو VMware أو Hyper-V)."),
    "no_ssh_hosts": ("No SSH hosts were found in ~/.ssh/config. | لا توجد خوادم SSH في ~/.ssh/config."),
    "pick_windows": ("A folder in Windows | مجلد في ويندوز"),
    "pick_wsl": ("A folder inside the distro | مجلد داخل التوزيعة"),
    "vm_no_route": ("This virtual machine has no address to reach it at, so Z Code cannot run "
                    "commands in it yet. | هذا الجهاز الوهمي ليس له عنوان نصل إليه، فـZ Code لا يستطيع "
                    "تشغيل أوامر فيه بعد."),
}

_DEB = {"ubuntu", "debian", "kali", "linuxmint", "mint", "pop", "elementary", "raspbian",
        "devuan", "neon", "zorin", "mx"}
_RPM = {"fedora", "rhel", "centos", "rocky", "almalinux", "ol", "oracle", "amzn", "opensuse",
        "opensuse-leap", "opensuse-tumbleweed", "suse", "sles", "mageia"}


def parse_distros(text):
    """Rows from `wsl.exe -l -v`: name, state, version, and whether the star marks it default.

    The output is a table whose columns are separated by runs of spaces, and the default row
    starts with '*'. A machine with no distro prints a sentence, not a table, so anything that
    does not parse is not a distro.
    """
    out = []
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        star = line.lstrip().startswith("*")
        body = line.lstrip().lstrip("*").strip()
        parts = body.split()
        if len(parts) < 2:
            continue
        if parts[0].upper() == "NAME":
            continue
        name, state = parts[0], parts[1]
        version = None
        if len(parts) >= 3:
            try:
                version = int(parts[2])
            except ValueError:
                version = None
        out.append({"name": name, "state": state, "version": version, "default": star})
    return out


def parse_status(text):
    """The two lines of `wsl.exe --status` this app needs, and nothing guessed from the rest."""
    got = {}
    for raw in (text or "").splitlines():
        line = raw.strip()
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        k = key.strip().lower()
        v = value.strip()
        if k == "default version":
            try:
                got["default_version"] = int(v)
            except ValueError:
                pass
        elif k == "default distribution":
            got["default_distro"] = v
    return got


def is_docker_desktop(name):
    """Docker Desktop's own distros are not somewhere a person installs their tools."""
    return (name or "").strip().lower().startswith("docker-desktop")


def distro_package_kind(os_release):
    """'deb' or 'rpm' from ID / ID_LIKE, because the distro's name says nothing reliable."""
    ident = None
    like = ""
    for raw in (os_release or "").splitlines():
        line = raw.strip()
        if line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().upper()
        value = value.strip().strip('"').strip("'")
        if key == "ID":
            ident = value.lower()
        elif key == "ID_LIKE":
            like = value.lower()
    if ident in _DEB:
        return "deb"
    if ident in _RPM:
        return "rpm"
    for token in like.replace(",", " ").split():
        if token in _DEB:
            return "deb"
        if token in _RPM:
            return "rpm"
    return None


class EnvStore:
    """The saved environments and the chosen one, in QSettings so they survive a restart.

    Row 300: the list is additive - opening a new environment adds to the list, it does not
    replace what is already there.
    """
    LIST = "env/list"
    CURRENT = "env/current"

    def __init__(self, settings):
        self.s = settings

    def load(self):
        raw = self.s.value(self.LIST, "") or ""
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except (ValueError, TypeError):
            return []
        return [x for x in data if isinstance(x, dict) and x.get("kind") and x.get("name")] \
            if isinstance(data, list) else []

    def save(self, envs):
        self.s.setValue(self.LIST, json.dumps(envs, ensure_ascii=False))
        return self

    def add(self, env):
        envs = self.load()
        if not any(x["kind"] == env["kind"] and x["name"] == env["name"] for x in envs):
            envs.append(env)
        self.save(envs)
        return self

    def current(self):
        return self.s.value(self.CURRENT, "") or ""

    def set_current(self, key):
        self.s.setValue(self.CURRENT, key)
        return self

    def key_of(self, env):
        return "%s:%s" % (env.get("kind", ""), env.get("name", ""))


# --- virtual machines ---------------------------------------------------------------------
# Three programs, three shapes: VirtualBox prints "name" {uuid}, vmrun prints .vmx paths, and
# Hyper-V is asked for JSON because its table is formatted for a person, not a parser.
def parse_vbox_vms(text):
    out = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line.startswith('"'):
            continue
        end = line.find('"', 1)
        if end < 0:
            continue
        name = line[1:end]
        rest = line[end + 1:].strip()
        ident = rest.strip("{}").strip() if rest.startswith("{") else ""
        if name:
            out.append({"name": name, "id": ident, "program": "virtualbox", "state": None})
    return out


def parse_vmrun_list(text):
    out = []
    for raw in (text or "").splitlines():
        path = raw.strip()
        if not path.lower().endswith(".vmx"):
            continue
        base = path.replace("\\", "/").rsplit("/", 1)[-1]
        out.append({"name": base[:-4], "path": path, "program": "vmware", "state": None})
    return out


def parse_hyperv_vms(text):
    try:
        data = json.loads(text or "[]")
    except (ValueError, TypeError):
        return []
    if isinstance(data, dict):
        data = [data]
    out = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict):
            continue
        name = item.get("Name") or item.get("name")
        if not name:
            continue
        state = item.get("State", item.get("state"))
        try:
            state = int(state)
        except (TypeError, ValueError):
            state = None
        out.append({"name": name, "state": state, "program": "hyperv"})
    return out


_HYPERV_STATE = {2: "Running", 3: "Stopped", 4: "Saved", 6: "Paused", 9: "Starting", 10: "Stopping"}


def vm_state_name(state):
    return _HYPERV_STATE.get(state, "Unknown")


_PROGRAM_NAMES = {"virtualbox": "VirtualBox", "vmware": "VMware", "hyperv": "Hyper-V"}


def vm_program_note(programs):
    """Which VM programs the machine has. None found is a sentence, not an empty list."""
    if not programs:
        return MSG["no_vm_program"]
    names = [_PROGRAM_NAMES.get(p, p) for p in programs]
    return " | ".join(names)


# --- SSH servers --------------------------------------------------------------------------
def parse_ssh_config(text):
    """The concrete hosts in ~/.ssh/config. A wildcard pattern is not a host you can pick."""
    hosts = []
    cur = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        key = parts[0].lower()
        value = parts[1].strip() if len(parts) > 1 else ""
        if key == "host":
            if cur:
                hosts.append(cur)
            names = value.split()
            pick = [n for n in names if "*" not in n and "?" not in n and not n.startswith("!")]
            cur = ({"name": pick[0], "hostname": pick[0], "user": "", "port": 22}
                   if pick else None)
            continue
        if cur is None:
            continue
        if key == "hostname" and value:
            cur["hostname"] = value
        elif key == "user" and value:
            cur["user"] = value
        elif key == "port" and value:
            try:
                cur["port"] = int(value)
            except ValueError:
                pass
    if cur:
        hosts.append(cur)
    return hosts


# --- is the chosen environment usable now --------------------------------------------------
def env_available(env, distros, vms, ssh_hosts):
    """(available, reason). Row 303: say what is missing instead of failing at the first command."""
    kind = (env or {}).get("kind")
    name = (env or {}).get("name", "")
    if kind == "wsl":
        for d in distros or []:
            if d.get("name") == name:
                return True, ""
        return False, MSG["env_unavailable"]
    if kind == "vm":
        for v in vms or []:
            if v.get("name") == name:
                if v.get("state") not in (2, None):
                    # stopped first: "open it" is the useful thing to say about a machine that
                    # is off, whatever its address is (row 303)
                    return False, MSG["env_unavailable"]
                if not vm_route(env):
                    return False, MSG["vm_no_route"]
                return True, ""
        return False, MSG["env_unavailable"]
    if kind == "ssh":
        for h in ssh_hosts or []:
            if h.get("name") == name:
                return True, ""
        return False, MSG["env_unavailable"]
    if kind == "windows":
        return True, ""
    return False, MSG["env_unavailable"]


# --- what each environment actually runs ---------------------------------------------------
ENV_KEYS = ("env/list", "env/current", "env/terminal")

POWERSHELL = ["powershell.exe", "-NoLogo"]


def windows_shells(distros):
    """The shell list for the terminal spot (row 291): PowerShell first - Ziyad's order - and the
    distro's own bash next to it. Nothing is removed from the list."""
    out = [{"name": "powershell", "label": "PowerShell", "kind": "windows", "argv": list(POWERSHELL)}]
    for d in distros or []:
        name = d.get("name", "")
        if not name or is_docker_desktop(name):
            continue
        out.append({"name": name, "label": name, "kind": "wsl",
                    "argv": ["wsl.exe", "-d", name, "--", "bash"]})
    return out


def exec_argv(env, command):
    """One command, inside the chosen environment, as an argv list - never a shell string."""
    env = env or {}
    kind = env.get("kind")
    if kind == "wsl":
        return ["wsl.exe", "-d", env.get("name", ""), "--", "bash", "-lc", command]
    if kind == "ssh":
        host = env.get("hostname") or env.get("name", "")
        user = env.get("user") or ""
        target = "%s@%s" % (user, host) if user else host
        return ["ssh", "-p", str(env.get("port", 22)), target, command]
    if kind == "vm":
        route = vm_route(env)
        return route + [command] if route else []
    if kind == "windows":
        return list(POWERSHELL) + ["-Command", command]
    return []


def windows_native_ok():
    """Row 299: picking an environment points commands, the project and the terminal at it; it
    never switches off what Windows itself does."""
    return True


def project_root_for(env, path):
    """The same folder, named the way the chosen environment names it. A WSL distro sees the
    Windows drive as /mnt/<drive>; an SSH or VM environment keeps the server's own path."""
    kind = (env or {}).get("kind")
    path = path or ""
    if kind == "wsl" and len(path) > 2 and path[1] == ":":
        drive = path[0].lower()
        rest = path[2:].replace("\\", "/").lstrip("/")
        return "/mnt/%s/%s" % (drive, rest)
    return path.replace("\\", "/") if kind in ("wsl",) else path


def start_vm_argv(vm):
    """Row 301: a stopped machine can be started from the list."""
    vm = vm or {}
    program = vm.get("program")
    name = vm.get("name", "")
    if program == "virtualbox":
        return ["VBoxManage", "startvm", name, "--type", "gui"]
    if program == "vmware":
        return ["vmrun", "start", vm.get("path", ""), "gui"]
    if program == "hyperv":
        return ["powershell.exe", "-Command", "Start-VM", "-Name", name]
    return []


def fetch_package_argv(kind, filename):
    """Row 280: the package is fetched inside the distro, by the distro's own tool."""
    if kind == "deb":
        return ["bash", "-lc", "apt-get download %s" % filename]
    if kind == "rpm":
        return ["bash", "-lc", "dnf download %s" % filename]
    return []


def shell_argv(env):
    """The interactive shell for an environment - the argv a terminal tab runs."""
    env = env or {}
    kind = env.get("kind")
    if kind == "wsl":
        return ["wsl.exe", "-d", env.get("name", ""), "--", "bash"]
    if kind == "ssh":
        host = env.get("hostname") or env.get("name", "")
        user = env.get("user") or ""
        target = "%s@%s" % (user, host) if user else host
        return ["ssh", "-p", str(env.get("port", 22)), target]
    if kind == "windows":
        return ["powershell.exe", "-NoLogo"]
    return []


# --- reaching the files (rows 292, 293) ----------------------------------------------------
def reach_path(env, path):
    """The same folder, named the way Windows reaches it. A distro's files are opened in place
    through \\\\wsl$\\<distro>\\... - nothing is copied (row 293)."""
    env = env or {}
    path = path or ""
    if env.get("kind") == "wsl":
        # a Windows path stays on the Windows side: the distro reaches it as /mnt/<drive>/...,
        # not through its own share
        if len(path) > 2 and path[1] == ":" and path[0].isalpha():
            return path.replace("\\", "/")
        name = env.get("name", "")
        inner = path.replace("\\", "/")
        if not inner.startswith("/"):
            inner = "/" + inner
        return "//wsl$/%s%s" % (name, inner)
    return path


def same_project(env, inner_path, reached):
    """True when the two names point at the same folder, so a project is opened once."""
    return reach_path(env, inner_path) == (reached or "").replace("\\", "/")


def open_choices(env):
    """Row 292: Open and Save ask which side the path is on, and each side starts somewhere real."""
    env = env or {}
    choices = [{"kind": "windows", "label": MSG["pick_windows"], "start": "C:/"}]
    if env.get("kind") == "wsl" and env.get("name"):
        choices.append({"kind": "wsl", "label": MSG["pick_wsl"],
                        "start": "//wsl$/%s/home" % env["name"]})
    return choices


# --- startup (row 294) --------------------------------------------------------------------
def startup_check(found):
    """What the app knows before the first command: is there an environment to run in?

    A missing distro is discovered here, at startup, and said in words - not at the first
    command the person types.
    """
    found = found or {}
    distros = [d for d in found.get("distros") or [] if not is_docker_desktop(d.get("name", ""))]
    if distros:
        return "ready", ""
    return "no_distro", MSG["no_distro"]


# --- one runtime environment, tools installed once (row 290) --------------------------------
def runtime_environment(found):
    """The distro Z Code runs in: the default one, else the first real one. Docker Desktop's own
    distros are never it, and no distro at all is a sentence, not a guess."""
    found = found or {}
    distros = [d for d in found.get("distros") or [] if not is_docker_desktop(d.get("name", ""))]
    for d in distros:
        if d.get("default"):
            return d, ""
    if distros:
        return distros[0], ""
    return None, MSG["no_distro"]


def installed_tools(settings, distro):
    """What was already installed into this distro, so it is installed once and reused."""
    raw = settings.value("env/installed/%s" % distro, "") or ""
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return []
    return sorted(x for x in data if isinstance(x, str)) if isinstance(data, list) else []


def install_once(settings, distro, tools):
    """The tools that still have to be installed, and the record updated. A second call with the
    same list returns nothing - the point of a runtime environment is that setup happens once."""
    have = set(installed_tools(settings, distro))
    todo = [t for t in (tools or []) if t not in have]
    if todo:
        settings.setValue("env/installed/%s" % distro,
                          json.dumps(sorted(have.union(todo)), ensure_ascii=False))
    return todo


def vm_route(vm):
    """How to reach a virtual machine: SSH to the address it was given, or nothing at all."""
    vm = vm or {}
    host = vm.get("hostname") or vm.get("ip") or ""
    if not host:
        return []
    user = vm.get("user") or ""
    target = "%s@%s" % (user, host) if user else host
    return ["ssh", "-p", str(vm.get("port", 22)), target]


# --- the chosen environment, for the two things a person does (row 298) --------------------
def current_environment(settings):
    """The environment saved as current, as a dict the rest of the app can use."""
    key = EnvStore(settings).current()
    if not key or ":" not in key:
        return {}
    kind, _, name = key.partition(":")
    env = {"kind": kind, "name": name}
    for saved in EnvStore(settings).load():
        if saved.get("kind") == kind and saved.get("name") == name:
            env.update(saved)
            break
    return env


def open_target(settings, path):
    """Where the file really is: a distro's file is opened through its share, everything else is
    left alone. With no environment chosen nothing is rewritten."""
    env = current_environment(settings)
    if not env:
        return path
    return reach_path(env, path)


def current_command_argv(settings, command):
    """The argv for a command in the current environment, or nothing when there is none."""
    env = current_environment(settings)
    if not env:
        return []
    return exec_argv(env, command)
