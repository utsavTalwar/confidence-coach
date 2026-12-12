"""Scoring rubric for Confidence Coach.

Five parameters, each scored 0-100 from measured sub-metrics, then mapped to a
1-5 band. Thresholds are first-pass values drawn from speech research and
coaching norms; they are meant to be re-tuned once human-rated clips exist.

Each sub-metric has a scoring rule:
  ("lower",  good, poor)        value <= good -> 100, value >= poor -> 0
  ("higher", good, poor)        value >= good -> 100, value <= poor -> 0
  ("range",  poor_lo, good_lo, good_hi, poor_hi)
                                inside [good_lo, good_hi] -> 100, linear to 0
                                at poor_lo / poor_hi
"""

from __future__ import annotations

BANDS = [
    # (min score, band, label)
    (85, 5, "Excellent"),
    (70, 4, "Strong"),
    (55, 3, "Adequate"),
    (40, 2, "Needs work"),
    (0, 1, "Weak"),
]

PARAMETERS = [
    {
        "key": "confidence",
        "name": "Confidence",
        "weight": 0.25,
        "question": "Does the voice sound steady and sure, or shaky and fading?",
        "submetrics": [
            {
                "key": "jitter_pct",
                "name": "Pitch shakiness (jitter)",
                "unit": "%",
                "rule": ("lower", 1.0, 2.2),
                "target": "under 1.0%",
                "weight": 0.3,
            },
            {
                "key": "shimmer_pct",
                "name": "Volume shakiness (shimmer)",
                "unit": "%",
                "rule": ("lower", 4.0, 9.0),
                "target": "under 4%",
                "weight": 0.3,
            },
            {
                "key": "trailing_off_pct",
                "name": "Sentences that trail off",
                "unit": "%",
                "rule": ("lower", 15, 50),
                "target": "under 15%",
                "weight": 0.4,
            },
        ],
        "bands": {
            5: "Steady, full voice throughout; sentences end as strongly as they start.",
            4: "Mostly steady; an occasional sentence fades at the end.",
            3: "Noticeable wobble or fading on some points.",
            2: "Voice often shakes or drops away at the end of sentences.",
            1: "Shaky, quiet delivery that undercuts most points.",
        },
        "tips": {
            "jitter_pct": "Slow down slightly and breathe from the diaphragm before key points; a supported breath steadies pitch.",
            "shimmer_pct": "Keep air flowing to the end of each phrase; shaky volume usually means running out of breath.",
            "trailing_off_pct": "Land the last word of every sentence at full volume, especially numbers and results.",
        },
    },
    {
        "key": "authority",
        "name": "Authority",
        "weight": 0.20,
        "question": "Does the speaker sound like they own their statements?",
        "submetrics": [
            {
                "key": "uptalk_pct",
                "name": "Statements ending with rising pitch",
                "unit": "%",
                "rule": ("lower", 10, 45),
                "target": "under 10%",
                "weight": 0.5,
            },
            {
                "key": "hedges_per_100w",
                "name": "Hedging phrases",
                "unit": "per 100 words",
                "rule": ("lower", 1.0, 5.0),
                "target": "under 1 per 100 words",
                "weight": 0.5,
            },
        ],
        "bands": {
            5: "Statements are delivered as facts: falling endings, no hedging.",
            4: "Clear ownership with a few softeners.",
            3: "Mix of firm statements and hedged or question-like ones.",
            2: "Frequent hedging or rising endings make claims sound unsure.",
            1: "Most claims sound like questions or are heavily qualified.",
        },
        "tips": {
            "uptalk_pct": "Let your pitch fall at the end of statements. Practise saying your result line with a downward finish.",
            "hedges_per_100w": "Cut 'I think', 'maybe', 'kind of' before facts. Say 'I led the migration', not 'I kind of led it'.",
        },
    },
    {
        "key": "fluency",
        "name": "Fluency",
        "weight": 0.20,
        "question": "Does the answer flow, or is it broken up by fillers and stalls?",
        "submetrics": [
            {
                "key": "fillers_per_min",
                "name": "Filler words (um, uh, you know)",
                "unit": "per min",
                "rule": ("lower", 2.0, 10.0),
                "target": "under 2 per minute",
                "weight": 0.45,
            },
            {
                "key": "long_pauses_per_min",
                "name": "Long pauses (over 1.5 s)",
                "unit": "per min",
                "rule": ("lower", 1.0, 5.0),
                "target": "under 1 per minute",
                "weight": 0.35,
            },
            {
                "key": "repeats_per_min",
                "name": "Repeated words and restarts",
                "unit": "per min",
                "rule": ("lower", 1.0, 5.0),
                "target": "under 1 per minute",
                "weight": 0.20,
            },
        ],
        "bands": {
            5: "Smooth delivery; pauses are deliberate, almost no fillers.",
            4: "Flows well with a few fillers or hesitations.",
            3: "Regular fillers or stalls, but the thread is easy to follow.",
            2: "Fillers and long pauses interrupt most sentences.",
            1: "Hard to follow because of constant fillers, stalls and restarts.",
        },
        "tips": {
            "fillers_per_min": "Replace 'um' with a silent half-second pause. Silence sounds more confident than a filler.",
            "long_pauses_per_min": "Long stalls usually mean the structure isn't clear. Outline Situation, Task, Action, Result before you speak.",
            "repeats_per_min": "Restarts come from starting a sentence before you know its end. Begin with the subject and verb: 'I built...'.",
        },
    },
    {
        "key": "pace",
        "name": "Pace",
        "weight": 0.15,
        "question": "Is the speed easy to follow and under control?",
        "submetrics": [
            {
                "key": "wpm",
                "name": "Speaking rate",
                "unit": "words/min",
                "rule": ("range", 95, 125, 165, 200),
                "target": "125-165 words/min",
                "weight": 0.6,
            },
            {
                "key": "pace_variation_pct",
                "name": "Pace swings between sections",
                "unit": "%",
                "rule": ("lower", 18, 45),
                "target": "under 18%",
                "weight": 0.4,
            },
        ],
        "bands": {
            5: "Comfortable, controlled pace from start to finish.",
            4: "Good pace with small rushes or slow patches.",
            3: "Somewhat fast or slow, or speeds up under pressure.",
            2: "Clearly rushed or dragging; hard to keep up or stay engaged.",
            1: "Pace makes the answer very hard to follow.",
        },
        "tips": {
            "wpm": "Aim for 125-165 words a minute. If you're fast, pause after each STAR section; if slow, trim the Situation.",
            "pace_variation_pct": "Big speed swings often mean rushing through the parts you're unsure of. Practise those parts on their own.",
        },
    },
    {
        "key": "engagement",
        "name": "Vocal variety",
        "weight": 0.20,
        "question": "Does the voice rise and fall to keep the listener interested?",
        "submetrics": [
            {
                "key": "pitch_var_st",
                "name": "Pitch variation",
                "unit": "semitones",
                "rule": ("range", 1.0, 2.2, 5.0, 8.0),
                "target": "2.2-5 semitones",
                "weight": 0.6,
            },
            {
                "key": "loudness_range_db",
                "name": "Loudness range (emphasis)",
                "unit": "dB",
                "rule": ("range", 4, 8, 18, 26),
                "target": "8-18 dB",
                "weight": 0.4,
            },
        ],
        "bands": {
            5: "Expressive and natural; key words are clearly emphasised.",
            4: "Good variety with some flat stretches.",
            3: "Somewhat flat; emphasis is there but limited.",
            2: "Mostly monotone; important points don't stand out.",
            1: "Flat, monotone delivery throughout.",
        },
        "tips": {
            "pitch_var_st": "Pick the 2-3 words that matter in each sentence (numbers, outcomes) and lift your voice on them.",
            "loudness_range_db": "Add contrast: slightly louder on the result, slightly softer on background detail.",
        },
    },
]


