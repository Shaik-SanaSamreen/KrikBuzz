# Krikbuzz Live --- Agent Instructions & Phase-by-Phase Prompts

> **Purpose:** This file is the single source of truth for AI coding
> agents working on Krikbuzz Live. Read it before making changes. It
> records completed work, pending work, and the approved prompts for
> each phase.
>
> **Project:** AccioJob India --- Full Stack Developer Round 2\
> **Product:** Krikbuzz Live --- a mobile-first, real-time cricket match
> centre with AI.

------------------------------------------------------------------------

## 1. Project rules --- read before every task

### Product requirements

Build a **responsive web application**, not native Android/iOS apps. It
must work well on mobile, tablet and desktop.

The application must provide: - Live scoreboard and ball-by-ball feed. -
Predictions and leaderboard. - Match-specific realtime fan chat. - "Ask
the Match" AI Q&A. - Authentication with `fan` and `admin` roles. - An
always-live demo match whose ID is exactly `demo`. - A ball simulator
producing at least one delivery every 3 seconds and looping
continuously. - Persistent storage for users, balls, predictions and
chat. - WebSocket fan-out and ordered reconnect replay.

### Approved technology direction

-   Frontend: React, TypeScript, Vite, Tailwind CSS.
-   Backend: Python, FastAPI, Uvicorn.
-   Database: PostgreSQL (Supabase when credentials are available).
-   ORM: SQLAlchemy 2.x async; driver: asyncpg.
-   Migrations: Alembic.
-   Realtime: native WebSockets.
-   Authentication: bearer JWT; securely hashed passwords.
-   AI: Gemini API (server-side only).
-   Redis Pub/Sub: for multi-instance fan-out when implemented.
-   Frontend deployment: Vercel; backend deployment: Render (or another
    suitable host).

These are project decisions, not permission to add unnecessary services.
Keep the implementation simple and testable.

### Non-negotiable engineering rules

1.  **Preserve the evaluator's API contract exactly.** Do not rename
    routes, request fields, response fields, WebSocket query parameters,
    or message fields.
2.  Never fake a successful API response or show fabricated live match
    data. Use explicit loading, empty, offline and error states until
    real backend data exists.
3.  Do not hardcode secrets. Keep credentials in ignored environment
    files and provide safe `.env.example` placeholders.
4.  Never expose Gemini, database, JWT or Redis secrets to the browser.
5.  Do not overwrite Git remotes, initialize a nested Git repository, or
    remove existing project files without approval.
6.  Avoid destructive migrations. Review migration operations before
    applying them to a real database.
7.  Keep modules reusable, typed, documented and testable.
8.  Preserve working features when implementing later phases. Do not
    redesign or rewrite unrelated modules.
9.  Run relevant tests/builds after changes and report actual results.
    Do not claim a test passed unless it was run.
10. Do not commit `.env`, `.env.local`, database passwords, API keys,
    tokens, `node_modules`, build output, virtual environments or
    caches.
11. Use UTC timestamps in storage.
12. Add authorization checks on the backend; hiding a button in the
    frontend is not security.
13. The simulator and live delivery path must not wait for AI
    generation.
14. Ensure a reconnecting WebSocket client receives all missed balls in
    sequence before it receives newer live balls.
15. Treat this file as a living record. Update the status and
    implementation notes after each approved phase.

### Required API contract --- do not change

-   `GET /api/health` → exactly `{ "status": "ok" }` when healthy.
-   `POST /api/auth/signup` body `{ "email", "password", "name" }` →
    `{ "token": "...", "user": {...} }`.
-   `POST /api/auth/login` body `{ "email", "password" }` →
    `{ "token": "...", "user": {...} }`.
-   `GET /api/matches`
-   `GET /api/matches/:id/balls?since=<seq>` → `{ "balls": [...] }`,
    containing every ball with sequence greater than `since`.
-   WebSocket: `/ws?matchId=<id>&since=<seq>`. Every ball message is
    JSON with `"type": "ball"` and an increasing integer `"seq"`.
-   `POST /api/matches/:id/predictions` body
    `{ "innings", "over", "bucket" }`, where bucket is `0-5`, `6-10`, or
    `11+`.
-   `GET /api/matches/:id/leaderboard`
-   `POST /api/matches/:id/chat` body `{ "text" }`
-   `POST /api/matches/:id/ask` body `{ "question" }` →
    `{ "answer": "..." }`.
-   `POST /api/matches/:id/simulate` --- admin only.

### Mandatory scoring / behaviour rules

-   Scoreboard: runs, wickets, overs (legal balls only), run rate,
    correct to the ball.
-   Ball sequence: increasing integer per match; persisted before
    broadcast.
-   WebSocket: fan-out to connected fans within one second; reconnect
    replays all missed balls in order before live events.
-   Predictions: one per fan per match/innings/over; lock when that over
    starts; score after over ends: 10 for exact bucket, 3 for an
    adjacent bucket, otherwise 0. Define and test bucket adjacency
    consistently (`0-5` ↔ `6-10` ↔ `11+`).
-   Chat: max 5 messages per user per 10 seconds; abusive content
    rejected with HTTP 422 after moderation.
-   AI commentary: one line per ball, generated from ball data only,
    asynchronous/non-blocking.
-   Ask the Match: answer only from stored match data; never invent
    stats; refuse unsupported questions.
