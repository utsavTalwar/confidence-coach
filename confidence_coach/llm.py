"""LLM providers for the coach: bundled/own Ollama, Claude, or any OpenAI-compatible API.

Every provider exposes the same two calls:
  test(cfg)                         -> {"ok": bool, "message": str, "models": [...]}
  generate(cfg, system, user, Model) -> a validated instance of the Pydantic Model
"""

from __future__ import annotations

import copy
import json
from typing import Iterator, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

GEN_TIMEOUT = httpx.Timeout(600.0, connect=10.0)  # local models on CPU can be slow
QUICK_TIMEOUT = httpx.Timeout(10.0)


class LLMError(Exception):
    """A user-facing problem talking to the model."""


# --- Shared helpers ------------------------------------------------------------

def flat_schema(model: type[BaseModel]) -> dict:
    """JSON schema with $refs inlined, titles removed and no extra properties.

    Local models (Ollama's grammar) and strict OpenAI-style APIs handle this
    plain form more reliably than Pydantic's default output.
    """
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(copy.deepcopy(defs[node["$ref"].split("/")[-1]]))
            out = {k: walk(v) for k, v in node.items() if k not in ("title", "default")}
            if out.get("type") == "object":
                out["additionalProperties"] = False
                out["required"] = list(out.get("properties", {}).keys())
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(raw)


def _parse_json(text: str, model: type[T]) -> T:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        return model.model_validate_json(text)
    except ValidationError as e:
        raise LLMError(f"The model's reply didn't match the expected format ({e.error_count()} problems). "
                       "Try again, or pick a larger model.") from e


def _http_error(e: Exception, where: str) -> LLMError:
    if isinstance(e, httpx.ConnectError):
        return LLMError(f"Can't reach {where}. Check that it's running and the address is right.")
    if isinstance(e, httpx.TimeoutException):
        return LLMError(f"{where} took too long to answer. A smaller model may help.")
    if isinstance(e, httpx.HTTPStatusError):
        detail = e.response.text[:300]
        if e.response.status_code in (401, 403):
            return LLMError(f"{where} rejected the API key ({e.response.status_code}).")
        return LLMError(f"{where} returned {e.response.status_code}: {detail}")
    return LLMError(f"{where}: {e}")


# --- Ollama ----------------------------------------------------------------------

# Suggestions shown in the setup pop-up. Sizes are the download size.
OLLAMA_CATALOG = [
    {"name": "llama3.2:3b", "size": "2.0 GB", "note": "Fast on most laptops. Good starting point."},
    {"name": "qwen2.5:7b", "size": "4.7 GB", "note": "Better coaching. Needs about 8 GB of free memory."},
    {"name": "llama3.1:8b", "size": "4.9 GB", "note": "Better coaching. Needs about 8 GB of free memory."},
]


def ollama_models(url: str) -> list[dict]:
    try:
        r = httpx.get(f"{url}/api/tags", timeout=QUICK_TIMEOUT)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        raise _http_error(e, "Ollama") from e
    return [{"name": m["name"], "size_bytes": m.get("size")} for m in r.json().get("models", [])]


def ollama_pull(url: str, model: str) -> Iterator[bytes]:
    """Stream Ollama's pull progress as NDJSON lines."""
    try:
        with httpx.stream("POST", f"{url}/api/pull", json={"model": model, "stream": True},
                          timeout=httpx.Timeout(None, connect=10.0)) as r:
            if r.status_code != 200:
                r.read()
                yield json.dumps({"error": f"Ollama returned {r.status_code}: {r.text[:200]}"}).encode() + b"\n"
                return
            for line in r.iter_lines():
                if line:
                    yield line.encode() + b"\n"
    except Exception as e:  # noqa: BLE001
        yield json.dumps({"error": str(_http_error(e, "Ollama"))}).encode() + b"\n"


