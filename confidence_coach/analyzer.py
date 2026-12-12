"""Audio analysis: transcript with word timings + prosody features -> metrics."""

from __future__ import annotations

import os
import re
import threading

import numpy as np
import parselmouth
from parselmouth.praat import call
import av
from faster_whisper import WhisperModel

SR = 16000
MODEL_NAME = os.environ.get("COACH_WHISPER_MODEL", "small.en")

# Prompting Whisper with disfluent text makes it keep fillers it would
# otherwise clean out of the transcript.
FILLER_PROMPT = "Umm, so, uh, I was, like, hmm... you know, I mean, er, okay."

FILLERS = {"um", "umm", "uhm", "uh", "uhh", "er", "erm", "ah", "ahh", "hmm", "mm", "mhm"}
FILLER_PHRASES = ["you know", "i mean"]
HEDGES = [
    "i think", "i guess", "i feel like", "i believe", "maybe", "perhaps",
    "kind of", "sort of", "kinda", "sorta", "probably", "hopefully",
    "i'm not sure", "i suppose", "somewhat", "a little bit", "more or less",
]

_model = None
_model_lock = threading.Lock()


def get_model() -> WhisperModel:
    global _model
    with _model_lock:
        if _model is None:
            _model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
    return _model


def _norm(word: str) -> str:
    return re.sub(r"[^a-z']", "", word.lower())


class AnalysisError(Exception):
    pass


