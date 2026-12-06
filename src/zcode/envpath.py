"""One PATH for everything Z Code starts.

The app, the terminal tabs and every command the Run button starts used to inherit only the
PATH the desktop launched them with. Tools that a login shell finds but a desktop launch does
not (snap, flatpak, /usr/local, ~/.dotnet, nvm, sdkman, ~/.cargo/bin, ~/.local/bin) were then
invisible to Z Code even though the user's own shell ran them fine. This module builds that
one list once, so the Run button, the terminal and the tool installer all see the same tools.
"""
import glob
import os


def extra_dirs():
    """Directories the desktop PATH usually misses, newest toolchain first."""
    home = os.path.expanduser("~")
    out = [os.path.join(home, ".local", "bin"),
           os.path.join(home, ".cargo", "bin"),
           os.path.join(home, ".dotnet"),
           os.path.join(home, ".dotnet", "tools"),
           "/usr/local/bin", "/usr/local/sbin",
           "/snap/bin",
           "/var/lib/flatpak/exports/bin",
           os.path.join(home, ".local", "share", "flatpak", "exports", "bin"),
           os.path.join(home, ".pyenv", "shims"),
           os.path.join(home, ".asdf", "shims"),
           os.path.join(home, ".local", "share", "mise", "shims"),
           os.path.join(home, ".bun", "bin"),
           os.path.join(home, ".deno", "bin")]
    # nvm keeps one directory per node version: newest first
    out.extend(sorted(glob.glob(os.path.join(home, ".nvm", "versions", "node", "*", "bin")),
                      reverse=True))
    for cand in ("java", "maven", "gradle", "kotlin", "scala", "sbt"):
        out.append(os.path.join(home, ".sdkman", "candidates", cand, "current", "bin"))
    return [d for d in out if d and os.path.isdir(d)]


def path_value(base=None):
    """The PATH to use: the extra directories first, then the inherited ones, no duplicates."""
    parts = extra_dirs()
    seen = set(parts)
    src = base if base is not None else os.environ.get("PATH", "")
    for p in src.split(os.pathsep):
        if p and p not in seen:
            seen.add(p)
            parts.append(p)
    return os.pathsep.join(parts)


def apply_to_environ():
    os.environ["PATH"] = path_value()