-   Quality: responsive UI, loading/empty/error states, keyboard and
    screen-reader basics.

------------------------------------------------------------------------

## 2. Current project status

### Completed and reported verified

-   [x] Empty workspace connected to an existing GitHub repository.
-   [x] React + TypeScript + Vite frontend initialized in `frontend/`.
-   [x] FastAPI backend initialized in `backend/`.
-   [x] Backend virtual environment and requirements file created.
-   [x] Basic project folders, README and `.gitignore` created.
-   [x] Frontend development server reported running at
    `http://127.0.0.1:5173/`.
-   [x] Backend reported running at `http://127.0.0.1:8001/`.
-   [x] `GET http://127.0.0.1:8001/api/health` reported
    `200 {"status":"ok"}`.
-   [x] Swagger docs reported available at `http://127.0.0.1:8001/docs`.
-   [x] Frontend UI foundation implemented: header/navigation, match
    centre, commentary, predictions, leaderboard/chat/Ask the Match
    areas and empty/error states.
-   [x] Frontend API base URL configured for local backend at port
    `8001`.
-   [x] CORS health check reported successful for origin
    `http://127.0.0.1:5173`.
-   [x] Frontend production build reported successful.
-   [x] `frontend/.env.local` reported ignored by Git.

### Not yet confirmed complete

-   [x] Inspect root and frontend `.gitignore` to ensure `.env`,
    `.env.*`, `!.env.example`, `*.local`, `node_modules/`,
    `frontend/dist/`, `backend/.venv/`, Python caches and test caches
    are handled correctly. Verified: all patterns present and
    `git ls-files` tracks only `README.md` (no secrets or generated files).
-   [x] Database models and initial Alembic migration implemented in
    `backend/app/models/`, `backend/app/schemas/`, and
    `backend/alembic/versions/0001_initial_schema.py` (verified via
    `py_compile`, SQLAlchemy mapper configuration, Pydantic validation,
    and `alembic upgrade head --sql`).
-   [x] Supabase project connection and credentials. Configured in
    ignored `backend/.env` (IPv4 Session pooler
    `aws-0-eu-west-1.pooler.supabase.com:5432`, `?ssl=require`) and
    verified live: `alembic upgrade head` applied `0001_initial_schema`
    (all 8 tables created in `public`).
-   [x] Authentication, match simulator, WebSocket delivery/replay,
    predictions, chat moderation, AI commentary, and Ask the Match
    implemented and verified against automated backend tests (`13 passed`)
    and frontend build (`npm run build`).
-   [x] Optional Redis Pub/Sub bridge (`app/websocket/redis_pubsub.py`),
    Phase 11 Voice Ask-the-Match & PWA manifest, and Phase 12 deploy
    configs (`Dockerfile`, `render.yaml`, `vercel.json`) + 50-client
    WebSocket load test implemented and verified (`15 passed`).
-   [x] Live cloud deployment completed and API/CORS/WS verified:
    -   Render backend: `https://krikbuzz-55wh.onrender.com`
    -   Vercel frontend: `https://krik-buzz-one.vercel.app`
    -   `FRONTEND_ORIGIN` configured on Render; CORS verified for Vercel
        origin (`Access-Control-Allow-Origin` + credentials).
    -   Gemini updated in commit `daf97f1` to configurable `GEMINI_MODEL`
        (default `gemini-flash-lite-latest`, `12s` timeout) because
        `gemini-2.0-flash` returned `404`; live moderation (`SAFE` pass,
        `ABUSIVE` `422`) and grounded Ask the Match verified.
-   [x] Remaining critical live bottlenecks fixed and re-verified
    (`e592173`, 2026-12-24):
    -   Moved WS DB replay outside `manager.get_match_lock` and added a
        bounded in-memory per-match ring buffer (`RECENT_BALL_BUFFER_SIZE=256`)
        for sub-millisecond atomic catch-up (`manager.py`, `ws.py`).
    -   Compensated simulator sleep (`max(0.1, interval - elapsed)`) in
        `simulator.py`: live ball cadence dropped from `4.6s–5.0s` to
        **`2.41s–2.88s` (~`2.50s`)**.
    -   Backend pytest suite: **`16 passed, 2 warnings`**.
    -   Live 50-client WS load test against Render passed **50/50**
        (`0` errors, `50/50` ordered/gap-free/duplicate-free across
        `seq 331–339`, live spread `< 1s`, `5/5` reconnect replay
        `[340..345]` `ordered_no_gap=True`).
-   [x] Medium & small hardening items completed and verified (2026-12-24):
    -   PostgreSQL transaction-scoped advisory lock
        (`pg_try_advisory_xact_lock` / `pg_advisory_xact_lock`) added in
        `backend/app/services/simulator.py` (with SQLite no-op fallback).
    -   Ball commentary status/error/retry tracking added:
        `commentary_status` (`pending|completed|failed|skipped`) +
        `commentary_error` on `Ball`, Alembic migration
        `0002_ball_commentary_status` applied live to Supabase, and
        idempotent 2-attempt retry in `ai_service.py`.
    -   Backend pytest suite: **`21 passed, 2 warnings`**.
    -   Frontend Vitest + React Testing Library suite added (`npm test`):
        **`5 test files passed, 12 tests passed`** (caught & fixed a
        duplicate React `key` in `MatchCentre.tsx` and stale fallback
        error text in `AskMatchPanel.tsx`). `npm run lint`: `0 errors`;
        `npm run build`: passed.
