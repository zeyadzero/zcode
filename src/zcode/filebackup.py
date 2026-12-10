"""Keep the file that is about to be overwritten as <name>.bak.

Zeyad's row: saving over a file from the editor had no way back -- the old bytes
were gone the moment the editor wrote. Same shape as canvasdoc.write(backup=True)
and linuxpanel, so the whole app keeps one habit instead of two.

The backup never blocks a save: if the copy cannot be made (read-only folder,
full disk, permission), the save goes ahead and the caller gets '' back.
"""
import os
import shutil


def backup_before_overwrite(path):
    """Copy `path` to `path + '.bak'`. Returns the backup path, or '' if there was
    nothing to keep (new file) or the copy failed."""
    if not path or not os.path.exists(path):
        return ""
    dst = path + ".bak"
    try:
        shutil.copy2(path, dst)
    except OSError:
        return ""
    return dst