def decode_audio(path: str) -> np.ndarray:
    """Decode any format PyAV understands (webm, m4a, mp3, wav, aiff) to 16 kHz mono float32."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SR)
    chunks = []
    with av.open(path, mode="r") as container:
        stream = container.streams.audio[0]
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        raise AnalysisError("No audio found in the file.")
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def transcribe(audio: np.ndarray) -> list[dict]:
    segments, _ = get_model().transcribe(
        audio,
        language="en",
        word_timestamps=True,
        initial_prompt=FILLER_PROMPT,
        vad_filter=False,
        beam_size=5,
        condition_on_previous_text=False,
    )
    words = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if not text:
                continue
            words.append(
                {"text": text, "norm": _norm(text), "start": float(w.start),
                 "end": float(w.end), "prob": float(w.probability)}
            )
    return words


def _mark_tokens(words: list[dict]) -> None:
    """Tag each word as filler / hedge / repeat (in place)."""
    for w in words:
        w["tags"] = []
        if w["norm"] in FILLERS:
            w["tags"].append("filler")
    norms = [w["norm"] for w in words]
    # multi-word fillers and hedges
    for phrases, tag in ((FILLER_PHRASES, "filler"), (HEDGES, "hedge")):
        for phrase in phrases:
            parts = [_norm(p) for p in phrase.split()]
            n = len(parts)
            for i in range(len(norms) - n + 1):
                if norms[i:i + n] == parts:
                    for j in range(i, i + n):
                        if tag not in words[j]["tags"]:
                            words[j]["tags"].append(tag)
    # immediate repeats ("I I", "the the"), ignoring fillers
    prev = None
    for w in words:
        if "filler" in w["tags"] or not w["norm"]:
            continue
        if prev is not None and w["norm"] == prev["norm"] and w["start"] - prev["end"] < 1.0:
            w["tags"].append("repeat")
        prev = w


def _utterances(words: list[dict]) -> list[list[dict]]:
    """Split into sentence-like chunks at punctuation or pauses > 0.35 s."""
    utts, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        ends_sentence = w["text"][-1:] in ".?!"
        gap = (nxt["start"] - w["end"]) if nxt else 99
        if ends_sentence or gap > 0.35:
            utts.append(cur)
            cur = []
    if cur:
        utts.append(cur)
    return utts


def _mean_db(times: np.ndarray, values: np.ndarray, start: float, end: float) -> float | None:
    mask = (times >= start) & (times <= end)
    if mask.sum() < 2:
        return None
    # average in the power domain, then back to dB
    return float(10 * np.log10(np.mean(10 ** (values[mask] / 10))))


def analyze(path: str) -> dict:
    audio = decode_audio(path)
    duration = len(audio) / SR
    if duration < 5:
        raise AnalysisError("Recording is shorter than 5 seconds. Record a fuller answer (30 s to 3 min works best).")
    if duration > 300:
        raise AnalysisError("Recording is longer than 5 minutes. Keep answers under 3 minutes.")
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak < 0.01:
        raise AnalysisError("The recording is almost silent. Check the microphone and try again.")

    words = transcribe(audio)
    if len(words) < 8:
        raise AnalysisError("Couldn't make out enough speech. Speak closer to the microphone and try again.")
    _mark_tokens(words)

    snd = parselmouth.Sound(audio.astype(np.float64), sampling_frequency=SR)
    pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
    f0 = pitch.selected_array["frequency"]
    f0_t = pitch.xs()
    intensity = snd.to_intensity(minimum_pitch=75, time_step=0.01)
    db = intensity.values[0]
    db_t = intensity.xs()

    voiced = f0 > 0
    metrics: dict[str, float | None] = {}
    notes: list[str] = []

    # --- Confidence: jitter, shimmer, trailing off ---------------------------
    pp = call(snd, "To PointProcess (periodic, cc)", 75, 500)
    jitter = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    metrics["jitter_pct"] = None if np.isnan(jitter) else jitter * 100
    metrics["shimmer_pct"] = None if np.isnan(shimmer) else shimmer * 100

    utts = _utterances(words)
    content_utts = [
        [w for w in u if "filler" not in w["tags"]] for u in utts
    ]
    content_utts = [u for u in content_utts if len(u) >= 4]

    trailing = checked = 0
    for u in content_utts:
        n_tail = max(1, round(len(u) * 0.25))
        head = _mean_db(db_t, db, u[0]["start"], u[-n_tail - 1]["end"])
        tail = _mean_db(db_t, db, u[-n_tail]["start"], u[-1]["end"])
        if head is None or tail is None:
            continue
        checked += 1
        if head - tail > 6.0:
            trailing += 1
    metrics["trailing_off_pct"] = 100 * trailing / checked if checked >= 3 else None
    if checked < 3:
        notes.append("Too few full sentences to judge trailing off.")

    # --- Authority: uptalk, hedging ------------------------------------------
    rising = judged = 0
    for u in content_utts:
        if u[-1]["text"].endswith("?"):
            continue  # genuine questions are allowed to rise
        end = u[-1]["end"]
        mask = (f0_t >= end - 0.5) & (f0_t <= end) & voiced
        if mask.sum() < 8:
            continue
        ref_mask = (f0_t >= u[0]["start"]) & (f0_t < end - 0.5) & voiced
        if ref_mask.sum() < 8:
            continue
        ref = np.median(f0[ref_mask])
        st = 12 * np.log2(f0[mask] / ref)
        t = f0_t[mask]
        slope = np.polyfit(t, st, 1)[0]
        change = slope * (t[-1] - t[0])
        judged += 1
        if change > 2.0:
            rising += 1
    metrics["uptalk_pct"] = 100 * rising / judged if judged >= 3 else None
    if judged < 3:
        notes.append("Too few clearly voiced sentence endings to judge rising intonation.")

    content_words = [w for w in words if "filler" not in w["tags"] and w["norm"]]
    # count phrases, not words: group consecutive hedge-tagged words
    hedge_count = 0
    in_hedge = False
    for w in words:
        if "hedge" in w["tags"]:
            if not in_hedge:
                hedge_count += 1
            in_hedge = True
        else:
            in_hedge = False
    metrics["hedges_per_100w"] = 100 * hedge_count / max(len(content_words), 1)

    # --- Fluency: fillers, long pauses, repeats ------------------------------
    span = words[-1]["end"] - words[0]["start"]
    minutes = max(span / 60, 1 / 60)
    filler_count = 0
    in_filler = False
    for w in words:
        if "filler" in w["tags"]:
            if not in_filler:
                filler_count += 1
            in_filler = True
        else:
            in_filler = False
    pauses = []
    for a, b in zip(words, words[1:]):
        gap = b["start"] - a["end"]
        if gap >= 1.0:
            pauses.append({"after": round(a["end"], 2), "length": round(gap, 1)})
    long_pauses = [p for p in pauses if p["length"] >= 1.5]
    repeats = sum(1 for w in words if "repeat" in w["tags"])
    metrics["fillers_per_min"] = filler_count / minutes
    metrics["long_pauses_per_min"] = len(long_pauses) / minutes
    metrics["repeats_per_min"] = repeats / minutes

    # --- Pace: words per minute, consistency ---------------------------------
    metrics["wpm"] = len(content_words) / minutes
    window = 10.0
    t0 = words[0]["start"]
    n_win = int(span // window)
    if n_win >= 3:
        counts = []
        for i in range(n_win):
            a, b = t0 + i * window, t0 + (i + 1) * window
            counts.append(sum(1 for w in content_words if a <= w["start"] < b))
        counts = np.array(counts, dtype=float)
        metrics["pace_variation_pct"] = 100 * counts.std() / counts.mean() if counts.mean() else None
    else:
        metrics["pace_variation_pct"] = None
        notes.append("Answer is under 30 seconds, so pace consistency isn't scored.")

    # --- Vocal variety: pitch variation, loudness range ----------------------
    vf0 = f0[voiced]
    if len(vf0) > 50:
        st_all = 12 * np.log2(vf0 / np.median(vf0))
        lo, hi = np.percentile(st_all, [5, 95])
        trimmed = st_all[(st_all >= lo) & (st_all <= hi)]
        metrics["pitch_var_st"] = float(trimmed.std())
        median_f0 = float(np.median(vf0))
        pitch_range = (float(np.percentile(vf0, 5)), float(np.percentile(vf0, 95)))
    else:
        metrics["pitch_var_st"] = None
        median_f0, pitch_range = None, None
    word_db = [
        x for x in (_mean_db(db_t, db, w["start"], w["end"]) for w in content_words) if x is not None
    ]
    if len(word_db) >= 10:
        p5, p95 = np.percentile(word_db, [5, 95])
        metrics["loudness_range_db"] = float(p95 - p5)
    else:
        metrics["loudness_range_db"] = None

    # pitch + loudness contour for the timeline chart (every 0.1 s)
    contour = []
    for t in np.arange(0, duration, 0.1):
        m = (f0_t >= t) & (f0_t < t + 0.1) & voiced
        dm = (db_t >= t) & (db_t < t + 0.1)
        contour.append(
            {
                "t": round(float(t), 1),
                "f0": round(float(np.median(f0[m])), 1) if m.sum() else None,
                "db": round(float(np.max(db[dm])), 1) if dm.sum() else None,
            }
        )

    return {
        "duration": round(duration, 1),
        "speaking_time": round(span, 1),
        "metrics": {k: (None if v is None else float(v)) for k, v in metrics.items()},
        "counts": {
            "words": len(content_words),
            "fillers": filler_count,
            "hedges": hedge_count,
            "long_pauses": len(long_pauses),
            "repeats": repeats,
            "sentences": len(content_utts),
        },
        "pitch": {"median_hz": median_f0, "range_hz": pitch_range},
        "words": [
            {"text": w["text"], "start": round(w["start"], 2), "end": round(w["end"], 2), "tags": w["tags"]}
            for w in words
        ],
        "pauses": pauses,
        "contour": contour,
        "notes": notes,
        "model": MODEL_NAME,
    }
