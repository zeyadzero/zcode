"""Stores and helpers for named sessions, snippets and folder sync
(0.9.24). No GTK here, so it is testable on its own.
Developed by Eng. Zeyad Hossam"""
import json
import os
import re
import stat
import tempfile
import time


def _slug(name):
    s = re.sub(r"[^\w\-. ]+", "_", (name or "").strip(), flags=re.UNICODE).strip(" .")
    return (s or "session")[:80]


def _private_write(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".w-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---------- named sessions ----------
def sessions_dir(base):
    return os.path.join(base, "named-sessions")


def save_named_session(base, name, tabs):
    """tabs: [{"title": str, "layout": serialized layout}]"""
    name = (name or "").strip()
    if not name:
        raise ValueError("a session needs a name")
    p = os.path.join(sessions_dir(base), _slug(name) + ".json")
    _private_write(p, {"name": name, "tabs": tabs, "format": 1})
    return p


def list_named_sessions(base):
    d = sessions_dir(base)
    out = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        j = json.load(fh)
                    out.append((j.get("name") or f[:-5], len(j.get("tabs") or [])))
                except Exception:
                    pass
    return out


def load_named_session(base, name):
    p = os.path.join(sessions_dir(base), _slug(name) + ".json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def delete_named_session(base, name):
    try:
        os.unlink(os.path.join(sessions_dir(base), _slug(name) + ".json"))
        return True
    except OSError:
        return False


# ---------- snippets ----------
def snippets_path(base):
    return os.path.join(base, "snippets.json")


def load_snippets(base):
    try:
        with open(snippets_path(base), encoding="utf-8") as f:
            j = json.load(f)
        return [{"name": str(x.get("name", "")), "text": str(x.get("text", ""))}
                for x in j if isinstance(x, dict) and x.get("name")]
    except Exception:
        return []


def save_snippet(base, name, text):
    name = (name or "").strip()
    if not name:
        raise ValueError("a snippet needs a name")
    cur = [s for s in load_snippets(base) if s["name"] != name]
    cur.append({"name": name, "text": text})
    cur.sort(key=lambda s: s["name"].lower())
    _private_write(snippets_path(base), cur)


def delete_snippet(base, name):
    cur = load_snippets(base)
    new = [s for s in cur if s["name"] != name]
    if len(new) != len(cur):
        _private_write(snippets_path(base), new)
        return True
    return False


# ---------- folder sync (upload only, never deletes) ----------
def manifest_path(base):
    return os.path.join(base, "sync-manifest.json")


def load_manifest(base, host):
    """{remote_path: [size, mtime]} of what this machine last uploaded to host."""
    try:
        with open(manifest_path(base), encoding="utf-8") as f:
            return dict((json.load(f).get(host) or {}))
    except Exception:
        return {}


def save_manifest(base, host, entries):
    try:
        with open(manifest_path(base), encoding="utf-8") as f:
            allm = json.load(f)
    except Exception:
        allm = {}
    allm[host] = entries
    _private_write(manifest_path(base), allm)


def record_uploads(manifest, uploads):
    """Remember each uploaded file's local size and mtime."""
    for lf, rf, _sz in uploads:
        try:
            st = os.stat(lf)
            manifest[rf] = [st.st_size, int(st.st_mtime), st.st_size, int(time.time())]
        except OSError:
            pass
    return manifest


def plan_sync(local_root, remote_root, remote_ls, max_files=5000, manifest=None):
    """Compare a local folder with a remote one. remote_ls(path) ->
    [(name, is_dir, size, mtime)]. Returns (uploads, mkdirs, skipped):
    uploads = [(local_path, remote_path, size)] for files that are missing
    remotely, differ in size, or are newer locally by more than 2 seconds.
    Nothing is ever deleted on either side."""
    uploads, mkdirs, skipped = [], [], 0
    stack = [(local_root, remote_root)]
    seen = 0
    while stack:
        lp, rp = stack.pop()
        try:
            rem = {r[0]: r for r in remote_ls(rp)}
        except Exception:
            rem = {}
            mkdirs.append(rp)
        try:
            names = sorted(os.listdir(lp))
        except OSError:
            continue
        for n in names:
            lf = os.path.join(lp, n)
            rf = rp.rstrip("/") + "/" + n
            try:
                st = os.lstat(lf)
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode):
                skipped += 1
                continue
            if stat.S_ISDIR(st.st_mode):
                if n not in rem:
                    mkdirs.append(rf)
                stack.append((lf, rf))
                continue
            if not stat.S_ISREG(st.st_mode):
                skipped += 1
                continue
            seen += 1
            if seen > max_files:
                skipped += 1
                continue
            r = rem.get(n)
            mf = (manifest or {}).get(rf)
            if r is None or r[1] or r[2] != st.st_size:
                uploads.append((lf, rf, st.st_size))
            elif mf is not None:
                # we uploaded it before: only a local change counts
                if mf[0] != st.st_size or mf[1] != int(st.st_mtime):
                    uploads.append((lf, rf, st.st_size))
            elif r[3] and st.st_mtime > r[3] + 61:
                # never uploaded by us: remote ls times are whole minutes
                uploads.append((lf, rf, st.st_size))
    return uploads, mkdirs, skipped


# ---- snippet variables: {{name}} or {{name:default}} ----
_VAR_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::([^{}]*))?\}\}")


