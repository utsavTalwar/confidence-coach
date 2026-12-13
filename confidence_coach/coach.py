"""AI coach: scores what the answer says (content) and writes coaching.

The delivery score stays purely acoustic (rubric.py). This module adds a second,
separate content score from an LLM, and drops any evidence quote that isn't
actually in the transcript so the coach can't put words in the speaker's mouth.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from .rubric import PARAMETERS as DELIVERY_PARAMETERS, band_for, score_value

ContentKey = Literal["relevance", "structure", "specificity", "impact", "concision"]

CONTENT_PARAMETERS = [
    {"key": "relevance", "name": "Relevance", "weight": 0.25,
     "question": "Did you answer the question that was asked?"},
    {"key": "structure", "name": "Structure", "weight": 0.20,
     "question": "Is there a clear situation, action and result (STAR), or does it wander?"},
    {"key": "specificity", "name": "Specificity", "weight": 0.25,
     "question": "Concrete details, numbers, and your own role ('I', not just 'we')?"},
    {"key": "impact", "name": "Impact", "weight": 0.15,
     "question": "Is there a clear outcome, and what you learned?"},
    {"key": "concision", "name": "Concision", "weight": 0.15,
     "question": "Does it get to the point without padding?"},
]

RUBRIC_TEXT = """For each parameter, first find the evidence, then write the feedback, then pick a band from 1 to 5 by matching the answer to these descriptions. Judge each parameter on its own: they usually differ.
- relevance: 5 answers exactly what was asked and stays on it the whole time. 3 answers it but drifts or spends long on background. 1 mostly answers a different question.
- structure: 5 clear Situation, Task, Action and Result in order, easy to follow. 3 the parts are there but jumbled, or the result is buried or rushed. 1 no discernible structure.
- specificity: 5 concrete details, tools or methods, numbers, and the speaker's own actions in the first person. 3 a few specifics mixed with generic phrases ("various stakeholders", "we worked hard"). 1 entirely vague.
- impact: 5 a clear, quantified outcome plus a lesson or reflection. 3 an outcome is stated but not quantified, or there's no lesson. 1 no outcome at all.
- concision: 5 every sentence earns its place, nothing to cut. 3 some padding, filler phrases or a long run-up. 1 rambling.
Use 4 and 2 for answers between those descriptions."""

SYSTEM_PROMPT = f"""You are an experienced interview and public-speaking coach. You get the transcript of a spoken answer to an interview question, plus measurements of how it was delivered (pace, fillers, hedges, pitch). Assess the content of the answer and give practical coaching.

{RUBRIC_TEXT}

Rules:
- Always address the speaker directly as "you". Never write "the speaker".
- Evidence must be short exact quotes copied from the transcript: 3 to 20 words each, never the whole answer. Never paraphrase inside a quote.
- Keep it brief: summary at most 2 sentences, each feedback at most 25 words, each strength or link one sentence.
- The transcript comes from speech recognition. Ignore small grammar slips, false starts and accent-related wording; don't penalise them in content scores (delivery is scored separately).
- Be specific and kind but honest. Talk to the speaker as "you".
- delivery_links: connect the delivery measurements to specific moments in the content when there's a real link (for example, hedges clustering where you describe your own decision). Use the verdict given for each measurement exactly as stated (for example, if pace is marked "too fast", don't call it slow). Leave the list empty if there's no clear link.
- fixes: up to 3 of the most valuable changes. For each, quote the original words, say what's wrong, and give a better way to say it.
- stronger_answer: rewrite the answer in the first person as the speaker could say it, 120-180 words. Keep their facts and story; don't invent achievements, numbers or details they didn't mention. Where a detail would help but is missing, use a placeholder like [number].
- follow_up_question: the most natural follow-up question an interviewer would ask next."""


class ContentScore(BaseModel):
    # Field order matters: the model writes evidence and feedback before choosing the band.
    evidence: list[str] = Field(description="1-2 short exact quotes (3-20 words) from the transcript")
    feedback: str = Field(description="At most 25 words, addressed to 'you'")
    band: Literal[1, 2, 3, 4, 5] = Field(description="Band from the rubric descriptions")


# Band -> 0-100 score, at the middle of each band's range in rubric.BANDS.
BAND_SCORE = {5: 92, 4: 77, 3: 62, 2: 47, 1: 25}


class ContentScores(BaseModel):
    """One required field per parameter, so no model can skip or repeat one."""
    relevance: ContentScore
    structure: ContentScore
    specificity: ContentScore
    impact: ContentScore
    concision: ContentScore


class Fix(BaseModel):
    quote: str = Field(description="Exact words from the transcript")
    issue: str
    better: str = Field(description="How to say it instead")


class CoachReport(BaseModel):
    summary: str = Field(description="Two sentences: the overall impression and the single biggest improvement")
    scores: ContentScores
    strengths: list[str] = Field(description="Up to 3 things that worked")
    delivery_links: list[str] = Field(description="Full sentences, each linking one delivery measurement to a specific moment in the answer")
    fixes: list[Fix]
    stronger_answer: str
    follow_up_question: str


class CoachRequest(BaseModel):
    """What the page sends after the delivery analysis."""
    question: str
    duration: float
    words: list[dict]          # [{text, start, end, tags}]
    rubric: dict               # delivery rubric result (overall + parameters)
    metrics: dict
    counts: dict
    session_id: str | None = None  # links the content score to the saved history entry


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", s.lower().replace("’", "'")).split())


def _transcript_with_times(words: list[dict]) -> str:
    """Plain transcript with a [m:ss] marker at sentence starts, about every 15 s."""
    out, last_mark = [], -999.0
    for i, w in enumerate(words):
        starts_sentence = i == 0 or words[i - 1]["text"].rstrip().endswith((".", "?", "!"))
        if starts_sentence and w["start"] - last_mark >= 15:
            out.append(f"[{int(w['start'] // 60)}:{int(w['start'] % 60):02d}]")
            last_mark = w["start"]
        out.append(w["text"])
    return " ".join(out)


def _verdict(value: float, rule: tuple, key: str) -> str:
    """Plain-words verdict for a measurement, so models don't misread the numbers."""
    score = score_value(value, rule)
    if score is not None and score >= 100:
        return "on target"
    if rule[0] == "range":
        low = value < rule[2]
        if key == "wpm":
            return "too slow" if low else "too fast"
        return "too low" if low else "too high"
    strength = "far " if (score or 0) < 40 else ""
    return f"{strength}{'too high' if rule[0] == 'lower' else 'too low'}"


