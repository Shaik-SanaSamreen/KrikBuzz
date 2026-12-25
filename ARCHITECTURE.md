# Krikbuzz Live — Architecture

## 1. System Diagram

```mermaid
flowchart LR
  Fan["Fan / Admin Browser (React, Vite, Tailwind, PWA)"] -->|"HTTP REST + JWT Bearer"| API["FastAPI Backend (Render / Uvicorn)"]
  Fan -->|"WS /ws?matchId=demo&since=seq"| WS["MatchConnectionManager (256-Ball Ring Buffer + Queues)"]
  API --> DB[("PostgreSQL / Supabase (SQLAlchemy 2.0 Async + asyncpg)")]
  SIM["DemoSimulatorController (2.5s Compensated Loop + Advisory Lock)"] -->|"1. Commit seq+1"| DB
  SIM -->|"2. Broadcast"| WS
  WS <-->|"Redis Pub/Sub (Render Key Value)"| REDIS[("Redis Channels: krikbuzz:match:{id}")]
  API -->|"Commentary / Moderation / Q&A (gemini-3.1-flash-lite)"| GEMINI["Gemini API (Server-Side Only)"]
```

## 2. Data Model

All timestamps are timezone-aware UTC (`DateTime(timezone=True)`). Migrations are managed via Alembic:
- `backend/alembic/versions/0001_initial_schema.py` — core 7-table schema
- `backend/alembic/versions/0002_ball_commentary_status.py` — `commentary_status` & `commentary_error` tracking on `balls`

| Table | Primary Key | Key Columns & Constraints | Purpose |
|---|---|---|---|
| `users` | `id` (UUID) | `email` (unique, indexed), `password_hash` (`bcrypt`), `role` (`'fan'` \| `'admin'`), `created_at` | Authentication & server-enforced RBAC |
| `matches` | `id` (String 64) | Supports exact ID `"demo"`; `team_a`, `team_b`, `status`, `current_innings`, `created_at`, `updated_at` | Match fixtures & lifecycle |
| `innings` | `id` (UUID) | `match_id` (FK), `innings_number`, `uq_innings_match_number`, `total_runs`, `wickets` (`0..10`), `legal_balls`, `extras` | Authoritative scoreboard aggregates |
| `balls` | `id` (UUID) | `match_id` (FK), `innings_id` (FK), `seq`, `uq_balls_match_seq(match_id, seq)`, `ix_balls_match_seq`, `over_number`, `ball_number`, `batsman_runs`, `extra_runs`, `total_runs`, `wicket`, `wicket_type`, `is_legal`, `commentary`, `commentary_status` (`'pending'` \| `'completed'` \| `'failed'` \| `'skipped'`), `commentary_error` (internal-only, redacted) | Ordered delivery history, reconnect replay & AI status |
| `predictions` | `id` (UUID) | `user_id` (FK), `match_id` (FK), `innings_number`, `over_number`, `bucket` (`'0-5'` \| `'6-10'` \| `'11+'`), `points` (nullable until scored), `uq_predictions_user_match_innings_over` | One prediction per fan/over + leaderboard scoring |
| `chat_messages` | `id` (UUID) | `match_id` (FK), `user_id` (FK), `text`, `moderation_status`, `created_at`, `ix_chat_messages_match_created` | Moderated fan chat & rolling 10s rate-limit checks |
| `match_events` | `id` (UUID) | `match_id` (FK), `event_type`, `event_data` (`JSONB`), `created_at` | Structured match events (e.g. G2 `innings_summary`) |

## 3. Core Flows

### Distributed Demo Simulator & Cadence
- `DemoSimulatorController` (`backend/app/services/simulator.py`) emits deliveries continuously for match `"demo"` using **compensated sleep** (`max(0.1, interval - elapsed)`) to sustain a **`~2.50s` steady-state cadence** over remote Supabase commits (`<= 3s` requirement).
- On PostgreSQL, `generate_next_ball` acquires a transaction-scoped advisory lock (`pg_try_advisory_xact_lock` for background loop, `pg_advisory_xact_lock` for admin manual steps; automatic release on commit/rollback/disconnect; no-op on SQLite tests) so multiple backend replicas never emit duplicate balls.

### Reconnect Replay & Race-Free Live Handoff
1. Each delivery allocates `next_seq = max(seq) + 1` inside the per-match lock + advisory lock and commits to PostgreSQL **before** broadcasting.
2. The frontend tracks `lastSeqRef` and reconnects to `/ws?matchId=<id>&since=<lastSeq>`.
3. In `backend/app/api/ws.py`, the server queries and sends missed rows (`seq > since ORDER BY seq ASC`) **outside** `manager.get_match_lock` in a single DB session — preventing concurrent reconnect storms from serializing remote DB round-trips or stalling the simulator.
4. It then acquires `manager.get_match_lock` only for sub-millisecond in-memory catch-up via `try_register_client_with_catchup` (`backend/app/websocket/manager.py`), pulling any balls committed mid-replay from a **bounded 256-ball per-match ring buffer** (`RECENT_BALL_BUFFER_SIZE = 256`) into the client's isolated `asyncio.Queue(maxsize=256)` before attaching it to live fan-out.
5. In the rare case >256 balls commit mid-replay, it loops back to DB refill (up to 3 times) before closing with `1013`. Duplicate `seq <= last_sent_seq` are skipped, and a 2-second send timeout isolates slow clients.

