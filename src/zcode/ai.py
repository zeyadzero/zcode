"""AI assistant core (3.83.0). Provider-agnostic, stdlib only.

The user's own provider, their own key. The key is held in memory for the
session and NEVER written to QSettings, disk, or logs. Provider, base URL
and model are preferences (not secrets) and may persist.

Supported providers:
  - "openai":    OpenAI-compatible POST {base}/v1/chat/completions
                 (OpenAI, OpenRouter, Ollama, LM Studio, any compatible API)
  - "anthropic": POST {base}/v1/messages with x-api-key
"""
import json
import urllib.error
import urllib.request

PROVIDERS = ("openai", "anthropic", "custom")

DEFAULTS = {
    "openai": ("https://api.openai.com", "gpt-4o-mini"),
    "anthropic": ("https://api.anthropic.com", "claude-sonnet-4-5"),
    "custom": ("http://localhost:11434", ""),
}

# session-only API key (never persisted)
_SESSION_KEY = [""]


def set_api_key(key):
    _SESSION_KEY[0] = key or ""


def api_key():
    return _SESSION_KEY[0]


def has_api_key():
    return bool(_SESSION_KEY[0].strip())


def clear_api_key():
    _SESSION_KEY[0] = ""


def get_provider(st):
    p = st.value("ai/provider", "openai")
    return p if p in PROVIDERS else "openai"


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