def _ollama_generate(cfg: dict, system: str, user: str, model: type[T]) -> T:
    if not cfg.get("model"):
        raise LLMError("No Ollama model chosen yet. Pick or download one in Coach settings.")
    body = {
        "model": cfg["model"],
        "stream": False,
        "keep_alive": "30m",  # avoid reloading the model (about a minute on CPU) between answers
        "format": flat_schema(model),
        "options": {"temperature": 0.2, "num_ctx": 6144},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        r = httpx.post(f"{cfg['url']}/api/chat", json=body, timeout=GEN_TIMEOUT)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 404:
            raise LLMError(f"Ollama doesn't have the model {cfg['model']}. Download it in Coach settings.") from e
        raise _http_error(e, "Ollama") from e
    return _parse_json(r.json().get("message", {}).get("content", ""), model)


# --- OpenAI-compatible (OpenAI, Groq, OpenRouter, Together, LM Studio, …) -------

def _oa_headers(cfg: dict) -> dict:
    return {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}


def openai_models(cfg: dict) -> list[dict]:
    try:
        r = httpx.get(f"{cfg['base_url']}/models", headers=_oa_headers(cfg), timeout=QUICK_TIMEOUT)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        raise _http_error(e, "The API") from e
    return sorted(({"name": m["id"]} for m in r.json().get("data", [])), key=lambda m: m["name"])


def _openai_generate(cfg: dict, system: str, user: str, model: type[T]) -> T:
    if not cfg.get("model"):
        raise LLMError("No model chosen yet. Enter a model name in Coach settings.")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    schema = flat_schema(model)
    body = {"model": cfg["model"], "messages": messages,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "coach_report", "strict": True, "schema": schema}}}
    url = f"{cfg['base_url']}/chat/completions"
    try:
        r = httpx.post(url, json=body, headers=_oa_headers(cfg), timeout=GEN_TIMEOUT)
        if r.status_code == 400:
            # Some compatible servers don't support json_schema: ask for plain JSON instead.
            body["response_format"] = {"type": "json_object"}
            body["messages"] = [{"role": "system", "content": system + "\n\nReply with only a JSON object matching "
                                 "this schema:\n" + json.dumps(schema)}, messages[1]]
            r = httpx.post(url, json=body, headers=_oa_headers(cfg), timeout=GEN_TIMEOUT)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        raise _http_error(e, "The API") from e
    choice = r.json()["choices"][0]
    return _parse_json(choice["message"].get("content") or "", model)


# --- Claude (Anthropic API) -----------------------------------------------------

def _claude_client(cfg: dict):
    import anthropic  # imported lazily so the app starts fast

    # With no key saved, the SDK falls back to ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic(api_key=cfg.get("api_key") or None, max_retries=2)


def _claude_errors(e: Exception) -> LLMError:
    import anthropic

    if isinstance(e, anthropic.AuthenticationError):
        return LLMError("Anthropic rejected the API key. Check it in Coach settings.")
    if isinstance(e, anthropic.PermissionDeniedError):
        return LLMError("This API key can't use that model.")
    if isinstance(e, anthropic.NotFoundError):
        return LLMError("That Claude model wasn't found.")
    if isinstance(e, anthropic.RateLimitError):
        return LLMError("Anthropic rate limit reached. Wait a minute and try again.")
    if isinstance(e, anthropic.APIStatusError):
        return LLMError(f"Anthropic API error {e.status_code}: {e.message}")
    if isinstance(e, anthropic.APIConnectionError):
        return LLMError("Can't reach the Anthropic API. Check your internet connection.")
    if "api_key" in str(e).lower() or "auth" in str(e).lower():
        return LLMError("No Anthropic API key. Add one in Coach settings.")
    return LLMError(f"Claude: {e}")


def _claude_generate(cfg: dict, system: str, user: str, model: type[T]) -> T:
    kwargs = {}
    if not cfg["model"].startswith("claude-haiku"):
        # On a safety decline, re-run the request on Anthropic's recommended fallback model.
        kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    try:
        client = _claude_client(cfg)
        resp = client.beta.messages.parse(
            model=cfg["model"],
            max_tokens=16000,
            output_config={"effort": "medium"},
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=model,
            **kwargs,
        )
    except Exception as e:  # noqa: BLE001
        raise _claude_errors(e) from e
    if resp.stop_reason == "refusal":
        raise LLMError("Claude declined to coach this answer.")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise LLMError("Claude's reply was cut off. Try again.")
    return resp.parsed_output


def claude_test(cfg: dict) -> dict:
    try:
        m = _claude_client(cfg).models.retrieve(cfg["model"])  # free call: checks key and model access
    except Exception as e:  # noqa: BLE001
        raise _claude_errors(e) from e
    return {"ok": True, "message": f"Connected. {m.display_name} is ready."}


# --- Dispatch ---------------------------------------------------------------------

def test(provider: str, cfg: dict) -> dict:
    try:
        if provider == "ollama":
            models = ollama_models(cfg["url"])
            have = any(m["name"] == cfg.get("model") for m in models)
            msg = (f"Connected. {cfg['model']} is ready." if have else
                   f"Connected. {len(models)} model(s) downloaded." + ("" if models else " Download one to start."))
            return {"ok": True, "message": msg, "models": models, "catalog": OLLAMA_CATALOG}
        if provider == "openai":
            try:
                models = openai_models(cfg)
            except LLMError:
                if not cfg.get("model"):
                    raise
                models = []  # some compatible servers have no /models; generation may still work
            return {"ok": True, "message": f"Connected. {len(models)} model(s) available." if models
                    else "Saved. This server doesn't list its models, so the first coaching run will confirm it.",
                    "models": models}
        if provider == "claude":
            return claude_test(cfg)
    except LLMError as e:
        return {"ok": False, "message": str(e)}
    return {"ok": False, "message": "Choose a provider first."}


def generate(provider: str, cfg: dict, system: str, user: str, model: type[T]) -> T:
    if provider == "ollama":
        return _ollama_generate(cfg, system, user, model)
    if provider == "openai":
        return _openai_generate(cfg, system, user, model)
    if provider == "claude":
        return _claude_generate(cfg, system, user, model)
    raise LLMError("The AI coach is off. Turn it on in Coach settings.")
