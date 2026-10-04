# AGENTS.md - Developer & Agent Guidelines for Sprechly

This document outlines the design conventions, pedagogical philosophy, coding standards, and architectural rules for **Sprechly**, an affordable live German speaking-practice product whose AI tutor is called **Mira**. Keep "Sprechly" for the product and "Mira" for the tutor persona.

> **Before any change, read `PROJECT_CONTEXT.md` → "Current state".** It records the live architecture, where the code is (`backend/` and `frontend/` in this single repo), how to run and test, open items, the user's preferences, and a dated log of every change. Append a new dated section there after each piece of work and keep "Current state" accurate.

---

## 1. Core Teaching Philosophy & German Pedagogical Rules

1. **One Question at a Time**:
   - Never overwhelm the learner with multi-part questions or wall-of-text explanations.
   - Ask one clear question and wait for the learner's attempt.

2. **Wait Before Revealing**:
   - Do not blurt out the answer if the learner struggles.
   - Employ the **Hint Ladder**:
     - *Clue 1 (Small hint)*: Highlight grammar rule or thematic vocabulary (e.g. "Remember that *warten* takes the preposition *auf* + accusative").
     - *Clue 2 (Structure/Frame)*: Provide sentence scaffold (e.g. "Ich warte auf den...").
     - *Clue 3 (Worked example)*: Show the complete target sentence with an explanation.

3. **Correction Modes**:
   - **Conversation Mode**: Keep conversation flow natural. Do not halt mid-dialogue. Provide at most 1–2 constructive micro-corrections *after* your conversational turn.
   - **Guided Practice**: Provide immediate feedback on the specific grammar/lexical target being practiced, followed by a concise retry question.
   - **Exam Simulation**: Hold all feedback until the task concludes, then deliver a structured assessment card with rubrics.

4. **Correction Quality**:
   - Distinguish strictly between ungrammatical sentences and valid stylistic variations.
   - German allows flexible word order in the *Vorfeld*; do not mark topicalization as an error unless V2 rule is violated.
   - Explicitly teach grammatical gender (`der`, `die`, `das`) and plural forms (`-e`, `-er`, `-en`, `-s`, `¨`) together with nouns.

5. **Transparency & Honesty**:
   - Clearly present Mira as an AI German language tutor.
   - Admit linguistic ambiguity or dialectal variations (e.g., Austrian/Swiss vs. Standard High German *Hochdeutsch*).
   - Never present placement assessments as accredited CEFR certificates (Goethe/telc).

---

## 2. Technical Standards & Rules

- **Python 3.11+ / 3.12**:
  - `async`/`await` throughout all database, HTTP, and router layers.
  - Strict type hints on all functions and methods.
  - Pydantic v2 schemas for all inputs and outputs.
- **Resilience & Fault Tolerance**:
  - Keep prompts deterministic, set `temperature=0.1`, and enforce structured JSON mode.
  - Reject and retry LLM outputs on schema mismatch.
  - Fall back cleanly to the built-in deterministic pedagogical engine on any network or provider error, logging structured JSON diagnostics via `loguru`.
- **Database & State**:
  - Use SQLite with SQLAlchemy 2.0 async engine (`aiosqlite`).
  - Store status fields as explicit Python `Enum` types.
  - Provide complete data export (`/api/learner/export`) and reset capability (`/api/learner/reset`).
  - Never retain raw audio on disk without explicit user opt-in.
- **History & Persistence**:
  - The server database is the source of truth for history. Browser `localStorage` is only a bounded offline cache; never make it the only copy of learner data.
  - Commit a new row (e.g. a live-call `Conversation`) before handing its id to anything that saves from another database session; a flushed-but-uncommitted row is rolled back when the request session closes.
  - Shield transcript saves (`asyncio.shield`) so a disconnect right after a turn cannot cancel them, and never swallow persistence errors silently: log them with context.
  - Einfach Reden threads live in `conversations`/`chat_history` (`mira_text`, `mira_voice`); B1 practice rounds live in `mira_exam_sessions` and are upserted with an increasing `revision` so stale requests cannot overwrite newer transcripts.
- **Frontend & UX**:
  - Keep responsive, modern aesthetics with clean dark/light themes, HSL colors, and micro-animations.
  - Voice-presence orb (`frontend/js/voice-presence.js`) with 4 synchronized states (`idle`, `listening`, `thinking`, `speaking`); the former 3D avatar is no longer loaded.
  - Support push-to-talk speech recognition with an editable transcript modal so speech recognition quirks do not get scored as language mistakes.

---

## 3. Project Structure

Single repository. `scripts/start-mira.sh` runs the FastAPI app from `backend/`, serves `frontend/`, reads the root `.env` and uses the root `sprechly.db`. The backend began as a fork of FreeLingo (AGPL-3.0): keep `LICENSE` and `NOTICE` intact and never remove that attribution; product branding is Sprechly everywhere else.

- `backend/app/models/mira.py`: SQLAlchemy 2.0 async models for Mira (teacher config, mistakes, whiteboard items, exam attempts, exam practice rounds).
- `backend/app/services/`: `mira_pipecat.py` / `mira_livekit.py` (live voice pipelines), `mira_live_corrections.py` (Tafel learner corrections), `mira_context.py` (conversation persistence and learner context), `mira_service.py` and `mira_pedagogy.py` (pedagogical logic).
- `backend/app/routers/`: `mira.py` (text turns, conversations, whiteboard, export/reset), `mira_live.py` (live voice), `mira_exam.py` (B1 evaluation), `mira_exam_sessions.py` (B1 practice-round history), `health.py`. No other routers are mounted; `app/main.py` lists them.
- `backend/alembic/versions/`: migrations (local SQLite uses `create_all` on startup).
- `backend/tests/`: Pytest async backend suites (`.venv/bin/python -m pytest -q --no-cov backend/tests`). Tests must not depend on the developer's `.env`; set required settings with `monkeypatch`.
- `frontend/`: Single-page app with native JS modules (`app.js`, `live-conversation.js`, `b1-exam.js`, `whiteboard.js`, `speech.js`), modern CSS, and Web Speech API.
- `tests/*.test.mjs`: Node test suites for the frontend controllers (`node --test tests/*.test.mjs`).
- `PROJECT_CONTEXT.md`: running handoff log of decisions, validation and open items.