-   [ ] Remaining tiny / ops items (2026-12-24):
    -   Real-browser click-through on `https://krik-buzz-one.vercel.app/`
        (Chrome remote debugging `DevToolsActivePort` not enabled).
    -   Admin account provisioning on live Supabase DB (only if demoing
        `POST /api/matches/{id}/simulate`).
    -   `REDIS_URL` intentionally unset on single-instance Render.
    -   Rotate Supabase DB password and Gemini API key shared in chat.

**Important:** A prompt being issued is not proof that a phase is
implemented. Only mark a task complete after inspecting the code and
running relevant tests.

------------------------------------------------------------------------

## 3. Phase-by-phase execution plan and prompts

Use one phase at a time. Do not start the next phase until the current
phase's output is reviewed and its acceptance checks pass.

### Phase 0 --- Repository and application foundation

**Status: Implemented; servers/build reported verified.**

**Prompt (historical / reference):**

``` text
We are starting a new full-stack project called Krikbuzz Live for an AccioJob Full Stack Developer Hackathon.

The current workspace is an empty folder already connected to an existing GitHub repository. Initialize the project foundation.

Frontend: React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Lucide React.
Backend: Python, FastAPI, SQLAlchemy async, PostgreSQL, native WebSockets, JWT.

Create:
frontend/
backend/app/{api,core,models,schemas,services,websocket}/
backend/tests/
backend/main.py
backend/requirements.txt
backend/.env.example
docs/
README.md
.gitignore

Initialize the frontend and backend, create modular starter files, configure environment loading, and document startup commands.

Preserve the existing Git repository and remote. Do not create a nested Git repository. Do not require Supabase, Gemini or Redis credentials yet. Do not create fake APIs or mock functionality. Verify both applications can run independently and report exact commands and errors. Do not implement hackathon features yet.
```

**Acceptance checks:** - Frontend starts at the configured Vite URL. -
Backend starts with Uvicorn. - No nested `.git` directory was
introduced. - Root `.gitignore` is correct. - README startup
instructions work.

### Phase 1 --- Responsive frontend UI foundation

**Status: Implemented; screenshot reviewed.**

**Prompt (historical / reference):**

``` text
Implement Phase 1 of Krikbuzz Live: the complete responsive frontend UI foundation.

Use the existing React + TypeScript + Vite project. Do not change backend functionality.

Create a premium sports-broadcasting design:
- Dark navy/near-black background.
- Emerald green primary accent and subtle gold highlights.
- White and muted-grey typography.
- Responsive mobile-first layout, restrained animations and accessible controls.

Build reusable components for:
1. Header: Krikbuzz branding, Home, Live Matches, Predictions, Leaderboard, Login and Signup.
2. Match Centre: live status, teams, scorecard area, innings, overs, wickets, run rate, current over, batting and bowling information.
3. Ball-by-ball commentary with distinct boundary, six, wicket and extra styles.
4. Predictions: buckets 0-5, 6-10, 11+, with honest locked/unlocked states.
5. Leaderboard with empty state.
6. Fan chat with empty/loading/error states.
7. Ask the Match AI panel with question input and answer/loading/error areas.

Use TypeScript interfaces, Lucide icons, reusable components and accessible responsive layouts. Do not create fake scores, fake messages, fake predictions, fake API responses or claim submissions succeeded. Keep API configuration environment-based. Backend local port is 8001. Preserve Vite setup. Report files created and errors, then wait for review.
```

**Acceptance checks:** - Desktop and mobile layouts render correctly. -
No fabricated match data or fake successful actions. - Loading, empty
and error states are clear. - Keyboard navigation and labels are
usable. - Existing frontend build passes.

### Phase 1B --- Frontend/backend health connectivity

**Status: Reported verified.**

**Prompt (historical / reference):**

``` text
Investigate and fix frontend API connectivity. FastAPI runs at http://127.0.0.1:8001 and GET /api/health returns {"status":"ok"}.

Inspect the API service and environment configuration. Use a Vite environment variable for the API base URL. For local development set frontend/.env.local to VITE_API_BASE_URL=http://127.0.0.1:8001. Ensure .env.local is ignored by Git. Verify FastAPI CORS permits http://127.0.0.1:5173. Test GET /api/health from the frontend and make the API status indicator reflect the real health-check result.

Preserve existing UI. Do not add mock responses or fake match data. Do not implement other features. Run the frontend build and report actual results.
```

**Reported result:** health returned 200 with the expected CORS header;
UI displayed API Online; frontend build succeeded. The
`/api/matches/live` and `/api/leaderboard` 404 responses were expected
at that time because feature routes had not yet been implemented.
Recheck against the final agreed route contract before release.

### Phase 2 --- Database architecture and models

**Status: Implemented; local model/schema/migration checks passed. Live PostgreSQL/Supabase migration pending credentials.**