def band_for(score: float) -> tuple[int, str]:
    for minimum, band, label in BANDS:
        if score >= minimum:
            return band, label
    return 1, "Weak"


def score_value(value: float | None, rule: tuple) -> float | None:
    if value is None:
        return None
    kind = rule[0]
    if kind == "lower":
        good, poor = rule[1], rule[2]
        if value <= good:
            return 100.0
        if value >= poor:
            return 0.0
        return 100.0 * (poor - value) / (poor - good)
    if kind == "higher":
        good, poor = rule[1], rule[2]
        if value >= good:
            return 100.0
        if value <= poor:
            return 0.0
        return 100.0 * (value - poor) / (good - poor)
    if kind == "range":
        poor_lo, good_lo, good_hi, poor_hi = rule[1:]
        if good_lo <= value <= good_hi:
            return 100.0
        if value <= poor_lo or value >= poor_hi:
            return 0.0
        if value < good_lo:
            return 100.0 * (value - poor_lo) / (good_lo - poor_lo)
        return 100.0 * (poor_hi - value) / (poor_hi - good_hi)
    raise ValueError(f"unknown rule {kind}")


def score_all(metrics: dict) -> dict:
    """Turn raw metrics into the full rubric report."""
    params_out = []
    overall_num = 0.0
    overall_den = 0.0
    for p in PARAMETERS:
        subs_out = []
        num = den = 0.0
        for s in p["submetrics"]:
            value = metrics.get(s["key"])
            sub_score = score_value(value, s["rule"])
            subs_out.append(
                {
                    "key": s["key"],
                    "name": s["name"],
                    "value": None if value is None else round(float(value), 2),
                    "unit": s["unit"],
                    "target": s["target"],
                    "score": None if sub_score is None else round(sub_score),
                }
            )
            if sub_score is not None:
                num += sub_score * s["weight"]
                den += s["weight"]
        score = num / den if den else None
        if score is None:
            band, label = None, "Not enough data"
            tip = None
        else:
            band, label = band_for(score)
            worst = min(
                (x for x in subs_out if x["score"] is not None),
                key=lambda x: x["score"],
            )
            tip = p["tips"][worst["key"]] if worst["score"] < 85 else None
            overall_num += score * p["weight"]
            overall_den += p["weight"]
        params_out.append(
            {
                "key": p["key"],
                "name": p["name"],
                "question": p["question"],
                "weight": p["weight"],
                "score": None if score is None else round(score),
                "band": band,
                "label": label,
                "descriptor": p["bands"].get(band) if band else None,
                "submetrics": subs_out,
                "tip": tip,
            }
        )
    overall = overall_num / overall_den if overall_den else None
    o_band, o_label = band_for(overall) if overall is not None else (None, None)
    return {
        "overall": None if overall is None else round(overall),
        "overall_band": o_band,
        "overall_label": o_label,
        "parameters": params_out,
    }


def rubric_reference() -> dict:
    """Rubric definitions for display."""
    return {
        "bands": [{"min": m, "band": b, "label": l} for m, b, l in BANDS],
        "parameters": [
            {
                "key": p["key"],
                "name": p["name"],
                "weight": p["weight"],
                "question": p["question"],
                "bands": p["bands"],
                "submetrics": [
                    {"name": s["name"], "target": s["target"], "unit": s["unit"]}
                    for s in p["submetrics"]
                ],
            }
            for p in PARAMETERS
        ],
    }
