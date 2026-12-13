"""Confidence Coach server: record or upload an answer, get a rubric score."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path

import json
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse

from . import history, llm, settings
from .analyzer import AnalysisError, analyze, get_model
from .coach import CONTENT_PARAMETERS, SYSTEM_PROMPT, CoachReport, CoachRequest, build_prompt, finalize
from .rubric import rubric_reference, score_all

STATIC = Path(__file__).parent / "static"
MAX_BYTES = 50 * 1024 * 1024
QUESTIONS_FILE = settings.DATA_DIR / "questions.json"
_q_lock = threading.Lock()

app = FastAPI(title="Confidence Coach")


@app.on_event("startup")
def warm_model() -> None:
    # Load Whisper in the background so the first analysis isn't slow.
    threading.Thread(target=get_model, daemon=True).start()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/rubric")
def rubric() -> dict:
    return rubric_reference()


@app.post("/api/analyze")
async def analyze_endpoint(audio: UploadFile = File(...), question: str = Form("")) -> dict:
    data = await audio.read()
    if not data:
        raise HTTPException(400, "Empty upload.")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 50 MB.")
    suffix = Path(audio.filename or "answer.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        result = await run_in_threadpool(analyze, path)
    except AnalysisError as e:
        raise HTTPException(422, str(e))
    except Exception as e:  # decoding errors etc.
        raise HTTPException(400, f"Couldn't process this audio: {e}")
    finally:
        os.unlink(path)
    result["rubric"] = score_all(result["metrics"])
    result["session_id"] = history.add(question, result)
    return result


# --- Score history for the progress view ---------------------------------------

@app.get("/api/history")
def get_history() -> list[dict]:
    return history.list_sessions()


@app.delete("/api/history/{session_id}")
def delete_session(session_id: str) -> dict:
    if not history.delete(session_id):
        raise HTTPException(404, "Session not found.")
    return {"ok": True}


@app.delete("/api/history")
def clear_history() -> dict:
    history.clear()
    return {"ok": True}



# --- Custom practice questions (saved to ~/.confidence-coach/questions.json) ----------------

class NewQuestion(BaseModel):
    text: str


def _load_questions() -> list[dict]:
    try:
        return json.loads(QUESTIONS_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_questions(items: list[dict]) -> None:
    QUESTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = QUESTIONS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False))
    tmp.replace(QUESTIONS_FILE)


@app.get("/api/questions")
def list_questions() -> list[dict]:
    return _load_questions()


@app.post("/api/questions")
def add_question(q: NewQuestion) -> dict:
    text = " ".join(q.text.split())
    if len(text) < 5:
        raise HTTPException(400, "Question is too short.")
    if len(text) > 500:
        raise HTTPException(400, "Keep the question under 500 characters.")
    with _q_lock:
        items = _load_questions()
        for item in items:
            if item["text"].lower() == text.lower():
                return item
        item = {"id": uuid.uuid4().hex[:12], "text": text}
        items.append(item)
        _save_questions(items)
    return item


@app.delete("/api/questions/{qid}")
def delete_question(qid: str) -> dict:
    with _q_lock:
        items = _load_questions()
        kept = [i for i in items if i["id"] != qid]
        if len(kept) == len(items):
            raise HTTPException(404, "Question not found.")
        _save_questions(kept)
    return {"ok": True}



# --- AI coach: settings, connection tests, model downloads, coaching ----------

@app.get("/api/llm/settings")
def get_llm_settings() -> dict:
    return settings.public_view()


@app.put("/api/llm/settings")
def put_llm_settings(patch: dict) -> dict:
    try:
        return settings.public_view(settings.update(patch))
    except ValueError as e:
        raise HTTPException(400, str(e))


def _candidate(provider: str, overrides: dict | None) -> dict:
    """Saved config for a provider, with unsaved form values from the page on top."""
    cfg = dict(settings.load()[provider])
    for k, v in (overrides or {}).items():
        if k in cfg and isinstance(v, str) and (v.strip() or k != "api_key"):
            cfg[k] = v.strip().rstrip("/") if k.endswith("url") else v.strip()
    return cfg


class TestRequest(BaseModel):
    provider: str
    config: dict = {}


@app.post("/api/llm/test")
async def test_llm(req: TestRequest) -> dict:
    if req.provider not in ("ollama", "claude", "openai"):
        raise HTTPException(400, "Unknown provider.")
    return await run_in_threadpool(llm.test, req.provider, _candidate(req.provider, req.config))


class PullRequest(BaseModel):
    url: str = ""
    model: str


@app.post("/api/llm/ollama/pull")
def pull_ollama_model(req: PullRequest) -> StreamingResponse:
    url = (req.url or settings.load()["ollama"]["url"]).rstrip("/")
    return StreamingResponse(llm.ollama_pull(url, req.model.strip()), media_type="application/x-ndjson")


@app.get("/api/coach/rubric")
def coach_rubric() -> dict:
    return {"parameters": CONTENT_PARAMETERS}


@app.post("/api/coach")
async def coach_endpoint(req: CoachRequest) -> dict:
    cfg = settings.load()
    provider = cfg["provider"]
    if provider in (None, "none"):
        raise HTTPException(409, "The AI coach is off. Turn it on in Coach settings.")
    if len(req.words) < 8:
        raise HTTPException(422, "Not enough words to coach.")
    try:
        report = await run_in_threadpool(llm.generate, provider, cfg[provider], SYSTEM_PROMPT, build_prompt(req), CoachReport)
    except llm.LLMError as e:
        raise HTTPException(502, str(e))
    out = finalize(report, req)
    out["provider"] = provider
    out["model"] = cfg[provider]["model"]
    if req.session_id:
        history.attach_content(req.session_id, out, out["model"])
    return out
