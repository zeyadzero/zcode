"""Local secrets vault for Z Code.

One encrypted file, one master password. The password itself is never
stored: a key is derived from it with PBKDF2-SHA256 and a random salt, a
verifier hash of that key is kept so a wrong password can say "wrong
password", and the entries are encrypted with Fernet under the same key.
Only ciphertext ever reaches the disk.
"""

import base64
import hashlib
import hmac
import json
import os

ITERATIONS = 240000
VERIFIER_LABEL = b"zcode-vault-v1"


def default_path():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "zcode", "vault.enc")


def have_crypto():
    try:
        import cryptography.fernet  # noqa: F401
        return True
    except Exception:
        return False


def _key(password, salt):
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return base64.urlsafe_b64encode(dk), dk


def _verifier(dk):
    return hmac.new(dk, VERIFIER_LABEL, hashlib.sha256).hexdigest()


class VaultStore:
    """The encrypted container. Unlock once; it stays unlocked until locked."""

    def __init__(self, path=None):
        self.path = path or default_path()
        self._fernet = None
        self._dk = None
        self._salt = None
        self.entries = []
        self.last_error = ""

    def exists(self):
        return os.path.isfile(self.path)

    def locked(self):
        return self._fernet is None

    # -- opening -------------------------------------------------------
    def create(self, password):
        if self.exists():
            self.last_error = "a vault already exists at %s" % self.path
            return False
        if len(password or "") < 8:
            self.last_error = "the master password needs at least 8 characters"
            return False
        if not have_crypto():
            self.last_error = "the cryptography module is not available"
            return False
        from cryptography.fernet import Fernet
        self._salt = os.urandom(16)
        b64, dk = _key(password, self._salt)
        self._dk = dk
        self._fernet = Fernet(b64)
        self.entries = []
        return self.save()

    def unlock(self, password):
        if not self.exists():
            self.last_error = "there is no vault file yet"
            return False
        if not have_crypto():
            self.last_error = "the cryptography module is not available"
            return False
        from cryptography.fernet import Fernet, InvalidToken
        try:
            with open(self.path) as f:
                blob = json.load(f)
            salt = base64.b64decode(blob["salt"])
            b64, dk = _key(password, salt)
            if not hmac.compare_digest(_verifier(dk), str(blob.get("verifier", ""))):
                self.last_error = "wrong password"
                return False
            fernet = Fernet(b64)
            data = json.loads(fernet.decrypt(
                blob["token"].encode("ascii")).decode("utf-8"))
        except InvalidToken:
            self.last_error = "the vault file is damaged, or the password is wrong"
            return False
        except Exception as e:
            self.last_error = "the vault file could not be read (%s)" % e
            return False
        self._salt = salt
        self._dk = dk
        self._fernet = fernet
        self.entries = list(data.get("entries") or [])
        self.last_error = ""
        return True

    def lock(self):
        self._fernet = None
        self._dk = None
        self._salt = None
        self.entries = []

    # -- writing -------------------------------------------------------
    def save(self):
        if self._fernet is None or self._salt is None:
            return False
        try:
            d = os.path.dirname(self.path)
            if d:
                os.makedirs(d, exist_ok=True)
            blob = {
                "v": 1,
                "salt": base64.b64encode(self._salt).decode("ascii"),
                "verifier": _verifier(self._dk),
                "token": self._fernet.encrypt(json.dumps(
                    {"entries": self.entries}).encode("utf-8")).decode("ascii"),
            }
            tmp = self.path + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(blob, f)
            os.replace(tmp, self.path)
            self.last_error = ""
            return True
        except Exception as e:
            self.last_error = "could not write the vault file (%s)" % e
            return False

    # -- entries -------------------------------------------------------
    def names(self):
        return [e.get("name", "") for e in self.entries]

    def get(self, name):
        for e in self.entries:
            if e.get("name") == name:
                return e
        return None

    def add(self, name, value, note=""):
        name = (name or "").strip()
        if not name:
            self.last_error = "the entry needs a name"
            return False
        if name in self.names():
            self.last_error = "'%s' is already in the vault" % name
            return False
        self.entries.append({"name": name, "value": value, "note": note or ""})
        if not self.save():
            self.entries.pop()
            return False
        return True

    def update(self, old_name, new_name, value, note=""):
        new_name = (new_name or "").strip()
        if not new_name:
            self.last_error = "the entry needs a name"
            return False
        if new_name != old_name and new_name in self.names():
            self.last_error = "'%s' is already in the vault" % new_name
            return False
        e = self.get(old_name)
        if e is None:
            self.last_error = "'%s' is not in the vault" % old_name
            return False
        before = dict(e)
        e["name"], e["value"], e["note"] = new_name, value, note or ""
        if not self.save():
            e.clear()
            e.update(before)
            return False
        return True

    def remove(self, name):
        e = self.get(name)
        if e is None:
            self.last_error = "'%s' is not in the vault" % name
            return False
        self.entries.remove(e)
        if not self.save():
            self.entries.append(e)
            return False
        return True
