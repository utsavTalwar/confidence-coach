# Confidence Coach

**Practise interview answers out loud and find out how you actually sound: steady or shaky, certain or hedging. Free, open source, and private.**

## The gap

Interviewers judge how you say something as well as what you say. A trembling voice, statements that rise at the end like questions, sentences that fade out, and a run of "I think" and "kind of" can make a strong answer sound unsure. Most candidates never hear this in themselves, because the usual ways to practise don't catch it:

- **Practising alone or with a friend** gives you impressions, not measurements, and nothing to compare against next week.
- **Content-feedback tools** transcribe your answer and comment on the words. They don't listen to your voice.
- **Speech-coaching apps** count filler words and check your pace, which is useful. But in the tools we looked at, the signs of nerves (a shaky voice, uptalk, trailing off) were rarely measured. Scores came as a single number without the working behind it, and most of these apps are cloud services or subscriptions.

So there's no free tool that measures the vocal signs of confidence, shows exactly why you got your score, keeps your recordings on your own machine, and ties how you sounded to what you said.

<p align="center"><img src="docs/screenshot.png" alt="Confidence Coach on a Mac: a delivery score of 63 with scores for confidence, authority, fluency, pace and vocal variety, and the AI coach's content score of 78 with feedback and quotes from the answer for relevance, structure, specificity, impact and concision" width="860"></p>

## How Confidence Coach closes it

| What's missing | What Confidence Coach does |
| --- | --- |
| Nervousness is heard but not measured | Measures voice shakiness (jitter and shimmer), sentences that trail off, uptalk on statements, and hedging phrases, alongside fillers, pauses and pace |
| Scores you can't check | Every score breaks down into the measures behind it, with the target you need to hit. The full rubric is published below, and you can change the thresholds yourself |
| Your voice goes to someone's server | Runs entirely on your computer. Audio is deleted as soon as it's scored |
| Delivery and content judged separately | An optional AI coach reads your transcript next to your delivery scores. It shows where nerves and weak content overlap, points out specific lines to change, and writes a stronger version of your answer |
| Generic practice prompts | Uses your own questions: the ones you expect in your next interview |
| Cost | Free and MIT-licensed. The AI coach can run on a free local model |

## What you get

Record or upload an answer, and Confidence Coach scores five delivery parameters on a 1–5 rubric: confidence, authority, fluency, pace and vocal variety. You also get your transcript with fillers and hedges highlighted, a pitch and loudness chart, and one practical tip per parameter.

The optional **AI coach** scores what you said (relevance, structure, specificity, impact, concision), quotes the exact lines to change, writes a stronger version of your answer, and suggests the likely follow-up question. You choose where it runs: a free local model through Ollama, Claude, or any OpenAI-compatible API.

## Screenshots

<details>
<summary>See every part of the app</summary>

Pick or add a question, then record or upload your answer.

<img src="docs/screenshots/01-practice.png" alt="The practice card with a question picker, a record button, upload, and a Score my answer button" width="720">

Your overall delivery score, with the five parameters at a glance.

<img src="docs/screenshots/02-delivery-score.png" alt="Overall delivery score of 63 with bars for confidence, authority, fluency, pace and vocal variety" width="720">

The optional AI coach: content scores with quotes from your answer, what worked, lines to change, how your voice and words connect, a stronger version of your answer, and the likely follow-up question.

<img src="docs/screenshots/03-ai-coach.png" alt="AI coach card with a content score of 76, five content parameter cards with quotes, suggested rewrites and a follow-up question" width="720">

Each delivery parameter, broken down into the measures behind it, with the target for full marks and a tip.

<img src="docs/screenshots/04-delivery-parameters.png" alt="Five delivery parameter cards listing measures such as jitter, uptalk, fillers per minute and words per minute" width="720">

Your pitch and loudness over the whole answer.

<img src="docs/screenshots/05-pitch-and-loudness.png" alt="Chart of pitch and loudness over time" width="720">

Your transcript, with fillers, hedges, repeated words and long pauses marked.

<img src="docs/screenshots/06-transcript.png" alt="Transcript with filler words, hedges and pauses highlighted, and counts below" width="720">

Progress over time: what changed, a trend chart, and a matrix of every score for every answer. (This screenshot uses sample history.)

