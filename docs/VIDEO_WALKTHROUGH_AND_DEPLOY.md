# Krikbuzz Live — Vercel Deployment & Video Walkthrough Guide

---

## Part 1: Production Deployment (Supabase + Render + Vercel)

> **Why Render + Vercel?**  
> Vercel excels at hosting the React + Vite frontend (`frontend/`). FastAPI with persistent WebSockets (`/ws`) and a continuous background ball simulator (`DemoSimulatorController`) requires a long-running Python server such as **Render** (`backend/render.yaml` or `backend/Dockerfile`).

### Step 1: Push Your Code to GitHub
Make sure your local changes are committed and pushed to `origin main` (never commit `.env`, `.env.local`, `node_modules/`, or `.venv/`).

### Step 2: Create Supabase PostgreSQL Database
1. Create a new Supabase project and copy the **PostgreSQL Connection String** (Transaction/Session pooler or Direct connection).
2. Format it for async SQLAlchemy (`asyncpg`):
   ```text
   postgresql+asyncpg://postgres.<project-ref>:<URL_ENCODED_PASSWORD>@<host>:5432/postgres
   ```

### Step 3: Deploy Backend on Render
1. In Render, click **New → Blueprint** (or **New → Web Service**) and connect your GitHub repo (`Shaik-SanaSamreen/KrikBuzz`).
2. `backend/render.yaml` is already configured with:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --ws-ping-interval 20 --ws-ping-timeout 20`
   - **Health Check Path**: `/api/health`
3. Add Environment Variables in Render Dashboard:
   - `DATABASE_URL` = your `postgresql+asyncpg://...` string
   - `JWT_SECRET` = strong 32+ char random secret
   - `JWT_ALGORITHM` = `HS256`
   - `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` = `60`
   - `GEMINI_API_KEY` = your Gemini API key (server-side only)
   - `REDIS_URL` = optional Redis URL (e.g., Upstash/Render Redis) if scaling across instances
   - `FRONTEND_ORIGIN` = your Vercel URL (e.g., `https://krikbuzz-live.vercel.app`)
4. Verify after deploy:
   - `GET https://<your-render-url>/api/health` → `{"status":"ok"}`
   - `GET https://<your-render-url>/api/matches` → includes `"id": "demo"`

