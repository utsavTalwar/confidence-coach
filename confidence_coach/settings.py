"""LLM coach settings, saved as JSON in the app's data folder.

API keys are stored here (file mode 600) and never sent back to the browser:
`public_view()` returns only whether a key is set and its last four characters.
"""

from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path

DATA_DIR = Path(os.environ.get("COACH_DATA_DIR") or Path.home() / ".confidence-coach")
SETTINGS_FILE = DATA_DIR / "settings.json"

# Set by docker compose when the bundled Ollama container is running.
BUNDLED_OLLAMA_URL = os.environ.get("COACH_BUNDLED_OLLAMA_URL", "").rstrip("/")

PROVIDERS = ("none", "ollama", "claude", "openai")
CLAUDE_MODELS = [
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "note": "Best coaching · about $0.06 per answer"},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "note": "Faster · about $0.03 per answer"},
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "note": "Fastest · under $0.01 per answer"},
]

DEFAULTS: dict = {
    "provider": None,  # None = not chosen yet, so the setup pop-up shows
    "ollama": {"url": BUNDLED_OLLAMA_URL or "http://localhost:11434", "model": ""},
    "claude": {"model": "claude-opus-5-5", "api_key": ""},
    "openai": {"base_url": "https://api.openai.com/v1", "model": "", "api_key": ""},
}

_lock = threading.Lock()


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update({kk: vv for kk, vv in v.items() if kk in out[k]})
        elif k in out:
            out[k] = v
    return out


def load() -> dict:
    try:
        raw = json.loads(SETTINGS_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        raw = {}
    return _merge(DEFAULTS, raw)


def _write(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.chmod(tmp, 0o600)
    tmp.replace(SETTINGS_FILE)


def update(patch: dict) -> dict:
    """Apply a partial update from the UI.

    For api_key fields: a non-empty string replaces the key, an absent or empty
    value keeps the stored key, and `clear_api_key: true` removes it.
    """
    with _lock:
        data = load()
        if "provider" in patch:
            if patch["provider"] not in PROVIDERS:
                raise ValueError("Unknown provider.")
            data["provider"] = patch["provider"]
        for section in ("ollama", "claude", "openai"):
            sp = patch.get(section)
            if not isinstance(sp, dict):
                continue
            for key, value in sp.items():
                if key == "clear_api_key" and value:
                    data[section]["api_key"] = ""
                elif key == "api_key":
                    if isinstance(value, str) and value.strip():
                        data[section]["api_key"] = value.strip()
                elif key in data[section] and isinstance(value, str):
                    data[section][key] = value.strip().rstrip("/") if key.endswith("url") else value.strip()
        _write(data)
        return data


def _key_view(key: str) -> dict:
    return {"has_key": bool(key), "key_hint": ("…" + key[-4:]) if len(key) >= 8 else ("set" if key else "")}


def public_view(data: dict | None = None) -> dict:
    d = data or load()
    return {
        "provider": d["provider"],
        "ollama": {**{k: d["ollama"][k] for k in ("url", "model")}, "bundled_url": BUNDLED_OLLAMA_URL or None},
        "claude": {"model": d["claude"]["model"], **_key_view(d["claude"]["api_key"]),
                   "env_key": bool(os.environ.get("ANTHROPIC_API_KEY")), "models": CLAUDE_MODELS},
        "openai": {"base_url": d["openai"]["base_url"], "model": d["openai"]["model"], **_key_view(d["openai"]["api_key"])},
    }