<img src="docs/screenshots/07-progress.png" alt="Progress view with change tiles, a trend line and a colour-coded score matrix" width="720">

The full rubric, so you can see exactly how each band is defined.

<img src="docs/screenshots/08-rubric.png" alt="Rubric table describing bands 1 to 5 for each parameter and the measures behind them" width="720">

Choose where the AI coach runs: a local model, Claude, another hosted API, or not at all.

<img src="docs/screenshots/09-ai-coach-setup.png" alt="AI coach setup dialog with options for a local model, Claude, another hosted API, or not now" width="720">

</details>

## Install and run

### Quick setup (macOS and Linux)

One command installs everything and starts the app:

```bash
curl -fsSL https://raw.githubusercontent.com/utsavTalwar/confidence-coach/main/install.sh | bash
```

Or, from a clone, run `./install.sh`. The script finds Python 3.10 or newer (and tells you how to get it if it's missing). It installs Confidence Coach into its own folder, `~/.confidence-coach-app`, and adds a `confidence-coach` command to `~/.local/bin`. Nothing is installed system-wide. Run it again to update. Use `./install.sh --no-run` to install without starting the app.

### Manual setup

You need **Python 3.10 or newer**. Check which version you have:

```bash
python3 --version
```

If it says 3.9 or older, or the command isn't found, install a current Python from [python.org](https://www.python.org/downloads/) (or `brew install python` on a Mac). Macs come with Python 3.9, which is too old.

Then install Confidence Coach into its own folder, so it doesn't clash with other Python software. On a Mac or Linux:

```bash
python3 -m venv ~/.confidence-coach-app
~/.confidence-coach-app/bin/pip install git+https://github.com/utsavTalwar/confidence-coach.git
~/.confidence-coach-app/bin/confidence-coach
```

On Windows (PowerShell):

```powershell
py -m venv $HOME\.confidence-coach-app
& $HOME\.confidence-coach-app\Scripts\pip install git+https://github.com/utsavTalwar/confidence-coach.git
& $HOME\.confidence-coach-app\Scripts\confidence-coach
```

The install needs [Git](https://git-scm.com/downloads). If you use [pipx](https://pipx.pypa.io), `pipx install git+https://github.com/utsavTalwar/confidence-coach.git` does the same in one step and lets you run plain `confidence-coach`.

If you see `error: externally-managed-environment`, you ran `pip install` outside the folder above. Use the full path to that folder's `pip`, as shown.

Your browser opens at http://localhost:8765. The first run downloads the speech recognition model (about 500 MB), so the first score takes a minute. After that, scoring a two-minute answer takes about 10–30 seconds on a typical laptop.

Options (add them to the command that starts the app):

```bash
confidence-coach --model base.en   # smaller, faster model (~150 MB), slightly less accurate
confidence-coach --port 9000       # use a different port
confidence-coach --no-browser      # don't open a browser tab
```

### With Docker (includes a local AI model server)

```bash
git clone https://github.com/utsavTalwar/confidence-coach.git
cd confidence-coach
docker compose up -d
```

Then open http://localhost:8765. This starts two containers: the app, and [Ollama](https://ollama.com) for the optional AI coach. The first build takes a few minutes. Your questions, settings and downloaded models are kept in Docker volumes between runs. Stop it with `docker compose down`.

To run just the app without Ollama:

```bash
docker build -t confidence-coach .
docker run -p 127.0.0.1:8765:8765 -v confidence-coach-data:/data confidence-coach
```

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
4. Open **Progress** in the top bar to see how your scores change over time. A matrix shows every parameter for every answer, along with how much each has changed and your best score. You can filter it to a single question.

Recording needs microphone permission. Browsers only allow it on `localhost` or HTTPS, so open the app at `http://localhost:8765` rather than your computer's IP address.

## Setting up the AI coach

The first time you open the app, a pop-up asks where the AI coach should run. You can change it later with the **AI coach** button in the top bar.

| Option | Cost | Privacy | What you need |
| --- | --- | --- | --- |
| **Run a model on this computer** (Ollama) | Free | Nothing leaves your computer | 4–8 GB of free memory. Pick a model in the pop-up and press Download. `llama3.2:3b` (2 GB) is a good start; 7–8B models coach better. |
| **Claude** (Anthropic API) | Pay per use, roughly $0.01–0.06 per answer depending on the model | Your transcript and scores are sent to Anthropic; the audio isn't | An API key from [console.anthropic.com](https://console.anthropic.com), or `ANTHROPIC_API_KEY` set in the environment |
| **Another hosted API** (OpenAI-compatible) | Depends on the service | Your transcript is sent to that service | Base URL, API key and model name (OpenAI, Groq, OpenRouter, Together, LM Studio…) |
| **Not now** | – | – | Delivery scores only |

**Using Docker on a Mac?** Docker can't use the Mac's GPU, so the bundled Ollama runs on the CPU and a coaching run can take a minute or two. For faster coaching, install the [Ollama app](https://ollama.com/download) on your Mac, then in the pop-up set the Ollama address to `http://host.docker.internal:11434`. If you run the app without Docker, the default `http://localhost:11434` already points at it.

API keys are saved in the app's data folder (`~/.confidence-coach/settings.json`, or the Docker volume), readable only by your user, and are never sent back to the browser.

The coach's quotes are checked against your transcript, and any quote that isn't really there is removed. The content score is shown separately from the delivery score because AI judgments are less consistent than the acoustic measurements: treat them as a second opinion.

## Privacy

- Audio is processed on your computer and deleted as soon as it's scored. It's never stored or sent anywhere.
- Your own questions, settings and score history are saved in `~/.confidence-coach/`. The history keeps each answer's scores, a few measurements (such as words per minute) and the question, but no audio and no transcript. You can delete one answer or clear it all from the progress view.
- Without the AI coach, the only network requests are the one-time speech model download from Hugging Face and the page's font (Google Sans Flex from Google Fonts). Without internet, the page falls back to a system font.
- With the AI coach on a local model, nothing else leaves your computer (apart from downloading the model). With a hosted option, the transcript and delivery measurements of each answer you score are sent to that provider.
- The app only listens on `localhost`, so other devices on your network can't open it or use your saved API keys.

## What the scores mean (and don't)

The delivery scores measure how you sound, from the acoustics and timing of your voice: steadiness, pitch, pauses, fillers, pace. They don't judge the content of your answer (that's the optional AI coach). The thresholds are first-pass values from speech research and coaching norms, not yet calibrated against human raters. Use the scores to track your own progress over time rather than as an absolute grade. Accents, microphones and background noise can all shift the numbers.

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

![Architecture: the browser page talks to a local FastAPI server, which scores the voice, optionally asks an AI model to coach the content, and saves settings and history on your computer](docs/architecture.svg)

To edit the diagram, open [docs/architecture.drawio](docs/architecture.drawio) in [draw.io](https://app.diagrams.net), then export it as SVG over `docs/architecture.svg`.

- `confidence_coach/analyzer.py` decodes the audio (PyAV) and transcribes it with word timings (faster-whisper). It measures pitch, loudness, jitter and shimmer with Parselmouth (Praat), then computes the raw metrics.
- `confidence_coach/rubric.py` holds the rubric (thresholds, weights, band descriptors, tips) and the scoring. Change the thresholds here to tune it.
- `confidence_coach/coach.py` is the AI coach: the content rubric, the prompt, and the check that drops quotes not found in the transcript.
- `confidence_coach/llm.py` talks to Ollama, Claude (Anthropic SDK, with structured outputs) and OpenAI-compatible APIs through one small interface.
- `confidence_coach/settings.py` stores the coach settings and API keys.
- `confidence_coach/history.py` saves each answer's scores for the progress view.
- `confidence_coach/server.py` is the FastAPI app: `POST /api/analyze`, `GET /api/rubric`, `/api/questions`, `/api/llm/*`, `/api/history` and `POST /api/coach`.
- `confidence_coach/static/index.html` is the record-and-report page.

Contributions are welcome, especially threshold calibration against real ratings.

## License

MIT, see [LICENSE](LICENSE). Dependencies keep their own licenses. Note that [Parselmouth](https://github.com/YannickJadoul/Parselmouth) and Praat are GPL-3.0, so a bundled distribution such as the Docker image includes GPL-licensed components. The Whisper models are MIT-licensed by OpenAI.
