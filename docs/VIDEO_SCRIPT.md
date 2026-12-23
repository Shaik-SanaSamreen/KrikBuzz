# Krikbuzz Live — Ready-to-Read Video Script (Part 1 + Part 2)

> **Total Runtime:** ~6–7 minutes  
> **Tip:** Keep `Krikbuzz Live` open in one browser tab, and your code/terminal (`pytest`) open in another tab or window.

---

## PART 1: End-User Demo (0:00 – 2:15)

### [0:00 – 0:25] Intro & Live Scoreboard
**[SHOW ON SCREEN: `Krikbuzz Live` dashboard on desktop, then resize briefly to mobile width to show responsive layout]**

> "Hi everyone! This is **Krikbuzz Live** — a real-time cricket match centre with AI, built for fans watching on their phones.
>
> Right here at the top is the **Match Centre**. You can see the live status badge, team scores, overs, run rate, and the current over's balls. Because this is powered by a live stream, every 2.5 seconds a new delivery comes in and updates both the scoreboard and the **Ball-by-Ball Commentary** below automatically — no page refresh needed. Notice how boundaries (`4`), sixes (`6`), wickets (`W`), and extras are color-coded so you can scan the action in a second."

### [0:25 – 0:45] Sign Up / Login
**[SHOW ON SCREEN: Click `Sign Up` in the header, create a fan account, show user name + `FAN` badge in the header]**

> "To make predictions and join the fan chat, I'll quickly sign up as a fan. Once logged in, my session is active and you can see my handle and `FAN` role in the header."

### [0:45 – 1:15] Next-Over Predictions & Leaderboard
**[SHOW ON SCREEN: Predictions panel (`0-5`, `6-10`, `11+`), select a bucket and click `Lock In`, then point to the `Leaderboard` panel]**

> "On the right is **Over Predictions**. Before the next over starts, I can pick whether `0–5`, `6–10`, or `11+` runs will be scored and lock in my prediction. Once that over begins, predictions automatically lock so nobody can cheat. When the over finishes, fans earn **10 points** for an exact match or **3 points** for an adjacent bucket, and the **Leaderboard** updates with total points and prediction accuracy."

### [1:15 – 1:45] Live Fan Chat & Moderation
**[SHOW ON SCREEN: Send a normal message in `Fan Chat`, then send an abusive message and show it being rejected]**

> "Below that is **Fan Chat**, where fans watching the same match can react together in real time. If I send a normal message like *'What a shot!'*, it appears immediately. If someone tries to send abusive language, moderation blocks it with an error and never saves or broadcasts it — keeping the room clean and spam-free."

### [1:45 – 2:15] Ask the Match (Text + Voice AI)
**[SHOW ON SCREEN: Click a quick prompt or type `"What is the current score and run rate?"`, show the grounded answer. Then ask `"What is the stadium weather?"` to show refusal. Optionally tap the mic button.]**

> "Finally, if you join a match late, **Ask the Match** lets you type—or even use the voice mic button—to ask questions like *'What is the current score and run rate?'*. It answers using the real match data. And if you ask something that isn't in the match data—like the stadium weather—it honestly tells you there's insufficient match data instead of making up a number."

---

## PART 2: Technical & Architecture Walkthrough (2:15 – 6:30)

### [2:15 – 2:55] Architecture & Stack Overview
**[SHOW ON SCREEN: `docs/END_TO_END_WORKFLOW.md` Mermaid diagram or project folder structure]**

> "Now let's look under the hood at how Krikbuzz Live is engineered.
> - **Frontend**: React, TypeScript, Vite, and Tailwind CSS, deployed on **Vercel** (`frontend/vercel.json`) with a PWA manifest (`manifest.webmanifest`) and Web Speech API voice input.
> - **Backend**: Python **FastAPI** with **SQLAlchemy 2.0 async**, **asyncpg**, and **Alembic** migrations targeting **PostgreSQL / Supabase**, deployed on **Render** (`backend/render.yaml` / `Dockerfile`).
> - **Realtime**: Native WebSockets with an optional **Redis Pub/Sub** bridge for multi-instance scaling.
> - **Database**: 7 normalized tables (`users`, `matches`, `innings`, `balls`, `predictions`, `chat_messages`, `match_events`) with UTC timestamps and strict constraints."

### [2:55 – 3:45] Walkthrough Question 1: How a Reconnecting Fan Gets Missed Balls
**[SHOW ON SCREEN: `backend/app/api/ws.py` and `backend/app/websocket/manager.py`]**

