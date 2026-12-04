"""Real config-format awareness: docker-compose, Kubernetes, Terraform,
Ansible, crontab, .env.

detect() names the format from filename + content; validate() returns
structural problems as lint rows [(line0, col0, length, msg)].
Pure Python + PyYAML (already a hard dependency) - no new packages."""
import os
import re

YAML_KINDS = ("compose", "k8s", "ansible")


def detect(file_path, text):
    """Config kind for this buffer, or None."""
    name = os.path.basename(file_path or "").lower()
    if name.startswith(".env"):
        return "env"
    if name in ("crontab", "crontab.txt") or name.endswith(".cron"):
        return "crontab"
    if name.endswith(".tf"):
        return "terraform"
    if re.search(r"(^|/)(docker-)?compose([.-][^/]*)?\.ya?ml$", (file_path or "").lower()):
        return "compose"
    if name.endswith((".yaml", ".yml")):
        if re.search(r"^apiVersion:\s*\S+", text, re.M) and re.search(r"^kind:\s*\S+", text, re.M):
            return "k8s"
        if re.search(r"^-\s*(name:.*\n\s+)?hosts:", text, re.M) or re.search(r"^\s*-?\s*hosts:", text, re.M):
            return "ansible"
    return None


def _yaml_docs(text):
    import yaml
    try:
        return list(yaml.safe_load_all(text)), None
    except Exception as ex:
        mark = getattr(ex, "problem_mark", None)
        ln = mark.line if mark else 0
        return None, (ln, 0, 1, "YAML: " + str(ex).splitlines()[0])


def _v_compose(text):
    docs, err = _yaml_docs(text)
    if err:
        return [err]
    rows = []
    doc = next((d for d in docs if isinstance(d, dict)), None)
    if doc is None:
        return [(0, 0, 1, "compose: يجب أن يكون الملف YAML mapping | file must be a YAML mapping")]
    if "version" in doc:
        for i, l in enumerate(text.splitlines()):
            if re.match(r"^version:", l):
                rows.append((i, 0, 1, "compose: المفتاح version أُزيل من المواصفة | 'version' is obsolete, remove it"))
                break
    services = doc.get("services")
    if not isinstance(services, dict) or not services:
        rows.append((0, 0, 1, "compose: لا توجد services معرّفة | no 'services' mapping defined"))
        return rows
    svc_line = {}
    cur = None
    for i, l in enumerate(text.splitlines()):
        m2 = re.match(r"^  (\S[^:]*):\s*$", l)
        if re.match(r"^services:\s*$", l):
            cur = "services"
            continue
        if cur == "services" and m2:
            svc_line[m2.group(1)] = i
        elif re.match(r"^\S", l):
            cur = None
    for name, svc in services.items():
        ln = svc_line.get(str(name), 0)
        if not isinstance(svc, dict):
            rows.append((ln, 0, 1, f"compose: يجب أن تكون الخدمة '{name}' mapping | service must be a mapping"))
            continue
        if "image" not in svc and "build" not in svc:
            rows.append((ln, 0, 1, f"compose: الخدمة '{name}' تتطلب image أو build | service needs 'image' or 'build'"))
        for p in (svc.get("ports") or []):
            if not re.match(r"^(\d{1,5}:)?\d{1,5}(:\d{1,5})?(/\w+)?$", str(p)):
                rows.append((ln, 0, 1, f"compose: port غريب '{p}' | odd port mapping (expect host:container)"))
    return rows


_K8S_KINDS = {
    "Pod", "Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job", "CronJob",
    "Service", "Ingress", "IngressClass", "ConfigMap", "Secret", "Namespace",
    "PersistentVolume", "PersistentVolumeClaim", "StorageClass", "ServiceAccount",
    "Role", "ClusterRole", "RoleBinding", "ClusterRoleBinding", "NetworkPolicy",
    "HorizontalPodAutoscaler", "LimitRange", "ResourceQuota", "PodDisruptionBudget",
    "CustomResourceDefinition",
}


def _v_k8s(text):
    docs, err = _yaml_docs(text)
    if err:
        return [err]
    rows = []
    doc_starts = [i for i, l in enumerate(text.splitlines()) if l.startswith("---") ]
    for n, doc in enumerate(docs):
        if doc is None:
            continue
        ln = doc_starts[n - 1] + 1 if n > 0 and n - 1 < len(doc_starts) else 0
        if not isinstance(doc, dict):
            rows.append((ln, 0, 1, "k8s: يجب أن يكون كل document من نوع mapping | each document must be a mapping"))
            continue
        for key in ("apiVersion", "kind"):
            if key not in doc:
                rows.append((ln, 0, 1, f"k8s: ناقص {key} | missing required field '{key}'"))
        kind = doc.get("kind")
        if kind and kind not in _K8S_KINDS:
            rows.append((ln, 0, 1, f"k8s: kind غير مألوف '{kind}' | unknown kind (typo?)"))
        meta = doc.get("metadata")
        if not isinstance(meta, dict) or not meta.get("name"):
            rows.append((ln, 0, 1, "k8s: metadata.name مطلوب | metadata.name is required"))
    return rows


