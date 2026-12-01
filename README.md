# Sprechly: speak German with Mira, your AI tutor

**Sprechly** is a free, open-source web app for practising **spoken German**. You talk to **Mira**, an AI German tutor, on a live voice call. She listens, waits for you to finish, answers like a real conversation partner and quietly writes corrections and better sentences on a whiteboard (the *Tafel*). Sprechly also includes **telc B1/B2 exam training**: oral exam simulation with scoring, and a written mock exam (*Modelltest*) with new tasks every time.

You run it yourself (on your computer or your own server) and bring your own API keys. There are no subscriptions and no tracking.

> Mira is an AI. Feedback, scores and level estimates are practice aids, **not** official telc, Goethe or CEFR results. Sprechly is not affiliated with telc gGmbH or the Goethe-Institut.

![Sprechly home page](docs/screenshots/home.png)

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Cost compared with paid apps](#cost-compared-with-paid-apps)
- [Requirements](#requirements)
- [Installation](#installation)
- [First start](#first-start)
- [API keys and costs](#api-keys-and-costs)
- [Accounts and invites](#accounts-and-invites)
- [Configuration](#configuration)
- [Using it from other devices (HTTPS)](#using-it-from-other-devices-https)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [Privacy](#privacy)
- [License and credits](#license-and-credits)
- [Support the project](#support-the-project)

## Features

- **Einfach Reden: live conversation.** Talk to Mira by voice (or type). She reacts to your idea and asks one follow-up question, without grammar lectures in between; under your sentence a quiet line shows a better version and why (*Besser: …*), including more natural word choices for your level. Choose *SprachPartner* (a relaxed conversation partner) or *Lehrer* (she also weaves better wording into her replies and now and then invites you to use it). Speak freely, tap a topic starter, or pick a situation such as flat hunting in Berlin, the Bürgeramt, a doctor's visit or a train ticket check, or describe your own. During a call, useful phrases help you keep talking. Conversations are saved and can be continued later. (The written *Besser* line comes with typed turns and the Pipecat and LiveKit calls; with the other live-audio providers Mira says her corrections.)
- **Tafel: corrections that do not interrupt.** A sentence built well, telc style, gets its mistakes marked on the whiteboard: the wrong words crossed out in red, the fix written above, the rule with a correct example. Any other faulty or clumsy sentence is not picked apart: you just see a short, natural way to say what you meant, with one sentence pattern to reuse. The *Besser* line of a live call, or the small dot under a typed sentence, opens its card.
- **B1/B2 Mündliche Prüfung: oral exam simulation.** Telc-style practice for all three parts (B1: Kontaktaufnahme, Thema diskutieren, Gemeinsam planen; B2: Über Erfahrungen sprechen, Diskussion, Gemeinsam planen), and for B2 the complete exam with preparation time, an examiner and a rating. A beep and a slow announcement open each part. When a round ends you get sentence-by-sentence feedback, scores on the telc criteria, learning targets and focused re-practice. The Verlauf keeps every part with its whole conversation.
- **Schriftliche Prüfung: the written telc exam (B1/B2).** Lesen 1–3, Sprachbausteine 1–2, Hören 1–3 and Schreiben, written fresh each time in the telc format and checked by a second AI that solves every task blind before you see it. Take the full timed paper (225 points, pass mark 135) or practise without a clock, and switch between all modules at any time. In a timed B2 paper, listening runs like the recording: reading time, then every text once. B2 asks for the text lengths of the telc practice test. The start page shows how often you practised each part and your last scores. You can download each paper as a printable PDF and its listening texts as MP3 files.
- **Bausteine: German chunks as bricks.** Learn multi-word units (*teilnehmen an*, *eine Entscheidung treffen*, *Ich bin der Meinung, dass …*) as bricks whose colour says what they do, whose notch says which case they demand, and whose fill shows how well you know them. In short rounds you snap the right noun phrase into the notch, choose the word order a connector demands, build sentences on the five fields of German word order and type chunks from memory. Bricks fill in over several days (spaced repetition). In a brick call Mira steers the conversation towards up to five of them without saying them: a brick reaches *automatic* only when you have said it before she did, three times in two calls (Pipecat or LiveKit; speech recognition cannot tell *den* from *dem*, so calls do not judge that ending). 64 chunks for B1 and B2; their cases and prepositions are not yet checked against a dictionary. The tab's interface is in English.
  *Sentences* shows whole sentences as bricks: type one (it is corrected if needed), generate ten on a set's topic, or keep the view open while you talk to Mira in a second window and watch the sentences she corrects on the Tafel arrive. *Swap bricks* strews replacement bricks under a sentence; drag them (or pick and place) to build new versions, or scatter everything and rebuild it. These sentences and swaps are written by AI: a second model call proofreads each sentence and each single swap, which catches many mistakes but not all, and a mix of swaps is not checked as a whole.
- **Satzmaschine: an X-ray reader for German texts.** Paste any text (up to 15,000 words) and hover a word to see its translation, case, base form with article and plural. Lenses show cases and verbs, TeKaMoLo and the Satzklammer, and a KI-Tutor explains words you mark.
- **Mistake notebook and review cards.** Every mistake becomes a "find and fix" card, scheduled with spaced repetition (SM-2).
- **One B1 | B2 switch.** It switches the whole app (exam tasks, Mira's level, scenarios) between B1 and B2.
- **Your language.** Mira explains grammar in English, German or your native language (30 languages) and links German grammar to it.
- **Light and dark theme**, plus a responsive layout for phones.
- **Accounts.** Invite-only multi-user accounts: each learner sees only their own data. Admins create invites in the app or on the command line.

## Screenshots

| Live conversation | Oral exam simulation |
| --- | --- |
| ![Einfach Reden](docs/screenshots/conversation.png) | ![B1 Prüfungstraining](docs/screenshots/exam.png) |

| Written exam (Schriftliche Prüfung) | Satzmaschine |
| --- | --- |
| ![Schriftliche Prüfung](docs/screenshots/modelltest.png) | ![Satzmaschine](docs/screenshots/satzmaschine.png) |

<details>
<summary>Light theme</summary>

![B1 Prüfungstraining in the light theme](docs/screenshots/exam-light.png)

</details>

## Cost compared with paid apps

Sprechly itself is free. You only pay the speech and AI providers for what you actually use, at their prices and with no markup.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/cost-comparison-dark.svg">
  <img alt="Bar chart of monthly cost in US dollars. Sprechly: $0.16 for text features and 4 mock exams, $1.22 for 2 hours of live voice, $3.05 for 5 hours, $6.10 for 10 hours, $12.20 for 20 hours. Paid apps: Talkpal $9.99, Praktika $12.00, Speak $14.99, Langua $19.99, SmarterGerman SG Chatbot $23.00, Duolingo Max $29.99." src="docs/cost-comparison-light.svg" width="100%">
</picture>

<details>
<summary>The same numbers as a table</summary>

| Option | Monthly cost (US$) | What you get |
| --- | ---: | --- |
| Sprechly: text features and 4 mock exams | ~0.16 | Typed chat, Tafel and Satzmaschine on free models; each written paper ~4 ¢ |
| Sprechly: 2 h live voice | ~1.22 | Pay per use |
| Sprechly: 5 h live voice | ~3.05 | Pay per use |
| Sprechly: 10 h live voice (≈ 20 min a day) | ~6.10 | Pay per use |
| Sprechly: 20 h live voice (≈ 40 min a day) | ~12.20 | Pay per use |
| Talkpal | 9.99 | Subscription |
| Praktika | 12.00 | Subscription |
| Speak | 14.99 | Subscription |
| Langua | 19.99 | Subscription |
| SmarterGerman SG Chatbot (B1 exam practice) | 23.00 | Subscription, 1-month plan |
| Duolingo Max | 29.99 | Subscription |

</details>

**How the Sprechly numbers are calculated:**

- They are **measured on real practice calls** (20 calls, 2.2 hours; automated test calls left out). In a real call Mira speaks about 18 % of the time, which is about 10,600 characters of speech per hour.
- That makes a live voice hour cost about **$0.61**:
  - Deepgram Nova-3 speech recognition listens for the whole call: $0.0048/min ≈ **$0.29/h** (Deepgram's current rate; at the regular $0.0077/min it is $0.46/h).
  - Mira's Aura-2 voice costs $0.030 per 1,000 characters ≈ **$0.32/h**.
  - Mira's replies: **$0**. They run on free OpenRouter models; no GPT (OpenAI) or Claude (Anthropic) models are used.
- Typed practice, Tafel corrections and the Satzmaschine also run on free models, so they cost nothing. A full written paper costs about 2–5 ¢ (two inexpensive models, also not OpenAI or Anthropic).
- New Deepgram accounts get free starter credit, so your first months can cost nothing at all.

**Be fair to the subscriptions:** they charge a flat price however much you practise, while Sprechly grows with use. At about 20 hours of live voice a month (40 minutes every day), Sprechly costs about as much as Praktika. Below that it is cheaper than every app in the chart.

App prices are the monthly-plan list prices reported in 2026 reviews and vendor pages ([ISSEN](https://www.issen.com/blog/ai-german-speaking-practice-apps/), [Praktika](https://praktika.ai/blog/duolingo-alternative-german), [Lingoda](https://www.lingoda.com/blog/en/best-apps-to-learn-german/), [SmarterGerman](https://smartergerman.com/chatbot/)). They vary by country, plan and promotion, and some apps have free tiers (Duolingo has reportedly made video calls free for all users), so check the current price before you compare. Deepgram rates: [Deepgram pricing summary](https://flexprice.io/pricing-index/deepgram); confirm on Deepgram's own pricing page.

## Requirements

- **macOS 12+, Linux, or Windows 10/11** (native or WSL 2)
- **Python 3.11, 3.12 or 3.13.** The setup script installs Python 3.12 for you if needed.
- **Chrome, Edge, Brave or another Chromium browser** (tested best)
- A **microphone** (headphones help Mira hear you while she speaks)
- API keys (see [API keys and costs](#api-keys-and-costs)):
  - **Deepgram** for German speech recognition and Mira's voice
  - **OpenRouter** for Mira's replies, feedback and the mock exams (one key per account, saved in the app)
- Optional: **Node.js 22+**, only to run the frontend tests

## Installation

```bash
git clone https://github.com/spasrichakkp/sprechly.git
cd sprechly
```

### One click (easiest)

Double-click **`Sprechly.command`** (macOS) or **`Sprechly.cmd`** (Windows) in the project folder. On Linux run `bash scripts/launch.sh`.

- The first time it runs the full setup below (uv, Python, packages, `.env`, your keys and admin account).
- After that, every click installs any missing or new packages (in well under a second when nothing is missing), runs the self-check again when `backend/requirements.txt` has changed, starts Sprechly and opens http://127.0.0.1:8000 in your browser.
- If Sprechly is already running, a click restarts it. Stop it with Ctrl+C or by closing its window.

`--no-browser` (Windows: `-NoBrowser`) skips opening the browser. If macOS refuses to open `Sprechly.command` because the folder came from a downloaded ZIP, right-click it → **Open** once.

### Automatic setup (recommended)

**macOS / Linux / WSL**

```bash
bash scripts/setup.sh
```

**Windows**: double-click `scripts\setup.cmd`, or run it in PowerShell/cmd:

```bat
scripts\setup.cmd
```

The setup script needs no admin rights, and you can safely run it again. It:

1. installs [uv](https://docs.astral.sh/uv/) if it is missing,
2. uses an installed Python 3.11–3.13 or installs Python 3.12 through uv,
3. creates `.venv` and installs every package,
4. runs a self-check (imports, MP3 and PDF export),
5. writes `.env` with a random `SECRET_KEY` and asks for your Deepgram key (hidden input),
6. offers to create your admin account and save its OpenRouter key.

Use `--no-prompt` (Windows: `-NoPrompt`) to skip the questions.

> On Windows every `bash scripts/NAME.sh …` command in this README is `scripts\NAME.cmd …` with the same arguments, and `.venv/bin/python` is `.venv\Scripts\python.exe`.

### Manual setup

```bash
# Linux only: the audio libraries need libsndfile
sudo apt install -y libsndfile1          # Debian/Ubuntu (Fedora: sudo dnf install libsndfile)

uv venv -p 3.12 .venv                    # or: python3 -m venv .venv
uv pip install -p .venv/bin/python -r backend/requirements.txt
                                         # or: .venv/bin/pip install -r backend/requirements.txt
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as SECRET_KEY in .env
```

Then put your Deepgram key into `.env` (`DEEPGRAM_API_KEY=…`).

## First start

```bash
bash scripts/start-mira.sh                                   # serves http://127.0.0.1:8000
bash scripts/sprechly-admin.sh create-admin --username admin # in a second terminal (skip if setup did it)
bash scripts/sprechly-admin.sh set-openrouter-key --username admin
```

Open **http://127.0.0.1:8000**, log in, and press **Gespräch starten** to talk to Mira. You can also save the OpenRouter key in the browser under **Einstellungen → Dein Konto → OpenRouter-Schlüssel**.

Use `MIRA_PORT=8765 bash scripts/start-mira.sh` for another port. On first start, the SQLite database `sprechly.db` is created automatically.

## API keys and costs

Sprechly itself is free. You pay the providers directly, at their prices:

| Service | Used for | Where to set it | Get a key |
| --- | --- | --- | --- |
| **Deepgram** | Speech recognition (Nova-3) and Mira's German voice (Aura-2) during live calls | `DEEPGRAM_API_KEY` in `.env` (one key for the server) | [console.deepgram.com](https://console.deepgram.com) (new accounts get starter credit) |
| **OpenRouter** | Mira's replies, corrections, exam feedback, Satzmaschine, written exam | Per account: Einstellungen → Dein Konto, or `sprechly-admin set-openrouter-key` | [openrouter.ai/keys](https://openrouter.ai/keys) |

- **Free models first.** Every AI request tries a free OpenRouter model and then `openrouter/free`, which picks another free model at random (`MIRA_FREE_MODELS`; the random pick cannot be restricted to a vendor), and only falls back to a cheap automatic model (`MIRA_FALLBACK_MODEL=openrouter/auto`, Anthropic and OpenAI excluded) if both fail or are rate-limited. Set `MIRA_FALLBACK_MODEL=` (empty) to use free models only.
- **The written exam** uses two inexpensive models (a writer and a blind solver, which must be different models) because free models were not reliable enough for exam tasks. A full paper costs a few cents.
- OpenRouter keys are checked before they are saved, stored **encrypted** with your `SECRET_KEY`, and never sent back to the browser (only the last four characters are shown). If you change `SECRET_KEY`, every account must save its key again.
- Without an OpenRouter key, typed chat falls back to a built-in offline teaching engine; live calls and AI feedback need a key.

## Accounts and invites

Sprechly is invite-only: nobody can register without a code.

- **Invite someone:** Einstellungen → Einladungen → *Einladung erstellen*, then send the link (`…/login?invite=ABCD-EFGH-JKMN`). Or use the command line:
  `bash scripts/sprechly-admin.sh invite --note "Student 1" --uses 1 --days 14 --base-url https://your-address`
- **Register:** the invite link opens the registration form. There the learner chooses a display name, native language, username and password (at least 10 characters).
- **Manage:** admins see all invites and accounts in Einstellungen, can withdraw codes, and can deactivate accounts (data is kept).
- **Passwords:** learners change their own in Einstellungen. Admins reset a forgotten one with `bash scripts/sprechly-admin.sh set-password --username NAME`. `bash scripts/sprechly-admin.sh users` lists all accounts.
- Logins last 30 days (`AUTH_SESSION_DAYS`). Five wrong passwords lock that name for 15 minutes.

## Configuration

All settings live in `.env` (see `.env.example` for every option with comments). The most useful ones:

| Variable | Default | Meaning |
| --- | --- | --- |
| `SECRET_KEY` | (required) | Random string of at least 32 characters; also encrypts the saved OpenRouter keys |
| `DATABASE_URL` | `sqlite+aiosqlite:///./sprechly.db` | SQLite file in the project folder (PostgreSQL also works) |
| `DEEPGRAM_API_KEY` | (empty) | Needed for live voice calls |
| `MIRA_FREE_MODELS` | a `:free` model, `openrouter/free` | Tried first for every AI request |
| `MIRA_FALLBACK_MODEL` | `openrouter/auto` | Cheap fallback; empty = free models only |
| `MIRA_MOCK_EXAM_MODEL` / `MIRA_MOCK_EXAM_SOLVER_MODEL` | DeepSeek / GLM flash models | Writer and blind solver of the written exam |
| `MIRA_PIPECAT_TTS_VOICE` | `aura-2-viktoria-de` | Mira's voice |
| `MIRA_CALL_IDLE_TIMEOUT_SECS` / `MIRA_CALL_MAX_DURATION_SECS` | `180` / `1800` | A call ends after 3 minutes of silence or 30 minutes in total |
| `MIRA_HOST` / `MIRA_PORT` | `127.0.0.1` / `8000` | Where the server listens (set when starting the script) |

## Using it from other devices (HTTPS)

Browsers only allow the microphone on `https://` or on `localhost`/`127.0.0.1`. To use Sprechly from your phone or let others use it:

1. Listen on the network: `MIRA_HOST=0.0.0.0 bash scripts/start-mira.sh`
2. Put it behind an HTTPS reverse proxy, for example [Caddy](https://caddyserver.com/):

   ```caddy
   sprechly.example.com {
       reverse_proxy 127.0.0.1:8000
   }
   ```

Under HTTPS the login cookie is marked `Secure` automatically. If you offer Sprechly to other people over a network, the AGPL requires you to offer them its source code (see [License](#license-and-credits)).

## Troubleshooting

- **The microphone is blocked:** open `http://127.0.0.1:8000` or `http://localhost:8000`, not a network IP over plain HTTP.
- **`libsndfile.so.1: cannot open shared object file` (Linux):** `sudo apt install -y libsndfile1`.
- **Port 8000 is already in use:** `MIRA_PORT=8080 bash scripts/start-mira.sh` (PowerShell: `$env:MIRA_PORT = "8080"; scripts\start-mira.cmd`).
- **Windows says Python 3.11–3.13 is required:** the `python` command may be the Microsoft Store placeholder. Run `scripts\setup.cmd` again (it installs Python 3.12 through uv) or `winget install Python.Python.3.12`.
- **Mira asks for a key:** save your OpenRouter key under Einstellungen → Dein Konto.
- **Database migrations:** tables are created on startup. To run Alembic explicitly: `.venv/bin/alembic -c backend/alembic.ini upgrade head`.

## Development

```bash
.venv/bin/python -m pytest -q --no-cov backend/tests   # backend tests (pytest)
node --test "tests/*.test.mjs"                         # frontend tests (Node 22+)
.venv/bin/ruff check backend/app                       # lint
```

Two backend tests call Microsoft's Edge text-to-speech service over the network and fail when that service refuses the connection.

### Project layout

```
backend/                 FastAPI app (Python 3.11+), layered route → service → repository
  app/api/routes/        thin HTTP and WebSocket endpoints, one module per area
  app/services/          domain logic: tutor, live (Pipecat voice pipeline), exam, mock_exam,
                         tafel, satzmaschine, bausteine, auth, learner, srs, llm
  app/repositories/      all database queries (SQLAlchemy 2.0 async)
  app/content/           frozen teaching content: exam topics, scenarios, languages
  app/models/, schemas/  database models and Pydantic v2 request/response models
  alembic/               database migrations
  tests/                 pytest suites
frontend/                browser app: plain JavaScript modules and CSS, no build step
  js/                    controllers (app, live conversation, exam, written exam, Satzmaschine,
                         Bausteine, whiteboard) with their methods grouped by feature in folders
  home.html, about.html, faq.html, login.html   public pages and login
tests/                   Node tests for the frontend
scripts/                 launch (one click), setup, start-mira, sprechly-admin: .sh for
                         macOS/Linux, .cmd + .ps1 for Windows
Sprechly.command, Sprechly.cmd   double-click launchers (macOS, Windows) for scripts/launch
docs/                    README images: screenshots and the cost chart (docs/cost_chart.py)
```

**Tech stack:** FastAPI, SQLAlchemy 2.0 (async SQLite/PostgreSQL), Pydantic v2, [Pipecat](https://github.com/pipecat-ai/pipecat) for the real-time voice pipeline, Deepgram (speech recognition and voice), OpenRouter (language models), ReportLab (PDF), vanilla JavaScript ES modules.

Contributions are welcome: open an issue or a pull request. Please keep the backend layering, add tests, and keep both the `.sh` and the Windows scripts in sync.

## Privacy

- Raw microphone audio is **never stored**; only finished transcripts are saved.
- Your data stays on the server you run. Each learner can **export** all their data or **reset** it in Einstellungen.
- Speech is processed by Deepgram and text by the OpenRouter model you use. Their privacy policies apply to what they receive.
- A call ends by itself after 3 minutes without speaking, so a forgotten tab does not keep the microphone open.

## License and credits

Sprechly is licensed under the **GNU Affero General Public License v3.0**; see [`LICENSE`](LICENSE). Its backend began as a fork of [FreeLingo](https://github.com/artcc/freelingo) by Arturo Carretero Calvo; see [`NOTICE`](NOTICE). If you run a modified version as a service for others, the AGPL requires you to offer them its source code.

"telc" and "Goethe-Zertifikat" are trademarks of their owners. Sprechly only follows their published exam formats for practice and is not endorsed by them.

## Support the project

Sprechly is free and built in my spare time. If it helps you learn German, a donation keeps it going and pays for testing costs. Thank you!

**PayPal:** sahilpasrichakkp@gmail.com