### Grounded AI Guardrails & Quota Protection
- **Model & timeouts (`backend/app/core/config.py`):** Configurable `GEMINI_MODEL` (default **`gemini-3.1-flash-lite`**) and `12s` HTTP timeout with retry on transient errors.
- **Non-blocking, rate-gated commentary (`ai_service.py`):** `schedule_ball_commentary` runs asynchronously *after* commit & broadcast, using only that ball's structured fields. Background calls are gated by `GEMINI_COMMENTARY_MIN_INTERVAL_SECONDS` (default **`60s`**, max 1 RPM) to preserve free-tier Gemini quota for Fan Chat moderation and Ask the Match; un-enriched balls use deterministic outcome templates and are recorded as `commentary_status='skipped'`.
- **Safe status & error tracking:** Idempotent 2-attempt retry skips already-`completed` rows. `commentary_error` stores only `HTTP <code>` or exception class name (never raw URLs containing `?key=...`) and is **omitted** from public `serialize_ball` responses.
- **Ask the Match:** `gather_match_facts` queries PostgreSQL first. Core numeric queries (score, wickets, overs, run rate, recent balls) are computed deterministically in Python/SQL. Open-ended questions pass only retrieved facts to Gemini with strict refusal instructions (`"Insufficient match data to answer that question."`). Because the schema does not store individual player names, player-level questions are honestly refused rather than hallucinated.
- **Fan chat moderation (`moderation.py`):** Enforces rolling `5 msgs / 10s` DB rate limit (`429`), regex + Gemini moderation (`422` on abuse, never persisted/broadcast), 1 retry on transient error, and fail-closed `503` if Gemini is unavailable. Status codes are logged without ever logging the API key.
- **Innings summary (G2):** Exact totals, boundaries, extras, and wickets are computed from DB before generating 3 highlights and broadcasting `innings_summary`.

### Offline PWA & Bonus Features
- `manifest.webmanifest` + `sw.js` cache the same-origin app shell for offline loading.
- `HomePage.tsx` persists the latest scorecard snapshot to `localStorage` (`OFFLINE_SNAPSHOT_KEY`) for offline viewing.
- Wicket alerts use the browser `Notification` API (in-tab alerts when enabled).
- Voice "Ask the Match" uses the Web Speech API in `AskMatchPanel.tsx`.

## 4. Production Deployment & Verified Benchmarks

- **Frontend (Vercel):** `https://krik-buzz-one.vercel.app/` (`frontend/vercel.json` SPA rewrites, `VITE_API_BASE_URL` pointing to Render).
- **Backend (Render):** `https://krikbuzz-55wh.onrender.com/` (`alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --ws-ping-interval 20 --ws-ping-timeout 20`, `FRONTEND_ORIGIN` set to Vercel URL).
- **Database (Supabase PostgreSQL):** IPv4 Session pooler (`eu-west-1:5432`, `?ssl=require`), migrated to `0002_ball_commentary_status`.
- **Pub/Sub (Render Key Value):** `REDIS_URL` configured for multi-instance fan-out via `RedisPubSubBridge`.
- **Automated tests:** Backend `pytest` (**`21 passed`**) · Frontend Vitest + React Testing Library (**`5 files / 12 passed`**) · `oxlint` (`0 errors`) · `tsc -b && vite build` passed.
- **Live 50-client WS load test (Render ↔ Supabase, post-ring-buffer fix `e592173`):**
  - Steady-state ball cadence: **`2.41s–2.88s` (~`2.50s`)** (down from `4.6s–5.0s`).
  - **`50/50`** clients received all 9 consecutive balls (`seq 331–339`), **`0` listener errors**, **`50/50` ordered/gap-free/duplicate-free**.
  - Live fan-out spread across 50 WAN clients: **`< 1s`** (catch-up `331–336` `mean=5.9ms, max=8.4ms`; live `337` `max=33.6ms`, `338` `p95=484.1ms, max=863.0ms`, `339` `max=912.7ms`).
  - Reconnect replay (5 clients after 7s disconnect): **`5/5`** received `[340..345]` (`ordered_no_gap=True`).

## 5. Key Trade-Offs & Scaling to 100,000 Fans

| Decision / Trade-Off | Current Choice | What Breaks First at 100k Fans & Next Mitigation |
|---|---|---|
| Single-process WS hub vs. distributed broker | `MatchConnectionManager` + **`RedisPubSubBridge`** (Render Key Value, `origin_instance` dedup) | **Breaks first:** single worker FD/event-loop limits → scale horizontally to multiple WS gateway instances behind a load balancer using the active Redis Pub/Sub bridge. |
| DB-backed replay & rate limiting | **256-ball in-memory ring buffer** (implemented) + PostgreSQL `balls` & `chat_messages` | **Breaks second:** cold-reconnect DB storm & hot count queries → PgBouncer pooling, shared Redis ring buffer, jittered client backoff, and Redis `INCR`/`EXPIRE` rate limits. |
| On-read leaderboard aggregation | SQL `SUM`/`COUNT` over `predictions` | Cache/materialise the leaderboard once per completed over. |
| Single-leader simulator | `DemoSimulatorController` (`2.5s` compensated loop) + **`pg_try_advisory_xact_lock`** (implemented) | Safe across multiple replicas today; for higher throughput, isolate simulator into a dedicated worker service. |
| AI commentary quota | `60s` rate-gate (`gemini-3.1-flash-lite`) protecting free-tier Chat & Ask | On a paid tier, lower or disable `GEMINI_COMMENTARY_MIN_INTERVAL_SECONDS` to enrich every ball live. |
| Hosting split | Frontend on Vercel, backend + Key Value on Render, DB on Supabase | Vercel does not host long-running WebSocket servers or background loops; Render handles both with `--proxy-headers` and WS keepalive. |
| Browser notifications vs. Web Push | Built-in `Notification` API + `localStorage` offline snapshot | Alerts fire while the tab is open; closed-tab push would require a Web Push server with VAPID keys. |