def _v_ansible(text):
    docs, err = _yaml_docs(text)
    if err:
        return [err]
    rows = []
    doc = next((d for d in docs if d is not None), None)
    if isinstance(doc, list):
        for play in doc:
            if isinstance(play, dict) and "hosts" not in play and any(
                    k in play for k in ("tasks", "roles", "handlers", "pre_tasks", "post_tasks")):
                rows.append((0, 0, 1, "ansible: play من غير hosts | play without 'hosts'"))
    elif isinstance(doc, dict):
        if "tasks" not in doc and "hosts" not in doc and "roles" not in doc:
            rows.append((0, 0, 1, "ansible: لا playbook ولا tasks باينة | neither a play nor a task list"))
    return rows


_TF_TOP = {"terraform", "provider", "resource", "data", "variable", "output",
           "locals", "module", "moved", "import", "check", "provisioner"}
_TF_HEAD = re.compile(r'^\s*(\w+)\s+("([^"]+)"\s+)?("([^"]+)"\s+)?\{\s*$')


def _v_terraform(text):
    rows = []
    depth = 0
    in_str = False
    for i, line in enumerate(text.splitlines()):
        code = re.sub(r"#.*$|//.*$", "", line)
        m = _TF_HEAD.match(code)
        if m and depth == 0:
            kind = m.group(1)
            if kind not in _TF_TOP:
                rows.append((i, 0, 1, f"terraform: بلوك غير مألوف '{kind}' | unknown top-level block"))
            if kind in ("resource", "data") and not (m.group(3) and m.group(5)):
                rows.append((i, 0, 1, f"terraform: {kind} يتطلب اسمين بين علامتي تنصيص | needs two quoted labels"))
            if kind in ("variable", "output", "provider", "module") and not m.group(3):
                rows.append((i, 0, 1, f"terraform: {kind} يتطلب اسمًا بين علامتي تنصيص | needs a quoted name"))
        j = 0
        while j < len(code):
            ch = code[j]
            if ch == '"' and (j == 0 or code[j - 1] != "\\"):
                in_str = not in_str
            elif not in_str:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth < 0:
                        rows.append((i, 0, 1, "terraform: قوس } زيادة | unmatched '}'"))
                        depth = 0
            j += 1
    if in_str:
        rows.append((len(text.splitlines()) - 1, 0, 1, 'terraform: علامة اقتباس غير مغلقة | unterminated string'))
    if depth > 0:
        rows.append((len(text.splitlines()) - 1, 0, 1, f"terraform: {depth} كتلة غير مغلقة | unclosed block(s), missing '}}'"))
    return rows


_ENV_LINE = re.compile(r"^(export\s+)?[A-Za-z_][A-Za-z0-9_]*=")


def _v_env(text):
    rows = []
    seen = {}
    for i, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if not _ENV_LINE.match(s):
            rows.append((i, 0, 1, ".env: السطر ليس بصيغة KEY=VALUE | line is not KEY=VALUE"))
            continue
        key = re.match(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)", s).group(1)
        if key in seen:
            rows.append((i, 0, 1, f".env: المفتاح '{key}' متكرر (أول مرة سطر {seen[key] + 1}) | duplicate key"))
        else:
            seen[key] = i
    return rows


def _v_crontab(text):
    from .cronpanel import valid_expr
    rows = []
    for i, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "=" in s and " " not in s.split("=")[0] and re.match(r"^[A-Za-z_]+\s*=", s):
            continue  # environment assignment like SHELL=/bin/bash
        if s.startswith("@"):
            expr = s.split()[0]
            cmd = s[len(expr):].strip()
        else:
            parts = s.split(None, 5)
            expr, cmd = " ".join(parts[:5]), (parts[5] if len(parts) > 5 else "")
        if not valid_expr(expr):
            rows.append((i, 0, 1, "crontab: الجدولة غلط | invalid schedule fields"))
        elif not cmd:
            rows.append((i, 0, 1, "crontab: لا يوجد أمر بعد الجدولة | no command after the schedule"))
    return rows


_VALIDATORS = {
    "compose": _v_compose,
    "k8s": _v_k8s,
    "ansible": _v_ansible,
    "terraform": _v_terraform,
    "env": _v_env,
    "crontab": _v_crontab,
}


def validate(kind, text):
    """Lint rows for a detected config kind; never raises."""
    try:
        return _VALIDATORS[kind](text)
    except Exception:
        return []
