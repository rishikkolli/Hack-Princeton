# Aurora — voice-first symptom checker

**Live demo: [rishikkolli.github.io/Hack-Princeton](https://rishikkolli.github.io/Hack-Princeton/)**

Say how you feel, and Aurora points you to a reliable health article. It started as a 24-hour **HackPrinceton 2022** project and was rebuilt in 2026 as a tested Python package plus a website that runs entirely in the browser.

**Team:** Kartik Aggarwal, Samarth Dev, Rishik Kolli, Krystian Bista

## What it does

1. **Listens.** You can speak (Web Speech API in the browser, SpeechRecognition in Python) or type.
2. **Understands plain language.** A phrase matcher finds symptoms, handles plurals ("headaches"), and ignores negations ("I don't have a fever", "no fever but a cough").
3. **Checks for danger first.** Warning signs such as chest pain, severe trouble breathing, stroke symptoms, fainting or a stiff neck trigger an urgent "get help now" message before anything else.
4. **Points to sources.** Matched symptoms are ranked by how many signals matched and linked to articles from Mayo Clinic, Healthline, Medical News Today and MedlinePlus.

> Aurora gives general health information, not a diagnosis or medical advice. In an emergency, call your local emergency number.

## Try the website

Use the [live demo](https://rishikkolli.github.io/Hack-Princeton/), or run it locally. Open `index.html` through any static server (the page loads the symptom database with `fetch`, so it won't work from `file://`):

```bash
python -m http.server 8000
# then visit http://localhost:8000
```

Voice input works in Chrome and Edge. Every browser can use typed input.

## Use the Python app

Requires Python 3.9+. The core has no dependencies.

```bash
python -m aurora                                   # chat by typing
python -m aurora --once "fever and a bad cough"    # one-shot answer
python -m aurora --once "chest pain" --json        # machine-readable result
python -m aurora --log sessions.jsonl              # keep a log of sessions

pip install -r requirements-voice.txt              # SpeechRecognition, PyAudio, pyttsx3
python -m aurora --voice                           # talk to it with your microphone
```

Or install it with `pip install -e .[voice]` and run `aurora`.

## Project layout

```
index.html                 website (no build step, no external dependencies)
web/aurora.js              in-browser matcher + chat UI (mirrors aurora/matcher.py)
web/style.css
aurora/data/symptoms.json  single source of truth: conditions, keywords, articles, red flags
aurora/matcher.py          tokenizer, phrase matching with negation, ranking, red flags
aurora/conversation.py     the healthy/sick conversation flow
aurora/speech.py           text and voice I/O backends
aurora/cli.py              command-line entry point
tests/                     pytest suite, including a check that the JS and Python matchers agree
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

To add a symptom, add a condition (keywords and an article) to `aurora/data/symptoms.json`. The site and the CLI both pick it up.

## What changed from the hackathon version

- Rewrote the single script as a package. The new version fixes bugs that kept the original from working end to end: health status was never saved, the exception handling was broken, the transcript path was hard-coded for Windows, and multi-word symptoms could never match.
- Replaced NLTK part-of-speech tagging with phrase matching that handles negation, which is more accurate on short spoken answers and needs no model downloads.
- Added emergency red-flag detection and a clear disclaimer.
- Made the website actually work: the "Get Care" form used to show a pasted terminal transcript, and now it runs the checker in the browser.
- Removed stock photos and placeholder testimonials, and cut the repo from 12 MB to under 100 KB.
