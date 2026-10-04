# Sprechly — affordable live German speaking practice

**Sprechly** lets students practise spoken German every day with **Mira**, an AI German tutor. Speak naturally, get corrected the way a teacher would, and prepare for the B1 speaking exam — without paying for private lessons.

Mira is an AI tutor. Practice feedback and level estimates are not official telc, Goethe or CEFR certificates.

## What you can do

- **Einfach Reden** — live spoken conversation with Mira (or typed chat). Choose *SprachPartner* (natural conversation, gentle micro-corrections) or *Lehrer* (one focused improvement per sentence). Conversations are saved and can be continued later.
- **Tafel** — after each sentence, your real mistakes appear on the whiteboard: red pen through the wrong words, the fix handwritten above, the corrected sentence highlighted, and the grammar rule with a correct example. It never interrupts the conversation; a small notification tells you when there is something new.
- **B1 Prüfungstraining** — timed telc-style speaking practice (Teil 1, 2 and 3) with Mira as exam partner or teacher, followed by sentence-by-sentence feedback, learning targets and focused re-practice. Every round is saved and can be reopened.
- **Notebook & review** — recurring mistakes and vocabulary with spaced repetition (SM-2).
- **Privacy** — raw microphone audio is never stored; only finished transcripts are kept. Export your data any time.

## Quick start

Requirements: Python 3.13+, [uv](https://docs.astral.sh/uv/) (or pip), a Chromium-based browser, and API keys for **Deepgram** (speech recognition and voices) and **OpenRouter** (Mira's replies and feedback).

```bash
uv venv -p 3.13 .venv
uv pip install -p .venv/bin/python -r backend/requirements.txt
cp .env.example .env          # then fill in SECRET_KEY, DEEPGRAM_API_KEY, OPENROUTER_API_KEY
bash scripts/start-mira.sh    # serves http://127.0.0.1:8000 (MIRA_PORT=8765 to change the port)
```

Open http://127.0.0.1:8000 and press the microphone button to talk to Mira.

## Tests

```bash
node --test tests/*.test.mjs                                   # frontend controllers
.venv/bin/python -m pytest -q --no-cov backend/tests           # backend
```

## Project layout

```
backend/            FastAPI service (Python)
  app/routers/      mira.py, mira_live.py, mira_exam.py, mira_exam_sessions.py, health.py
  app/services/     live voice (mira_pipecat.py, mira_livekit.py), Tafel corrections,
                    conversation memory, tutoring logic, SM-2
  app/models/       SQLAlchemy models
  alembic/          database migrations (SQLite tables are created automatically)
  tests/            pytest suites
frontend/           browser app (plain JavaScript modules, no build step)
tests/              Node tests for the frontend
scripts/            start-mira.sh
PROJECT_CONTEXT.md  detailed architecture, decisions and change log
```

## License

Sprechly is licensed under the **GNU Affero General Public License v3.0** (see `LICENSE`). Its backend is a modified version of [FreeLingo](https://github.com/artcc/freelingo) by Arturo Carretero Calvo — see `NOTICE`. If you run Sprechly as a service for others, the AGPL requires you to offer them the source code of the version you run.
