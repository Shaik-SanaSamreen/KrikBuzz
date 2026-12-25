# Krikbuzz Live

A mobile-first, real-time cricket match centre with live WebSocket ball streaming, over predictions, moderated fan chat, grounded **"Ask the Match"** AI Q&A, Redis Pub/Sub scaling, and offline PWA support.

## Live Demo

- **Frontend (Vercel):** https://krik-buzz-one.vercel.app/
- **Backend API (Render):** https://krikbuzz-55wh.onrender.com/
- **Health Check:** https://krikbuzz-55wh.onrender.com/api/health → `{"status":"ok"}`
- **API Docs (Swagger):** https://krikbuzz-55wh.onrender.com/docs

> *Note: Backend runs on Render's free tier, so the very first request after idle periods may take ~30–60s to wake up.*

- **Architecture & Scaling:** [ARCHITECTURE.md](./ARCHITECTURE.md)
- **End-to-End Workflow:** [docs/END_TO_END_WORKFLOW.md](./docs/END_TO_END_WORKFLOW.md)
- **Video Script & Q&A:** [docs/VIDEO_SCRIPT.md](./docs/VIDEO_SCRIPT.md)
- **Deployment Guide:** [docs/VIDEO_WALKTHROUGH_AND_DEPLOY.md](./docs/VIDEO_WALKTHROUGH_AND_DEPLOY.md)

---

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS v4, React Router, Axios, Lucide React, Vitest + React Testing Library, PWA Service Worker (`frontend/public/sw.js`)
- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy 2.0 async, `asyncpg`, Alembic (`0001_initial_schema` → `0002_ball_commentary_status`), native WebSockets, PyJWT, `bcrypt`
- **Data & Scaling:** PostgreSQL (Supabase IPv4 Session pooler), Redis Pub/Sub (Render Key Value), Gemini API (`gemini-3.1-flash-lite`, server-side only)

---

## Feature Status

| Requirement | Status | Notes |
|---|---|---|
| **M1** Auth & server-enforced roles (`fan`/`admin`) | Done | `bcrypt` + PyJWT; public signup always creates `fan`; `/simulate` is admin-only (`403` for fans) |
| **M2** Sequenced live feed & exact scorecard | Done | Always-live `demo` match loops at **`~2.50s`/ball** (`≤ 3s`); legal-ball overs math; `uq_balls_match_seq` |
| **M3** Realtime WS fan-out `< 1s` & replay | Done | DB replay outside lock + **256-ball in-memory ring-buffer** atomic catch-up; **live 50-client Render test: 50/50 ordered, `< 1s` spread** |
| **M4** Predictions & live leaderboard | Done | `0-5`, `6-10`, `11+`, server-enforced over lock, unique DB constraint, idempotent `10/3/0` scoring |
| **M5** Fan chat, rate limit & moderation | Done | Realtime WS `chat` broadcast, rolling `5 / 10s` DB rate limit (`429`), Gemini moderation (`422` abusive, fail-closed `503`) |
| **M6** Grounded AI commentary & Ask the Match | Done | Non-blocking async commentary with `commentary_status`/retry tracking (`60s` rate-gate protects free-tier quota; configurable to `0`); DB-first Q&A refusing unsupported/player-name questions |
| **M7** Responsive UI, states & accessibility | Done | Mobile-first layout, loading/empty/error states, ARIA labels/roles, keyboard focus |
| **G1** Multi-instance WS scaling (Redis Pub/Sub) | Done | `RedisPubSubBridge` (Render Key Value, `origin_instance` dedup) + `pg_try_advisory_xact_lock` distributed simulator lock |
| **G2** AI innings summary (3 highlights) | Done | Triggered async on innings end; stored in `match_events` & broadcast via WS |
| **Bonus** Voice "Ask the Match" | Done | Web Speech API mic input in `AskMatchPanel` |
| **Bonus** Offline Scorecard PWA | Done | `manifest.webmanifest`, `sw.js` Service Worker, `localStorage` snapshot cache (`OFFLINE_SNAPSHOT_KEY`) |
| **Bonus** Wicket Alerts | Done | Browser `Notification` API toggle firing on live `wicket: true` deliveries (in-tab alerts) |

---

## Verified Live Production Benchmarks (Render ↔ Supabase)

After eliminating DB/WAN I/O inside `manager.get_match_lock` (commit `e592173`):

| Metric | Result |
|---|---|
| Steady-state simulator cadence | **`2.41s–2.88s` (~`2.50s`/ball)** *(down from `4.6s–5.0s`)* |
| 50-client WS delivery (`seq 331–339`) | **`50 / 50` clients**, **`0` errors**, **`50 / 50` ordered / gap-free / duplicate-free** |
| Live 50-client fan-out spread | Catch-up `331–336`: `mean=5.9ms, max=8.4ms` · live `337`: `max=33.6ms` · `338`: `p95=484.1ms, max=863.0ms` · `339`: `max=912.7ms` *(all `< 1s`)* |
| 5-client reconnect replay (7s disconnect) | **`5 / 5`** received `[340, 341, 342, 343, 344, 345]` (`ordered_no_gap=True`) |