**Verified implementation notes:**
- Models created in `backend/app/models/`: `User` (`users`), `Match` (`matches`, string PK supporting `"demo"`), `Innings` (`innings`), `Ball` (`balls` with `uq_balls_match_seq` and `ix_balls_match_seq`), `Prediction` (`predictions` with `uq_predictions_user_match_innings_over`), `ChatMessage` (`chat_messages`), `MatchEvent` (`match_events` with `JSONB`).
- Schemas created in `backend/app/schemas/`: `user.py`, `match.py`, `innings.py`, `ball.py`, `prediction.py` (including `LeaderboardEntrySchema`), `chat_message.py`, `match_event.py`.
- Session & Alembic: `backend/app/core/database.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_initial_schema.py`.
- Dependencies updated in `backend/requirements.txt`: added `alembic>=1.13.0` and `email-validator>=2.2.0`.
- Checks run and passed: `py_compile` (39 files), `configure_mappers()`, Pydantic schema validation, `alembic upgrade head --sql`, and `GET http://127.0.0.1:8001/api/health` (`200 {"status":"ok"}`).
- Outstanding: live `alembic upgrade head` pending Supabase `DATABASE_URL`; transactional `seq` allocation/locking to be implemented with the simulator in Phase 4.

**Prompt:**

``` text
Implement Phase 2: database architecture and data models. Supabase credentials are not available yet. Do not require an active cloud database connection; build models and migrations so Supabase PostgreSQL can be connected later without rewriting the models.

Use SQLAlchemy 2.x async, asyncpg, Alembic and Pydantic.

Create models for:
1. users: id, name, unique email, password_hash, role (fan/admin), created_at.
2. matches: string id (must support exactly "demo"), team_a, team_b, status, current_innings, created_at, updated_at.
3. innings: id, match_id, innings_number, batting_team, bowling_team, total_runs, wickets, legal_balls, extras.
4. balls: id, match_id, innings_id, seq, over_number, ball_number, batsman_runs, extra_runs, total_runs, wicket, wicket_type, is_legal, commentary, created_at.
5. predictions: id, user_id, match_id, innings_number, over_number, bucket, points, created_at.
6. chat_messages: id, match_id, user_id, text, moderation_status, created_at.
7. match_events: id, match_id, event_type, event_data, created_at.

Add foreign keys, indexes and constraints. Sequence numbers must be strictly increasing per match and unique per match. A fan must have at most one prediction per match/innings/over. Use UTC timestamps. Design storage to support ordered reconnect replay and leaderboard scoring.

Create models in backend/app/models/, Pydantic schemas in backend/app/schemas/, reusable async database session management, environment-based database configuration, Alembic configuration and an initial migration. Do not hardcode credentials. Do not create fake data. Do not modify the frontend, break /api/health, require Supabase credentials, implement authentication or implement the simulator in this phase. Do not run destructive migrations.

After implementation, explain tables and relationships, show migration operations, run syntax/model validation and tests that do not require a live database. Wait for review.
```

**Additional design review required before accepting Phase 2:** - Decide
whether `matches.id` is a string primary key or whether a separate UUID
plus public match key is cleaner; whichever is chosen, all required
routes must accept `/matches/demo`. - A database unique constraint can
enforce uniqueness of `(match_id, seq)`, but strict increasing sequence
allocation also needs a transaction-safe allocator/locking strategy. -
Store legal-ball status and extras explicitly enough to calculate overs
correctly. - Store or derive prediction scoring consistently; prevent
duplicate scoring on retries. - Keep commentary generation status/error
separate if needed, so delayed AI work cannot block ball persistence or
broadcasting. - Review Alembic migration before applying it to Supabase.

**Acceptance checks:** - Models import successfully. - Alembic can
generate/show the initial migration. - Foreign keys, unique constraints
and indexes are present. - No live credentials are needed for local
model tests. - Existing health endpoint still passes.

### Phase 3 --- Authentication and server-enforced roles

**Status: Implemented and verified (`tests/test_auth.py`: 5 passed).**

- Implemented `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`, and `GET /api/auth/admin-check` in `backend/app/api/auth.py` with `bcrypt` hashing and PyJWT bearer tokens.
- Server-side `require_fan` and `require_admin` dependencies in `backend/app/core/deps.py`; public signup always assigns `fan`.
- Added safe admin provisioning CLI in `backend/scripts/create_admin.py` (no hardcoded credentials).

**Prompt:**

``` text
Implement Phase 3: authentication and authorization for Krikbuzz Live using the existing database models and exact required API contract.

Required endpoints:
POST /api/auth/signup with {email,password,name}
POST /api/auth/login with {email,password}
Both return {token,user}.

Requirements:
- Hash passwords using a modern password hashing algorithm (Argon2id or bcrypt with safe parameters).
- Never store plaintext passwords or return password hashes.
- Issue signed JWT bearer tokens with configured expiry and secure signing secret from environment.
- Validate tokens on protected routes.
- Roles are exactly fan and admin; enforce permissions on the server.
- Public signup must never allow a user to choose or self-assign admin. New public accounts are fans.
- Provide a safe, documented admin-provisioning method for local/deployment operations; do not hardcode an admin password.
- Validate email/password/name and return appropriate HTTP errors.
- Avoid leaking whether a password is correct or exposing sensitive account details.
- Add tests for signup, login, duplicate email, invalid credentials, missing/invalid token, fan access and admin-only access.
- Preserve GET /api/health and all existing project architecture.
- Do not create fake authentication or hardcoded users.
- Do not change the required request/response shapes.
Report tests and wait for review.
```

