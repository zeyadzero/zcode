"""Docker Compose helpers: find the compose file, read ${VAR} usage, compare with .env, and turn
docker compose's raw interpolation errors into a clear message (no network, no docker needed)."""
import os
import re
import shutil

COMPOSE_NAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?[?\-+])([^}]*))?\}")
ERR_RE = re.compile(r"required variable (\w+) is missing a value(?::\s*(.*))?")
WARN_RE = re.compile(r'The \\?"(\w+)\\?" variable is not set')


def find_compose_file(cwd):
    for n in COMPOSE_NAMES:
        p = os.path.join(cwd or "", n)
        if os.path.isfile(p):
            return p
    return None


def parse_env_file(path):
    out = {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.startswith("export "):
                    k = k[7:]
                out[k.strip()] = v.strip().strip("'\"")
    except OSError:
        pass
    return out


def env_example_path(cwd):
    for n in (".env.example", ".env.sample", "env.example", ".env.template"):
        p = os.path.join(cwd or "", n)
        if os.path.isfile(p):
            return p
    return None


def analyse(cwd):
    """-> dict(compose, has_env, example, required_missing[], blank_missing[], hint)."""
    comp = find_compose_file(cwd)
    res = {"compose": comp, "has_env": os.path.isfile(os.path.join(cwd or "", ".env")),
           "example": env_example_path(cwd), "required_missing": [], "blank_missing": []}
    if not comp:
        return res
    try:
        text = open(comp, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return res
    env = parse_env_file(os.path.join(cwd, ".env")) if res["has_env"] else {}
    for m in VAR_RE.finditer(text):
        name, op, _arg = m.group(1), m.group(2), m.group(3)
        have = (name in env and env[name] != "") or (name in os.environ and os.environ[name] != "")
        if have:
            continue
        if op in ("?", ":?"):
            if name not in res["required_missing"]:
                res["required_missing"].append(name)
        elif op is None:
            if name not in res["blank_missing"]:
                res["blank_missing"].append(name)
    return res


def create_env_from_example(cwd):
    """Copy .env.example -> .env (never overwrites). Returns (ok, message_pair)."""
    ex = env_example_path(cwd)
    dst = os.path.join(cwd, ".env")
    if os.path.exists(dst):
        return False, ".env already exists, not overwritten | .env موجود بالفعل ومتغيرش"
    if not ex:
        return False, "no .env.example in this folder | لا يوجد .env.example في المجلد"
    shutil.copyfile(ex, dst)
    os.chmod(dst, 0o600)
    return True, ("created .env from %s in %s: open it and fill the values | "
                  "أُنشئ .env من %s في %s: افتحه واملأ القيم") % (
        os.path.basename(ex), dst, os.path.basename(ex), dst)


def humanize(output, cwd=None):
    """Replace raw interpolation errors with a short explanation. Returns None when not applicable."""
    miss = []
    for m in ERR_RE.finditer(output or ""):
        if m.group(1) not in miss:
            miss.append(m.group(1))
    if not miss:
        for m in WARN_RE.finditer(output or ""):
            if m.group(1) not in miss:
                miss.append(m.group(1))
    if not miss:
        return None
    return miss


def is_empty_ps(output):
    lines = [l for l in (output or "").strip().splitlines() if l.strip() and not l.startswith("time=")]
    return len(lines) <= 1 and (not lines or lines[0].upper().startswith("NAME"))
