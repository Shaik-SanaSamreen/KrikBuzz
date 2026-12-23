# Krikbuzz Live — Architecture

## 1. System Diagram

```mermaid
flowchart LR
  Fan["Fan / Admin Browser<br/>(React + Vite + Tailwind + PWA)"] -->|"HTTP REST + JWT Bearer"| API["FastAPI Backend<br/>(Render / Uvicorn)"]
  Fan -->|"WS /ws?matchId=demo&since=seq"| WS["MatchConnectionManager<br/>(Per-Match Lock + Bounded Queues)"]
  API --> DB[("PostgreSQL / Supabase<br/>(SQLAlchemy 2.0 Async + asyncpg)")]
  SIM["DemoSimulatorController<br/>(2.5s Single-Leader Loop)"] -->|"1. Commit seq+1"| DB
  SIM -->|"2. Broadcast"| WS
  WS <-->|"Optional Multi-Instance Pub/Sub"| REDIS[("Redis Channels<br/>krikbuzz:match:{id}")]
  API -->|"Async Commentary / Moderation / Q&A"| GEMINI["Gemini API<br/>(Server-Side Only)"]
```

## 2. Data Model

All timestamps are timezone-aware UTC (`DateTime(timezone=True)`). Migrations are managed via Alembic (`backend/alembic/versions/0001_initial_schema.py`).

| Table | Primary Key | Key Columns & Constraints | Purpose |
|---|---|---|---|
| `users` | `id` (UUID) | `email` (unique, indexed), `password_hash` (`bcrypt`), `role` (`'fan'` \| `'admin'`), `created_at` | Authentication & server-enforced RBAC |
| `matches` | `id` (String 64) | Supports exact ID `"demo"`; `team_a`, `team_b`, `status`, `current_innings`, `created_at`, `updated_at` | Match fixtures & lifecycle |
| `innings` | `id` (UUID) | `match_id` (FK), `innings_number`, `uq_innings_match_number`, `total_runs`, `wickets` (`0..10`), `legal_balls`, `extras` | Authoritative scoreboard aggregates |
| `balls` | `id` (UUID) | `match_id` (FK), `innings_id` (FK), `seq`, `uq_balls_match_seq(match_id, seq)`, `ix_balls_match_seq`, `over_number`, `ball_number`, `batsman_runs`, `extra_runs`, `total_runs`, `wicket`, `wicket_type`, `is_legal`, `commentary` | Ordered delivery history & reconnect replay |
| `predictions` | `id` (UUID) | `user_id` (FK), `match_id` (FK), `innings_number`, `over_number`, `bucket` (`'0-5'` \| `'6-10'` \| `'11+'`), `points` (nullable until scored), `uq_predictions_user_match_innings_over` | One prediction per fan/over + leaderboard scoring |
| `chat_messages` | `id` (UUID) | `match_id` (FK), `user_id` (FK), `text`, `moderation_status`, `created_at`, `ix_chat_messages_match_created` | Moderated fan chat & rolling 10s rate-limit checks |
| `match_events` | `id` (UUID) | `match_id` (FK), `event_type`, `event_data` (`JSONB`), `created_at` | Structured match events (e.g. G2 `innings_summary`) |

## 3. Core Flows

### Reconnect Replay & Race-Free Live Handoff
1. Each delivery allocates `next_seq = max(seq) + 1` inside a per-match `asyncio.Lock` and commits to PostgreSQL **before** broadcasting.
2. The frontend tracks `lastSeqRef` and reconnects to `/ws?matchId=<id>&since=<lastSeq>`.
3. The WebSocket handler acquires the same per-match `asyncio.Lock`, replays all persisted rows where `seq > since ORDER BY seq ASC`, and registers the client's bounded `asyncio.Queue(maxsize=256)` with `last_sent_seq` **before** releasing the lock.
4. Duplicate `seq <= last_sent_seq` are skipped, and a 2-second send timeout isolates slow clients.

### Grounded AI Guardrails
- **Non-blocking commentary**: `schedule_ball_commentary` runs asynchronously *after* commit & broadcast, using only that ball's structured fields.
- **Ask the Match**: `gather_match_facts` queries PostgreSQL first. Core numeric queries (score, wickets, overs, run rate, recent balls) are computed deterministically in Python/SQL. Open-ended questions pass only retrieved facts to Gemini with strict refusal instructions.
- **Innings summary (G2)**: Exact totals, boundaries, extras, and wickets are computed from DB before generating 3 highlights.

## 4. Key Trade-Offs & Scaling to 100,000 Fans

| Decision / Trade-Off | Current Choice | What Breaks First at 100k Fans & Mitigation |
|---|---|---|
| Single-process WS hub vs. distributed broker | Native in-process `MatchConnectionManager` + optional `RedisPubSubBridge` | **Breaks first:** single worker FD/event-loop limits → horizontally scale WS gateways connected via Redis Pub/Sub (`origin_instance` dedup). |
| DB-backed replay & rate limiting | PostgreSQL `balls` & `chat_messages` queries | **Breaks second:** reconnect query storm & hot count queries → add PgBouncer pooling, Redis/in-memory ring buffer for recent balls, jittered client backoff, and Redis `INCR`/`EXPIRE` rate limits. |
| On-read leaderboard aggregation | SQL `SUM`/`COUNT` over `predictions` | Cache/materialise the leaderboard once per completed over. |
| Single-leader simulator | In-process `DemoSimulatorController` (`2.5s` loop) | In multi-instance production, guard with a distributed lock (Redis/Postgres advisory lock) so only one instance emits balls. |
| Hosting split | Frontend on Vercel, backend on Render | Vercel does not host long-running WebSocket servers or background simulator loops; Render handles both with `--proxy-headers` and WS keepalive. |
| Browser notifications vs. Web Push | Built-in `Notification` API (no extra keys/services) | Alerts fire while the tab is open; true closed-tab push would add a Web Push server with VAPID keys. |