**Acceptance checks:** contract tests for both auth routes; hashed
passwords; public signup cannot create admin; server-side role
enforcement; token expiry/invalid-token tests.

### Phase 4 --- Match API, always-live demo match and ball simulator

**Status: Implemented and verified (`tests/test_matches_and_simulator.py`: 3 passed).**

- Deterministic scoring engine in `backend/app/services/scoring.py` (legal/illegal balls, extras, wickets, overs, run rate, prediction buckets).
- Idempotent `demo` match seeding (`ensure_demo_match`) and continuous background `DemoSimulatorController` (2.5s interval, single-leader lock) in `backend/app/services/simulator.py`.
- `GET /api/matches`, `GET /api/matches/{id}/balls?since=<seq>`, and admin-only `POST /api/matches/{id}/simulate` in `backend/app/api/matches.py`.

**Prompt:**

``` text
Implement Phase 4: match APIs, cricket scoring engine and the always-live demo simulator.

Use the existing database models and authentication. Preserve the required API contract.

Implement:
- GET /api/matches
- GET /api/matches/{id}/balls?since=<seq> returning {"balls":[...]} for every stored ball with seq greater than since, in ascending order.
- Ensure match id "demo" exists through a safe idempotent startup/seed operation. Do not reset or delete existing match history on restart.
- Build a continuous simulator for demo that generates at least one delivery every 3 seconds and loops forever.
- Prevent duplicate simulator loops when the app starts or reloads. Use a safe single-leader/lock strategy appropriate to the deployment model.
- Persist every delivery and allocate a unique increasing integer seq per match transactionally before broadcasting.
- Correctly model legal deliveries, wides, no-balls, byes/leg-byes, runs, wickets and innings progression.
- Calculate scoreboard runs, wickets, legal overs and run rate correctly.
- Ensure overs display uses legal balls only; e.g. six legal balls complete an over, while illegal deliveries do not advance the legal-ball count.
- Keep a deterministic, testable scoring engine separate from the simulator loop.
- Add tests for legal/illegal balls, extras, wickets, over transitions, innings totals, sequence ordering, replay query and simulator idempotency.
- Do not invent actual real-world match data; this is a clearly labelled simulated demo match.
- Preserve /api/health and authentication.
Report tests and wait for review.
```

**Acceptance checks:** simulator continues after startup; at least one
ball every 3 seconds; persisted increasing sequence; correct score
calculation; `demo` route works; no duplicate simulator loops.

### Phase 5 --- WebSocket fan-out and reconnect replay

**Status: Implemented and verified (`tests/test_websocket.py`: 1 passed, latency < 1s).**

- Authenticated `WS /ws?matchId=<id>&since=<seq>` in `backend/app/api/ws.py`.
- Per-match atomic lock across DB replay and subscription registration (`MatchConnectionManager` in `backend/app/websocket/manager.py`) with isolated per-client send queues and `ping`/`pong` heartbeats.

**Prompt:**

``` text
Implement Phase 5: reliable real-time WebSocket delivery for Krikbuzz Live.

Required WebSocket endpoint:
 /ws?matchId=<id>&since=<seq>

Requirements:
1. Authenticate WebSocket clients using the agreed secure bearer-token strategy. Do not silently allow unauthorized access to protected fan streams.
2. Validate matchId and since.
3. On connection, fetch and send every persisted ball with seq greater than since in ascending order.
4. Prevent a race between replay and live subscription. A ball arriving during replay must not be lost or delivered out of order. Design and document an atomic subscription/replay handoff using a per-match lock, event buffer, or equivalent robust approach.
5. Send each ball as JSON containing at minimum {"type":"ball","seq":<integer>} plus the ball data.
6. Ensure each client sees strictly increasing sequence numbers and no missing deliveries.
7. Broadcast only after the ball has been committed to persistent storage.
8. Isolate slow/disconnected clients so one client cannot block delivery to all others.
9. Clean up disconnected sockets and handle ping/pong/heartbeats and shutdown.
10. Add tests for multiple clients, ordering, reconnect replay, replay/live race, disconnect and malformed parameters.
11. Measure server-side broadcast latency and provide a repeatable test for the one-second requirement.
12. Do not add Redis unless needed for the separate scaling phase; keep a clean broadcaster interface so Redis can be added later.

Do not change the endpoint or message contract. Report test evidence and wait for review.
```

**Acceptance checks:** replay is complete and ordered; no replay/live
race; all connected clients receive each event; one slow client does not
block others; latency test is repeatable.

### Phase 6 --- Predictions and leaderboard

**Status: Implemented and verified (`tests/test_predictions.py`: 2 passed).**

- `POST /api/matches/{id}/predictions` (server-enforced over lock, unique per user/match/innings/over) and `GET /api/matches/{id}/leaderboard` in `backend/app/api/predictions.py`.
- Idempotent over-completion scoring (`10` exact, `3` adjacent, `0` otherwise) in `backend/app/services/predictions.py`.

**Prompt:**