---

## Environment Configuration (`.env.example`)

Copy templates and fill in your own credentials (never commit `.env` or `.env.local`):

- **Backend:** [backend/.env.example](./backend/.env.example)
  - `DATABASE_URL` (`postgresql+asyncpg://...` for PostgreSQL / Supabase Session pooler)
  - `JWT_SECRET` (32+ char random string)
  - `JWT_ALGORITHM=HS256`
  - `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`
  - `GEMINI_API_KEY` (optional, server-side only)
  - `GEMINI_MODEL` (optional, defaults to `gemini-3.1-flash-lite`)
  - `GEMINI_COMMENTARY_MIN_INTERVAL_SECONDS` (optional, defaults to `60`; set `0` on paid keys)
  - `REDIS_URL` (optional, Render Key Value / Upstash `rediss://` for multi-instance Pub/Sub)
  - `FRONTEND_ORIGIN` (e.g. `http://127.0.0.1:5173` locally or `https://krik-buzz-one.vercel.app` in production)
- **Frontend:** [frontend/.env.example](./frontend/.env.example)
  - `VITE_API_BASE_URL=http://127.0.0.1:8001`

---

## Local Setup & Startup

### Backend (port `8001`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # set DATABASE_URL and JWT_SECRET
alembic upgrade head
uvicorn main:app --reload --host 127.0.0.1 --port 8001
```
- Health: `http://127.0.0.1:8001/api/health` → `{"status":"ok"}`
- Docs: `http://127.0.0.1:8001/docs`

### Frontend (port `5173`)
```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev -- --host 127.0.0.1 --port 5173
```
- App: `http://127.0.0.1:5173`

---

## Test Logins & Admin Provisioning

No credentials are hardcoded in the repository.
- **Fan account:** Use the **Sign Up** button in the UI (or `POST /api/auth/signup`), which always assigns `role: "fan"`.
- **Admin account:** Provision safely via CLI after running migrations:
  ```powershell
  cd backend
  python -m scripts.create_admin --email admin@example.com --name "Krikbuzz Admin" --password "<your-strong-password>"
  ```

---

## Required API Contract

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Returns `{"status":"ok"}` |
| POST | `/api/auth/signup` | Register fan `{email, password, name}` → `{token, user}` |
| POST | `/api/auth/login` | Login `{email, password}` → `{token, user}` |
| GET | `/api/matches` | List matches & current scoreboard |
| GET | `/api/matches/{id}/balls?since={seq}` | Replay missed balls (`{"balls": [...]}`) |
| WS | `/ws?matchId={id}&since={seq}` | Live stream + ordered replay (`"type": "ball"`, `"seq"`) |
| POST | `/api/matches/{id}/predictions` | Submit prediction `{innings, over, bucket}` |
| GET | `/api/matches/{id}/leaderboard` | Match leaderboard |
| POST | `/api/matches/{id}/chat` | Send moderated, rate-limited chat `{text}` |
| POST | `/api/matches/{id}/ask` | Grounded AI Q&A `{question}` → `{"answer": "..."}` |
| POST | `/api/matches/{id}/simulate` | Admin-only simulator control |

---

## Verification

- **Backend tests (`21 passed`):** auth/RBAC, scoring, simulator + PostgreSQL advisory lock, WS replay + 50-client local load test, predictions/leaderboard, chat `422`/`429`, grounded AI + commentary status/retries/redaction, G2 innings summary, Redis Pub/Sub:
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend tests (`5 files / 12 passed`), lint (`0 errors`), & build:**
  ```powershell
  cd frontend
  npm test
  npm run lint
  npm run build
  ```

---

## AI Usage Log

- **Development assistance:** Used AI coding assistance (Antigravity) to build and verify the React/Vite UI, FastAPI modular backend, SQLAlchemy/Alembic schema, WebSocket ring-buffer manager, Redis Pub/Sub bridge, automated backend/frontend test suites, production hardening, and documentation.
- **Runtime AI (Gemini API — `gemini-3.1-flash-lite`, server-side only):** Used for (1) non-blocking 1-line ball commentary from structured ball data (`60s` free-tier rate-gate), (2) chat abuse moderation (`HTTP 422`, fail-closed `503`), (3) grounded phrasing in **Ask the Match**, and (4) 3-highlight innings summaries (**G2**). Core statistics are computed deterministically from PostgreSQL, and API keys are never exposed in responses, logs, or stored error text.
