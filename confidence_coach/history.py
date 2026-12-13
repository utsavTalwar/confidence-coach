"""Score history for the progress view, saved to ~/.confidence-coach/history.json.

Only scores, a few headline measurements and the question are kept: no audio and no transcript.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone

from . import settings

HISTORY_FILE = settings.DATA_DIR / "history.json"
MAX_SESSIONS = 1000
KEEP_METRICS = ("wpm", "fillers_per_min", "hedges_per_100w", "uptalk_pct", "jitter_pct", "pitch_var_st")
_lock = threading.Lock()


def _load() -> list[dict]:
    try:
        items = json.loads(HISTORY_FILE.read_text())
        return items if isinstance(items, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save(items: list[dict]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = HISTORY_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-MAX_SESSIONS:], indent=1, ensure_ascii=False))
    tmp.replace(HISTORY_FILE)


def list_sessions() -> list[dict]:
    return _load()


def add(question: str, result: dict) -> str | None:
    """Record a scored answer. Returns the session id, or None if there was nothing to score."""
    rubric = result["rubric"]
    if rubric["overall"] is None:
        return None
    metrics = result.get("metrics", {})
    session = {
        "id": uuid.uuid4().hex[:12],
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "question": " ".join(question.split())[:500],
        "duration": round(result["duration"], 1),
        "overall": rubric["overall"],
        "delivery": {p["key"]: p["score"] for p in rubric["parameters"]},
        "metrics": {k: None if metrics.get(k) is None else round(float(metrics[k]), 2) for k in KEEP_METRICS},
        "content": None,
    }
    with _lock:
        items = _load()
        items.append(session)
        _save(items)
    return session["id"]


def attach_content(session_id: str, coach: dict, model: str) -> None:
    """Add the AI coach's content scores to a recorded answer."""
    with _lock:
        items = _load()
        for s in items:
            if s["id"] == session_id:
                s["content"] = {
                    "overall": coach["overall"],
                    "scores": {p["key"]: p["score"] for p in coach["parameters"]},
                    "model": model,
                }
                _save(items)
                return


def delete(session_id: str) -> bool:
    with _lock:
        items = _load()
        kept = [s for s in items if s["id"] != session_id]
        if len(kept) == len(items):
            return False
        _save(kept)
        return True


def clear() -> None:
    with _lock:
        _save([])
