"""AI assistant core (3.83.0). Provider-agnostic, stdlib only.

The user's own provider, their own key. The key is held in memory for the
session and, when the user presses Save in the AI settings dialog, stored in
this machine's local settings (ai/api_key) so the next launch finds it. It is
never written into the code or a log. Provider, base URL and model are
preferences (not secrets) and persist the same way.

Supported providers:
  - "openai":    OpenAI-compatible POST {base}/v1/chat/completions
                 (OpenAI, OpenRouter, Ollama, LM Studio, any compatible API)
  - "anthropic": POST {base}/v1/messages with x-api-key
"""
import json
import os
import time
import urllib.error
import urllib.request

PROVIDERS = ("openrouter", "openai", "anthropic", "custom")

DEFAULTS = {
    # OpenRouter is first because it is the one provider Zeyad's own free key
    # covers: its /api/v1/chat/completions is OpenAI-compatible, and every id
    # in FREE_MODELS ends in ":free", so a chat costs $0.
    "openrouter": ("https://openrouter.ai/api", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    "openai": ("https://api.openai.com", "gpt-4o-mini"),
    "anthropic": ("https://api.anthropic.com", "claude-sonnet-4-5"),
    "custom": ("http://localhost:11434", ""),
}

# The free tier, as the key itself reports it. Any id ending in ":free" is $0;
# the first one is the model the key was tested with on 2026-12-09.
FREE_MODELS = (
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "meta/muse-ember-1.1:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "liquid/lfm-3-1.7b:free",
    "particle-ai/particle-1:free",
    "recursive/flint-v1.1:free",
    "scaledown/toolcall:free",
    "openrouter/free",
)


def free_models():
    """Model ids that cost nothing on this provider (OpenRouter's free tier)."""
    return list(FREE_MODELS)


# the key for this session: empty until local settings, ZC_AI_KEY, or the dialog fills it
_SESSION_KEY = [""]


def set_api_key(key):
    _SESSION_KEY[0] = key or ""


def api_key():
    return _SESSION_KEY[0]


def has_api_key():
    return bool(_SESSION_KEY[0].strip())


def clear_api_key():
    _SESSION_KEY[0] = ""


KEYRING_SERVICE = "zcode-ai"
KEYRING_USER = "api-key"
ENC_ENTRY = "ai/api_key_enc"
PLAIN_ENTRY = "ai/api_key"


def _keyring():
    """The OS keyring, or None when this machine has no working one.

    A keyring that exists but has no backend (keyring.backends.fail) is the same
    as none: asking it to store a key raises NoKeyringError. Saying "encrypted"
    while that happens would be a promise the machine cannot keep.
    """
    try:
        import keyring
        from keyring.backends.fail import Keyring as _Fail
        kr = keyring.get_keyring()
        if kr is None or isinstance(kr, _Fail):
            return None
        return kr
    except Exception:
        return None


def _fernet_from_keyring():
    """The Fernet that encrypts the stored key, built from a key held in the keyring.

    The key is created once, on the first Save, and never leaves the keyring: the
    settings file gets ciphertext only. Returns (fernet, None) or (None, reason).
    """
    try:
        import base64
        from cryptography.fernet import Fernet
    except Exception:
        return None, "cryptography module missing"
    kr = _keyring()
    if kr is None:
        return None, "no keyring backend on this machine"
    try:
        secret = kr.get_password(KEYRING_SERVICE, KEYRING_USER)
        if not secret:
            secret = Fernet.generate_key().decode("ascii")
            kr.set_password(KEYRING_SERVICE, KEYRING_USER, secret)
        return Fernet(secret.encode("ascii") if isinstance(secret, str) else secret), None
    except Exception as e:
        return None, "keyring refused: %s" % e


def storage_mode(st):
    """How the key on disk is protected right now: "encrypted", "plaintext" or "none".

    The settings dialog shows this, so a machine without a keyring says so instead
    of quietly writing the key in the clear.
    """
    try:
        enc = st.value(ENC_ENTRY, "") or ""
        plain = st.value(PLAIN_ENTRY, "") or ""
    except Exception:
        enc = plain = ""
    if enc:
        return "encrypted"
    if plain:
        return "plaintext"
    return "none"


def saved_api_key(st):
    """The key stored in local settings, or "" (the environment is not consulted).

    An encrypted entry is decrypted with the keyring; a plaintext one (written before
    this, or on a machine with no keyring) is read as it is, so nothing that already
    works stops working.
    """
    try:
        enc = st.value(ENC_ENTRY, "") or ""
    except Exception:
        enc = ""
    if enc:
        f, _why = _fernet_from_keyring()
        if f is not None:
            try:
                return f.decrypt(enc.encode("utf-8") if isinstance(enc, str) else enc).decode("utf-8").strip()
            except Exception:
                return ""
        return ""
    try:
        v = st.value(PLAIN_ENTRY, "") or ""
    except Exception:
        v = ""
    return v.strip() if isinstance(v, str) else ""


def save_api_key(st, key):
    """Store the key the user typed and pressed Save on.

    Writes only the ai/api_key entry of the app's own settings file, and only
    when the user pressed Save in the settings dialog. Nothing else in this
    module writes a key.
    """
    key = (key or "").strip()
    if not key:
        return False
    f, _why = _fernet_from_keyring()
    if f is not None:
        st.setValue(ENC_ENTRY, f.encrypt(key.encode("utf-8")).decode("ascii"))
        try:
            st.remove(PLAIN_ENTRY)
        except Exception:
            pass
    else:
        # no keyring on this machine: the key is stored as it is, and the dialog says
        # so out loud. Storing ciphertext whose key sits next to it would be worse.
        st.setValue(PLAIN_ENTRY, key)
    st.sync()
    set_api_key(key)
    return True


def forget_api_key(st):
    """Remove the stored key, after the user cleared the field and confirmed."""
    try:
        st.remove(ENC_ENTRY)
        st.remove(PLAIN_ENTRY)
        st.sync()
    except Exception:
        pass
    clear_api_key()


def key_from_settings(st):
    """Read a key the user put in local settings. Reading only.

    Order: the ZC_AI_KEY environment variable, then the stored key -- encrypted
    with a key from the system keyring when the machine has one, plaintext in the
    settings file when it does not. Nothing here writes: save_api_key() is the
    single place that stores a key, and only after the user pressed Save.
    """
    env = (os.environ.get("ZC_AI_KEY") or "").strip()
    if env:
        return env, "env"
    v = saved_api_key(st)
    return v, ("settings" if v else "")


def load_key_from_settings(st):
    """Fill the session key from local settings when the session has none.

    Returns "session", "env", "settings" or "" (nothing found).
    """
    if has_api_key():
        return "session"
    k, src = key_from_settings(st)
    if k:
        set_api_key(k)
    return src


def get_provider(st):
    p = st.value("ai/provider", "openrouter")
    return p if p in PROVIDERS else "openrouter"


def set_provider(st, p):
    if p in PROVIDERS:
        st.setValue("ai/provider", p)


def get_base_url(st):
    p = get_provider(st)
    return st.value("ai/base_url", DEFAULTS[p][0])


def set_base_url(st, url):
    st.setValue("ai/base_url", (url or "").strip().rstrip("/"))


def get_model(st):
    p = get_provider(st)
    return st.value("ai/model", DEFAULTS[p][1])


def set_model(st, model):
    st.setValue("ai/model", (model or "").strip())


CHAT_FILE = os.path.expanduser("~/.zcode/ai_last_chat.json")
ATTACH_KEY = "ai/attach_file"


def attach_enabled(st):
    """Is sending the file being edited turned on? Off unless the user says so."""
    v = st.value(ATTACH_KEY, False)
    return v is True or str(v).lower() in ("true", "1")


def set_attach(st, on):
    st.setValue(ATTACH_KEY, bool(on))


def save_chat(messages, transcript):
    """Keep the last conversation so it survives a restart. The API key is
    never part of it: it lives in memory only."""
    try:
        d = os.path.dirname(CHAT_FILE)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(CHAT_FILE, "w", encoding="utf-8") as f:
            json.dump({"messages": messages, "transcript": transcript,
                       "saved": time.strftime("%Y-%m-%d %H:%M:%S")},
                      f, ensure_ascii=False)
        return True
    except (OSError, TypeError, ValueError):
        return False


def load_chat():
    """The saved conversation, or None when there is none to restore."""
    try:
        with open(CHAT_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        return None
    return data


class Cancel:
    """Set .stopped to true to stop a streaming reply at the next chunk."""

    def __init__(self):
        self.stopped = False


# Context budget. A provider rejects a conversation that is too long, and its
# error does not say which part was too long, so the panel trims before it sends.
# Characters are the measure because a real tokenizer would need a dependency:
# about 4 characters per token for English, fewer for Arabic, so this is an
# estimate and the wording says "about".
CHARS_PER_TOKEN = 4
DEFAULT_MAX_TOKENS = 12000


def get_max_tokens(st):
    """The conversation budget in tokens, from settings, with a sane default."""
    try:
        n = int(st.value("ai/max_tokens", DEFAULT_MAX_TOKENS))
    except (TypeError, ValueError):
        return DEFAULT_MAX_TOKENS
    return n if n >= 500 else DEFAULT_MAX_TOKENS


def estimate_tokens(messages):
    """About how many tokens a conversation costs, by character count."""
    chars = sum(len((m.get("content") or "")) for m in messages)
    return chars // CHARS_PER_TOKEN


def fit_messages(messages, max_tokens=DEFAULT_MAX_TOKENS, keep_last=2):
    """Drop the oldest turns until the conversation fits the budget.

    Returns (kept, dropped). The system prompt always stays, and so do the
    newest keep_last turns: a cut question would be worse than an honest
    provider error. `dropped` is the number of messages left out, so the panel
    can say so instead of silently sending a different conversation.
    """
    if not messages:
        return [], 0
    system = [m for m in messages if m.get("role") == "system"]
    rest = [m for m in messages if m.get("role") != "system"]
    if estimate_tokens(system + rest) <= max_tokens:
        return list(messages), 0
    keep = max(1, int(keep_last))
    dropped = 0
    while rest and estimate_tokens(system + rest) > max_tokens and len(rest) > keep:
        rest.pop(0)
        dropped += 1
    while rest and rest[0].get("role") != "user":
        rest.pop(0)                 # a tail must open with a question, not an answer
        dropped += 1
    return system + rest, dropped


class AIError(Exception):
    """Honest failure: HTTP status, network problem, or bad config."""


def _post_json(url, payload, headers, timeout=60):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers=dict({"Content-Type": "application/json"}, **headers),
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            body = ""
        # A bare "HTTP 429" left the user staring at a spinner. Say what the
        # limit is and what to do, in both languages, so the panel can pick one.
        if e.code == 429:
            raise AIError(
                "The provider is rate limiting this key (HTTP 429): OpenRouter allows "
                "20 requests a minute and 50 a day on the free tier. Wait a minute and "
                "send it again. | المزوّد رفض الطلب لأنه فوق الحد (HTTP 429): OpenRouter "
                "بيسمح بـ20 طلب في الدقيقة و50 في اليوم على الحساب المجاني. استنى دقيقة "
                "وأرسل مرة أخرى.")
        if e.code in (401, 403):
            raise AIError(
                "The provider rejected the key (HTTP %s): %s Check the key in AI Settings. "
                "| المزوّد رفض المفتاح (HTTP %s): %s راجع المفتاح في إعدادات AI."
                % (e.code, body or e.reason, e.code, body or e.reason))
        raise AIError("HTTP %s from the provider: %s" % (e.code, body or e.reason))
    except urllib.error.URLError as e:
        raise AIError("Could not reach the provider: %s" % e.reason)
    except ValueError:
        raise AIError("The provider returned a reply that is not valid JSON.")


def chat(messages, st, timeout=60):
    """Send a chat conversation and return the assistant's text reply.

    messages: [{"role": "system"|"user"|"assistant", "content": str}, ...]
    Raises AIError on any failure. The session key must be set first.
    """
    provider = get_provider(st)
    base = get_base_url(st)
    model = get_model(st)
    key = api_key().strip()
    if not base:
        raise AIError("No provider URL is set - open AI Settings first.")
    if not model:
        raise AIError("No model is set - open AI Settings first.")
    if not key:
        raise AIError("No API key for this session - open AI Settings and type it.")

    if provider == "anthropic":
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        turns = [m for m in messages if m["role"] != "system"]
        payload = {"model": model, "max_tokens": 4096, "messages": turns}
        if system:
            payload["system"] = system
        data = _post_json(base + "/v1/messages", payload,
                          {"x-api-key": key, "anthropic-version": "2023-06-01"},
                          timeout)
        try:
            return "".join(b.get("text", "") for b in data["content"])
        except (KeyError, TypeError):
            raise AIError("Unexpected Anthropic reply shape.")

    # openai / custom: OpenAI-compatible chat completions
    payload = {"model": model, "messages": messages}
    data = _post_json(base + "/v1/chat/completions", payload,
                      {"Authorization": "Bearer " + key}, timeout)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AIError("Unexpected provider reply shape.")


def _sse_lines(resp):
    """Yield the payload of each `data:` line in a server-sent event stream."""
    for raw in resp:
        line = raw.decode("utf-8", "replace").strip()
        if not line or line.startswith(":"):
            continue
        if line.startswith("data:"):
            line = line[5:].strip()
        if line == "[DONE]":
            return
        yield line


def chat_stream(messages, st, on_delta, cancel=None, timeout=120):
    """Same request as chat(), but the reply arrives in pieces.

    on_delta(text) is called for every piece as it arrives; the full reply is
    returned at the end. cancel is a Cancel; when it is stopped the stream ends
    and whatever arrived so far is returned.
    """
    provider = get_provider(st)
    base = get_base_url(st)
    model = get_model(st)
    key = api_key().strip()
    if not base:
        raise AIError("No provider URL is set - open AI Settings first.")
    if not model:
        raise AIError("No model is set - open AI Settings first.")
    if not key:
        raise AIError("No API key for this session - open AI Settings and type it.")

    if provider == "anthropic":
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        turns = [m for m in messages if m["role"] != "system"]
        payload = {"model": model, "max_tokens": 4096, "messages": turns,
                   "stream": True}
        if system:
            payload["system"] = system
        url = base + "/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    else:
        payload = {"model": model, "messages": messages, "stream": True}
        url = base + "/v1/chat/completions"
        headers = {"Authorization": "Bearer " + key}

    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers=dict({"Content-Type": "application/json",
                      "Accept": "text/event-stream"}, **headers),
        method="POST")
    out = []
    last_data = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for line in _sse_lines(r):
                if cancel is not None and cancel.stopped:
                    break
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                last_data = data
                piece = _delta_text(provider, data)
                if piece:
                    out.append(piece)
                    on_delta(piece)
            if not out and last_data is not None:
                # a server that ignores stream=True answers with the whole reply in one
                # plain JSON body (no deltas at all): use it instead of returning nothing
                whole = _message_text(provider, last_data)
                if whole:
                    out.append(whole)
                    on_delta(whole)
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            body = ""
        # A bare "HTTP 429" left the user staring at a spinner. Say what the
        # limit is and what to do, in both languages, so the panel can pick one.
        if e.code == 429:
            raise AIError(
                "The provider is rate limiting this key (HTTP 429): OpenRouter allows "
                "20 requests a minute and 50 a day on the free tier. Wait a minute and "
                "send it again. | المزوّد رفض الطلب لأنه فوق الحد (HTTP 429): OpenRouter "
                "بيسمح بـ20 طلب في الدقيقة و50 في اليوم على الحساب المجاني. استنى دقيقة "
                "وأرسل مرة أخرى.")
        if e.code in (401, 403):
            raise AIError(
                "The provider rejected the key (HTTP %s): %s Check the key in AI Settings. "
                "| المزوّد رفض المفتاح (HTTP %s): %s راجع المفتاح في إعدادات AI."
                % (e.code, body or e.reason, e.code, body or e.reason))
        raise AIError("HTTP %s from the provider: %s" % (e.code, body or e.reason))
    except urllib.error.URLError as e:
        raise AIError("Could not reach the provider: %s" % e.reason)
    return "".join(out)


def _message_text(provider, data):
    """The whole reply out of a non-streamed answer (a server that ignored stream=True)."""
    try:
        if provider == "anthropic":
            return "".join(c.get("text", "") for c in (data.get("content") or [])
                           if isinstance(c, dict))
        choices = data.get("choices") or []
        if not choices:
            return ""
        return (choices[0].get("message") or {}).get("content") or ""
    except (AttributeError, KeyError, TypeError):
        return ""


def _delta_text(provider, data):
    """Pull the text of one streamed event out of a provider's chunk."""
    try:
        if provider == "anthropic":
            if data.get("type") == "content_block_delta":
                return data["delta"].get("text", "")
            return ""
        choices = data.get("choices") or []
        if not choices:
            return ""
        return (choices[0].get("delta") or {}).get("content") or ""
    except (AttributeError, KeyError, TypeError):
        return ""


def test_connection(provider, base, model, key, timeout=20):
    """One small round trip, using the values on screen rather than saved ones."""
    saved_key = _SESSION_KEY[0]
    _SESSION_KEY[0] = (key or "").strip()
    st = _Stub(provider=provider, base=base, model=model)
    try:
        reply = chat([{"role": "user", "content": "Reply with the single word: ready"}],
                     st, timeout=timeout)
        return reply.strip() or "(empty reply)"
    finally:
        _SESSION_KEY[0] = saved_key


class _Stub:
    """A QSettings lookalike so the pure functions can be called with plain values."""

    def __init__(self, provider=None, base=None, model=None):
        self._v = {}
        if provider is not None:
            self._v["ai/provider"] = provider
        if base is not None:
            self._v["ai/base_url"] = (base or "").strip().rstrip("/")
        if model is not None:
            self._v["ai/model"] = (model or "").strip()

    def value(self, key, default=None):
        return self._v.get(key, default)


def list_models(provider, base, key, timeout=20):
    """Model ids the provider offers (OpenAI-compatible /v1/models only)."""
    if provider == "anthropic":
        raise AIError("Listing models is only supported for OpenAI-compatible "
                      "providers; type the model name for Anthropic.")
    base = (base or "").strip().rstrip("/")
    if not base:
        raise AIError("No provider URL is set.")
    req = urllib.request.Request(
        base + "/v1/models",
        headers={"Authorization": "Bearer " + (key or "").strip()}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raise AIError("HTTP %s from the provider: %s" % (e.code, e.reason))
    except urllib.error.URLError as e:
        raise AIError("Could not reach the provider: %s" % e.reason)
    except ValueError:
        raise AIError("The provider returned a reply that is not valid JSON.")
    try:
        return sorted(str(m["id"]) for m in data.get("data", []))
    except (KeyError, TypeError):
        raise AIError("Unexpected model list shape.")


SYSTEM_PROMPT = (
    "You are the built-in AI assistant of Z Code, a DevOps IDE. "
    "Answer concisely and practically. When the user pastes code, respect its "
    "language. Give commands for the user's OS (Linux) unless told otherwise.")


def ask(prompt, st, context="", timeout=60):
    """One-shot question with optional code/file context."""
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    if context:
        msgs.append({"role": "user", "content": context})
    msgs.append({"role": "user", "content": prompt})
    return chat(msgs, st, timeout)
