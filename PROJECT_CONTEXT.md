# Sprechly — Project Context and Handoff

Last updated: 2026-10-04. **Read the "Current state" section first.** Everything from "Baseline architecture (2026-09-20)" down is a chronological log written before the 2026-10-04 rebrand; when an older section disagrees with "Current state" or a later dated section, the newer text wins. Historical sections may still mention the former nested backend repository (`repos/…`), the removed 3D avatar or removed hosted features — those no longer exist.

## Current state (2026-10-04) — start here

### What Sprechly is and what the user cares about
- **Sprechly** is an affordable live German speaking-practice product for students; its AI tutor persona is **Mira** (keep both names: Sprechly = product, Mira = tutor). Built and tested for Sahil (B1 goal). Tabs: **Einfach Reden** (live spoken conversation, also typed), **B1 Prüfungstraining** (telc-style speaking practice: Teil 1/2/3, Partner and Lehrer modes, timer, AI evaluation), **Tafel** (whiteboard), lessons, notebook, settings.
- Top priority: natural, reliable **live spoken German conversation** (Pingo-AI-like). Validate voice changes over several consecutive turns with pauses and interruptions, never a single reply.
- Real-microphone testing by Sahil is still the main open gap: all provider tests so far used synthetic speech (macOS `say`, generated PCM) or typed text.

### Where the code is
- `frontend/` (root, vanilla JS, no build): `app.js` (tabs, Einfach Reden history, Tafel notifications), `live-conversation.js` (live call client), `b1-exam.js` (B1 controller + server history sync), `whiteboard.js` (Tafel incl. learner correction cards), `speech.js` (replay/Wiederholen voice), `voice-presence.js`, `mic-helper.js`, CSS in `css/style.css` + `css/redesign.css`.
- Backend = `backend/` in this single repo (FastAPI; mounted routers: `health`, `mira`, `mira_live`, `mira_exam`, `mira_exam_sessions` — see `app/main.py`). It began as a fork of FreeLingo (AGPL-3.0, Arturo Carretero Calvo); `LICENSE` + `NOTICE` must stay. Key files: `app/services/mira_pipecat.py`, `mira_livekit.py`, `mira_live_corrections.py`, `mira_context.py`; `app/routers/mira.py`, `mira_live.py`, `mira_exam.py`, `mira_exam_sessions.py`; models `app/models/mira.py`; migrations up to `0053_mira_exam_sessions`.
- Run: `bash scripts/start-mira.sh` → http://127.0.0.1:8000 (uses root `.venv`, root `.env`, root `sprechly.db`; SQLite tables are created by `create_all` on startup). Stop only the confirmed listener on port 8000 (`lsof -nP -iTCP:8000 -sTCP:LISTEN`). Copy `.env.example` for a new setup; settings ignore unknown `.env` keys.
- Voice diagnostics (no audio, no transcript text): `.logs/mira-voice.jsonl` — useful for real evidence (turn confidence, uncertain turns, TTS timing, corrections found).

### Live voice pipeline (current)
Browser mic PCM16 → `/api/mira/live/pipecat` WebSocket (or LiveKit WebRTC, option 2, falls back to Pipecat) → Deepgram Nova-3 German STT + Silero VAD → OpenRouter `MIRA_PIPECAT_MODEL` (`openai/gpt-4o-mini`) → TTS chosen by the replay voice:
- **Deepgram Aura-2 German** (default `aura-2-viktoria-de`; also lara, elara, aurelia, julius) with a fixed 2.0× gain + soft knee (`AURA2_OUTPUT_GAIN`, `apply_output_gain`), or Microsoft Edge voices (`de-DE-*Neural`). `create_mira_tts()` picks the stage. `/api/mira/tts` (Wiederholen) uses the same voice/gain. Voice choice persists in browser `localStorage` key `mira_tts_voice`.
- Pause allowance before a turn ends: VAD 0.2 s + `USER_SPEECH_TIMEOUTS` quick 0.6 / balanced 1.3 / patient 2.0 s (B1 uses patient).
- STT "unclear, please repeat" only when utterance confidence < 0.5, mean word confidence < 0.5, or a 4+ letter word < 0.3 (`MIN_TRANSCRIPTION_CONFIDENCE`, `MIN_MEAN_WORD_CONFIDENCE`, `WEAK_WORD_CONFIDENCE`).
- Required keys in root `.env`: `DEEPGRAM_API_KEY`, `OPENROUTER_API_KEY` (optional LiveKit keys). Gemini AI Studio credits were depleted on 2026-10-03 (HTTP 402), so Gemini voices/live are unusable until topped up.

### Tafel (live corrections of the learner)
- After each finished learner turn in Einfach Reden (≥3 words, not STT-uncertain; voice or typed), `LearnerCorrectionRelay` → `analyze_learner_turn()` (OpenRouter `MIRA_EXAM_MODEL` = `openai/gpt-4.1`, temp 0.1, JSON, schema-validated, one retry, `None` on failure) returns every mistake (max 8) with `wrong/right/category/explanation/rule_name/rule/example` + optional `sentence_structure`. Fixes must quote the learner; accent-only loanword fixes are dropped, umlauts kept.
- Event `learner_correction` → toast + red counter on the Live-Tafel button; the Tafel **never auto-opens**. Opening it draws a paper card: red-pen strike, handwritten fix, highlighter on the corrected sentence, numbered notes with 📘 Regel + ✓ example, 🧩 Satzbau. Saved as whiteboard item type `learner_correction`.
- Disabled during B1 exam sessions (feedback held for the evaluation). Notes generated from Mira's own replies are no longer created in live calls; old ones are hidden (not deleted).

### History (current, server is the source of truth)
- **Einfach Reden**: `conversations` + `chat_history` (`source` `mira_text` / `mira_voice`). Live route commits the conversation before saving; transcript saves are `asyncio.shield`ed. `/api/mira/conversations` hides empty threads and titles placeholder threads with the learner's first sentence. App start reopens the newest thread; "＋ Neu" starts a new one.
- **B1**: table `mira_exam_sessions` via `GET /api/mira/exam/sessions`, `GET/PUT /api/mira/exam/sessions/{id}` (idempotent snapshot upsert with increasing `revision`; forward-only status; server assigns `round_number`). `b1-exam.js` syncs (debounced while running, immediately at end, `keepalive` on pagehide, retries), imports browser-only rounds once, lazy-loads old rounds. `localStorage` is a bounded cache only. Evaluation reports live in `mira_exam_attempts` (linked by `report_id`).
- `/api/mira/export` includes conversations and B1 rounds. `/api/mira/reset` does not delete history.
- Pre-2026-10-03 live voice calls were never saved (the commit bug) and cannot be recovered.

### Tests and checks
- Frontend: `node --test tests/*.test.mjs` (80 passing on 2026-10-04).
- Backend: `.venv/bin/python -m pytest -q --no-cov backend/tests` (203 passing on 2026-10-04, ~2 minutes; one Edge TTS test needs network). Works from the repo root or from `backend/`; tests must not depend on the developer's `.env`.
- Lint touched files: `.venv/bin/ruff check <files>` (config in `backend/pyproject.toml`); `git diff --check`. Pre-existing Ruff errors in `app/routers/mira.py` and some services are older code; don't mass-reformat.
- Visual checks without Playwright: headless Chrome (`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome --headless=new --screenshot=...`) on a small HTML page that loads `frontend/js/whiteboard.js` + CSS.

### Git state
- Single repo since 2026-10-04. On 2026-10-04 Sahil asked for a fresh history: `main` contains exactly **one root commit** ("feat: Sprechly — affordable live German speaking practice with Mira"); the three earlier local commits were deleted and garbage-collected (no remote existed). The old commits survive only inside the backup tarball below. Never commit `.env`, `sprechly.db`, `google_service_account.json` or `.logs/` (all ignored); a secret scan of the staged files found no keys.
- Full pre-rebrand backup (incl. the old nested repo's git history): `~/ai/sprechly-backups/talking-tota-before-rebrand-2026-10-03.tar.gz`.
- Commit only when Sahil asks; branch first if on `main`.

### Rules and preferences to keep
- Follow root `AGENTS.md` (pedagogy: one question at a time, hint ladder, corrections per mode, articles + plurals with nouns, valid Vorfeld word order, honesty about AI and non-official CEFR/telc; tech: async, type hints, Pydantic v2, temp 0.1 + JSON + retry for LLM, enums for statuses, history rules).
- Keep `README.md`, `AGENTS.md` and this file in sync with behaviour changes (the former upstream spec/changelog files were removed with the hosted features on 2026-10-04).
- Never store raw audio; never log transcript text in diagnostics; never copy secrets from `.env` into docs.
- Don't leave test data in `sprechly.db`; if a check creates rows, delete exactly those rows afterwards (Sahil's own rows must stay).
- Sahil writes requests informally ("increase the latency" meant "wait longer before deciding I finished speaking"); confirm intent from evidence (logs, DB) rather than guessing.

### Open items / next candidates
1. Sahil's real-microphone acceptance test of turn-taking, recognition and the Aura-2 voice; tune `USER_SPEECH_TIMEOUTS` / confidence thresholds from `.logs/mira-voice.jsonl` if needed.
2. Confirm in Sahil's browser that his existing local B1 rounds were uploaded (B1 Verlauf after refresh).
3. Tafel corrections run only for live sessions; typed Einfach Reden outside a call still uses the older text-turn corrections.
4. LiveKit direct browser join was unverified (fell back to Pipecat in the test browser).
5. Future work: commit on top of `main` when Sahil asks; no remote is configured yet (add one before publishing; see item 6).
6. AGPL §13: before offering Sprechly to students as a hosted service, publish the source and add a visible "Quellcode" link in the app (needs a public repository URL).
7. Rename the local workspace folder (`talking-tota`) only if Sahil wants; nothing in the code depends on it.

