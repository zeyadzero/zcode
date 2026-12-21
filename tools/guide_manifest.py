#!/usr/bin/env python3
"""Row 530: the guide that ships inside the package has to be the guide of this build.

The package carried a 3.91.0 guide inside a 3.92.43 build, and nothing refused it: the old
check only asked whether a guide file existed. This writes a manifest from the guide sources
themselves (version read out of the guide's own cover, sha of every source file) and a --check
that fails when the manifest, the sources and CURRENT_VERSION disagree.

  python3 tools/guide_manifest.py --write   # after the guide is regenerated
  python3 tools/guide_manifest.py --check   # exits 1 on any disagreement
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GDIR = os.path.join(HERE, "src", "zcode", "data", "guide")
MANIFEST = os.path.join(GDIR, "MANIFEST.json")
MW = os.path.join(HERE, "src", "zcode", "mainwindow.py")
VER_RE = re.compile(r"CURRENT_VERSION\s*=\s*[\"']([0-9][0-9.]*)[\"']")
COVER_RE = re.compile(r"(?:الإصدار|Version)\s*([0-9]+\.[0-9]+\.[0-9]+)")


def current_version():
    txt = open(MW, encoding="utf-8").read()
    m = VER_RE.search(txt)
    if not m:
        sys.exit("REFUSED: CURRENT_VERSION is not in %s" % MW)
    return m.group(1)


def guide_version(path):
    """The version the guide itself prints on its cover, not a number someone typed."""
    try:
        out = subprocess.run(["pdftotext", "-f", "1", "-l", "1", path, "-"],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception as exc:                       # pdftotext missing is not a pass
        sys.exit("REFUSED: cannot read the guide cover (%s)" % exc)
    out = re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", out)   # bidi marks sit between the word and the number
    m = COVER_RE.search(out)
    return m.group(1) if m else None


def sources():
    out = {}
    for name in sorted(os.listdir(GDIR)):
        if not name.lower().endswith(".pdf"):
            continue
        path = os.path.join(GDIR, name)
        out[name] = {"sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
                     "version": guide_version(path),
                     "bytes": os.path.getsize(path)}
    return out


def write():
    data = {"build_version_at_write": current_version(), "sources": sources()}
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print("wrote %s: build %s, %d source file(s)" % (MANIFEST, data["build_version_at_write"],
                                                     len(data["sources"])))
    for name, s in data["sources"].items():
        print("  %-28s version %s  sha %s" % (name, s["version"], s["sha256"][:8]))


MANIFEST_EXPORT = os.path.join(GDIR, "guide_manifest.json")


def exported():
    """The manifest the guide export writes next to the pages: the version it printed on the
    cover and how many page images it produced. A folder with fewer images than the manifest
    promises is a failure, not a warning (owner, 21 Dec 13:23)."""
    if not os.path.exists(MANIFEST_EXPORT):
        return None
    try:
        return json.load(open(MANIFEST_EXPORT, encoding="utf-8"))
    except Exception as exc:
        return {"_error": str(exc)}


def check_exported(data, cv, fails):
    """The export manifest is the authority when it is there. It carries sections.zcode:
    the version printed on the cover, the page width, and how many images each language
    produced. Only sections.zcode is read: an app-wide width field once carried another
    product's 827 px and would have compared the wrong number (owner, 21 Dec 14:04)."""
    if data is None:
        return False
    if "_error" in data:
        fails.append("guide_manifest.json cannot be read: %s" % data["_error"])
        return True
    sec = ((data.get("sections") or {}).get("zcode") or {})
    if not sec:
        fails.append("guide_manifest.json has no sections.zcode")
        return True
    ver = str(sec.get("version", "")).strip()
    if not ver:
        fails.append("sections.zcode carries no version")
    elif ver != cv:
        fails.append("sections.zcode says version %s, this build is %s" % (ver, cv))
    width = sec.get("page_width_px")
    for lang, info in sorted((sec.get("languages") or {}).items()):
        if not isinstance(info, dict):
            continue
        folder = os.path.join(GDIR, "zcode-%s" % lang)
        if not os.path.isdir(folder):
            fails.append("%s: no image folder at %s" % (lang, folder))
            continue
        files = [f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".jpeg"))]
        want = info.get("image_pages")
        if want is None:
            fails.append("%s: sections.zcode promises no image count" % lang)
        elif len(files) != int(want):
            fails.append("%s: the manifest promises %s page images, the folder has %d"
                         % (lang, want, len(files)))
        iw = info.get("image_width_px")
        if iw is not None and width is not None and int(iw) != int(width):
            fails.append("%s: image_width_px %s disagrees with page_width_px %s"
                         % (lang, iw, width))
    return True



def stale_pdfs(fails):
    """Any PDF still sitting in data/guide must not be older than the export manifest: an old
    guide next to the new one is the exact defect this row is about, and it would make the gate
    read the wrong cover the day the manifest goes missing (owner, 21 Dec 14:10)."""
    if not os.path.exists(MANIFEST_EXPORT):
        return
    stamp = os.path.getmtime(MANIFEST_EXPORT)
    for name in sorted(os.listdir(GDIR)):
        if not name.lower().endswith(".pdf"):
            continue
        path = os.path.join(GDIR, name)
        if os.path.getmtime(path) < stamp - 1:
            fails.append("%s is older than guide_manifest.json: the export is %s, this file is %s"
                         % (name, time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp)),
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))))


def check():
    fails = []
    cv = current_version()
    stale_pdfs(fails)
    if check_exported(exported(), cv, fails):
        for line in fails:
            print("FAIL " + line)
        print("guide gate: %s" % ("0 failed" if not fails else "%d failed" % len(fails)))
        return 1 if fails else 0
    if not os.path.exists(MANIFEST):
        fails.append("no manifest: the guide has never been checked against this build")
        data = None
    else:
        data = json.load(open(MANIFEST, encoding="utf-8"))
    now = sources()
    cv = current_version()
    if data:
        if not now:
            fails.append("no guide sources in %s" % GDIR)
        for name, s in now.items():
            got = (data.get("sources") or {}).get(name)
            if not got:
                fails.append("%s is not in the manifest (a source changed without a --write)" % name)
                continue
            if got.get("sha256") != s["sha256"]:
                fails.append("%s changed since the manifest (sha %s, manifest %s)"
                             % (name, s["sha256"][:8], (got.get("sha256") or "")[:8]))
            if s["version"] is None:
                fails.append("%s: the cover prints no version" % name)
            elif s["version"] != cv:
                fails.append("%s prints version %s, this build is %s"
                             % (name, s["version"], cv))
    for line in fails:
        print("FAIL " + line)
    print("guide gate: %s" % ("0 failed" if not fails else "%d failed" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
        sys.exit(0)
    if "--check" in sys.argv:
        sys.exit(check())
    sys.exit("usage: guide_manifest.py --write|--check")
