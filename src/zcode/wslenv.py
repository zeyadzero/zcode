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
                  "on the next start. | مفيش توزيعة WSL متثبتة. ثبّت واحدة من ويندوز، وZ Code "
                  "هيلاقيها أول ما يفتح تاني."),
    "needs_admin_restart": ("Installing a distro needs an administrator and may need a restart. "
                            "Nothing is installed yet. | تثبيت التوزيعة محتاج صلاحية مدير وممكن "
                            "يحتاج إعادة تشغيل. مفيش حاجة اتثبتت لسه."),
    "env_unavailable": ("This environment is not available now: open it first, then pick it again. "
                        "| البيئة دي مش متاحة دلوقتي: افتحها الأول وبعدين اختارها تاني."),
    "docker_desktop_note": ("Docker Desktop is running on WSL, but its distros are Docker's own "
                            "and you cannot install into them. | Docker Desktop شغال على WSL، بس "
                            "التوزيعات بتاعته بتاعة Docker نفسه ومينفعش تثبّت جواها."),
    "no_vm_program": ("No virtual machine program was found (VirtualBox, VMware or Hyper-V). "
                      "| مفيش برنامج أجهزة وهمية موجود (VirtualBox أو VMware أو Hyper-V)."),
    "no_ssh_hosts": ("No SSH hosts were found in ~/.ssh/config. | مفيش خوادم SSH في ~/.ssh/config."),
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