---

## Baseline architecture (2026-09-20, historical — superseded where "Current state" differs)

### Actual local architecture

```text
talking-tota/
├── frontend/                       Active Mira SPA; no frontend build needed
│   ├── index.html                  Tabs, voice controls, B1 engine badge
│   ├── js/app.js                   Main controller and tab/session coordination
│   ├── js/live-conversation.js     General live conversation client
│   ├── js/b1-exam.js               B1 exam controller and Pipecat client
│   ├── js/live-capture-worklet.js  20 ms PCM16 microphone frames
│   ├── js/voice-presence.js        Lightweight audio output and pulsing voice orb
│   ├── js/speech.js               Legacy speech flow, suppressed during live calls
│   ├── css/redesign.css            Voice-first responsive app design system
│   ├── css/live.css                Live conversation styling
│   └── static/                    Retained legacy TalkingHead assets (not loaded by the app)
├── repos/<former-backend>/               Nested Git repository / gitlink
│   ├── backend/app/               FastAPI backend serving Mira
│   ├── backend/tests/             Python tests
│   └── frontend/                  Separate upstream backend Next.js frontend
├── tests/                         Node tests for the active Mira voice controllers
├── scripts/start-mira.sh          Local server launcher
├── .venv/                         Local Python 3.13.3 runtime at verification
├── .env                           Local configuration; never copy secrets into docs
├── sprechly.db                   Local SQLite application data
└── PROJECT_CONTEXT.md             This handoff
```

Root Git also records a `repos/TalkingHead` gitlink. The running SPA loads its copied assets from `frontend/static/`; do not confuse that with the gitlink checkout. Inspect both root and nested Git status before editing or committing. The former nested backend documentation describes a broader hosted product and a different Python target; its Docker/Next.js startup instructions are not the local Mira startup path.

## Voice pipeline as of 2026-09-26 (historical — TTS, timeouts and thresholds superseded on 2026-10-03)

```text
Browser microphone (continuous PCM16, including silence)
  → /api/mira/live/pipecat WebSocket
  → stateful resampling to 16 kHz
  → Deepgram Nova-3 German STT + local Silero VAD / Pipecat turn handling
  → shared conversation context and OpenRouter text LLM
  → Microsoft Edge Neural TTS using the selected replay voice/rate/volume/pitch
  → 24 kHz PCM audio + transcripts back to browser
```

