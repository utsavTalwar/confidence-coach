"""AI coach: scores what the answer says (content) and writes coaching.

The delivery score stays purely acoustic (rubric.py). This module adds a second,
separate content score from an LLM, and drops any evidence quote that isn't
actually in the transcript so the coach can't put words in the speaker's mouth.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from .rubric import band_for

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

RUBRIC_TEXT = """Score each parameter 0-100 using these anchors:
- relevance: 90+ answers exactly what was asked and stays on it. 60 answers a nearby question or drifts for a while. 30 mostly misses the question.
- structure: 90+ clear Situation, Task, Action, Result in order, easy to follow. 60 the parts are there but jumbled or the result is buried. 30 no discernible structure.
- specificity: 90+ concrete details, names of tools or methods, numbers, and the speaker's own actions in the first person. 60 some detail but generic phrases ("various stakeholders", "we worked hard"). 30 entirely vague.
- impact: 90+ a clear, ideally quantified outcome plus a lesson or reflection. 60 an outcome is implied but not stated, or no lesson. 30 no outcome at all.
- concision: 90+ every sentence earns its place; fits a 1-2 minute answer. 60 noticeable padding, repetition or a long run-up. 30 rambling."""

SYSTEM_PROMPT = f"""You are an experienced interview and public-speaking coach. You get the transcript of a spoken answer to an interview question, plus measurements of how it was delivered (pace, fillers, hedges, pitch). Assess the content of the answer and give practical coaching.

{RUBRIC_TEXT}

Rules:
- Evidence must be exact quotes copied from the transcript, a few words to one sentence each. Never paraphrase inside an evidence quote.
- The transcript comes from speech recognition. Ignore small grammar slips, false starts and accent-related wording; don't penalise them in content scores (delivery is scored separately).
- Be specific and kind but honest. Talk to the speaker as "you".
- delivery_links: connect the delivery measurements to specific moments in the content when there's a real link (for example, hedges clustering where the speaker describes their own decision). Leave the list empty if there's no clear link.
- fixes: up to 3 of the most valuable changes. For each, quote the original words, say what's wrong, and give a better way to say it.
- stronger_answer: rewrite the answer as the speaker could say it in about 60-90 seconds. Keep their facts and story; don't invent achievements, numbers or details they didn't mention. Where a detail would help but is missing, use a placeholder like [number].
- follow_up_question: the most natural follow-up question an interviewer would ask next."""


class ContentScore(BaseModel):
    key: ContentKey
    score: int = Field(description="0-100, using the anchors in the rubric")
    evidence: list[str] = Field(description="1-3 exact quotes from the transcript that justify the score")
    feedback: str = Field(description="One or two sentences on what to keep or change")


class Fix(BaseModel):
    quote: str = Field(description="Exact words from the transcript")
    issue: str
    better: str = Field(description="How to say it instead")


class CoachReport(BaseModel):
    summary: str = Field(description="Two sentences: the overall impression and the single biggest improvement")
    scores: list[ContentScore] = Field(description="Exactly one entry per parameter")
    strengths: list[str] = Field(description="Up to 3 things that worked")
    delivery_links: list[str]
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


def build_prompt(req: CoachRequest) -> str:
    m, c, R = req.metrics, req.counts, req.rubric

    def fmt(v, nd=1):
        return "n/a" if v is None else f"{v:.{nd}f}"

    delivery = "\n".join(f"- {p['name']}: {p['score'] if p.get('score') is not None else 'n/a'}/100 ({p.get('label', '')})"
                         for p in R.get("parameters", []))
    return f"""Interview question: {req.question}

Transcript ({req.duration:.0f} seconds, {c.get('words', 0)} words):
{_transcript_with_times(req.words)}

Delivery scores (from the voice analysis, overall {R.get('overall', 'n/a')}/100):
{delivery}

Delivery measurements:
- Pace: {fmt(m.get('wpm'), 0)} words/min
- Fillers: {c.get('fillers', 0)} ({fmt(m.get('fillers_per_min'))}/min); hedges: {c.get('hedges', 0)} ({fmt(m.get('hedges_per_100w'))} per 100 words); repeated words: {c.get('repeats', 0)}
- Long pauses over 1.5 s: {c.get('long_pauses', 0)}
- Statements ending with rising pitch (uptalk): {fmt(m.get('uptalk_pct'), 0)}%; sentences trailing off: {fmt(m.get('trailing_off_pct'), 0)}%
- Pitch variation: {fmt(m.get('pitch_var_st'))} semitones

Assess the content and coach the speaker."""


def finalize(report: CoachReport, req: CoachRequest) -> dict:
    """Keep only verifiable quotes, fill gaps, and compute the content score."""
    transcript = _norm(" ".join(w["text"] for w in req.words))
    in_transcript = lambda q: len(_norm(q)) >= 3 and _norm(q) in transcript  # noqa: E731

    by_key = {}
    for s in report.scores:
        by_key.setdefault(s.key, s)  # first entry wins if the model repeats a key

    params, dropped = [], 0
    for p in CONTENT_PARAMETERS:
        s = by_key.get(p["key"])
        if s is None:
            params.append({**p, "score": None, "band": None, "label": "Not scored", "evidence": [], "feedback": ""})
            continue
        score = max(0, min(100, int(s.score)))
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
