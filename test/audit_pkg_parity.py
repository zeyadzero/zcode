"""The deb and the rpm are the same product - a claim, so measure it.

Same version, two packages, and nothing said they had to match. The rpm shipped the user guide as
PDFs while the deb shipped page images and the viewer reads images, so one package's guide worked
and the other's was empty. This compares the two payloads: every path in one and not the other, and
every path whose bytes differ. A difference passes only when packaging/PACKAGE-ALLOWANCES.txt names
it with a reason, so adding an allowance is a deliberate act somebody can review.

    python3 test/audit_pkg_parity.py --deb-dir /tmp/d --rpm-list /tmp/rpm-files.txt
"""
import argparse, fnmatch, hashlib, os, sys

ALLOW = os.path.join("packaging", "PACKAGE-ALLOWANCES.txt")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(root):
    out = {}
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(dirpath, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if rel.startswith("./"):
                rel = rel[2:]
            out[rel] = (os.path.getsize(p), sha(p))
    return out


def read_list(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            rel = parts[0]
            if rel.startswith("./"):
                rel = rel[2:]
            out[rel] = (int(parts[1]), parts[2])
    return out


def allowances(path=ALLOW):
    """[(glob, reason)] - a line without a reason is not an allowance."""
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [x.strip() for x in line.split("|", 1)]
            if len(parts) != 2 or not parts[1]:
                continue
            out.append((parts[0], parts[1]))
    return out


def allowed(rel, rules):
    for pat, reason in rules:
        if fnmatch.fnmatch(rel, pat):
            return reason
    return None


def compare(deb, rpm, rules):
    """Returns (problems, counts). A problem is (kind, path, detail)."""
    problems = []
    for rel in sorted(set(deb) - set(rpm)):
        if not allowed(rel, rules):
            problems.append(("only in deb", rel, "%d bytes" % deb[rel][0]))
    for rel in sorted(set(rpm) - set(deb)):
        if not allowed(rel, rules):
            problems.append(("only in rpm", rel, "%d bytes" % rpm[rel][0]))
    for rel in sorted(set(deb) & set(rpm)):
        if deb[rel][1] != rpm[rel][1] and not allowed(rel, rules):
            problems.append(("different bytes", rel, "%s vs %s" % (deb[rel][1][:12], rpm[rel][1][:12])))
    return problems, {"deb": len(deb), "rpm": len(rpm)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deb-dir")
    ap.add_argument("--rpm-dir")
    ap.add_argument("--rpm-list")
    ap.add_argument("--allowances", default=ALLOW)
    a = ap.parse_args()
    if not a.deb_dir or not (a.rpm_dir or a.rpm_list):
        print("need --deb-dir and one of --rpm-dir/--rpm-list")
        return 2
    deb = walk(a.deb_dir)
    rpm = walk(a.rpm_dir) if a.rpm_dir else read_list(a.rpm_list)
    rules = allowances(a.allowances)
    problems, counts = compare(deb, rpm, rules)
    print("deb %d files · rpm %d files · allowances %d" % (counts["deb"], counts["rpm"], len(rules)))
    for kind, rel, detail in problems[:40]:
        print("DIFF %-16s %s  %s" % (kind, rel, detail))
    if len(problems) > 40:
        print("... and %d more" % (len(problems) - 40))
    if problems:
        print("\n%d unexplained difference(s): the two packages are not the same product" % len(problems))
        return 1
    print("\nthe two packages carry the same files with the same bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