def snippet_vars(text):
    """Ordered, unique [(name, default)] of the {{vars}} in a snippet."""
    seen, out = set(), []
    for m in _VAR_RE.finditer(text):
        if m.group(1) not in seen:
            seen.add(m.group(1))
            out.append((m.group(1), m.group(2) or ""))
    return out


def fill_snippet(text, values):
    """Replace every {{name}} with its value (falls back to the default). A
    value never carries a line break: that could run extra commands."""
    def sub(m):
        v = values.get(m.group(1))
        if v is None or v == "":
            v = m.group(2) or ""
        return str(v).replace("\r", " ").replace("\n", " ")
    return _VAR_RE.sub(sub, text)


def plan_sync2(local_root, remote_root, remote_ls, manifest=None, two_way=True, max_files=5000):
    """Two-way, conflict-detecting plan. remote_ls(path) -> [(name, is_dir, size, mtime)].
    Returns a dict:
      uploads   [(local, remote, size)]  changed only locally (or new locally)
      downloads [(remote, local, size)]  new on the remote, or changed only there (two_way)
      conflicts [(local, remote, size)]  changed on BOTH sides since our last upload
                                         (or remote clearly newer with no baseline)
      mkdirs    remote folders to create; lmkdirs local folders to create
      skipped   links and special files
    NOTHING is ever deleted or overwritten by the plan: conflicts are only listed.
    Remote change since our upload = remote size differs from what we uploaded, or remote
    mtime is more than 2 minutes after the upload (a skewed clock can hide or fake this)."""
    man = manifest or {}
    uploads, downloads, conflicts, mkdirs, lmkdirs, skipped = [], [], [], [], [], 0
    stack = [(local_root, remote_root, True)]
    seen = 0
    loops = 0
    while stack:
        lp, rp, rexists = stack.pop()
        loops += 1
        if loops > 20000:
            break
        rem = {}
        if rexists:
            try:
                rem = {r[0]: r for r in remote_ls(rp)}
            except Exception:
                rem = {}
                mkdirs.append(rp)
        try:
            names = sorted(os.listdir(lp))
        except OSError:
            names = []
        lset = set(names)
        for n in names:
            lf = os.path.join(lp, n)
            rf = rp.rstrip("/") + "/" + n
            try:
                st = os.lstat(lf)
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode):
                skipped += 1
                continue
            if stat.S_ISDIR(st.st_mode):
                if n not in rem or not rem[n][1]:
                    mkdirs.append(rf)
                stack.append((lf, rf, bool(n in rem and rem[n][1])))
                continue
            if not stat.S_ISREG(st.st_mode):
                skipped += 1
                continue
            seen += 1
            if seen > max_files:
                skipped += 1
                continue
            r = rem.get(n)
            mf = man.get(rf)
            if r is None or r[1]:
                uploads.append((lf, rf, st.st_size))
                continue
            if mf is not None:
                local_changed = (mf[0] != st.st_size or mf[1] != int(st.st_mtime))
                rsize = mf[2] if len(mf) > 2 else mf[0]
                up_at = mf[3] if len(mf) > 3 else None
                remote_changed = (r[2] != rsize) or bool(up_at and r[3] and r[3] > up_at + 120)
                if local_changed and remote_changed:
                    conflicts.append((lf, rf, st.st_size))
                elif local_changed:
                    uploads.append((lf, rf, st.st_size))
                elif remote_changed and two_way:
                    downloads.append((rf, lf, r[2]))
            else:
                # no baseline (never synced by us): same size = same; otherwise the newer side
                # wins only when it is clearly newer, else it is a conflict
                if r[2] == st.st_size:
                    continue
                if r[3] and r[3] > st.st_mtime + 61:
                    conflicts.append((lf, rf, st.st_size))
                elif r[3] and st.st_mtime > r[3] + 61:
                    uploads.append((lf, rf, st.st_size))
                else:
                    conflicts.append((lf, rf, st.st_size))
        if two_way:
            for n, r in sorted(rem.items()):
                if n in lset or n in (".", ".."):
                    continue
                lf = os.path.join(lp, n)
                rf = rp.rstrip("/") + "/" + n
                if r[1]:
                    lmkdirs.append(lf)
                    stack.append((lf, rf, True))
                else:
                    downloads.append((rf, lf, r[2]))
    return {"uploads": uploads, "downloads": downloads, "conflicts": conflicts,
            "mkdirs": mkdirs, "lmkdirs": lmkdirs, "skipped": skipped}


def keep_both_name(remote_path, stamp=None):
    """Where the local copy goes when 'keep both' resolves a conflict."""
    stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
    d, n = os.path.split(remote_path)
    root, ext = os.path.splitext(n)
    return "%s/%s.local-%s%s" % (d.rstrip("/"), root, stamp, ext)
