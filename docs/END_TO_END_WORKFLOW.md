# Krikbuzz Live — End-to-End Architecture & Workflow Guide

This document describes the complete end-to-end workflow of **Krikbuzz Live** from local setup and database migrations through live ball simulation, WebSocket reconnect replay, predictions, moderated fan chat, grounded AI Q&A, Redis multi-instance scaling, and production deployment.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
  User["Fan / Admin Browser (React + Vite)"] -->|HTTP + JWT| API["FastAPI Backend"]
  User -->|"WS /ws?matchId=demo&since=seq"| WS["MatchConnectionManager"]
  API --> DB[("PostgreSQL / Supabase (SQLAlchemy Async)")]
  SIM["DemoSimulatorController (2.5s loop)"] -->|1. Commit seq+1| DB
  SIM -->|2. Broadcast| WS
  WS <-->|Optional Pub/Sub| REDIS[("Redis Channels")]
  API -->|Async / Grounded| GEMINI["Gemini API (Server-Side Only)"]
```

---

## 2. Step-by-Step End-to-End Workflow

### Step 1: Environment & Project Setup
1. **Backend (`backend/`)**:
   - Create and activate virtual environment (`python -m venv .venv`).
   - Install dependencies (`pip install -r requirements.txt`).
   - Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` (`postgresql+asyncpg://...`), `JWT_SECRET` (32+ chars), `FRONTEND_ORIGIN`, and optional `GEMINI_API_KEY` and `REDIS_URL`.
2. **Frontend (`frontend/`)**:
   - Install dependencies (`npm install`).
   - Set `frontend/.env.local` with `VITE_API_BASE_URL=http://127.0.0.1:8001` (or production API origin).

### Step 2: Database Schema & Alembic Migrations
1. Models in `backend/app/models/` define 7 PostgreSQL tables:
   - `users` (`id`, `name`, `email` unique, `password_hash`, `role` `fan|admin`, `created_at`)
   - `matches` (`id` string PK supporting `"demo"`, `team_a`, `team_b`, `status`, `current_innings`, `created_at`, `updated_at`)
   - `innings` (`id`, `match_id`, `innings_number`, `batting_team`, `bowling_team`, `total_runs`, `wickets`, `legal_balls`, `extras`)
   - `balls` (`id`, `match_id`, `innings_id`, `seq`, `over_number`, `ball_number`, `batsman_runs`, `extra_runs`, `total_runs`, `wicket`, `wicket_type`, `is_legal`, `commentary`, `created_at`) with `uq_balls_match_seq(match_id, seq)` and `ix_balls_match_seq`
   - `predictions` (`id`, `user_id`, `match_id`, `innings_number`, `over_number`, `bucket`, `points`, `created_at`) with `uq_predictions_user_match_innings_over`
   - `chat_messages` (`id`, `match_id`, `user_id`, `text`, `moderation_status`, `created_at`)
   - `match_events` (`id`, `match_id`, `event_type`, `event_data` JSONB, `created_at`)
2. Apply migrations to PostgreSQL/Supabase:
   ```powershell
   cd backend
   .\.venv\Scripts\alembic.exe upgrade head
   ```

### Step 3: Authentication & Role Provisioning
1. **Fan Signup (`POST /api/auth/signup`)**:
   - Validates `{ email, password, name }`.
   - Normalizes email, hashes password with `bcrypt`, enforces `role="fan"` server-side, and returns `{ token, user }`.
2. **Login (`POST /api/auth/login`)**:
   - Verifies password hash and returns signed JWT `{ token, user }` (or uniform `401` on invalid email/password).
3. **Admin Provisioning (`backend/scripts/create_admin.py`)**:
   ```powershell
   python -m scripts.create_admin --email admin@example.com --name "Admin" --password "StrongPassword123!"
   ```
   Only `admin` users can call `POST /api/matches/{id}/simulate`.

### Step 4: Always-Live `demo` Match & Ball Simulator
1. On FastAPI startup (`backend/main.py` lifespan):
   - `ensure_demo_match(db)` idempotently creates match `"demo"` and Innings 1 if not already present (never deletes existing history).
   - `simulator_controller.start()` starts a single-leader background loop emitting a delivery every 2.5 seconds (`<= 3s`).
2. For each delivery (`generate_next_ball`):
   - Acquires per-match `asyncio.Lock`.
   - Computes `next_seq = max(seq) + 1` inside the DB transaction.
   - Applies deterministic cricket rules (`app/services/scoring.py`): legal deliveries advance `legal_balls` (6 legal balls = 1 over); wides/no-balls add runs/extras without advancing `legal_balls`.
   - Commits `Ball` and updated `Innings` to PostgreSQL **before** broadcasting.
   - When `innings_completed` (`wickets == 10` or `legal_balls == 120`), opens the next innings so `"demo"` loops continuously.