def _measurements(metrics: dict) -> str:
    lines = []
    for p in DELIVERY_PARAMETERS:
        for s in p["submetrics"]:
            v = metrics.get(s["key"])
            if v is None:
                continue
            val = f"{v:.0f}" if s["unit"] == "words/min" or (s["unit"] == "%" and v >= 10) else f"{v:.1f}"
            lines.append(f"- {s['name']}: {val} {s['unit']} (target {s['target']}) -> {_verdict(v, s['rule'], s['key'])}")
    return "\n".join(lines)


def build_prompt(req: CoachRequest) -> str:
    c, R = req.counts, req.rubric

    delivery = "\n".join(f"- {p['name']}: {p['score'] if p.get('score') is not None else 'n/a'}/100 ({p.get('label', '')})"
                         for p in R.get("parameters", []))
    return f"""Interview question: {req.question}

Transcript ({req.duration:.0f} seconds, {c.get('words', 0)} words):
{_transcript_with_times(req.words)}

Delivery scores (from the voice analysis, overall {R.get('overall', 'n/a')}/100):
{delivery}

Delivery measurements (verdicts are final):
{_measurements(req.metrics)}
- Counts: {c.get('fillers', 0)} fillers, {c.get('hedges', 0)} hedges, {c.get('repeats', 0)} repeated words, {c.get('long_pauses', 0)} pauses over 1.5 s

Assess the content and coach me. Talk to me as "you" and keep every quote short."""


def finalize(report: CoachReport, req: CoachRequest) -> dict:
    """Keep only verifiable quotes, fill gaps, and compute the content score."""
    transcript = _norm(" ".join(w["text"] for w in req.words))
    def in_transcript(q: str) -> bool:
        n = _norm(q)
        return len(n) >= 3 and len(n.split()) <= 30 and n in transcript

    by_key = {p["key"]: getattr(report.scores, p["key"], None) for p in CONTENT_PARAMETERS}

    params, dropped = [], 0
    for p in CONTENT_PARAMETERS:
        s = by_key.get(p["key"])
        if s is None:
            params.append({**p, "score": None, "band": None, "label": "Not scored", "evidence": [], "feedback": ""})
            continue
        score = BAND_SCORE[int(s.band)]
        good = [q for q in s.evidence if in_transcript(q)]
        dropped += len(s.evidence) - len(good)
        band, label = band_for(score)
        params.append({**p, "score": score, "band": band, "label": label, "evidence": good[:3], "feedback": s.feedback})

    scored = [p for p in params if p["score"] is not None]
    overall = None
    if scored:
        w = sum(p["weight"] for p in scored)
        overall = round(sum(p["score"] * p["weight"] for p in scored) / w)
    band, label = band_for(overall) if overall is not None else (None, "Not scored")

    fixes = [f.model_dump() for f in report.fixes if in_transcript(f.quote)][:3]
    dropped += len(report.fixes) - len([f for f in report.fixes if in_transcript(f.quote)])

    return {
        "overall": overall, "overall_band": band, "overall_label": label,
        "summary": report.summary,
        "parameters": params,
        "strengths": report.strengths[:3],
        "delivery_links": report.delivery_links[:3],
        "fixes": fixes,
        "stronger_answer": report.stronger_answer,
        "follow_up_question": report.follow_up_question,
        "unverified_quotes_removed": dropped,
    }
