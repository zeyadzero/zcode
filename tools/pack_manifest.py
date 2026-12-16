#!/usr/bin/env python3
"""One manifest line per package, and a version number that can only be spent once.

Two different debs both reporting 0.9.323 are two different programs under one name: whoever
installs "0.9.323" cannot tell which one they got, and neither can we when a bug report comes in.
A version is spent once. This refuses to record a second build of a (name, version) that already
has a line with a different sha256, and exits non-zero without writing anything, so the packaging
script can delete the deb instead of shipping it.

    tools/pack_manifest.py --outdir dist --deb dist/z-code_3.92.39_all.deb --write
"""
import argparse, hashlib, json, os, subprocess, sys

MANIFEST = "PACKAGES.jsonl"


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def split_name(filename):
    """z-code_3.92.39_all.deb -> ("z-code", "3.92.39"); the version is the second field."""
    base = os.path.basename(filename)
    if base.endswith(".deb"):
        base = base[:-4]
    parts = base.split("_")
    if len(parts) < 2:
        return base, ""
    return parts[0], parts[1]


def load(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def commit_of():
    try:
        c = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.run(["git", "diff", "--quiet"], capture_output=True).returncode != 0
        return c + ("+dirty" if dirty else "")
    except Exception:
        return ""


def check(outdir, deb, write=False):
    """Returns (ok, message). ok=False means: do not ship this file."""
    name, version = split_name(deb)
    path = os.path.join(outdir, MANIFEST)
    sha, size = sha256_of(deb), os.path.getsize(deb)
    lines = load(path)
    same = [l for l in lines if l.get("name") == name and l.get("version") == version]
    if same:
        old = same[0]
        if old.get("sha256") == sha:
            return True, "%s %s already recorded with this sha256 (%d bytes) - same build" % (name, version, size)
        return False, ("REFUSED: %s %s is already recorded with sha256 %s (%s bytes), this file is %s (%d bytes).\n"
                       "A version is spent once: bump the version, or rebuild the same commit."
                       % (name, version, old.get("sha256"), old.get("size"), sha, size))
    if write:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"name": name, "version": version, "sha256": sha, "size": size,
                                 "commit": commit_of(), "file": os.path.basename(deb)},
                                ensure_ascii=False, sort_keys=True) + "\n")
        return True, "recorded %s %s sha256 %s (%d bytes)" % (name, version, sha, size)
    return True, "new %s %s sha256 %s (%d bytes) - not recorded (no --write)" % (name, version, sha, size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="dist")
    ap.add_argument("--deb", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    ok, msg = check(a.outdir, a.deb, a.write)
    print(msg)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