### Step 5: Real-Time WebSocket Fan-Out & Reconnect Replay
1. Frontend connects to `WS /ws?matchId=demo&since=<lastSeq>&token=<jwt>`.
2. Server authenticates the JWT token and validates `matchId` and `since >= 0`.
3. **Atomic Replay + Live Handoff**:
   - Server acquires `manager.get_match_lock(matchId)`.
   - Queries PostgreSQL for all `Ball` rows where `seq > since` ordered by `seq ASC`, and sends them to the socket.
   - Registers the client's isolated `asyncio.Queue` with `last_sent_seq = last_replayed_seq` *before* releasing the lock.
   - Any concurrent ball waits for the lock, commits, and enters the queue; duplicate `seq <= last_sent_seq` are skipped.
4. **Slow Client Isolation**: Each client has a bounded `asyncio.Queue(maxsize=256)` and a 2-second send timeout so one slow client cannot block other subscribers.
5. **Client Reconnect**: On socket close, the frontend waits 3s and reconnects with `since=<lastSeqRef.current>`, receiving every missed ball in exact order.

### Step 6: Over Predictions & Leaderboard
1. **Submit Prediction (`POST /api/matches/{id}/predictions`)**:
   - Body: `{ "innings": 1, "over": 2, "bucket": "0-5" | "6-10" | "11+" }`.
   - Backend enforces: authenticated fan, at most 1 prediction per `(user_id, match_id, innings, over)`, and **locks** predictions as soon as the target over starts.
2. **Idempotent Scoring (`app/services/predictions.py`)**:
   - When the 6th legal ball of an over completes, `score_completed_over` sums runs in that over, maps to `0-5`, `6-10`, or `11+`, and updates only rows where `points IS NULL`:
     - Exact bucket: **10 points**
     - Adjacent bucket (`0-5 ↔ 6-10 ↔ 11+`): **3 points**
     - Otherwise: **0 points**
3. **Leaderboard (`GET /api/matches/{id}/leaderboard`)**:
   - Aggregates persisted `points` and exact-match accuracy with deterministic tie-breaking.

### Step 7: Moderated Fan Chat & Rate Limiting
1. **Send Message (`POST /api/matches/{id}/chat`)**:
   - Enforces max **5 messages per user in a rolling 10-second window** via DB timestamp query (`HTTP 429` if exceeded).
   - Runs moderation (`app/services/moderation.py`): rejects abusive content with `HTTP 422` without persisting/broadcasting; fails closed (`HTTP 503`) if Gemini moderation is enabled and unreachable.
   - Persists approved message and broadcasts `{"type": "chat", "message": ...}` over WebSocket.

### Step 8: Grounded AI Commentary & Ask the Match
1. **Async Ball Commentary**: `schedule_ball_commentary` runs asynchronously *after* ball commit & broadcast so AI latency never blocks live delivery.
2. **Ask the Match (`POST /api/matches/{id}/ask`)**:
   - Retrieves authoritative match/innings/ball facts from PostgreSQL first (`gather_match_facts`).
   - Answers score/overs/run-rate/recent-ball questions deterministically or via Gemini constrained strictly to retrieved facts.
   - Refuses unsupported external questions without inventing statistics.

### Step 9: Multi-Instance Scaling with Redis Pub/Sub
- When `REDIS_URL` is configured, `RedisPubSubBridge` (`app/websocket/redis_pubsub.py`) publishes committed events to `krikbuzz:match:{match_id}` tagged with `origin_instance`.
- Remote instances forward incoming events to their local `MatchConnectionManager`; the originating instance skips its own `origin_instance` to prevent duplicate delivery.
- If Redis is unavailable, local WebSocket delivery continues and reconnecting clients still replay missed balls from PostgreSQL by `seq`.

---

## 3. Running Locally & Deploying

### Local Development
- **Backend**:
  ```powershell
  cd backend
  .\.venv\Scripts\Activate.ps1
  uvicorn main:app --reload --host 127.0.0.1 --port 8001
  ```
- **Frontend**:
  ```powershell
  cd frontend
  npm run dev -- --host 127.0.0.1 --port 5173
  ```

### Verification Commands
- **Backend tests** (includes auth, scoring, simulator, WS replay, 50-client WS load test, predictions, chat moderation/rate-limit, grounded AI, and Redis Pub/Sub):
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend lint & production build**:
  ```powershell
  cd frontend
  npm run lint
  npm run build
  ```

### Production Deployment
- **Backend (Render / Docker)**: Use `backend/Dockerfile` or `backend/render.yaml` (`alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --ws-ping-interval 20 --ws-ping-timeout 20`). Configure `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, `REDIS_URL`, and `FRONTEND_ORIGIN` in hosting secrets.
- **Frontend (Vercel)**: Deploy `frontend/` with `frontend/vercel.json` SPA rewrites and `VITE_API_BASE_URL` pointing to the deployed backend URL.
