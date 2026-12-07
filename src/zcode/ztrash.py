"""One trash for the whole app.

A file that is deleted from the notes library or from the file tree goes here
first, into a batch folder with a manifest, so it can be put back where it came
from. Nothing in this module imports Qt: the vault layer uses it too, and the
file tree and the notes page then share one trash and one undo.
"""
import json
import os
import shutil
import time

TRASH_ROOT = os.path.join(os.path.expanduser("~"), ".local", "share", "zcode", "trash")


def move(paths):
    """Move each path into a new batch folder under the trash, with a manifest.

    Returns the batch folder, or None when nothing could be moved.
    """
    when = time.strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(TRASH_ROOT, when)
    n = 1
    while os.path.isdir(bdir):
        n += 1
        bdir = os.path.join(TRASH_ROOT, "%s-%d" % (when, n))
    try:
        os.makedirs(bdir, exist_ok=True)
    except OSError:
        return None
    items = []
    for i, p in enumerate(paths, 1):
        src = os.path.abspath(p)
        dest = os.path.join(bdir, "%03d__%s" % (i, os.path.basename(src.rstrip("/")) or "item"))
        try:
            shutil.move(src, dest)
        except OSError:
            continue
        items.append({"path": src, "trash": dest})
    if not items:
        return None
    try:
        with open(os.path.join(bdir, "manifest.json"), "w") as fh:
            json.dump({"when": when, "items": items}, fh, indent=2)
    except OSError:
        pass
    return bdir


def newest():
    """(batch folder, manifest) of the newest batch that has not been undone yet."""
    if not os.path.isdir(TRASH_ROOT):
        return None, None
    dirs = sorted((d for d in os.listdir(TRASH_ROOT)
                   if os.path.isdir(os.path.join(TRASH_ROOT, d))), reverse=True)
    for d in dirs:
        bdir = os.path.join(TRASH_ROOT, d)
        mpath = os.path.join(bdir, "manifest.json")
        if not os.path.exists(mpath):
            continue
        try:
            with open(mpath) as fh:
                man = json.load(fh)
        except (OSError, ValueError):
            continue
        if not (man.get("items") or []):
            continue
        return bdir, man
    return None, None


def restore(bdir, man):
    """Put a batch back where it came from. Nothing at those paths is overwritten.

    Returns how many came back.
    """
    back = 0
    for it in man.get("items") or []:
        src, dst = it.get("trash"), it.get("path")
        if not src or not dst or not os.path.exists(src) or os.path.exists(dst):
            continue
        try:
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            shutil.move(src, dst)
            back += 1
        except OSError:
            pass
    try:
        os.rename(os.path.join(bdir, "manifest.json"),
                  os.path.join(bdir, "manifest.undone.json"))
    except OSError:
        pass
    return back
