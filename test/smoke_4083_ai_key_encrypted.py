"""Row 225: the saved AI key is encrypted, and its key lives in the system keyring.

Ziyad's decision (ب) on 10 Dec: encrypt the key with a key from the OS keyring. The
settings file must hold ciphertext only -- the plaintext key must not appear anywhere
in it. On a machine with no working keyring the app says so out loud and stores the
key as it is, because ciphertext whose key sits next to it would be a false promise.

Runs with a fake keyring, so the check is about our code and not about whether this
box happens to run a Secret Service.
"""
import os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

bad = 0


def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


class FakeSettings(object):
    def __init__(self):
        self.d = {}

    def value(self, k, default=""):
        return self.d.get(k, default)

    def setValue(self, k, v):
        self.d[k] = v

    def remove(self, k):
        self.d.pop(k, None)

    def sync(self):
        pass


class FakeKeyring(object):
    def __init__(self):
        self.store = {}

    def get_password(self, service, user):
        return self.store.get((service, user))

    def set_password(self, service, user, pw):
        self.store[(service, user)] = pw


def install_keyring(working):
    kr = FakeKeyring() if working else None
    mod = types.ModuleType("keyring")
    backends = types.ModuleType("keyring.backends")
    failmod = types.ModuleType("keyring.backends.fail")

    class Fail(object):
        pass

    failmod.Keyring = Fail
    mod.get_keyring = lambda: (kr if working else Fail())
    sys.modules["keyring"] = mod
    sys.modules["keyring.backends"] = backends
    sys.modules["keyring.backends.fail"] = failmod
    return kr


import zcode.ai as ai

# read through getattr: on the code before this change these names do not exist, and the
# test should report every check that fails instead of stopping at the first AttributeError
ENC = getattr(ai, "ENC_ENTRY", "ai/api_key_enc")
PLAIN = getattr(ai, "PLAIN_ENTRY", "ai/api_key")
mode = getattr(ai, "storage_mode", lambda st: "plaintext")
SVC = getattr(ai, "KEYRING_SERVICE", "zcode-ai")
USR = getattr(ai, "KEYRING_USER", "api-key")

# 1) a machine with a working keyring: ciphertext on disk, plaintext nowhere
kr = install_keyring(True)
st = FakeSettings()
ok = ai.save_api_key(st, "sk-test-123")
ck(ok, "save reports success")
blob = repr(st.d)
ck("sk-test-123" not in blob, "the plaintext key is not in the settings file", blob[:80])
ck(ENC in st.d, "an encrypted entry was written")
ck(PLAIN not in st.d, "no plaintext entry is left beside it")
ck(ai.saved_api_key(st) == "sk-test-123", "the key reads back through the keyring")
ck(mode(st) == "encrypted", "the mode says encrypted", mode(st))
ck(kr.store.get((SVC, USR)), "the encryption key itself is in the keyring")

# 2) removing it clears both entries
ai.forget_api_key(st)
ck(not st.d, "forget removes the stored entry", repr(st.d)[:80])
ck(ai.saved_api_key(st) == "", "nothing reads back after forget")
ck(mode(st) == "none", "the mode says none")

# 3) a machine with no keyring: stored as it is, and the mode says plaintext
install_keyring(False)
st2 = FakeSettings()
ai.save_api_key(st2, "sk-test-456")
ck(st2.d.get(PLAIN) == "sk-test-456", "with no keyring the key is stored plainly")
ck(mode(st2) == "plaintext", "and the mode says plaintext, not encrypted", mode(st2))
ck(ai.saved_api_key(st2) == "sk-test-456", "the key still reads back")

# 4) a key stored before this change keeps working
st3 = FakeSettings()
st3.setValue(PLAIN, "sk-old-789")
ck(ai.saved_api_key(st3) == "sk-old-789", "a key saved the old way is still read")

print("%d checks, %d failed" % (13, bad))
sys.exit(1 if bad else 0)
