# Confidence Coach

Practice answering interview questions out loud and get feedback on **how** you said it, not just what you said. Record or upload an answer, and Confidence Coach scores five delivery parameters on a 1–5 rubric: confidence, authority, fluency, pace and vocal variety. You also get your transcript with fillers and hedges highlighted, a pitch and loudness chart, and one practical tip per parameter.

It's free, open source (MIT), and runs **entirely on your own computer**. Your recordings are never uploaded anywhere.

## Install and run

You need **Python 3.10 or newer** ([download](https://www.python.org/downloads/)). Then, in a terminal:

```bash
pip install git+https://github.com/utsavTalwar/confidence-coach.git
confidence-coach
```

Your browser opens at http://localhost:8765. The first run downloads the speech recognition model (about 500 MB), so the first score takes a minute. After that, scoring a two-minute answer takes about 10–30 seconds on a typical laptop.

Options:

```bash
confidence-coach --model base.en   # smaller, faster model (~150 MB), slightly less accurate
confidence-coach --port 9000       # use a different port
confidence-coach --no-browser      # don't open a browser tab
```

### With Docker

```bash
docker build -t confidence-coach https://github.com/utsavTalwar/confidence-coach.git
docker run -p 8765:8765 -v confidence-coach-data:/data confidence-coach
```

Then open http://localhost:8765. The volume keeps your saved questions and the downloaded model between runs.

### From a clone (for development)

```bash
git clone https://github.com/utsavTalwar/confidence-coach.git
cd confidence-coach
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/confidence-coach
```

## Using it

1. Pick a question from the bank, or add your own with **Add your own question**.
2. Tap the mic and answer for 1–3 minutes, then tap again to stop. (Or upload a recording: most audio formats work.)
3. Press **Score my answer**.

Recording needs microphone permission. Browsers only allow it on `localhost` or HTTPS, so open the app at `http://localhost:8765` rather than your computer's IP address.

## Privacy

- Audio is processed on your computer and deleted as soon as it's scored. Nothing is stored or sent anywhere.
- Your own questions are saved in `~/.confidence-coach/questions.json`.
- The only network requests are the one-time model download from Hugging Face and the page's font (Google Sans Flex from Google Fonts). Without internet, the page falls back to a system font.

## What the scores mean (and don't)

The scores measure **delivery** from the acoustics and timing of your voice: steadiness, pitch, pauses, fillers, pace. They don't judge the content of your answer. The thresholds are first-pass values from speech research and coaching norms, not yet calibrated against human raters. Use the scores to track your own progress over time rather than as an absolute grade. Accents, microphones and background noise can all shift the numbers.

## The rubric

| Parameter | Weight | Measures | Full marks at |
| --- | --- | --- | --- |
| Confidence | 25% | Pitch shakiness (jitter), volume shakiness (shimmer), sentences that trail off | jitter < 1%, shimmer < 4%, < 15% of sentences fade |
| Authority | 20% | Statements ending with rising pitch (uptalk), hedging phrases ("I think", "kind of") | < 10% uptalk, < 1 hedge per 100 words |
| Fluency | 20% | Fillers (um, uh, you know), long pauses over 1.5 s, repeated words | < 2 fillers/min, < 1 long pause/min, < 1 repeat/min |
| Pace | 15% | Words per minute, pace swings across 10-second windows | 125–165 wpm, < 18% variation |
| Vocal variety | 20% | Pitch variation (semitones), word-level loudness range | 2.2–5 semitones, 8–18 dB |

Each measure scores 0–100 (full marks inside the target, falling linearly to 0 at a "poor" threshold). A parameter's score is the weighted mean of its measures, and the overall score is the weighted mean of the parameters.

| Band | Score | Label |
| --- | --- | --- |
| 5 | 85–100 | Excellent |
| 4 | 70–84 | Strong |
| 3 | 55–69 | Adequate |
| 2 | 40–54 | Needs work |
| 1 | 0–39 | Weak |

All thresholds live in `confidence_coach/rubric.py`. They are first-pass values from speech research and coaching norms, not yet calibrated against human ratings.

## How it works

- `confidence_coach/analyzer.py` decodes the audio (PyAV) and transcribes it with word timings (faster-whisper). It measures pitch, loudness, jitter and shimmer with Parselmouth (Praat), then computes the raw metrics.
- `confidence_coach/rubric.py` holds the rubric (thresholds, weights, band descriptors, tips) and the scoring. Change the thresholds here to tune it.
- `confidence_coach/server.py` is the FastAPI app: `POST /api/analyze`, `GET /api/rubric`, and `/api/questions`.
- `confidence_coach/static/index.html` is the record-and-report page.

Contributions are welcome, especially threshold calibration against real ratings.

## License

MIT, see [LICENSE](LICENSE). Dependencies keep their own licenses. Note that [Parselmouth](https://github.com/YannickJadoul/Parselmouth) and Praat are GPL-3.0, so a bundled distribution such as the Docker image includes GPL-licensed components. The Whisper models are MIT-licensed by OpenAI.
