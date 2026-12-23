# Krikbuzz Live

A mobile-first, real-time cricket match centre with AI commentary, over predictions, moderated fan chat, and grounded **"Ask the Match"** Q&A.

- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS v4, React Router, Axios, Lucide React, PWA Service Worker (`frontend/public/sw.js`)
- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0 async, `asyncpg`, Alembic, native WebSockets, PyJWT, `bcrypt`, optional Redis Pub/Sub & Gemini API
- **Architecture & Trade-Offs:** See [ARCHITECTURE.md](./ARCHITECTURE.md)
- **End-to-End Workflow:** See [docs/END_TO_END_WORKFLOW.md](./docs/END_TO_END_WORKFLOW.md)
- **Video Walkthrough Script & Q&A:** See [docs/VIDEO_SCRIPT.md](./docs/VIDEO_SCRIPT.md)
- **Deployment Guide:** See [docs/VIDEO_WALKTHROUGH_AND_DEPLOY.md](./docs/VIDEO_WALKTHROUGH_AND_DEPLOY.md)

---

## Feature Status

| Requirement | Status | Notes |
|---|---|---|
| **M1** Auth & server-enforced roles (`fan`/`admin`) | Done | `bcrypt` + PyJWT; public signup always creates `fan`; `/simulate` is admin-only |
| **M2** Sequenced live feed & exact scorecard | Done | `demo` match loops at `2.5s`/ball; legal-ball overs math; `uq_balls_match_seq` |
| **M3** Realtime WS fan-out `< 1s` & replay | Done | Atomic per-match lock replay-to-live handoff; **50-client test: `24.35–25.16ms`** |
| **M4** Predictions & live leaderboard | Done | `0-5`, `6-10`, `11+`, server over lock, unique per fan/over, idempotent `10/3/0` scoring |
| **M5** Fan chat, rate limit & moderation | Done | Rolling `5 / 10s` (`429`), abuse blocking (`422`), WS `chat` broadcast |
| **M6** Grounded AI commentary & Ask the Match | Done | Non-blocking async commentary; DB-first Q&A with refusal for unsupported questions |
| **M7** Responsive UI, states & accessibility | Done | Mobile/desktop layout, loading/empty/error states, ARIA labels & keyboard focus |
| **G1** Multi-instance WS scaling (Redis Pub/Sub) | Done | `RedisPubSubBridge` with `origin_instance` deduplication & graceful fallback |
| **G2** AI innings summary (3 highlights) | Done | Triggered async on innings end; stored in `match_events` & broadcast via WS |
| **Bonus** Voice "Ask the Match" | Done | Web Speech API mic input in `AskMatchPanel` |
| **Bonus** Offline Scorecard PWA | Done | `manifest.webmanifest`, `sw.js` Service Worker, `localStorage` snapshot cache |
| **Bonus** Wicket Push Alerts | Done | Browser `Notification` API toggle firing on live `wicket: true` deliveries |

---

## Environment Configuration (`.env.example`)

Copy templates and fill in your own credentials (never commit real `.env` or `.env.local` files):

- **Backend:** [backend/.env.example](./backend/.env.example)
  - `DATABASE_URL` (`postgresql+asyncpg://...` for PostgreSQL / Supabase)
  - `JWT_SECRET` (32+ char random string)
  - `JWT_ALGORITHM=HS256`
  - `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`
  - `GEMINI_API_KEY` (optional, server-side only)
  - `REDIS_URL` (optional, for multi-instance Pub/Sub)
  - `FRONTEND_ORIGIN=http://127.0.0.1:5173`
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

- **Backend tests** (`16 passed` including 50-client WS load test, reconnect replay, Redis Pub/Sub, G2 innings summary, moderation `422`, rate limit `429`):
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend lint & build** (`0 errors`):
  ```powershell
  cd frontend
  npm run lint
  npm run build
  ```

---

## AI Usage Log

- **Development assistance:** Used AI coding assistance (Antigravity) to scaffold the React/Vite UI, FastAPI modular backend, SQLAlchemy/Alembic schema, WebSocket manager, Redis Pub/Sub bridge, automated tests, and documentation. Every test suite and production build was executed locally and verified before committing.
- **Runtime AI (Gemini API, server-side only):** Used optionally for (1) non-blocking 1-line ball commentary from structured ball data, (2) chat abuse moderation (`HTTP 422`, fail-closed `503`), (3) grounded phrasing in **Ask the Match**, and (4) 3-highlight innings summaries (**G2**). Core statistics are always computed deterministically from PostgreSQL.