> "A key challenge in live sports is handling mobile network drops without losing balls or delivering duplicates.
> 1. Every ball in `backend/app/services/simulator.py` gets a strictly increasing integer `seq` per match, enforced by a unique constraint `uq_balls_match_seq(match_id, seq)` in PostgreSQL, and is **committed before** any WebSocket broadcast.
> 2. On the frontend (`HomePage.tsx`), `lastSeqRef` tracks the highest `seq` received. When the socket drops and reconnects, it connects to `/ws?matchId=demo&since=<lastSeq>`.
> 3. On the backend (`app/api/ws.py`), we acquire a **per-match `asyncio.Lock`** across two steps: first we query PostgreSQL for `seq > since ORDER BY seq ASC` and replay those missed balls; second, we register the client's isolated `asyncio.Queue` with `last_sent_seq` **before** releasing the lock.
> 4. Because the simulator also acquires that same per-match lock before committing and broadcasting, there is zero race condition between replay and live events. Each client also has its own bounded `asyncio.Queue` with a 2-second send timeout so one slow phone never blocks other fans."

### [3:45 – 4:20] Auth, Predictions & Chat Guardrails
**[SHOW ON SCREEN: `backend/app/api/auth.py`, `backend/app/api/predictions.py`, `backend/app/services/moderation.py`]**

> "All rules are enforced on the server, never just in the UI:
> - **Auth & Roles**: Public `/api/auth/signup` hashes passwords with `bcrypt` and always assigns `role='fan'`. Admin actions like `POST /api/matches/{id}/simulate` are guarded by `require_admin`, returning `403` for fans.
> - **Predictions**: Enforced by `uq_predictions_user_match_innings_over` so a fan can only submit once per over, and the backend locks the over as soon as its first ball is bowled. Scoring (`score_completed_over`) only updates rows where `points IS NULL`, making retries 100% idempotent.
> - **Fan Chat**: Rolling 10-second rate limit (`5` messages → `HTTP 429`) checked against PostgreSQL timestamps, and abusive content is rejected with `HTTP 422` before persistence."

### [4:20 – 5:00] Walkthrough Question 2: Stopping AI from Inventing Stats
**[SHOW ON SCREEN: `backend/app/services/ai_service.py`]**

> "For AI, we have two strict guardrails:
> 1. **Non-blocking commentary**: `schedule_ball_commentary` runs asynchronously *after* the ball is committed and broadcast, using only that ball's structured fields—so AI latency never delays the live feed.
> 2. **Grounded Ask the Match**: `gather_match_facts` queries authoritative `Match`, `Innings`, and `Ball` rows from PostgreSQL first. Core numeric questions (score, wickets, overs, run rate, recent balls) are calculated deterministically in Python/SQL. When Gemini is called, it receives only those retrieved facts and is instructed to refuse anything outside them rather than hallucinating."

### [5:00 – 5:45] Walkthrough Question 3: What Breaks First at 100,000 Fans?
**[SHOW ON SCREEN: `backend/app/websocket/redis_pubsub.py`]**

> "At 100,000 concurrent fans, three things break in order, and here is how we address them:
> 1. **Single-process WebSocket fan-out & OS file descriptors**: One FastAPI/Uvicorn worker cannot hold 100k sockets or loop over 100k queues. Our **Redis Pub/Sub bridge** (`RedisPubSubBridge`) lets us scale out horizontally across multiple backend instances—each publishing committed events with an `origin_instance` ID so local delivery isn't duplicated.
> 2. **Reconnect DB storm**: If 100k fans reconnect simultaneously, 100k `SELECT * FROM balls WHERE seq > since` queries will overwhelm Postgres. In production, we pair this with PgBouncer connection pooling, a Redis/in-memory ring buffer of recent balls, and jittered exponential backoff on client reconnects.
> 3. **Per-message DB rate-limit & leaderboard queries**: Moving the 5-msg/10s counter to Redis (`INCR` + `EXPIRE`) and caching the leaderboard on over completion removes hot read/write contention from Postgres."

### [5:45 – 6:30] Automated Tests & 50-Client Load Test Proof
**[SHOW ON SCREEN: Terminal running `.\.venv\Scripts\pytest.exe -v -s`]**

> "Finally, everything is backed by 16 automated tests (`pytest -v`), including auth, role enforcement, scoring math, prediction locking, chat rate limits and `422` moderation, grounded AI, G2 3-highlight innings summaries, two-instance Redis Pub/Sub routing, and a live **50-client WebSocket load test** (`test_contract_and_load.py`) where all 50 clients received live broadcasts in ~25 milliseconds (`min=24.35ms, mean=24.78ms, max=25.16ms`) and 10 reconnecting clients replayed missed balls with zero gaps.
>
> Thank you for watching!"

---

## Walkthrough Q&A Cheat Sheet (Keep Open During Q&A)

### Q1: How does a reconnecting fan get missed balls?
> **Short answer:** Every ball has a unique, increasing `seq` persisted **before** broadcast, and a **per-match `asyncio.Lock`** makes the replay-to-live handoff atomic.

