"""JWT sign/verify: HMAC in pure stdlib, RSA/ECDSA/EdDSA through the openssl CLI.
No third-party dependencies. Keys come in as PEM text and are written to
chmod-600 temp files only for the duration of one openssl call."""
import base64
import hashlib
import hmac as hmac_mod
import json
import os
import stat
import subprocess
import tempfile
import time

ALGS = ["HS256", "HS384", "HS512", "RS256", "RS384", "RS512",
        "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"]

_HASH = {"256": hashlib.sha256, "384": hashlib.sha384, "512": hashlib.sha512}
_OSSL_DIGEST = {"256": "-sha256", "384": "-sha384", "512": "-sha512"}
_ES_SIZE = {"ES256": 32, "ES384": 48, "ES512": 66}


def b64e(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64d(s):
    s = s.strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def decode(token):
    """-> (header dict, payload dict, signature bytes, signing_input str)."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("a JWT has exactly 3 parts (got %d)" % len(parts))
    header = json.loads(b64d(parts[0]))
    payload = json.loads(b64d(parts[1]))
    return header, payload, b64d(parts[2]), parts[0] + "." + parts[1]


def encode(header, payload):
    return b64e(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        b64e(json.dumps(payload, separators=(",", ":")).encode())


def _write600(data, suffix=""):
    fd, path = tempfile.mkstemp(prefix="zcode-jwt-", suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    return path


def _ossl(args):
    r = subprocess.run(["openssl"] + args, capture_output=True, timeout=60)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace").strip()


# ---------- ECDSA DER <-> raw (JWS uses raw R||S) ----------
def der_to_raw(der, size):
    if len(der) < 8 or der[0] != 0x30 or der[2] != 0x02:
        raise ValueError("not a DER ECDSA signature")
    lr = der[3]
    r = der[4:4 + lr]
    i = 4 + lr
    if der[i] != 0x02:
        raise ValueError("not a DER ECDSA signature")
    ls = der[i + 1]
    s = der[i + 2:i + 2 + ls]
    r = r.lstrip(b"\x00").rjust(size, b"\x00")
    s = s.lstrip(b"\x00").rjust(size, b"\x00")
    return r + s


def raw_to_der(raw, size):
    if len(raw) != 2 * size:
        raise ValueError("raw signature must be %d bytes" % (2 * size))

    def _int(b):
        b = b.lstrip(b"\x00") or b"\x00"
        if b[0] & 0x80:
            b = b"\x00" + b
        return b"\x02" + bytes([len(b)]) + b

    body = _int(raw[:size]) + _int(raw[size:])
    return b"\x30" + bytes([len(body)]) + body


# ---------- signing ----------
def sign(alg, signing_input, key):
    """key: secret string for HS*, PEM private key text otherwise. -> signature bytes"""
    data = signing_input.encode("ascii")
    if alg.startswith("HS"):
        digest = _HASH[alg[2:]]
        if isinstance(key, str):
            key = key.encode("utf-8")
        return hmac_mod.new(key, data, digest).digest()
    if alg == "EdDSA":
        kp = _write600(key.encode(), ".pem")
        dp = _write600(data)
        sp = dp + ".sig"
        try:
            code, _o, err = _ossl(["pkeyutl", "-sign", "-inkey", kp, "-rawin",
                                   "-in", dp, "-out", sp])
            if code != 0:
                raise ValueError("openssl: " + err)
            return open(sp, "rb").read()
        finally:
            for p in (kp, dp, sp):
                if os.path.exists(p):
                    os.unlink(p)
    family, bits = alg[:2], alg[2:]
    kp = _write600(key.encode(), ".pem")
    dp = _write600(data)
    sp = dp + ".sig"
    try:
        args = ["dgst", _OSSL_DIGEST[bits], "-sign", kp, "-out", sp]
        if family == "PS":
            args += ["-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:-1"]
        args.append(dp)
        code, _o, err = _ossl(args)
        if code != 0:
            raise ValueError("openssl: " + err)
        sig = open(sp, "rb").read()
    finally:
        for p in (kp, dp, sp):
            if os.path.exists(p):
                os.unlink(p)
    if family == "ES":
        sig = der_to_raw(sig, _ES_SIZE[alg])
    return sig


def verify(alg, signing_input, signature, key):
    """-> (ok bool, error str). key: secret string or PEM public key text."""
    data = signing_input.encode("ascii")
    if alg.startswith("HS"):
        want = sign(alg, signing_input, key)
        return (hmac_mod.compare_digest(want, signature), "" if hmac_mod.compare_digest(want, signature) else "signature mismatch")
    kp = _write600(key.encode(), ".pem")
    dp = _write600(data)
    if alg.startswith("ES"):
        signature = raw_to_der(signature, _ES_SIZE[alg])
    sp = _write600(signature, ".sig")
    try:
        if alg == "EdDSA":
            code, _o, err = _ossl(["pkeyutl", "-verify", "-pubin", "-inkey", kp,
                                   "-rawin", "-in", dp, "-sigfile", sp])
            return code == 0, "" if code == 0 else "openssl: " + err
        args = ["dgst", _OSSL_DIGEST[alg[2:]], "-verify", kp, "-signature", sp]
        if alg.startswith("PS"):
            args += ["-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:-2"]
        args.append(dp)
        code, out, err = _ossl(args)
        ok = code == 0 and b"Verified OK" in out
        return ok, "" if ok else "openssl: " + (err or out.decode("utf-8", "replace"))
    finally:
        for p in (kp, dp, sp):
            if os.path.exists(p):
                os.unlink(p)


def encode_and_sign(alg, payload, key, kid=None):
    header = {"alg": alg, "typ": "JWT"}
    if kid:
        header["kid"] = kid
    si = encode(header, payload)
    return si + "." + b64e(sign(alg, si, key))


def expiry_info(payload, now=None):
    """Human status for exp/iat/nbf. -> list of (claim, text, is_bad)."""
    now = int(now if now is not None else time.time())
    out = []
    if "exp" in payload:
        left = int(payload["exp"]) - now
        out.append(("exp", ("expired %d min ago" % (-left // 60)) if left < 0
                    else ("expires in %d min" % (left // 60)), left < 0))
    if "nbf" in payload:
        early = int(payload["nbf"]) - now
        out.append(("nbf", ("not valid for %d more min" % (early // 60)) if early > 0
                    else "already valid", early > 0))
    if "iat" in payload:
        age = now - int(payload["iat"])
        out.append(("iat", "issued %d min ago" % (age // 60), False))
    return out


def gen_secret(nbytes=32):
    return b64e(os.urandom(nbytes))


def gen_keypair(alg):
    """openssl CLI generation. -> (private_pem, public_pem). Raises ValueError."""
    kp = _write600(b"", ".pem")
    pp = kp + ".pub"
    try:
        if alg.startswith("ES"):
            curve = {"ES256": "prime256v1", "ES384": "secp384r1", "ES512": "secp521r1"}[alg]
            code, _o, err = _ossl(["genpkey", "-algorithm", "EC",
                                   "-pkeyopt", "ec_paramgen_curve:" + curve, "-out", kp])
        elif alg == "EdDSA":
            code, _o, err = _ossl(["genpkey", "-algorithm", "ed25519", "-out", kp])
        else:  # RS / PS
            code, _o, err = _ossl(["genpkey", "-algorithm", "RSA",
                                   "-pkeyopt", "rsa_keygen_bits:2048", "-out", kp])
        if code != 0:
            raise ValueError("openssl: " + err)
        code, _o, err = _ossl(["pkey", "-in", kp, "-pubout", "-out", pp])
        if code != 0:
            raise ValueError("openssl: " + err)
        return open(kp).read(), open(pp).read()
    finally:
        for p in (kp, pp):
            if os.path.exists(p):
                os.unlink(p)