``` text
Implement Phase 6: over predictions, scoring and leaderboard.

Required routes:
POST /api/matches/{id}/predictions with {innings,over,bucket}
GET /api/matches/{id}/leaderboard

Allowed buckets: "0-5", "6-10", "11+".

Rules:
- Only authenticated fans can submit predictions.
- One prediction per user per match/innings/over, enforced by a database unique constraint and transaction handling.
- Prediction must be submitted before the target over starts. Lock it as soon as that over begins; enforce this on the backend, not only in the UI.
- Score only after the over is complete.
- Award 10 points for the correct bucket, 3 for an adjacent bucket, 0 otherwise.
- Define adjacency as neighbouring entries in the ordered bucket list [0-5, 6-10, 11+].
- Prevent double scoring if the scoring job/event is retried.
- Return useful validation errors for invalid bucket, wrong innings/over, locked over, duplicate prediction and unauthorized user.
- Leaderboard must be derived from persisted scores, with deterministic tie-breaking.
- Add tests for boundaries, lock timing, duplicates, adjacent buckets, exact matches, zero points, retries and leaderboard ordering.
- Preserve all existing API contracts.
Do not fabricate predictions or leaderboard rows. Report tests and wait for review.
```

**Acceptance checks:** one prediction only; lock is server-enforced;
scoring is idempotent; leaderboard reflects stored scores.

### Phase 7 --- Fan chat, rate limiting and AI moderation

**Status: Implemented and verified (`tests/test_chat_and_ai.py`: passed).**

- `GET` and `POST /api/matches/{id}/chat` in `backend/app/api/chat.py`.
- DB-backed rolling 10-second rate limit (max 5 messages -> HTTP 429) and moderation (HTTP 422 on abusive text, HTTP 503 fail-closed on Gemini provider error) in `backend/app/services/moderation.py`, plus WebSocket `chat` broadcast.

**Prompt:**

``` text
Implement Phase 7: persistent match-specific fan chat with rate limiting and AI moderation.

Required route:
POST /api/matches/{id}/chat with {text}

Requirements:
- Authenticated fans can send messages to the selected match.
- Persist accepted messages.
- Broadcast accepted messages to connected clients using the realtime architecture, with a clearly defined chat event type that does not break the required ball message contract.
- Enforce at most 5 messages per user in any rolling 10-second window on the backend. Use a shared store or database-safe strategy appropriate to deployment; do not rely only on in-memory limits in a multi-instance setup.
- Integrate Gemini moderation server-side. Keep the API key secret.
- Reject abusive content with HTTP 422 and do not persist/broadcast rejected messages.
- Handle AI provider timeout/error safely. Do not silently accept content when moderation is required and unavailable; return a clear retryable service error.
- Validate text length and reject empty/whitespace messages.
- Add tests for allowed/rejected messages, 422 response, rate limit, concurrent requests, provider timeout and persistence/broadcast behaviour.
- Do not create fake chat messages.
Report tests and wait for review.
```

**Acceptance checks:** messages persist; realtime event reaches match
clients; rate limit is enforced; abusive messages receive HTTP 422 and
are not stored.

### Phase 8 --- AI commentary and Ask the Match

**Status: Implemented and verified (`tests/test_chat_and_ai.py`: passed).**

- Non-blocking async ball commentary task (`schedule_ball_commentary`) and grounded `answer_match_question` in `backend/app/services/ai_service.py`.
- `POST /api/matches/{id}/ask` in `backend/app/api/ai.py` returning `{"answer": "..."}` from DB facts and refusing unsupported questions.

**Prompt:**

``` text
Implement Phase 8: grounded Gemini commentary and Ask the Match.

Required route:
POST /api/matches/{id}/ask with {question}
Response: {"answer":"..."}

AI commentary:
- Generate one concise commentary line for every persisted ball using only that ball's structured data.
- AI generation must run asynchronously after the ball is committed and broadcast. Never wait for Gemini before persisting/broadcasting the ball.
- Store commentary and generation status. Handle retries and provider failures without creating duplicate commentary.
- Commentary must not claim facts absent from the ball data.

Ask the Match:
- Retrieve relevant facts from the database first (score, top scorer, overs, wickets, recent balls, etc.).
- Pass only retrieved facts and the user's question to the model.
- Instruct the model to answer solely from supplied facts.
- If the data cannot answer the question, return a clear refusal/insufficient-data answer; never invent numbers, players or events.
- For numeric/statistical questions, prefer deterministic database calculations and use the LLM only to phrase the answer.
- Validate empty/oversized questions and handle provider timeouts.
- Keep Gemini API key server-side in environment variables.
- Add tests proving known facts are answered from data and unsupported facts are refused; test that fabricated numbers are not returned.
- Do not use model-generated statistics as source of truth.
Report tests and wait for review.
```

**Acceptance checks:** every ball can receive commentary asynchronously;
live delivery is not blocked; Q&A is grounded in database data; unknown
questions are refused.

### Phase 9 --- Product quality, integration and accessibility

**Status: Implemented and build-verified (`npm run lint`: 0 errors; `npm run build`: passed).**

- Aligned `frontend/src/lib/api.ts`, `frontend/src/services/matchApi.ts`, `AuthModal.tsx`, `Header.tsx`, `AppShell.tsx`, `PredictionsPanel.tsx`, `HomePage.tsx`, `LiveMatchesPage.tsx`, and `LeaderboardPage.tsx` with the exact Section 4 API & WebSocket contract.
- Added JWT session persistence, WebSocket `/ws?matchId=...&since=<lastSeq>` reconnect replay, and real loading/empty/error states.

