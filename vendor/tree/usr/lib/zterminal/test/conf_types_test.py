#!/usr/bin/env python3
"""Wrong-type and out-of-range config values must fall back to the default.

Each case writes a config.json, loads it through the app's own load_conf(),
and checks the value that comes back: right type, right range, and equal to
the default when the saved value could not be used.
"""
import json
import os
import subprocess
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)

CASES = [
    ("opacity", "abc", 100),
    ("opacity", 5000, 100),
    ("opacity", -50, 100),
    ("opacity", None, 100),
    ("zmodem", "yes", True),
    ("zmodem", 3, True),
    ("zmodem", [], True),
    ("font", 123, "Monospace 11"),
    ("bg_image", 42, ""),
    ("bg_image", None, ""),
    ("bookmarks", "x", []),
    ("language", 5, "en"),
    ("color_scheme", [], "Z Dark"),
    ("bg_dim", "a lot", 0),
    ("copy_on_select", "sure", False),
    # row 17: a saved null is not a choice, for every key the row lists.
    # 0.9.319/0.9.320 measured these against the real loader.
    ("zmodem", None, True),
    ("show_tabs", None, True),
    ("language", None, "en"),
    ("color_scheme", None, "Z Dark"),
    ("font", None, "Monospace 11"),
    ("bg_dim", None, 0),
    ("close_on_exit", None, True),
]

DRIVER = (
    "import json,sys;"
    "sys.path.insert(0, %r);"
    "import zterminal as z;"
    "c = z.load_conf();"
    "print(json.dumps({'value': c.get(%r)}))"
)


def run_case(key, bad, expect):
    d = tempfile.mkdtemp(prefix="ztconf-")
    cfg = os.path.join(d, ".config", "zterminal")
    os.makedirs(cfg)
    with open(os.path.join(cfg, "config.json"), "w") as f:
        json.dump({key: bad}, f)
    env = dict(os.environ, HOME=d, XDG_CONFIG_HOME=os.path.join(d, ".config"))
    p = subprocess.run([sys.executable, "-c", DRIVER % (APP, key)],
                       env=env, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        tail = (p.stderr.strip().splitlines() or [""])[-1]
        return False, "crashed: %s" % tail
    try:
        got = json.loads(p.stdout.strip().splitlines()[-1])["value"]
    except Exception:
        return False, "no value: %r" % (p.stdout[-200:],)
    ok = got == expect and type(got) is type(expect)
    return ok, "got %r expected %r" % (got, expect)


def main():
    red = 0
    for key, bad, expect in CASES:
        ok, note = run_case(key, bad, expect)
        if not ok:
            red += 1
        print("%s %s=%r -> %s" % ("PASS" if ok else "FAIL", key, bad, note))
    return _gate.finish("conf_types_test", len(CASES), red)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
