"""Confidence Coach server: record or upload an answer, get a rubric score."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path

import json
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from .analyzer import AnalysisError, analyze, get_model
from .rubric import rubric_reference, score_all

STATIC = Path(__file__).parent / "static"
MAX_BYTES = 50 * 1024 * 1024
DATA_DIR = Path(os.environ.get("COACH_DATA_DIR") or Path.home() / ".confidence-coach")
QUESTIONS_FILE = DATA_DIR / "questions.json"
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
async def analyze_endpoint(audio: UploadFile = File(...)) -> dict:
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
    return result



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