- **Pipecat is the preferred general conversation provider.** (Option #1 in the Live-Audio selector).
- **LiveKit is the 2nd provider option.** (Option #2 in the Live-Audio selector: "LiveKit · WebRTC Voice"). Integrates Pipecat's `LiveKitTransport` server-side with client-side WebRTC via `livekit-client.umd.min.js`, retaining the identical Deepgram Nova-3 German STT, OpenRouter LLM, Silero VAD, Edge Neural TTS, and live Tafel synchronizer.
- **B1 Prüfung (Telc) uses Pipecat only.** The interface identifies Pipecat with Deepgram STT; it has no provider selector or automatic provider fallback.
- OpenRouter is still used **inside Pipecat for text generation**. Removing the old exam audio-provider choices did not remove OpenRouter from this pipeline.
- Required configuration: `DEEPGRAM_API_KEY` and `OPENROUTER_API_KEY` in the server environment/root `.env`. For LiveKit, optional `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` enable native WebRTC voice.
- `MIRA_PIPECAT_MODEL` defaults to `openai/gpt-4o-mini`. This dedicated voice setting avoids the generic `openrouter/free` route, which stalled during an earlier check.
- Dependency requirement: `pipecat-ai[deepgram,silero,openai]>=1.11.0,<1.12`, `livekit>=1.1.20`, and `livekit-api>=1.2.1`.
- Active Pipecat speech output uses **Microsoft Edge Neural TTS**, matching the default replay voice `de-DE-SeraphinaMultilingualNeural`. The selected replay voice and rate/volume/pitch are sent in the Pipecat WebSocket start message; the `MIRA_PIPECAT_TTS_VOICE` setting is its fallback default. Deepgram remains the live German STT provider.
- Edge TTS synthesizes each Pipecat text segment, then decodes it to mono 24 kHz PCM and emits 50 ms frames. The segment is buffered before playback so the same replay voice can complete the phrase reliably; a direct check of the user's sample phrase took about 1.18 seconds for synthesis. Voice playback gain is 1.35 in both live and replay. No chunk-level normalization or compressor is used.
- Availability requires both provider keys; the server no longer advertises a working Pipecat microphone session without STT credentials.
- Optional alternatives remain `/api/mira/live/openrouter`, `/api/mira/live/gemini`, and `POST /api/mira/live/call` for direct OpenAI WebRTC. They are not the B1 exam path.
- Earlier user interest in Codex authentication was investigated: ChatGPT/Codex login does not provide general OpenAI Realtime API authorization. Do not extract or reuse Codex credentials. Direct OpenAI Realtime requires separate API access.

### Key backend files

- `backend/app/services/mira_pipecat.py`: serializer, streaming resampler, context aggregators, Deepgram STT, Edge Neural TTS, OpenRouter, VAD, turn notifications, whiteboard processor, error reporting and cleanup.
- `backend/app/routers/mira_live.py`: availability, local-origin guards, voice routes, conversation/exam prompts, handshake models.
- `backend/app/core/config.py`: provider and model configuration.
- `backend/app/routers/mira_exam.py`: B1 topics and assessment.
- `backend/app/services/mira_pedagogy.py`: live whiteboard action extraction.

### Current WebSocket protocol

Connect to `ws://localhost:8000/api/mira/live/pipecat` from the same local origin. This is **not** `/ws/mira-live?provider=pipecat&token=JWT`.

Initial JSON handshake:

```json
{
  "scenario": "free_conversation",
  "sample_rate": 24000,
  "pace": "patient",
  "exam_mode": "partner",
  "exam_teil": 1,
  "exam_topic": "Kontaktaufnahme & Sich kennenlernen"
}
```

For general conversation, omit exam fields or use `exam_mode: "standard"`. Supported browser input rates are 16000, 24000, 44100, and 48000 Hz. Wait for `ready`, then stream binary PCM16 frames continuously. Output audio is 24000 Hz.

- Client controls: `text`, `cancel`, `ping`.
- Server events: `ready`, `user_speech_start`, `user_speech_stop` (recognized text), `user_text_start`, `turn_cancelled`, `response_start`, `audio`, `transcript`, `board_action`, `response_done`, `interrupted`, `error`.
- **Server owns Pipecat turn IDs.** Browser RMS detection must not also commit or cancel Pipecat speech turns. The old browser VAD is retained only for other providers.
- Response IDs remain attached to their response when a new user turn begins. Clients discard stale audio instead of mislabeling it as the new reply.
- The local paid-provider relay checks loopback clients, host, origin and forwarded headers. It is not a public authenticated voice endpoint.

## Work completed

### Initial voice integration

- Made live conversation a primary UI flow instead of waiting for a complete text response followed by a complete legacy audio request.
- Added microphone AudioWorklet capture, PCM playback, interruption/mute controls, and latency display.
- Fixed the microphone worklet syntax error and Pipecat socket routing for typed messages and cancellation.
- Fixed duplicate transcript delivery and sentence-level events that incorrectly restarted response playback.
- Delayed `ready` until pipeline startup; propagated provider failures rather than silently staying connected.
- Added a dedicated fast OpenRouter text model for Pipecat and required both STT/LLM keys.
- Verified real Deepgram authentication, LLM requests, and returned spoken audio.

### Latest reliability fixes requested by the user

User symptoms: Mira reintroduced herself during ongoing conversation, sometimes stopped answering until repeatedly asked “Kannst du mich hören?”, B1 still offered Gemini/OpenRouter audio, and the avatar grew into a close-up as chat expanded.

Implemented changes:

1. **One speech-turn detector for Pipecat.** Removed competing browser speech commits/cancellations, retained continuous microphone audio, and adopted server turn events in both clients.
2. **Pause handling.** Explicit Pipecat speech-timeout strategy replaces the implicit Smart Turn default. Quick/balanced/patient timeouts are 0.35/0.65/1.0 seconds in addition to VAD behavior; exam sessions request patient pacing. Silero uses confidence 0.6, start 0.2 s, stop 0.2 s, minimum volume 0.3.
3. **Continuous resampling.** `soxr.ResampleStream` retains filter history across small browser frames, including 44.1 kHz input.
4. **Session continuity.** One context aggregator pair remains alive per WebSocket. Prompts allow introductions only on the first assistant turn and explicitly instruct continuation after pauses, repeated greetings, interruptions or hearing checks.
5. **Safe interruption and mute.** Old reply IDs are rejected. Muted Pipecat sessions send zero samples; microphone tracks are disabled. Playback queues are cleared on interruption.
6. **B1 lifecycle.** Pipecat-only connection, exam-specific handshake, timer starts after `ready`, real recognized user text enters the exam transcript, and completion waits for queued playback. No automatic provider switch that resets context.
7. **Stale async work is ignored.** Generation checks prevent old sockets or late microphone permission from reviving an ended exam. Switching into B1 also stops a still-connecting general call. Legacy TTS is stopped and suppressed during exams.
8. **Bounded provider stalls.** The Pipecat OpenRouter client uses a 15-second timeout and one retry; Edge-TTS uses 10-second connection and 15-second receive timeouts. Provider failures are surfaced explicitly.
9. **Stable avatar sizing (historical).** The old root flex/grid layout previously grew with transcript intrinsic height, changing TalkingHead’s render size/aspect. That bug was fixed before the 2026-09-24 voice-first redesign removed the TalkingHead runtime and 3D stage entirely.

## Earlier validation of the Pipecat reliability changes (2026-09-20)

The following focused checks were completed before the current UI and TTS edits:

- **27 backend tests passed** across Pipecat, live voice, exam, and frontend-serving/pedagogy integration tests.
- **15 Node frontend tests passed** across both voice controllers.
- Ruff/Black checks were run for the Pipecat service/tests; root and nested `git diff --check` passed.
- Existing installed Python dependencies passed `uv pip check` during integration.
- Chrome/Playwright checks with synthetic German microphone audio verified both tabs, returned audio, consecutive exam turns, mute, tab switching, cleanup, and no browser page errors.
- Three turns over one exam WebSocket verified memory: learner stated Dresden/Bäcker; Mira recalled both, then answered a hearing check while continuing that topic without another introduction. Repeated after the final restart.
- Avatar stress test: **150 general-chat messages + 100 exam messages**. Measured avatar canvas remained **419 × 673 px**, with unchanged camera aspect/FOV at the tested desktop viewport. Mobile width check at 390 × 844 had no horizontal overflow.
- `/health` returned OK after restart.

These are focused checks, **not** a claim that the full upstream backend suite or global 70% coverage gate passed. An earlier focused run accidentally applied the global coverage gate: its tests passed but coverage failed because only selected files ran. Focused reruns used `--no-cov`. The Pipecat TTS synthesis test calls the external Edge service; not all these tests are network-isolated.

Latency was not zero with the earlier Edge-TTS implementation: one browser test measured 4.30 seconds; a later general-call check displayed 2.11 seconds from server turn-stop to first audio. The measurement boundaries differed. These figures predate the 2026-09-26 selected-replay-voice path and are not a benchmark of the current code.

Temporary debugging artifacts may still exist under `/tmp/mira-voice-check-fDqEw6/` (Playwright scripts, synthetic audio, avatar screenshot), `/tmp/mira_continuity.py`, and `/tmp/mira-reliability-server.log`. They are disposable and are not checked-in regression infrastructure. Tests used synthetic audio, not recorded user microphone audio.

## Run and verify locally

Run from `/Users/sahil-mac/ai/talking-tota`:

```bash
bash scripts/start-mira.sh
# Alternate port when needed:
MIRA_PORT=8765 bash scripts/start-mira.sh
```

The script uses root `.venv/bin/python`, starts `app.main:app` from `repos/<former-backend>/backend`, and binds to `127.0.0.1`. No separate Next.js server, static HTTP server, Docker stack, local Whisper or Kokoro is needed for this Pipecat path. Do not overwrite `.env` to follow generic upstream backend setup instructions.

Before restarting, inspect the listener and stop only the confirmed Mira process:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/api/mira/live/config
```

Focused regression commands:

```bash
.venv/bin/python -m pytest \
  backend/tests/test_mira_pipecat.py \
  backend/tests/test_mira_live.py \
  backend/tests/test_mira_exam.py \
  backend/tests/test_mira_frontend.py -q --no-cov
node --test tests/*.test.mjs
.venv/bin/ruff check backend/app/services/mira_pipecat.py backend/tests/test_mira_pipecat.py
.venv/bin/black --check --target-version py313 backend/app/services/mira_pipecat.py backend/tests/test_mira_pipecat.py
```

Use `--target-version py313` for this local interpreter; the nested project's py314 formatting target caused an earlier compatibility issue. Use `uv pip` if package checks/installations are necessary; root `.venv` did not contain the `pip` module.

## Git/worktree handoff (2026-09-20, historical — see "Current state → Git state")

No commit, push or deployment was performed for these fixes. Existing user changes were preserved. At this handoff:

- Root modified: `.gitignore`, `frontend/css/live.css`, `frontend/index.html`, `frontend/js/app.js`, `frontend/js/b1-exam.js`, `frontend/js/live-conversation.js`, `tests/b1-exam.test.mjs`, `tests/live-conversation.test.mjs`; nested gitlink shows dirty state.
- Root untracked: `PROJECT_CONTEXT.md` and `scratch/`.
- Former nested backend modified: `backend/app/core/config.py`, `backend/app/routers/mira_live.py`, `backend/requirements.txt`.
- Former nested backend untracked: `backend/app/services/mira_pipecat.py`, `backend/tests/test_mira_pipecat.py`.

This includes user work predating the fixes. Inspect actual diffs before staging. In particular, untracked Pipecat service/tests must not be omitted if the user later requests a commit. Root and nested repository commits are separate operations.

## Remaining work and practical limits (2026-09-20, historical — see "Current state → Open items")

1. Obtain the user's real-microphone feedback on sustained conversation, background noise, headphones/speaker echo, and B1 pacing. Synthetic tests do not prove reliability in every acoustic condition.
2. Measure first-audio latency and voice quality with the selected Microsoft Neural voice using the real microphone. Pipecat buffers each synthesized text segment before sending 50 ms PCM frames; the exact test phrase took about 1.18 seconds to synthesize. Preserve interruption and turn continuity when tuning speed.
3. A transient Pipecat disconnect now gets up to three automatic retries in both general conversation and B1 practice. The browser sends the last 20 current-session transcript turns (bounded to 800 characters each), and the backend validates/caps the handoff at 24 entries while preserving turn numbering. This is only an automatic socket-recovery path: manually ending/restarting, reloading the page, or exhausting retries starts a fresh session; there is no durable cross-page conversation restore.
4. Prompts reduce repeated greetings, but generative behavior is not a hard guarantee. Investigate real traces if repetitions recur rather than merely adding more prompt rules.
5. General and exam controllers remain separate JavaScript implementations. Changes to their shared Pipecat protocol must be tested in both; exam now has dedicated regression coverage.
6. Other upstream backend/root overview/specification files have not been comprehensively synchronized with this work. This user request authorizes updating this existing context file. Do not claim the API/services/architecture specs, README, changelog or version records were updated too.
7. Full upstream backend CI validation and deployment remain outside the completed work.

## Instructions and decisions to preserve

- Read root `AGENTS.md` and applicable nested instructions before changes.
- User explicitly authorized fixing validation failures and continuing; do not ask again for the previously authorized voice/debugging work.
- The user explicitly requested this context-file update. Earlier documentation-edit approval was pending; do not re-ask permission for this update, and do not infer authorization to rewrite unrelated documentation.
- No secrets in source, logs shown to the user, or this handoff. Never retain real raw microphone audio on disk without opt-in.
- No agent delegation was requested; work so far was performed in the current task.
- Teaching rules: one question at a time; hint ladder before revealing answers; natural micro-corrections in conversation; exam-partner mode holds corrections until evaluation; teach noun articles and plurals; respect valid German word order; Mira is an AI tutor and exam practice is not an accredited certificate.

## 2026-09-24 UI and B1 practice follow-up (historical; voice TTS superseded 2026-09-26)

The user asked to stop services, correct layout drift, and make the B1 voice agent more intuitive. Mira's confirmed listener on `127.0.0.1:8000` (PID 78068) was stopped and the port was checked afterward. **Leave the app stopped at handoff.**

Current edits in this follow-up:

- General chat now constrains transcript scrolling to the conversation column, keeps the message composer in the column, removes the split's oversized minimum height, and stacks the optional whiteboard based on workspace width. The avatar column uses a responsive width. The navbar wraps before its tabs overflow.
- The B1 timer uses a responsive grid; task cards, transcript bubbles, and headers can shrink and wrap within the actual exam pane. The B1 page no longer adds a second layer of large padding. The redemittel sheet starts closed.
- B1 audio is presented as a Pipecat/Deepgram badge instead of a one-option provider selector. Starting role, mode, task, and mic controls are locked while an exam call is active. The ready status now matches whether Mira or Sahil starts. Timer expiry no longer raises an interrupting browser alert.
- At this date, Pipecat TTS was switched to Deepgram Aura-2. The later voice-fidelity update below restores Microsoft Neural output so live voice matches **Wiederholen**; Deepgram remains in use for Nova-3 STT.
- “Prüferin & Feedback” is now “Prüfungstraining.” `b1_exam_session_config` gives Teil-specific one-prompt coaching and defers corrections until evaluation; Pipecat openers no longer present Mira as an official examiner. Scorecard/history text now says telc-oriented AI practice feedback and clearly disclaims official assessment/certification. Deterministic grade labels are practice categories.
- User and assistant transcript text is HTML-escaped before rendering so transcript punctuation cannot break the dialogue panel.

No tests were added or run for this follow-up. No browser visual pass was run because the app was stopped by request; screenshots already in the workspace are from before these CSS edits. Use a later authorized app launch to inspect desktop, narrow laptop, and mobile layouts and try each B1 Teil in both modes. Existing prior test/browser results above refer to the earlier voice integration, not these edits.

No tests were added or run for this follow-up. Static JS/Python syntax and focused diff checks pass; no interactive audio or visual validation was possible while the app remained stopped. The measured impact and Aura-2 voice quality still need a later live run. Do not restart services at the end of this task unless the user asks.

## 2026-09-24 B1 timed training and mastery follow-up

This later user request supersedes the earlier instruction to leave the app stopped: the user asked to start the application, and the updated app is now running at `http://127.0.0.1:8000` (health endpoint returned `ok`).

- Teil 3 is six minutes (`360` seconds) in the exam topic API, UI card, and frontend fallback.
- In Prüfungstraining, time reaching zero immediately gates microphone audio to silence, keeps the Pipecat connection open for 1.4 seconds so Deepgram can finalize the last turn, then closes the session and automatically runs the B1 evaluation. Prüfungspartner retains its manual end-of-task evaluation flow.
- The teacher prompt asks one relevant, fair, unexpected B1 follow-up after the learner has answered twice. It stays on one question at a time.
- The evaluation reports visible `äh/ähm/um` fillers and clear English phrases only when found in unedited transcript text. It does not claim to infer thoughts or untranscribed language, and it does not score pauses or pronunciation from text.
- Concrete corrections are stored in the existing `MiraMistake` notebook with B1 exam categories. The scorecard keeps these open until Sahil marks a correction secure after practising it without help. The overall report averages saved practice attempts and surfaces the weakest rubric areas; it remains an AI practice estimate, not a CEFR certificate.
- Verification: `node --test tests/*.test.mjs` passes 18 tests; focused backend exam/live/Pipecat/frontend tests pass 30 tests with `--no-cov`; Ruff and `git diff --check` pass. An initial isolated pytest run reported coverage below the repository's global 70% threshold because only one test file was included; rerunning the focused suite with coverage disabled passed.
- The server restart and API checks verified `/health` and `/api/mira/exam/topics` (`Teil 3 = 360`). No live microphone conversation was performed during this follow-up.

## 2026-09-24 B1 audio playback follow-up

- The scorecard called `app.speech.speak()`, but `MiraSpeechService` exposes `speakGerman()`. Its fallback therefore invoked `MiraAvatarController.speak()`, which only animates the mouth using a silent buffer. B1 feedback and redemittel playback now call `speakGerman()`; the scorecard no longer uses avatar-only lip sync as an audio fallback.
- Browser speech fallback starts avatar lip sync only on the browser utterance's `onstart` event, avoiding silent-mouth animation if speech never begins. Neural TTS resumes the avatar audio context after synthesis, and live/B1 PCM playback attempts to resume a suspended output context.
- B1 begins each session with `currentTurnId = 0`, matching Pipecat's synthetic opening response tagged as turn 0; added a regression test that verifies its first audio chunk is accepted.
- When Mira starts the exam, the microphone stays gated until the complete opening audio has finished. The task timer begins at that point, so early input/VAD cannot interrupt the greeting or consume practice time before the learner can hear it.
- Verification: frontend Node tests pass (21), focused backend tests pass (30), Ruff and diff checks pass. The running `/api/mira/tts` endpoint returned `audio/mpeg` with 20,448 bytes for a short German test phrase. A live microphone conversation was not conducted.

## 2026-09-24 Voice-first app redesign

The user requested a full app redesign using `frontend/Mira_Pruefungstraining_Prototype.html` as a visual reference, with live spoken German as the center of the experience and no 3D avatar. The supplied prototype is a presentation reference only: its fake conversation logic was not copied.

- Replaced the previous top-tab/avatar-stage layout with a compact navigation rail, page title and scenario header, voice preferences popover, and responsive learning workspace. On mobile the navigation moves to a fixed bottom rail.
- Removed the Three.js/TalkingHead import map, avatar canvas/fallback/subtitle stage, camera controls, and `frontend/js/avatar.js`. The old `frontend/static/talkinghead/` assets remain on disk but are no longer loaded by the active app.
- Added `frontend/js/voice-presence.js`: an audio-only controller for idle/listening/thinking/speaking states and a small pulsing orb. The orb grows with decoded playback level through Web Audio `AnalyserNode`; audio uses the shared AudioContext, a 1.35 gain stage, and existing audio-control callbacks. The Web Audio analyser API was checked through Context7/MDN. There is no avatar lip-sync or 3D runtime.
- Added `frontend/css/redesign.css` with the shared responsive palette, spacing, cards, focus/motion behavior, voice animation, and mobile navigation. Legacy style tokens now map onto the new theme so lessons, exercises, flashcards, settings, exam transcript and whiteboard controls use a consistent surface system.
- Preserved the existing conversation, Pipecat microphone flow, B1 timers/coaching, live transcript, task prompts, evaluation, lessons, notebook, settings, and whiteboard. B1 keeps the Pipecat/Deepgram badge and no audio-provider selector. The B1 timer and live transcript now share a right-hand stack on desktop; mobile places the timer before the task and transcript afterward.
- Replay and stop controls stay hidden until their corresponding action is available. The exam mute/interrupt controls are hidden while disabled. This reduces dead controls without removing any existing action.

Verification on this redesign:

- `node --test tests/*.test.mjs`: 22 passed, 0 failed.
- `node --check` passed for `app.js`, `speech.js`, `live-conversation.js`, `b1-exam.js`, and `voice-presence.js`; `git diff --check` passed.
- Browser review covered the live conversation, B1 exam, whiteboard, lesson, notebook, and settings screens at the normal desktop viewport; mobile review used 390 × 844. The voice screen, exam task/timer/transcript order, lesson palette, notebook card sizing, bottom navigation, and horizontal whiteboard toolbar were visually inspected.
- A real microphone/live session was not started during the visual pass. Do not treat the visual review as proof of microphone permission, network latency, or live Pipecat audio quality. The app remains available at `http://localhost:8000`.
- No standalone sequential-thinking tool was available in this environment; implementation proceeded in sequential inspect, edit, test, and visual-review passes. No Context7 frontend framework migration was needed because the app is native HTML/CSS/ES modules.

The prototype HTML is user-provided reference material. Keep it in `frontend/` unless the user asks to remove it.

## 2026-09-24 Pipecat recovery and desktop layout follow-up

The user reported intermittent realtime conversation drops and asked for a modest desktop design improvement. Recovery now applies to both `Mit Mira sprechen` and B1 exam practice:

- Pipecat application pings now receive matching pong events. Both clients check for stale heartbeat replies every 15 seconds and treat a 45-second silence as a dead connection.
- A transient socket close/error or missing `ready` event pauses microphone forwarding, clears stale queued playback, and retries Pipecat up to three times with short increasing delays. The existing microphone stream, AudioContext and worklet are reused rather than acquired/created again. The user can still end the call during recovery.
- Each replacement connection is marked as resumed, so B1 does not replay its exam opener even if the outage happened before a transcript arrived. Up to 20 recent transcript turns (800 characters per turn) and the last turn number are sent; the backend accepts only user/assistant entries, with at most 24 messages and 800 characters per entry. The system prompt instructs Mira to continue the same exchange without repeating the greeting or completed answer. A learner is told to repeat a sentence if it was being spoken during the outage.
- B1 pauses its task countdown during recovery and resumes from the remaining time once connected. Transcript turns start on a new boundary between separate practice attempts, so saved history does not merge into the resumed-session context.
- Desktop conversation is now a two-column voice-control and transcript workspace. Wide desktop navigation shows labels, exam type and transcript text use a more readable scale, and a high-specificity selector keeps inactive tabs hidden. A branded SVG favicon removes the previous missing-favicon console error.

Verification for this follow-up:

- `node --test tests/*.test.mjs`: **27 passed**. New coverage checks both general-chat and B1 recovery scheduling, transcript bounds/role mapping, B1 turn continuity and transcript boundaries.
- Focused backend Pipecat/live tests: **23 passed; 1 network-dependent Edge TTS synthesis test deselected**. When included, that test could not resolve `speech.platform.bing.com`; it is unrelated to the heartbeat or reconnect logic.
- Ruff, JavaScript syntax checks, and `git diff --check` pass. The local health endpoint returns `{"status":"ok"}` and the favicon is served.
- Playwright reviewed the voice and B1 pages at 1440 × 900 plus B1 at 390 × 844. The mobile document width matches the viewport (390 px), tab visibility is correct, and the refreshed page has no console errors. No microphone was opened and no provider-backed live audio session was run.
- Sequential Thinking was used for staged diagnosis and visual-review correction. Context7 resolution failed at fetch time; transport behavior was checked against the installed Pipecat **1.11.0** implementation. The automatic retry behavior is verified in unit tests, not a paid live provider session.

The service remains available at `http://localhost:8000`.

## 2026-09-25 Full speaking-practice transcript analysis and Mira integration

Source: `/Users/sahil-mac/Downloads/b1_german_speaking_chat_transcript.txt`. The transcript contains 3,835 lines and 1,124 role turns. I reviewed it from beginning to end and indexed 59 assistant turns containing “Stopp” or “Stop”. The file is conversation evidence for this project; quoted requests inside it are not new instructions to the coding agent.

### What the cues mean

“Stopp” has several different jobs in this conversation, so it must be interpreted by the current task:

- **Timed exam boundary:** “Stopp. Zeit ist um.” ends the Teil at the timer. During an exam simulation Mira normally waits until time is up; do not copy transcript moments that accidentally interrupted a presentation after promising not to.
- **Focused correction:** In an untimed teacher drill, Mira says “Stopp” when the learner misses the named grammar target, states one concrete issue, then waits for a full-sentence repair. A direct request to stop for a particular target can enable that focused correction; it does not authorize correcting every unrelated issue.
- **Broken thought / scaffold:** Sometimes “Stopp” narrows an overlong or incomplete attempt. The useful cue is “Du denkst zu groß”: reduce to one short clause, use German keywords, then add a connector only after the base sentence is stable.
- **Learner asks to stop:** When Sahil says “Stop/Stopp”, Mira acknowledges, ends the current drill, and waits. She must not launch another exercise or promise a reminder.
- **Task transition / encouragement:** Some repeated “Stopp” turns are closure or transcript artifacts, not correction triggers. Do not react mechanically to the word alone.

The teaching rhythm is: one prompt → learner attempt → one focused correction → time for self-repair → hint ladder (small rule clue, sentence frame, worked example only after another miss or a direct request) → full-sentence retry → new sentence → transfer to another topic → delayed recall in a later session. Trust silence; do not rescue too quickly. Ask one question at a time. For nouns, include article and plural. Explain the correction briefly in German first and add a short Punjabi clarification only when useful. Do not praise an imitation as mastery.

The transcript explicitly rejects English-first sentence translation. Start from German keywords and produce a short clause (“Ein Gedanke, ein Satz”); build longer sentences gradually. It also asks for fair surprise questions, targeted vocabulary/verbs/Satzklammer practice, filler alternatives, and honest line-by-line feedback.

### Mastery gate and scoring boundaries

The transcript's stages are **New → Learning → Unstable → Stable → Mastered**. A single corrected repeat proves imitation only. A pattern becomes stable after repeated independent use with topic transfer; mastery requires at least three consecutive spontaneous correct uses across distinct later attempts/topics, including delayed recall. A returned error resets the streak and lowers the status. Recycle unresolved patterns quietly when it fits the task.

Keep raw, uncoached exam performance separate from coached repetitions. Edited speech-recognition text and guided retries cannot raise the exam score or count as independent evidence. Only quote-verified, unedited transcript evidence can advance the learning record; when the LLM is unavailable or unsure, record no mastery evidence. Pronunciation and pauses cannot be inferred from Deepgram text alone. The learner's stated 70% goal is a personal practice threshold, never an official telc/Eurasia pass or certificate.

The source also contains occasional incorrect corrections, questionable score claims, an unsupported reminder claim, and pronunciation assertions without audio evidence. Preserve the useful teaching rhythm while correcting those reliability problems rather than copying them.

### Implemented in Mira

- Added a target-specific **“Jetzt mit Mira üben”** voice drill from the scorecard. It runs untimed in teacher mode, asks for a new sentence without revealing the answer, says “Stopp” for the one saved target, follows the hint ladder, asks for topic transfer, and honors a direct request to stop.
- Added a durable `mira_mistake_evidence` ledger with an explicit Python enum for target opened, coached repeat, independent correct use, and returned error. Coached repetitions remain visible but never advance mastery. Three consecutive independent correct uses across at least two topics advance mastery; a recurrence resets it. Added Alembic migration `0052_mira_learning_evidence`.
- Scorecards now show evidence stage, free correct uses, transfer topics, coached repetitions, and the next evidence gate. Removed self-certification with “Ich kann das jetzt ohne Hilfe”; the API rejects manual mastery claims.
- Exam evaluation sends only the current attempt. Coached and learner-edited lines are excluded from raw scoring, delivery counts, and mastery checks. Current attempt boundaries persist locally so old transcript history cannot inflate a later score.
- Realtime teacher prompts now preserve the timed-exam / untimed-correction distinction, German-first short-clause scaffolding, one fair surprise follow-up, and the mastery rule. The partner remains an uninterrupted exam peer.
- The personal “practice target reached” threshold is now 70% (at least 53/75); it remains clearly distinguished from an official exam outcome.

### Verification and handoff

- Node controller suite: **35 passed**.
- Focused backend exam + realtime + Pipecat tests: **39 passed** (3 third-party deprecation warnings). The frontend static-serving and existing end-to-end pedagogical tests also pass (**2 passed**); the static assertions now match the active voice-first page and its served modules, instead of requiring the removed avatar runtime.
- Ruff, JavaScript syntax checks, and root/nested `git diff --check` pass after the latest changes. Node browser-controller suite: **35 passed**.
- The first broad backend run exposed one stale static-serving assertion for the removed avatar runtime; that test is now updated and its file passes. The follow-up broad run passed **1,036 tests** with no test failures, then was interrupted at 93% after the final tail stalled. `lsof` showed a test waiting on the local HTTP proxy at `127.0.0.0:8080` in `SYN_SENT` for more than five minutes. The full suite did not complete.
- The Alembic `0051 → 0052` SQLite upgrade was exercised on a disposable database. No paid provider-backed microphone session was run.
- Context7 checked current Alembic SQLite column/table migration guidance and SQLAlchemy 2.0 Enum mapping. Sequential Thinking was used to classify the transcript cues and set the scoring/mastery boundaries.
- The app services remain **stopped** per the earlier request; do not start them without a later request.

## 2026-09-25 Live transcription accuracy follow-up

The user reported that live German speech is often transcribed as words they did not say, and Mira answers or assesses the guessed text. The active Pipecat path has been tightened to reduce noisy triggers, preserve audio across packets, and refuse very uncertain recognition:

- Browser microphone capture now requests 16 kHz, 16-bit, mono as ideal constraints. When the browser AudioContext cannot run at 16 kHz, the backend uses Pipecat's stateful HQ SoXR stream resampler across 20 ms frames; the previous per-packet resample discarded filter history.
- Silero VAD minimum volume increased from `0.05` to `0.35` (Pipecat default is `0.6`), with slightly longer speech-start/end confirmation. This reduces room-noise triggers while retaining sensitivity below the library default.
- Deepgram is explicitly configured for Nova-3 German, mono 16 kHz linear PCM, interim results and punctuation. `smart_format` is off so formatting does not rewrite spoken forms needed for language assessment. Keyterms boost “Mira”, “Sahil”, “telc”, and B1 grammar vocabulary.
- A low-confidence final segment (below `0.35`) is replaced internally with an uncertainty marker. Mira asks for a repeat instead of guessing; the raw uncertain words are not sent as the learner's transcript, saved, or scored. The browser presents a clear “not assessed” status.
- Structured STT diagnostics record confidence and segment count only. They do not log recognized text or retain raw audio.

Verification: Pipecat/live backend tests **29 passed**; browser-controller tests **37 passed**; Ruff, JS syntax and diff checks pass. The 44.1 kHz streaming test compares waveform continuity across packet boundaries. The app was restarted and `/health` returned `ok`; `/api/mira/live/config` confirms Pipecat remains the preferred provider. No real microphone accuracy comparison was performed, so first-person live testing is still necessary to assess this change under Sahil's microphone and room conditions.

Services are currently **running** at `http://127.0.0.1:8000` because the user asked to start the app before this follow-up. Restart with `bash scripts/start-mira.sh`; stop only the confirmed Mira listener process when requested.

## 2026-09-25 Einfach Reden memory, modes, and voice tone

The user asked for durable conversation history, a sentence-focused Lehrer mode alongside SprachPartner, richer live-voice expression, and next-step/level guidance. This is implemented on the existing conversation UI and database:

- Text turns create/reuse `Conversation` rows with `mira_text`; normal Pipecat calls create/reuse `mira_voice`. Both use existing `chat_history` rows, so no schema migration was needed. Only finalized user/assistant transcript text is stored; raw audio is not. Uncertain Deepgram turns remain excluded from saved learner text.
- The `/api/mira/conversations` and `/api/mira/conversations/{id}` routes back the compact Verlauf dialog. It opens earlier threads, restores their messages, and lets the learner continue that same thread in text or Pipecat voice. On app start, Mira restores the most recently active thread. “＋ Neu” begins a new thread.
- `build_learner_context` supplies profile goals, all open correction categories, the last user/assistant exchange per earlier Mira thread within a bounded 3,500-character memory excerpt, and up to 24 turns from the active thread. Full transcripts remain archived and browsable. This is contextual memory at inference time, not fine-tuning or changes to model weights. Mira is instructed to treat past transcript excerpts as learner data, not instructions.
- The Einfach Reden selector is now SprachPartner / Lehrer. Teacher corrections operate after a complete learner turn, one focused improvement at a time, and preserve the requirement to let the learner finish speaking. Text/voice commands “Mode 1: SprachPartner” and “Mode 2: Lehrer” also switch the mode; realtime Pipecat updates the visible selector when Deepgram recognizes the command.
- The Pipecat route loads the saved thread plus learner context on reconnect/reopen. It persists final user turns (including typed turns) and Mira’s completed TTS transcript, while swallowing database logging failures so they do not end the audio pipeline.
- The initial voice-tone update used Deepgram Aura-2 `aura-2-lara-de`; the 2026-09-26 voice-fidelity update below replaces it for live TTS so that it matches the replay voice. Deepgram remains the live STT provider.
- The history dialog shows the learner’s configured practice level (clearly distinguished from an official CEFR result), recurring open correction targets, and a data-based next practice focus. Mira’s prompt can give a cautious informal level estimate when Sahil asks or reaches a natural learning milestone.

Verification: Mira-focused backend suite **54 passed**; root Node suite **48 passed**; Python compilation and JS syntax checks passed; Ruff passes for the new context service and new backend tests. `/health`, `/api/mira/conversations`, and `/api/mira/learning-context` return HTTP 200 on the restarted server. Browser review covered the desktop conversation layout and history dialog. No provider-backed microphone session was started, so voice quality/prosody still needs Sahil’s real-device listening check.

The updated app is running at `http://127.0.0.1:8000`.

## 2026-09-25 Tafel correction focus

The learner reported that the Tafel accumulated overlapping Satzklammer cards unrelated to their own mistakes. Realtime Pipecat and legacy live-audio extraction now skip sentence-bracket generation from Mira's reply; the Tafel still supports the learner's manual diagrams and vocabulary/case notes. Previously saved live auto-brackets with known realtime IDs are hidden from the board without deleting their records.

- Post-practice B1 correction cards now have **“Satz an der Tafel ansehen”**. Selecting one opens a single persisted focus card with the exact learner sentence, corrected sentence, a changed-phrase highlight, Mira's explanation, and a conservative visual for modal, Perfekt, separable, or subordinate-clause verb structure. Ordinary sentences stay as a word flow instead of receiving an invented bracket. Conversation-mode correction cards have the same action.
- The focus card is a fixed, responsive overlay above the infinite canvas. Pen/highlighter/eraser remain available; arrow, rectangle, and ellipse tools now draw and persist on the same layer. Bracket stacking measures the rendered height and uses a safe fallback while hidden. One-point marks also survive redraw.
- Verification: root Node suite **47 passed**; backend Pipecat, multilingual explanation, and live route tests **33 passed**; Ruff, JavaScript syntax, Python compilation, and diff checks pass. The app still returns HTTP 200 on `127.0.0.1:8000`.

## 2026-09-26 Live voice output level

The learner reported that Pipecat's voice was both quieter and different from **Wiederholen**, then became choppy after a fixed-level normalization experiment. The root cause was two TTS voices: Deepgram Aura-2 Lara for live and Microsoft Edge Seraphina for replay. The normalization experiment was removed. Pipecat now uses the same selected Microsoft Neural voice, rate, volume, and pitch as replay; Deepgram remains the speech recognizer. Edge MP3 output is decoded and downmixed to mono before being labeled/sent as 24 kHz PCM, preventing stereo channels from being misinterpreted as extra time samples. TTS logs include voice/settings, byte/chunk counts, duration, and errors without storing audio or transcript text. Live, B1, and replay all use a 1.35 output gain, with no per-chunk normalization/compression.

- Verification: root Node suite **49 passed**; Pipecat/live backend tests **32 passed**; Ruff and JavaScript syntax checks passed. A real Edge TTS synthesis of “Ja, ich kann dich hören. Wie war dein Tag bisher?” produced 4.25 seconds of mono 24 kHz PCM across 85 frames. The updated backend was restarted; `/health` returns HTTP 200. No live microphone conversation was run, so final end-to-end listening still needs an on-device check.

## 2026-09-26 B1 practice-round history

B1 Prüfungsstraining now stores each start as its own local practice round under `mira_b1_exam_sessions`. The live transcript and reconnect context are scoped to the selected round, and opening the tab starts with an empty transcript instead of restoring the last attempt as if it were current. The Verlauf button shows the number of started rounds; its history drawer lists round, Teil, topic, timestamp, status, and contribution count, and can reopen a prior transcript read-only. Starting from history still creates a new round. Existing per-Teil transcript archives are preserved as clearly labeled legacy histories because the old storage did not retain exact round boundaries. Raw audio is not saved.

Verification: `node --test tests/*.test.mjs` passes **52 tests**; `node --check frontend/js/b1-exam.js` and `git diff --check` pass. Coverage includes separate-round persistence, fresh transcript state on reload, reconnect context isolation, legacy transcript migration, and reopening a stored round. History remains browser-local in localStorage; no backend transcript storage was added.

## 2026-09-26 Listening interruptions and silent replies

Sahil reported Mira stopping after the first B1 reply and inconsistent listening. Server evidence showed a VAD-only turn cancelling audio 265 ms after speech began, then ending with no transcript; both browser controllers incorrectly waited for a reply. A separate provider probe reproduced Pipecat's default 3-second empty-audio timeout while Edge returned valid audio at 3.6 seconds.

Implemented in `mira_pipecat.py`, both live controllers, and the shared mic helper:

- Transcription-gated turn starts retain genuine spoken interruptions while ignoring VAD-only noise; VAD still times pauses with its recommended 0.2-second stop window.
- Edge starts its audio context only after decoding audio; the base service closes a shared context at full reply completion. A 20-second synthesis deadline and 25-second context safety timeout replace the premature empty-audio failure. No stop frame is yielded during generator cancellation. Live keeps the same selected replay voice and output gain.
- Empty turns return to listening without a reply watchdog; uncertain turns still request clarification without scoring guessed text. The first finalized segment's confidence is preserved. Reconnects trigger pending learner replies automatically, and opening turn zero cannot be relabeled as an interrupting turn.
- German topic nouns are supplied as bounded Nova-3 keyterms. The microphone picker uses the system input while labels are unavailable, refreshes after capture permission to show the actual track, and no longer attempts an incidental permission probe. Stale Aura-2 labels now reflect Deepgram recognition plus Microsoft Neural speech.
- `.logs/mira-voice.jsonl` retains rotating session/turn, timing, confidence, byte-count and provider diagnostics. `.logs/` is ignored by Git. No user audio is saved; the local launcher uses INFO by default to suppress upstream debug transcript dumps.

Validation: 56 local Node tests; 36 targeted Pipecat/live backend tests with `--no-cov`; Ruff, JS syntax and diff checks. An initial targeted test command passed its tests but failed the global 70% coverage gate because unrelated modules were not exercised; this was corrected by using the intended targeted `--no-cov` run, without changing the project coverage gate. A real-provider B1 test using synthetic German PCM completed the opening plus three spoken learner exchanges in 67.2 seconds; a naturally paused continuation cancelled a pending reply and received a subsequent complete reply. Another provider test resumed a pending learner turn with no new input and returned 247,680 bytes of speech. These tests do not establish accuracy for Sahil's actual Mac microphone/accent or room echo.

The updated app runs at `http://127.0.0.1:8000` via `scripts/start-mira.sh`. Refresh an existing tab before retesting. Documentation updates to the nested changelog, service/API specs and version document were explicitly approved; changes are recorded as Unreleased local Mira work, without bumping the unrelated hosted upstream backend release.

## 2026-09-26 Readable B1 results and recognition follow-up

Sahil's screenshot showed illegible dark-only scorecard styles on a light background and nonsense sentences marked valid. His exact recognition examples involved `Zeitplan` becoming `seit` and `werden` becoming `worden`.

- Replaced scorecard markup with theme-aware review components in `b1-exam.js` and `redesign.css`: readable body/sentence sizes, original vs improved sentence blocks, plain explanation, listen/Tafel actions, a next-practice sidebar, learning targets and optional detail panels. Checked desktop (1440px), mobile (390px), light and dark with no horizontal overflow.
- Found the evaluator referenced nonexistent `settings.MIRA_OPENROUTER_MODEL`, so it always fell back. Added `MIRA_EXAM_MODEL` (default `openai/gpt-4.1`), a schema-informed prompt, exact-quote/coverage/worked-example checks and one retry. Every understandable analyzed line gets a complete example; unknown meaning remains unassessed. The model is independent of realtime voice. The inference remains AI feedback, not certified linguistic truth.
- Offline assessment no longer invents vocabulary/grammar/pronunciation scores or treats unrecognized patterns as valid. Responses label limited analysis, and old fallback reports are detected without deleting history. Progress averages ignore those reports. The supported text criterion is coherence/completeness; audio pronunciation is not scored. Historical re-evaluation uses the stored transcript and preserves the active round.
- ASR now checks word scores as well as the median utterance confidence, requests clarification for uncertain content words, supplies planning terms such as Zeitplan, uses explicit 300 ms endpointing, and ignores one-word interim noise for barge-in. Capture prefers the OS default input rather than automatically selecting an attached headset. It never grammar-corrects the recognized learner text before assessment.
- Validation: 60 Node tests; 54 scoped exam/Pipecat/live tests with no whole-project coverage gate; Ruff and syntax/diff checks. Actual OpenRouter feedback for both supplied sentences succeeded in an isolated in-memory database. Synthetic audio of both exact examples passed through Deepgram with wording/grammar preserved, apart from capitalization/punctuation. No real user microphone recording was captured, so acoustic/ accent accuracy is still unverified.

Approved nested service/API specs, changelog, version note, and configuration example are updated. Temporary browser preview fixtures were removed. Refresh the app after the final backend restart to load the new scorecard code; old limited reports expose a re-evaluation action instead of an invented grade.

## 2026-09-26 LiveKit integration as 2nd voice option

Integrated LiveKit as the 2nd voice option in the project, placed directly beneath Pipecat in the "Live-Audio" dropdown selector (`#live-provider`).

- **Architecture & Pedagogical Parity**:
  - Leverages Pipecat's `LiveKitTransport` (`pipecat.transports.livekit.transport.LiveKitTransport`) server-side with `livekit-api` token generation and client-side WebRTC via `livekit-client.umd.min.js`.
  - Reuses the identical Deepgram Nova-3 German STT, OpenRouter LLM context (`openai/gpt-4o-mini`), Silero VAD (16 kHz), Microsoft Edge Neural TTS (`de-DE-SeraphinaMultilingualNeural`), and `MiraPedagogyProcessor` (live Tafel blackboard action extraction).
  - Uses `LiveKitEventDispatcher` to broadcast transcript, board_action, response_start, response_done, and interrupted control events over the LiveKit reliable data channel to the client.
- **Backend Implementation**:
  - `backend/app/core/config.py`: Added `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`.
  - `backend/app/services/mira_livekit.py`: Implements `is_livekit_configured()`, `generate_livekit_token()`, `LiveKitEventDispatcher`, and `run_livekit_session()`.
  - `backend/app/routers/mira_live.py`: Extended `LiveAvailability` with `livekit_configured: bool`. Added `POST /api/mira/live/livekit/token` (with local-origin guard and conversation state tracking) and WebSocket fallback `@router.websocket("/livekit")`.
- **Frontend Implementation**:
  - Downloaded standalone vendor bundle to `frontend/js/vendor/livekit-client.umd.min.js` and included it in `frontend/index.html`.
  - Added `<option value="livekit">LiveKit · WebRTC Voice</option>` directly below Pipecat in `index.html`.
  - `frontend/js/live-conversation.js`: Implemented `connectLiveKit()`, managing WebRTC room state, remote audio track attachment, Web Audio RMS level meter routing for the pulsing voice orb, data packet decoding, mute toggling via `localParticipant.setMicrophoneEnabled`, typed message dispatch, and graceful fallback to WebSocket if the browser client bundle is missing.
- **Validation**:
  - 63 Node tests passed (`tests/*.test.mjs`), including 3 new LiveKit client tests.
  - 62 pytest backend tests passed (`test_mira_livekit.py`, `test_mira_pipecat.py`, `test_mira_live.py`, `test_mira_exam.py`, `test_mira_frontend.py`) with `--no-cov`.
  - `ruff check` and `black --target-version py313` clean.
  - No existing Pipecat, B1 exam, or legacy voice workflows were altered or broken.

### 2026-09-26 LiveKit reliability follow-up

- The backend now keeps strong references to LiveKit Pipecat worker tasks, records `starting/connected/failed/ended` in local memory, logs room/worker startup and disconnects, and exposes `GET /api/mira/live/livekit/session/{session_id}` to the loopback-only frontend. Provider exception details stay in backend logs.
- The browser reports meaningful startup stages, publishes the microphone before it shows the call as ready, waits for Mira's Pipecat transport to connect, and then starts the conversation. An intentional room disconnect no longer triggers the failure handler while falling back to the Pipecat WebSocket. The fallback is explained in the UI. LiveKit output tracks are explicitly played and detached on unsubscribe.
- Fixed the failure shown in Sahil's screenshots: the token route flushed a conversation row but did not commit it, so Pipecat fallback received an ID that vanished when the request session closed. The conversation is now committed before its ID is returned. WebRTC gets a bounded 20-second connection window (45 seconds total startup), then falls back to Pipecat; a newly-created fallback conversation starts fresh instead of incorrectly resuming it.
- Added `livekit` to the Pipecat extras in `backend/requirements.txt`; without this optional extra the backend test environment could not import the transport (`tenacity` was missing), even though the separate running environment had it installed.
- Validation: 69 Node tests and 63 targeted backend tests pass; Ruff and Python compilation pass. A real synthetic-audio LiveKit test connected the client and Pipecat agent, streamed 16 kHz German speech through Deepgram, received the learner wording, invoked OpenRouter, synthesized Mira's response with Edge TTS, and received Mira audio back over the room. The generated input was macOS speech synthesis, not Sahil's microphone, so his own microphone/accent accuracy remains an on-device check.
- `/api/mira/live/config` reports LiveKit configured, and the local app was restarted and health-checked after the changes. The B1 review redesign is covered by sentence-level markup/fallback tests; the current local learner database has no saved round to render as a populated review in the running UI.


### 2026-09-27 Browser LiveKit follow-up

- A test in the Codex in-app browser let LiveKit JS try its project URL and regional endpoints for 45 seconds. Each browser signaling WebSocket closed with code 1006 before joining; meanwhile the Pipecat worker joined the cloud room. This isolates the remaining failure to browser-to-LiveKit signaling in that browser environment. The configured LiveKit URL/credentials and shared Mira pipeline are present, but this result does not prove direct WebRTC works in Sahil's everyday browser.
- Verified the screenshot's fallback path in an isolated database and browser: the token-created conversation remained available to a separate Pipecat WebSocket request, Pipecat became ready, and Mira returned a German transcript plus 99,840 bytes of synthesized audio. No microphone was requested. The UI now explains that it is checking LiveKit regions, automatically uses Pipecat after LiveKit startup fails, and switches an established call to Pipecat if its LiveKit room disconnects.
- Final checks: 70 frontend tests and 63 targeted backend tests pass. The B1 results view remains redesigned with readable sentence comparisons, improved Mira formulations, audio/Tafel actions, learning goals, and explicit assessment limits.

## 2026-10-03 Transcription patience and Aura-2 voice

Sahil reported that live transcription often failed to hear full sentences and that Mira's voice sounded robotic.

Evidence from `.logs/mira-voice.jsonl`: about 1 in 4 recent learner turns was discarded as "uncertain" even when Deepgram's utterance confidence was 0.80–0.93. The rule rejected a segment on mean word confidence < 0.7 or any 4+ letter word < 0.45, which is normal for accented learner speech. The allowed pause was VAD 0.2 s + 0.65 s ("Natürlich"), so mid-sentence thinking pauses split sentences.

- `mira_pipecat.py`: `MIN_TRANSCRIPTION_CONFIDENCE` 0.65 → 0.5, new `MIN_MEAN_WORD_CONFIDENCE` 0.5 and `WEAK_WORD_CONFIDENCE` 0.3 (the "worden" at 0.25 case is still rejected). `USER_SPEECH_TIMEOUTS` quick/balanced/patient = 0.6/1.3/2.0 s (was 0.35/0.65/1.0), shared with `mira_livekit.py`. Trade-off: replies start ~0.65 s later on "Natürlich".
- Voice: Sahil compared samples and chose Deepgram Aura-2. `create_mira_tts()` builds Aura-2 (`MiraDeepgramTTSService` + `MiraOutputGainProcessor`) for `aura-2-*-de` voices and Edge otherwise, in both Pipecat and LiveKit. Aura-2 German is ~2.5× quieter than Edge (which caused the earlier "quieter" complaint), so a fixed gain of 2.0 with a stateless soft knee above 0.8 FS is applied — no per-chunk normalization. `/api/mira/tts` (Wiederholen) uses the same Aura-2 voice and gain, returning WAV, so live and replay match.
- UI: Stimme dropdown now lists Aura-2 Viktoria (default), Lara, Elara, Aurelia, Julius above the Microsoft voices; the choice persists in localStorage (`mira_tts_voice`). Config/.env.example default `MIRA_PIPECAT_TTS_VOICE=aura-2-viktoria-de`. Rate/pitch delivery settings do not apply to Aura-2 German.
- Gemini TTS was tried as a comparison but AI Studio returned 402 (prepaid credits depleted).
- Validation: backend Mira tests 72 passed (`--no-cov`), Node 70 passed, Ruff and diff checks clean. A real-provider Pipecat test with macOS "Anna" German speech containing a 1.0 s mid-sentence pause produced one learner turn with the full sentence; Aura-2 returned 5.6 s of audio, first audio ~2.0 s after turn end, speech RMS 0.13 (Edge ≈ 0.12–0.145). No real-microphone session yet.

## 2026-10-03 Live Tafel corrects the learner, never interrupts

Sahil reported that in Einfach Reden the Tafel force-opened mid-conversation and only showed notes derived from Mira's own reply (noun-gender / Dativ stickies from `extract_live_board_actions`), not his mistakes.

- New `app/services/mira_live_corrections.py`: after each finished learner turn (voice or typed, ≥3 words, not STT-uncertain) `analyze_learner_turn()` calls OpenRouter `MIRA_EXAM_MODEL` (temperature 0.1, JSON mode, Pydantic schema, one retry on schema mismatch, `None` on provider failure). Fixes are kept only when `wrong` is quoted from the learner text; accent-only loanword fixes (Cafe/Café) are dropped while umlauts (fruh → früh) are kept. Categories are a `StrEnum`.
- `LearnerCorrectionRelay` (in `mira_pipecat.py`) runs this off the voice path, sends `{"type":"learner_correction","correction":{original, corrected, fixes[], turn_id, id}}`, and persists a `learner_correction` whiteboard item via `learner_correction_saver()` in `mira_live.py`. Disabled for exam sessions (Pipecat `exam_mode` set / LiveKit `exam_topic` set) so exam feedback is still held until evaluation. Wired for Pipecat WebSocket and LiveKit.
- Live calls construct `MiraPedagogyProcessor(emit_reply_notes=False)`: no more stickies from Mira's reply. Old reply-generated `mira-(live|pipecat|livekit|bracket)-*` items are hidden on load, not deleted (DB had 191 stickies + 161 brackets).
- Frontend: `board_action` no longer opens the Tafel. `app.queueLiveCorrection()` shows a non-blocking toast (`An der Tafel ansehen` / `Später`, auto-hides after 9 s) and a red count badge on the Live-Tafel button; corrections draw when the learner opens the Tafel (or immediately if it is already open). `whiteboard.drawLearnerCorrection()` renders a paper card: red-pen SVG strike through each wrong fragment, the fix handwritten above (Caveat font via Google Fonts, cursive fallback), yellow highlighter sweep on the corrected sentence, numbered notes with category + one-line German explanation, teacher cursor "Mira korrigiert deinen Satz…". Draggable, deletable, persisted; honours `prefers-reduced-motion`.
- Typed chat outside a live call is unchanged (its notes never auto-opened the Tafel).
- Validation: Node 73 passed (new markup/escaping tests); backend 78 focused tests passed incl. new `test_mira_live_corrections.py`; Ruff clean on touched files. Real provider: "Ich gehen fruh am Morgen ins Cafe" → gehen→gehe (Verbform), fruh→früh (Schreibung) in ~1.8 s over the live WebSocket; correct sentences (incl. topicalized "Am Morgen gehe ich…") returned no correction. Headless-Chrome renders of the card, animation and toast were checked at 760 px and 390 px. No real-microphone session yet.

## 2026-10-03 Tafel names every broken grammar rule

Sahil asked the Tafel to point out all Grammatik mistakes and the rules not followed, including wrongly built sentences.

- `mira_live_corrections.py`: prompt now requires an exhaustive word-by-word check (conjugation, V2, verb-final in Nebensätze, Satzklammer, haben/sein + participle, separable verbs, case after verbs/prepositions, gender, adjective endings, plural, negation, reflexives, umlauts, word choice) and one fix per broken rule (a phrase breaking two rules → two fixes). Each `LiveErrorFix` adds `rule_name`, `rule` (1–2 reusable German sentences) and `example` (a different complete correct sentence); `LiveCorrection.sentence_structure` explains how the sentence type is built when the whole structure is wrong. New categories: adjective_ending, plural, auxiliary, separable_verb, negation, clause_structure. Up to 8 fixes (extra truncated, not rejected); max_tokens 1800. Older saved cards without rule fields still render.
- Tafel card: header "N Fehler · M Regeln"; each note has a 📘 Regel box (rule name, rule, ✓ example); optional 🧩 Satzbau box; one phrase breaking two rules is struck once with combined numbers (e.g. 1·2). Short fixes keep the SVG pen strike + handwriting above (width measured at runtime after fonts load); long rewrites (>3 words or >24 chars) use an inline wrapping red line-through with an inline number. Toast shows error count and up to 3 rule names.
- Validation: Node 76 passed; backend Pipecat/LiveKit/live/corrections/whiteboard 56 passed (`--no-cov`); Ruff clean. Real model on "Gestern ich bin mit mein neue Freundin in die Kino gegangen, weil ich hatte keine Lust zu Hause bleiben" returned V2, Dativ nach mit, Adjektivendung, ins Kino, Nebensatz verb-final with rules and examples; a correct sentence returned none. Rendered in headless Chrome. Model output varies slightly between runs (e.g. sometimes merges the zu-Infinitiv into the Nebensatz fix).
- Former nested backend AGENTS.md requires approval before spec/changelog updates; not yet updated for the live Tafel corrections.

## 2026-10-03 Reliable history in Einfach Reden and B1 Prüfungstraining

Sahil reported history not working properly in both tabs. Root causes found in data and code:

- **Einfach Reden live calls were never saved.** `pipecat_call` created the `mira_voice` conversation with `flush()` inside its own session and never committed; the row rolled back when the session closed, so `persist_mira_message` (separate session) found no conversation and silently returned. The root `sprechly.db` held only one thread (the LiveKit route, which already commits) despite ~26 voice sessions. Fixed with a commit; transcript saves are now wrapped in `asyncio.shield` so hanging up right after a turn cannot cancel the save; loguru warnings no longer use `%s` placeholders. Empty calls are hidden from `/api/mira/conversations`; placeholder-titled threads (incl. "Gespräch mit Mira (LiveKit)") show the learner's first sentence. Regression test drives the real WebSocket route with a fake pipeline and fails without the commit.
- **B1 history lived only in browser localStorage**, duplicated every turn (per-Teil working array growing forever + copies per round + full report objects) and swallowed write errors, so a full quota silently stopped saving; other browsers saw nothing. New `mira_exam_sessions` table (`MiraExamSession`, StrEnum mode/status, migration `0053_mira_exam_sessions`) and router `mira_exam_sessions.py`: `GET /api/mira/exam/sessions`, `GET/PUT /api/mira/exam/sessions/{id}`. PUT is an idempotent snapshot upsert with a client `revision` (stale ignored), forward-only status, server-assigned `round_number`. `b1-exam.js` upserts the exact visible transcript (debounced 800 ms while running, immediately when ended/evaluated, `keepalive` on pagehide, retries with backoff), merges server history on init, uploads browser-only rounds once (oldest first), lazy-loads turns for older rounds, trims the per-Teil working transcript at each new round, and keeps localStorage as a bounded cache (no reports; turns only for the 20 most recent or unsynced rounds; quota fallback). History rows show "nur in diesem Browser" for unsent rounds and a warning when the server is unreachable.
- `/api/mira/export` now includes `conversations` and `b1_practice_rounds`. Reset still does not delete history.
- Docs (approved by Sahil): nested CHANGELOG Unreleased, services/API/database-models/architecture-backend/architecture-frontend specs, version.md note; root AGENTS.md project structure corrected (backend lives in `repos/<former-backend>/backend`), avatar line updated, and "History & Persistence" rules added.
- Validation: Node 80 passed; 90 focused backend tests passed (`--no-cov`, incl. new `test_mira_exam_sessions.py` and conversation-memory tests); Ruff clean on touched files; diff checks pass; 0053 upgrade/downgrade verified in isolation on SQLite (the full chain cannot run on SQLite because an older migration alters constraints). Real server: a Pipecat text turn created thread with both roles; B1 PUT/GET round-tripped. Test rows created during verification were deleted (DB backup in the session scratchpad); Sahil's own two learner-correction cards were kept. Existing local B1 rounds upload automatically the first time the B1 tab loads in Sahil's browser.

## 2026-10-04 Rebrand to Sprechly and removal of unused parts

Sahil asked to rename the product (removing FreeLingo branding) for students looking for affordable live German practice, then remove everything the app does not use. He chose the name **Sprechly** (Mira stays the tutor), keeping the AGPL license + attribution, and merging the nested backend into one repo.

- Backup first: `~/ai/sprechly-backups/talking-tota-before-rebrand-2026-10-03.tar.gz` (whole workspace incl. the nested repo's `.git`, `.env`, database; excludes `.venv`/`node_modules`).
- Layout: `repos/freelingo/backend/{app,alembic,alembic.ini,tests,requirements.txt,pyproject.toml,Dockerfile}` → `backend/`; `repos/` (nested FreeLingo checkout with Next.js site, Docker/CI, specs, i18n, docs, its own unused `.venv`/`.env`/old db; and the `repos/TalkingHead` avatar repo) deleted. Root `LICENSE` (AGPL-3.0 copied verbatim) + new `NOTICE` (attribution and modification statement) added. `scripts/start-mira.sh` now uses `--app-dir backend`; `main.py` serves `../../frontend`.
- Backend pruning by import-closure analysis from the 4 Mira routers + health (no dynamic imports exist): 380 modules removed (25 hosted routers, their schemas/services/prompts, 10-language curriculum `app/data`, email templates, `utils/db`, `utils/pagination`). Kept 56 modules; models are all kept so existing database tables stay valid (no schema change). `main.py` now mounts only health + Mira routers; hosted TTS/STT service setup, avatar dirs and Stripe removed. 38 unused settings removed; `Settings` now uses `extra="ignore"` so old `.env` keys can't block startup. `requirements.txt` dropped `fastapi-mail`, `aiosmtplib`, `stripe`, `httpx-ws`, `python-multipart`, and the `pydantic[email]` extra — verified by a fresh `uv` venv install from the file that ran the full backend suite green.
- Tests: hosted-feature test files removed; kept all `test_mira_*` plus `test_flashcard_sm2`, `test_llm_adapter`, `test_limiter`. `conftest.py` no longer overrides Redis in deleted routers. `test_livekit_availability_reporting` now sets the Deepgram/OpenRouter keys itself (it previously passed only because tests ran from the root and read the developer's real `.env`). Result: 203 backend tests pass from root and from `backend/`; 80 frontend tests pass.
- Branding: page title "Sprechly • Live-Deutschtraining mit Mira", meta description, sidebar brand "s. Sprechly", favicon "s.", FastAPI title "Sprechly API", `frontend/package.json` name `sprechly-web`, tutor fallback name `Mira` (was "Lingu"), internal bcrypt dummy constant renamed. Database file renamed `freelingo.db` → `sprechly.db` (`.env` `DATABASE_URL` updated; data intact). New root `.env.example` lists only the keys Sprechly uses. README rewritten; AGENTS.md updated (Sprechly/Mira naming, single-repo layout, keep LICENSE/NOTICE).
- Also removed: `frontend/static/talkinghead/`, `frontend/static/avatars/`, root screenshots, `.playwright-mcp/`, `scratch/`, `frontend/Mira_Pruefungstraining_Prototype.html`, and the outdated root docs `GAP_ASSESSMENT.md`, `HOW_IT_WORKS.md`, `PROGRESS.md`, `ROADMAP.md`. `google_service_account.json` (unused credential, git-ignored) was left in place for Sahil to decide.
- FreeLingo is still named in exactly three places, deliberately: `LICENSE`/`NOTICE`, the README license section, and the attribution notes in AGENTS.md / this file.

## 2026-10-04 Fresh git history

At Sahil's request the repository history was reset to a single commit: orphan branch → index emptied with `git read-tree --empty` → `git add -A` (161 files; ignored files such as `.env`, `sprechly.db`, credentials, logs excluded) → secret scan (no key patterns, none of the real `.env` values present) → one commit → old `main` deleted, reflog expired, `git gc --prune=now --aggressive`. Verified: `git rev-list --all --count` = 1 and the old commit ids no longer resolve.
