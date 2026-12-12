"""Kotlin debugger adapter (3.75.0). fwcd/kotlin-debug-adapter 0.4.4 (bundled
from .i18n import T
in the package under data/kotlin-debug-adapter/, MIT license - see
data/kotlin-debug-adapter/LICENSE.txt) speaks DAP natively over stdio; this
thin stdio relay makes it look like every other Z Code adapter and rewrites
the generic launch request: the .kt file's Gradle/Maven project is built
first, then the file's facade class (package + NameKt) is debugged.

Needs a JDK (java) to run the adapter and Gradle or Maven to build the
project. Single loose .kt files cannot be resolved by the adapter without a
build system - a build.gradle(.kts) or pom.xml is required. The relay says so
plainly instead of failing silently."""
from .i18n import T   # every message in this module goes through T()
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading

KOTLIN_EXT = (".kt", ".kts")


def _data_root():
    from .adapters import root_for
    return root_for("kotlin-debug-adapter", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "kotlin-debug-adapter"))


def adapter_script():
    env = os.environ.get("ZC_KOTLIN_ADAPTER")
    if env and os.path.isfile(env) and os.access(env, os.X_OK):
        return env
    here = _look(os.path.join(_data_root(), "bin/kotlin-debug-adapter"))
    if here:
        return here
    fetched = _fetch()
    if fetched:
        here = _look(os.path.join(fetched, "bin/kotlin-debug-adapter"))
        if here:
            return here
    return shutil.which("kotlin-debug-adapter")


def _look(here):
    if not os.path.isfile(here):
        return None
    if not os.access(here, os.X_OK):
        try:
            os.chmod(here, 0o755)
        except OSError:
            pass
    return here if os.access(here, os.X_OK) else None


def _fetch():
    from .adapters import fetch_once
    return fetch_once("kotlin-debug-adapter")


def _fetch():
    from .adapters import fetch_once
    return fetch_once("kotlin-debug-adapter")


def java_path():
    if os.environ.get("ZC_JAVA"):
        return os.environ["ZC_JAVA"]
    jh = os.environ.get("JAVA_HOME")
    if jh:
        cand = os.path.join(jh, "bin", "java")
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return shutil.which("java")


def kotlin_available():
    return bool(adapter_script() and java_path())


def _project_root(path):
    """Nearest ancestor directory holding a Gradle or Maven build file."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        for f in ("build.gradle", "build.gradle.kts", "settings.gradle",
                  "settings.gradle.kts", "pom.xml"):
            if os.path.isfile(os.path.join(d, f)):
                return d
        nd = os.path.dirname(d)
        if nd == d:
            return None
        d = nd


def _main_class(source):
    """Facade class for a Kotlin file: (package.)CapitalizedFileNameKt."""
    pkg = ""
    try:
        with open(source, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.match(r"\s*package\s+([\w.]+)", line)
                if m:
                    pkg = m.group(1) + "."
                    break
    except OSError:
        pass
    base = os.path.splitext(os.path.basename(source))[0]
    base = base[:1].upper() + base[1:]
    return pkg + base + "Kt"


def build(root):
    """Build the debuggee's project (classes only). Raises RuntimeError with
    an honest message on failure."""
    if os.path.isfile(os.path.join(root, "pom.xml")) and not (
            os.path.isfile(os.path.join(root, "build.gradle")) or
            os.path.isfile(os.path.join(root, "build.gradle.kts"))):
        mvn = shutil.which("mvn")
        if not mvn:
            raise RuntimeError("Maven project but mvn not found (sudo apt install maven)")
        p = subprocess.run([mvn, "-q", "-DskipTests", "compile"],
                           cwd=root, capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            raise RuntimeError(T("mvn compile: | ترجمة mvn: ") + (p.stdout + p.stderr).strip()[-400:])
        return
    gradlew = os.path.join(root, "gradlew")
    if os.path.isfile(gradlew) and os.access(gradlew, os.X_OK):
        cmd = [gradlew]
    else:
        g = shutil.which("gradle")
        if not g:
            raise RuntimeError(
                "Gradle project but no gradlew wrapper and no gradle found "
                "(sudo apt install gradle)")
        cmd = [g]
    p = subprocess.run(cmd + ["compileKotlin", "-x", "test"],
                       cwd=root, capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        # compileKotlin fails in android/multiplatform setups; try plain build
        p = subprocess.run(cmd + ["build", "-x", "test"],
                           cwd=root, capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            raise RuntimeError(T("gradle build: | بناء gradle: ") + (p.stdout + p.stderr).strip()[-400:])


def _read_msg(f):
    n = None
    while True:
        line = f.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            n = int(line.split(b":", 1)[1])
    if n is None:
        return None
    return f.read(n)


def _write_msg(f, raw):
    f.write(b"Content-Length: %d\r\n\r\n" % len(raw))
    f.write(raw)
    f.flush()


def rewrite_launch(msg):
    """Rewrite a generic DAP launch request for the Kotlin adapter. Returns
    (raw_bytes, error) - exactly one is set."""
    a = msg.setdefault("arguments", {})
    source = a.get("program")
    root = _project_root(source or "")
    if not root:
        return None, ("Kotlin debugging needs a Gradle or Maven project: no "
                      "build.gradle(.kts) or pom.xml found above %s. "
                      % os.path.basename(source or ""))
    try:
        build(root)
    except Exception as ex:
        return None, str(ex)
    a["mainClass"] = _main_class(source)
    a["projectRoot"] = root
    a.pop("program", None)
    a.pop("console", None)
    a.pop("justMyCode", None)
    a.pop("stdio", None)
    a.pop("python", None)
    return json.dumps(msg).encode(), None


def main():
    exe = adapter_script()
    if not exe or not java_path():
        sys.exit(1)
    env = dict(os.environ)
    jh = env.get("JAVA_HOME")
    if not jh:
        jp = java_path()
        if jp and jp.endswith(os.path.join("bin", "java")):
            env["JAVA_HOME"] = os.path.dirname(os.path.dirname(jp))
    proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, env=env)
    out = sys.stdout.buffer
    inp = sys.stdin.buffer

    def down():
        try:
            while True:
                raw = _read_msg(proc.stdout)
                if raw is None:
                    break
                _write_msg(out, raw)
        finally:
            os._exit(0)

    threading.Thread(target=down, daemon=True).start()
    try:
        while True:
            raw = _read_msg(inp)
            if raw is None:
                break
            try:
                msg = json.loads(raw)
            except ValueError:
                msg = None
            if msg and msg.get("command") == "launch":
                raw, err = rewrite_launch(msg)
                if err:
                    _write_msg(out, json.dumps({
                        "seq": 0, "type": "response", "request_seq": msg.get("seq", 0),
                        "success": False, "command": "launch",
                        "message": err}).encode())
                    continue
            _write_msg(proc.stdin, raw)
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