1. **Sequenced & durable writes** (`backend/app/services/simulator.py`, `backend/app/models/ball.py`): Each delivery gets `next_seq = max(seq) + 1`, enforced by PostgreSQL unique constraint `uq_balls_match_seq(match_id, seq)` and indexed on `(match_id, seq)`. Committed to the DB **before** broadcasting.
2. **Client watermark** (`frontend/src/pages/HomePage.tsx`): Tracks `lastSeqRef` (highest `seq` seen). On disconnect, reconnects after 3s to `/ws?matchId=demo&since=<lastSeq>`.
3. **Atomic replay + live handoff** (`backend/app/api/ws.py`, `backend/app/websocket/manager.py`):
   - Both the simulator and the WebSocket handler acquire the same per-match `asyncio.Lock`.
   - Under that lock, the server queries PostgreSQL for all balls with `seq > since ORDER BY seq ASC`, sends them in order, and registers the client's isolated `asyncio.Queue` with `last_sent_seq = last_replayed_seq` **before** releasing the lock.
   - Any concurrent ball waits for the lock, commits, and enters the queue; duplicate `seq <= last_sent_seq` are skipped.
   - HTTP fallback also exists at `GET /api/matches/{id}/balls?since=<seq>`.

### Q2: How do you stop the AI from inventing stats?
> **Short answer:** **Retrieve-first grounding** — PostgreSQL is the single source of truth, core math is deterministic, and Gemini only phrases supplied facts (or refuses).

1. **Ball commentary** (`backend/app/services/ai_service.py` — `schedule_ball_commentary`):
   - Runs **asynchronously after** commit and broadcast, so AI latency never blocks the live feed.
   - Prompt includes only that ball's structured fields (`over`, `ball`, `batsman_runs`, `extra_runs`, `total_runs`, `is_legal`, `wicket`, `wicket_type`) with explicit instructions not to invent names or facts.
2. **Ask the Match** (`backend/app/services/ai_service.py` — `gather_match_facts` & `answer_match_question`):
   - Queries authoritative `Match`, `Innings`, and `Ball` rows from PostgreSQL first.
   - Core numeric questions (score, wickets, overs, run rate, recent balls) are computed **deterministically in Python/SQL** — the LLM doesn't do math.
   - For open-ended questions, Gemini receives **only** the retrieved facts and is instructed to reply `"Insufficient match data to answer that question."` if the data can't answer it.
3. **Innings summary (G2)** (`backend/app/services/ai_service.py` — `generate_innings_summary`):
   - Pre-computes exact totals, fours, sixes, extras, and wickets from DB before optionally asking Gemini to phrase the 3 highlights.

### Q3: What breaks first at 100,000 fans?
> **Short answer:** First the **single-process WebSocket server**, second the **DB reconnect storm**, and third **hot per-request DB queries** for rate limiting and leaderboards.

1. **Single-process WebSocket fan-out & OS file descriptors** *(breaks first)*:
   - One Uvicorn/Python worker cannot hold 100k concurrent sockets or iterate over 100k `asyncio.Queue`s in a single event loop.
   - **Fix**: Scale horizontally behind a load balancer with multiple gateway instances connected by **`RedisPubSubBridge`** (`backend/app/websocket/redis_pubsub.py`), which tags each message with `origin_instance` to prevent duplicate local delivery.
2. **Database reconnect storm**:
   - If 100k fans reconnect simultaneously, 100k `SELECT * FROM balls WHERE seq > since` queries saturate Postgres connections.
   - **Fix**: Add **PgBouncer** / Supabase connection pooling, serve recent-ball replays from a **Redis/in-memory ring buffer**, and use **jittered exponential backoff** on client reconnects.
3. **Hot DB queries (chat rate limit & leaderboard)**:
   - Currently `enforce_chat_rate_limit` (`backend/app/services/moderation.py`) counts rows in Postgres and `GET /leaderboard` aggregates on read.
   - **Fix**: Move the 5-msg/10s rolling counter to **Redis** (`INCR` + `EXPIRE`), and cache/materialise the leaderboard once per completed over.

---

## Bonus Features Checklist (All Implemented)
- **Voice "Ask the Match"**: Web Speech API mic button in `frontend/src/components/ai/AskMatchPanel.tsx`.
- **Offline Scorecard PWA**: `frontend/public/manifest.webmanifest`, `frontend/public/sw.js` Service Worker (registered in `frontend/src/main.tsx`), and `localStorage` snapshot fallback in `frontend/src/pages/HomePage.tsx`.
- **Wicket Push Alerts**: Browser `Notification` API toggle (`Enable Wicket Alerts`) in `frontend/src/pages/HomePage.tsx`, firing on live WebSocket `wicket: true` deliveries.
- **G2 AI Innings Summary (3 Highlights)**: `generate_innings_summary` in `backend/app/services/ai_service.py` + live summary banner in `frontend/src/pages/HomePage.tsx`.
