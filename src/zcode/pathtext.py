"""How a path is written on screen | شكل المسار على الشاشة.

Rows 435, 439 and the sweep after them: the same defect came back three times in three tabs --
a label printed the whole absolute home path (/home/<account>/...). One helper, used by every
label that shows a path, and the tooltip keeps the real path so nothing is hidden, only shortened.
Input fields (the explorer address bar, the working-folder boxes) keep the real path: they are the
value the app uses, not a caption.
"""
import os


def short_path(p, home=None):
    if not p:
        return p
    home = os.path.expanduser("~") if home is None else home
    try:
        ap = os.path.abspath(p)
        if home and home != "/" and os.path.commonpath([ap, home]) == home:
            return "~" + ap[len(home):]
    except (ValueError, OSError):
        pass
    return p