**Prompt:**

``` text
Perform a product-quality and integration pass on Krikbuzz Live without changing the required API contracts.

Requirements:
- Connect the UI to real backend endpoints and WebSocket events.
- Remove any remaining placeholder/fake data or fake success states.
- Show real loading, empty, offline and error states.
- Show scoreboard values derived from the authoritative backend data.
- Keep mobile-first responsive behaviour across phone, tablet and desktop.
- Ensure keyboard navigation, visible focus, semantic headings, form labels, accessible names and screen-reader status announcements.
- Ensure live updates do not cause disruptive page jumps.
- Add reconnect UI and recover using the last received seq.
- Handle expired login tokens and unauthorized responses cleanly.
- Add frontend tests for important components and user flows.
- Run production build and backend tests.
- Do not redesign unrelated working components or weaken security.
Report a checklist of verified requirements and outstanding issues.
```

### Phase 10 --- Redis Pub/Sub and multi-instance scale (good to have)

**Status: Implemented and verified (`tests/test_redis_pubsub.py`: passed).**

- Implemented `RedisPubSubBridge` in `backend/app/websocket/redis_pubsub.py` with `origin_instance` deduplication, exponential-backoff reconnect, and graceful degradation when `REDIS_URL` is unset.
- Wired into `MatchConnectionManager` (`backend/app/websocket/manager.py`) and `backend/main.py` lifespan.

**Prompt:**

``` text
Implement Redis Pub/Sub scaling for the WebSocket hub across at least two backend instances.

Requirements:
- Keep the existing WebSocket endpoint and event contract unchanged.
- Publish committed match-ball events to a match-specific Redis channel.
- Each backend instance subscribes and forwards events to its locally connected clients.
- Avoid duplicate delivery to a client connected to one instance.
- Handle Redis reconnects, subscription recovery and graceful shutdown.
- Persistent PostgreSQL remains the source of truth; Redis is not the durable ball store.
- Reconnect replay must still query PostgreSQL by seq.
- Configure Redis URL through environment variables; never hardcode credentials.
- Add integration tests with two app instances and multiple clients.
- Document failure modes and what happens if Redis is unavailable.
Do not claim 100,000-fan capacity without load-test evidence.
```

### Phase 11 --- Bonus features

**Status: Implemented (Voice "Ask the Match" + PWA manifest).**

- Added optional Web Speech API voice input in `frontend/src/components/ai/AskMatchPanel.tsx`.
- Added `frontend/public/manifest.webmanifest` and linked it in `frontend/index.html`.

Choose features based on remaining time: - PWA/offline scorecard. - Push
notifications for wickets. - AI innings summary with three highlights
when an innings ends. - Voice "Ask the Match".

Do not compromise mandatory features for bonus points.

### Phase 12 --- Deployment, contract testing, load testing and walkthrough

**Status: Deployed live (Supabase + Render + Vercel) and verified end-to-end including live 50-client WebSocket fan-out and reconnect replay.**

- Added `backend/Dockerfile`, `backend/render.yaml`, `frontend/vercel.json`, and `docs/END_TO_END_WORKFLOW.md`.
- Local in-process 50-client WS load test + 10-client reconnect replay passed (`min=194.52ms, mean=195.00ms, max=195.39ms`).
- **Live deployment verified (2026-12-24):**
  - Supabase `eu-west-1` Session pooler migrated (`0001_initial_schema`).
  - Render `https://krikbuzz-55wh.onrender.com`: `/api/health` `200`, `OPTIONS /api/matches/demo/ask` `200` (CORS), `/api/matches` `200`, `/api/matches/demo/ask` deterministic + Gemini `200`, `/ws?matchId=demo&since=0` replayed `seq` 1, 2, 3.
  - Vercel `https://krik-buzz-one.vercel.app`: `200`, JS bundle `/assets/index-BozcfWY1.js` contains Render URL (`True`) and not `127.0.0.1:8001` (`False`).
- **Live 50-client WS load test — before fix (`daf97f1`):**
  - 50/50 connected in `12.8s`, `0` listener errors, but only `17/50` received `seq 219` and simulator stalled behind `get_match_lock` (`42.1s` and `23.7s` gaps); steady-state cadence was `4.6s–5.0s`.
- **Live 50-client WS load test — after fix (`e592173`):**
  - Steady-state cadence: **`2.41s–2.88s` (~`2.50s`)** (meets `<= 3s`).
  - 50/50 clients connected (`17.5s` TLS burst), `0` listener errors, **`50/50` ordered/gap-free/duplicate-free** across all 9 balls (`seq 331–339`).
  - Fan-out spread across 50 WAN clients: ring-buffer catch-up `331–336` (`mean=5.9ms, max=8.4ms`), `337` (`mean=18.6ms, p95=29.6ms, max=33.6ms`), live `338` (`mean=157.4ms, p95=484.1ms, max=863.0ms`), live `339` (`mean=402.1ms, p95=912.7ms, max=912.7ms`).
  - 5-client reconnect replay after 7s disconnect: **5/5** received `[340, 341, 342, 343, 344, 345]` (`ordered_no_gap=True`).

**Prompt:**

