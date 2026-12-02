"""Bundled pure-Python dependencies (3.58).

The package ships DB drivers, debugpy, the Python language server and black
inside zcode/vendor, so one install is enough - nothing is pip-installed by
hand. System-installed copies always win; the bundled copy is a fallback that
is appended to the END of sys.path (and of PYTHONPATH for child processes)."""
import importlib
import os
import sys

VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")


def vendor_dir():
    return VENDOR if os.path.isdir(VENDOR) else None


def ensure_path():
    v = vendor_dir()
    if v and v not in sys.path:
        sys.path.append(v)
    return v


def use(name):
    """Import a module, falling back to the bundled copy. Raises ImportError."""
    try:
        return importlib.import_module(name)
    except ImportError:
        if ensure_path() is None:
            raise
        importlib.invalidate_caches()
        return importlib.import_module(name)


def available(name):
    """True when the module can be found (system or bundled) - without importing it."""
    import importlib.util
    try:
        if importlib.util.find_spec(name) is not None:
            return True
    except (ImportError, ValueError):
        pass
    v = vendor_dir()
    return bool(v and (os.path.isdir(os.path.join(v, name)) or os.path.isfile(os.path.join(v, name + ".py"))))


def child_env(extra=None):
    """Environment for helper processes (debug adapter, language server, black)
    so `python -m <tool>` finds the bundled copy when nothing else provides it."""
    env = dict(os.environ)
    v = vendor_dir()
    if v:
        cur = env.get("PYTHONPATH", "")
        parts = [p for p in cur.split(os.pathsep) if p]
        if v not in parts:
            parts.append(v)
        env["PYTHONPATH"] = os.pathsep.join(parts)
    if extra:
        env.update(extra)
    return env
