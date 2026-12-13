# -*- coding: utf-8 -*-
"""Prepare a GitHub release for the auto-updater - and stop before publishing.

The updater downloads one asset by name and refuses to install without its
`.sha256` beside it (test/smoke_46_update_feed.py proves both). So a release is not
"attach the deb": it is the deb, the sha file that names it, and a tag the updater's
is_newer can read.

This script does the part that can be checked and writes the commands for the part
that publishes. It never publishes: the owner approves the repo and the files first.

    python3 tools/release_github.py zeyadzero/zcode 3.92.29
"""
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def current_version():
    with open(os.path.join(ROOT, "src", "zcode", "mainwindow.py"), encoding="utf-8") as f:
        return re.search(r'^CURRENT_VERSION = "([^"]+)"', f.read(), re.M).group(1)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    repo, version = argv[1].strip(), argv[2].strip()
    if "/" not in repo:
        print("the repo must be owner/name, got %r" % repo)
        return 2
    tree = current_version()
    if tree != version:
        print("the tree says %s and the release says %s - a release that disagrees with "
              "the app is the defect this check exists for" % (tree, version))
        return 1
    deb = os.path.join(ROOT, "dist", "z-code_%s_all.deb" % version)
    if not os.path.exists(deb):
        print("no deb at %s - build it first (./build_deb.sh)" % deb)
        return 1
    h = hashlib.sha256()
    with open(deb, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    digest = h.hexdigest()
    sha_path = deb + ".sha256"
    with open(sha_path, "w", encoding="utf-8") as f:
        f.write("%s  %s\n" % (digest, os.path.basename(deb)))
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"],
                           capture_output=True, text=True).stdout.strip()
    print("repo    : %s" % repo)
    print("version : %s (tree %s, commit %s%s)" % (version, tree, head,
                                                   ", DIRTY" if dirty else ""))
    print("asset   : %s (%d bytes)" % (os.path.basename(deb), os.path.getsize(deb)))
    print("sha256  : %s" % digest)
    print("sha file: %s" % sha_path)
    print("tag     : v%s" % version)
    print("")
    print("nothing was published. When the owner says go, these are the two commands:")
    print("")
    print("  gh release create v%s --repo %s --title \"Z Code %s\" --notes-file RELEASE.md \\" % (version, repo, version))
    print("      \"%s\" \"%s\"" % (deb, sha_path))
    print("")
    print("  gh release view v%s --repo %s --json tag_name,isDraft,isPrerelease,assets" % (version, repo))
    print("")
    print("A private repo makes the updater useless to anyone but its owner: "
          "releases/latest needs the repo to be readable.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