### Step 4: Deploy Frontend on Vercel
1. Go to [vercel.com](https://vercel.com) → **Add New → Project** → import `KrikBuzz`.
2. Configure Project Settings:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
   - (`frontend/vercel.json` handles SPA routing rewrites automatically.)
3. Add Environment Variable in Vercel:
   - `VITE_API_BASE_URL` = `https://<your-render-url>` (no trailing slash)
4. Click **Deploy**, then verify in the live Vercel app:
   - Header shows **`API Online`**
   - Live `demo` match updates automatically via WebSocket (`wss://<your-render-url>/ws?matchId=demo&since=...`).

---

## Part 2: End-to-End Video Walkthrough Script

### 1. Problem & Architecture Overview (0:00 – 2:00)
- **Goal**: Mobile-first real-time cricket match centre delivering ball updates in `< 1s`, zero missed balls on reconnect, predictions, moderated fan chat, and grounded AI.
- **Stack**: React + TypeScript + Vite + Tailwind CSS (Vercel) ↔ FastAPI + SQLAlchemy Async + PostgreSQL/Supabase + Native WebSockets + Optional Redis Pub/Sub (Render) + Server-side Gemini AI.

### 2. Live Demo & Core Features Walkthrough (2:00 – 8:00)
- **M1 (Auth & Roles)**: Show `POST /api/auth/signup` and `POST /api/auth/login` returning JWT + `user` (`role: "fan"`). Explain `require_admin` protecting `POST /api/matches/{id}/simulate` (`403` for fans).
- **M2 (Live Feed & Scoring Engine)**: Show `matches`, `innings`, and `balls` tables. Highlight `app/services/scoring.py`: legal deliveries advance `legal_balls` (6 legal balls = 1 over), while wides/no-balls add runs/extras without advancing overs.
- **M3 (Realtime WebSockets)**: Show the 2.5s `DemoSimulatorController` committing `Ball(seq)` to PostgreSQL **before** broadcasting `{"type":"ball","seq":...}` to connected clients. Show our measured 50-client load test (`min=194.52ms, mean=195.00ms, max=195.39ms`).
- **M4 (Predictions & Leaderboard)**: Show `0-5`, `6-10`, `11+` prediction buckets, server-enforced lock once an over starts, unique constraint `(user_id, match_id, innings_number, over_number)`, idempotent scoring (`10` exact, `3` adjacent, `0` otherwise), and live leaderboard.
- **M5 (Fan Chat & Moderation)**: Show DB-backed rolling 10-second rate limit (`5 msgs / 10s` → `HTTP 429`) and AI/rule moderation rejecting abuse with `HTTP 422` without persisting.
- **M6 (AI Commentary & Ask the Match)**: Show non-blocking async ball commentary (`schedule_ball_commentary`) and grounded `POST /api/matches/{id}/ask`.
- **G1 & Bonus**: Show `RedisPubSubBridge` for multi-instance fan-out, Voice "Ask the Match" microphone button, and PWA manifest.

### 3. Answering the 3 Key Walkthrough Questions (8:00 – 12:00)

#### Q1: How does a reconnecting fan receive missed balls in order without duplicates or gaps?
- Every ball is assigned a strictly increasing per-match integer `seq` (`uq_balls_match_seq`) and committed to PostgreSQL **before** WebSocket broadcast.
- The frontend tracks `lastSeqRef` and reconnects to `/ws?matchId=demo&since=<lastSeq>`.
- On the backend (`app/api/ws.py` + `app/websocket/manager.py`), the server acquires a **per-match `asyncio.Lock`** across two steps:
  1. Queries PostgreSQL for all balls with `seq > since ORDER BY seq ASC` and replays them to the socket.
  2. Registers the client's isolated `asyncio.Queue` with `last_sent_seq = last_replayed_seq` **before** releasing the lock.
- Because the simulator also acquires the same per-match lock before committing and broadcasting, no ball can be missed or arrive out of order during the replay-to-live handoff.

#### Q2: How do you stop the AI from inventing stats?
- **Retrieve-first grounding (`app/services/ai_service.py`)**: `gather_match_facts(db, match_id)` queries authoritative `Match`, `Innings`, and `Ball` rows from PostgreSQL first.
- **Deterministic math**: Core numeric questions (score, wickets, overs, run rate, recent balls) are computed directly in Python/SQL rather than by the LLM.
- **Strict prompt constraint & refusal**: When Gemini is called, it receives *only* the retrieved facts and is instructed to answer solely from them or reply `"Insufficient match data to answer that question."` Unsupported external questions (e.g., stadium weather) are refused rather than hallucinated.
- **Non-blocking commentary**: Ball commentary runs asynchronously *after* the ball is committed and broadcast, using only that ball's structured fields.

#### Q3: What breaks first at 100,000 fans, and how does the architecture scale?
1. **First bottleneck — Single-process WebSocket fan-out & file descriptors**: One Uvicorn worker cannot hold 100k concurrent TCP/WebSocket connections or loop over 100k queues in a single Python event loop without CPU/memory saturation.
   - **Fix**: Horizontally scale WebSocket gateway instances behind a load balancer and connect them via **Redis Pub/Sub** (`RedisPubSubBridge` in `app/websocket/redis_pubsub.py`), so each instance only fans out to its local subset of connections.
2. **Second bottleneck — Database connections & reconnect storm**: If 100k fans reconnect simultaneously after a network blip, 100k `SELECT * FROM balls WHERE seq > since` queries can overwhelm PostgreSQL.
   - **Fix**: Use PgBouncer / Supabase connection pooling, read replicas or an in-memory/Redis ring-buffer cache of recent balls per match, and jittered exponential backoff on client reconnects.
3. **Third bottleneck — Per-user DB rate-limit queries & leaderboard aggregations**:
   - **Fix**: Move the 5-msg/10s chat rate limit to Redis (`INCR` + `EXPIRE`), and cache/materialise the match leaderboard on over completion instead of aggregating on every read.