``` text
Prepare Krikbuzz Live for hackathon evaluation.

Deployment:
- Configure frontend and backend production environments.
- Connect production PostgreSQL and apply reviewed Alembic migrations.
- Configure JWT, Gemini and Redis secrets only in hosting environment settings.
- Configure production CORS for the actual frontend origin.
- Ensure the demo match simulator runs exactly once across deployed instances (use a safe distributed leader/lock strategy).
- Ensure WebSocket proxying and keepalive settings work in production.
- Verify all required routes on the deployed live link.
- Do not expose secrets in logs, frontend bundles or repository.

Testing:
- Create automated contract tests for every required HTTP endpoint and WebSocket message.
- Test signup/login, role enforcement and admin-only simulate route.
- Test sequence persistence and GET balls?since replay.
- Test reconnect replay and ordering.
- Test prediction locking, duplicate prevention and scoring.
- Test chat rate limiting and HTTP 422 moderation.
- Test grounded AI answers and refusal for unknown facts.
- Run a 50-client WebSocket test against the deployed link and measure delivery latency. Report actual results.
- Test reconnect after network interruption and verify no missed balls.
- Run frontend production build, backend test suite and migration checks.

Walkthrough preparation:
Create concise explanations and diagrams for:
1. How a reconnecting fan receives missed balls.
2. How AI is prevented from inventing statistics.
3. What may fail first at 100,000 fans and how the architecture scales.
4. Database schema and sequence allocation.
5. Prediction locking and idempotent scoring.
6. Chat moderation and rate limiting.

Do not claim any test or scale result that was not actually measured. Produce a final deployment checklist, known limitations and a 20-minute walkthrough outline.
```

**Acceptance checks:** deployed contract tests pass; 50-client test
evidence is recorded; reconnect test proves no missing balls; secrets
are not exposed; walkthrough answers are supported by the
implementation.

------------------------------------------------------------------------

## 4. Required endpoint and event contract quick reference

  Method   Path                                    Purpose
  -------- --------------------------------------- ------------------------------
  GET      `/api/health`                           Health
  POST     `/api/auth/signup`                      Register fan
  POST     `/api/auth/login`                       Login
  GET      `/api/matches`                          List matches
  GET      `/api/matches/{id}/balls?since={seq}`   Fetch missed balls
  WS       `/ws?matchId={id}&since={seq}`          Realtime match stream
  POST     `/api/matches/{id}/predictions`         Submit prediction
  GET      `/api/matches/{id}/leaderboard`         Leaderboard
  POST     `/api/matches/{id}/chat`                Send chat message
  POST     `/api/matches/{id}/ask`                 Ask match AI
  POST     `/api/matches/{id}/simulate`            Admin-only simulator control

Do not add `/live` suffixes or alternate route names unless the
evaluator specification is formally updated. Keep route paths exactly as
listed.

------------------------------------------------------------------------

## 5. Environment variable template

Use placeholders only in `.env.example`. Actual values belong in ignored
local `.env` files or hosting secrets.

``` env
# Backend
DATABASE_URL=
JWT_SECRET=
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
GEMINI_API_KEY=
REDIS_URL=
FRONTEND_ORIGIN=http://127.0.0.1:5173

# Frontend (frontend/.env.example)
VITE_API_BASE_URL=http://127.0.0.1:8001
```

Do not commit real values. For SQLAlchemy async PostgreSQL, use the
correct async driver URL format (for example `postgresql+asyncpg://...`)
and safely URL-encode special characters in credentials. Prefer a single
`DATABASE_URL` over separately assembling credentials in application
code.

------------------------------------------------------------------------

## 6. Git and collaboration workflow

Before starting a phase: 1. Check `git status`. 2. Read this file and
inspect the existing implementation. 3. Make changes only for the
current phase. 4. Run tests/builds. 5. Review diffs for secrets,
unrelated changes and generated files. 6. Update this file's status only
after verifying the work. 7. Commit with a descriptive message after
approval.

Suggested commit messages: -
`chore: initialize Krikbuzz Live foundation` -
`feat: build responsive cricket match centre UI` -
`fix: configure frontend API connectivity` -
`feat: add database models and migrations` -
`feat: implement JWT authentication and roles` -
`feat: add demo match simulator and scoring engine` -
`feat: implement WebSocket replay and broadcasting` -
`feat: add over predictions and leaderboard` -
`feat: add moderated realtime fan chat` -
`feat: add grounded AI commentary and match Q&A` -
`test: add evaluator contract and load tests` -
`chore: prepare production deployment`

------------------------------------------------------------------------

## 7. Agent handoff instruction

At the beginning of every new coding session, the agent must: 1. Read
this `AGENTS.md` completely. 2. Inspect the current repository and Git
status. 3. Compare actual code with the status recorded above. 4. Never
assume a phase is complete just because its prompt appears here. 5. Tell
the user which phase is next and what files it expects to change. 6.
Work only on the approved phase. 7. Run and report verifiable checks. 8.
Update this file with actual implementation status, test results,
changed files and unresolved issues.

**Current next action:** All implementation, hardening, live deployment,
automated backend (`21 passed`) + frontend (`12 passed`) tests, and live
50-client WS load test are complete and verified. Only tiny ops/manual
items remain: real-browser click-through on
`https://krik-buzz-one.vercel.app/`, optional admin account provisioning
on Supabase, optional Redis on multi-instance scale, and rotating the
Supabase/Gemini credentials shared in chat.
