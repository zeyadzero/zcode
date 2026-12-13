"""Row 266: the app never repairs ownership behind the user's back.

Every package built before 3.92.12 carried its payload as uid 1000, and dpkg sets ownership
only on files it unpacks, so on a machine that installed one, files under the install path can
belong to that user. The postinst repairs them - but if the postinst never ran (a manual
unpack, a copied tree, a container build), the app used to keep working with the wrong owner
and said nothing.

The owner's decision (13 Dec, 08:08): no silent chown. Detect it, say exactly what is wrong,
and print the one command the user runs by hand. Nothing is changed here.
"""
import os

PATHS = ("/opt/z-code", "/usr/lib/zcode")


def wrong_owner(paths=PATHS, uid=0):
    """[(path, uid)] for the install paths that exist and are not owned by root."""
    out = []
    for p in paths:
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_uid != uid:
            out.append((p, st.st_uid))
    return out


def command(paths):
    """The single command that repairs it, for the user to run themselves."""
    return "sudo chown -R root:root " + " ".join(paths)


def notice(paths=PATHS, uid=0):
    """The one line to show, or '' when everything is already root-owned."""
    bad = wrong_owner(paths, uid)
    if not bad:
        return ""
    # three lines, each one copyable on its own: the user has to paste the command, and a
    # command broken across the middle of a path cannot be copied (owner, 13 Dec 08:17)
    what = ", ".join("%s (uid %d)" % (p, u) for p, u in bad)
    cmd = command([p for p, _u in bad])
    # the path sits alone on its own line and the uid rides on the first line, so the shape
    # of the message does not depend on how tight a space renders next to a bracket, and the
    # command can be copied whole (owner, 13 Dec 08:20)
    uids = sorted({u for _p, u in bad})
    paths = [p for p, _u in bad]
    uid_txt = ", ".join("uid %d" % u for u in uids)
    return ("Z Code is installed but owned by another user (%s). Nothing was changed.\n"
            "%s\n"
            "Run this yourself:\n"
            "%s" % (uid_txt, "\n".join(paths), cmd))
