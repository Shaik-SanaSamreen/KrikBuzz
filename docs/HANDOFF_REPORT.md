# Krikbuzz Live — Session Handoff Report

> **Date:** 2026-12-24  
> **Repository:** `Shaik-SanaSamreen/KrikBuzz` (branch: `main`)  
> **Purpose:** Complete summary of everything completed, what is currently rolling out, and exact steps to continue cleanly on another laptop.  
> **Security:** This file intentionally contains **no secrets** (no DB passwords, API keys, JWT secrets, or tokens).

---

## 1. Live Deployment URLs

| Service | URL / Info | Status |
|---|---|---|
| **Frontend (Vercel)** | `https://krik-buzz-one.vercel.app/` | Live (`200 OK`, bundle embeds Render URL) |
| **Backend (Render)** | `https://krikbuzz-55wh.onrender.com/` | Live (`200 OK`, CORS allows Vercel origin) |
| **Database (Supabase PostgreSQL)** | IPv4 Session pooler `aws-0-eu-west-1.pooler.supabase.com:5432` (`?ssl=require`) | Live, migrated to `0002_ball_commentary_status` |
| **Redis (Upstash)** | Not configured (`REDIS_URL` blank) | Optional (only needed for 2+ backend instances) |

---

## 2. Everything Completed (with Commits)

| Commit | Summary |
|---|---|
| `6e82a22` | Initial full-stack Krikbuzz Live app, tests, deploy configs, and docs. |
| `daf97f1` | Fixed retired `gemini-2.0-flash` (`404`) by adding configurable `GEMINI_MODEL` (initially `gemini-flash-lite-latest`) and raising Gemini timeout `5s → 12s`. |
| `afbb301` | Updated `AGENTS (5).md` with live Supabase/Render/Vercel deploy status and first live 50-client WS load test bottleneck findings. |
| `e592173` | **Major realtime fix:** moved WS DB replay outside `manager.get_match_lock`, added bounded in-memory 256-ball ring buffer (`try_register_client_with_catchup`) for sub-millisecond atomic catch-up, and compensated simulator sleep (`max(0.1, interval - elapsed)`). |
| `104c6d1` | Recorded verified live 50-client WS load test and `~2.50s` cadence results in `AGENTS (5).md`. |
| `e9322ec` | **Medium & small hardening items:** (1) PostgreSQL transaction-scoped advisory lock (`pg_try_advisory_xact_lock` / `pg_advisory_xact_lock`, SQLite no-op fallback) in `simulator.py`; (2) `commentary_status` (`pending\|completed\|failed\|skipped`) + `commentary_error` columns on `Ball`, Alembic migration `0002_ball_commentary_status` (applied live to Supabase), and idempotent 2-attempt retry in `ai_service.py`; (3) **Frontend Vitest + React Testing Library suite** (`npm test`), which caught & fixed a duplicate React `key` in `MatchCentre.tsx` and stale placeholder error copy in `AskMatchPanel.tsx`. |
| `2a0e49b` | Added `30s` rate-gate on background AI commentary (`should_schedule_ball_commentary`), API key whitespace stripping, and moderation retry + status-code logging (never logging the key). |
| `bb2dad5` | Switched default `GEMINI_MODEL` to **`gemini-3.1-flash-lite`** (since `gemini-flash-lite-latest` hit `429`), raised commentary rate-gate to **`60s`** (max 1 RPM), redacted `commentary_error` (stores only `HTTP <code>` or exception class name), and removed `commentary_error` from public `serialize_ball`. |

### Verified Automated & Live Results
- **Supabase migrations:** `0001_initial_schema` and `0002_ball_commentary_status` applied live (tables: `alembic_version`, `balls`, `chat_messages`, `innings`, `match_events`, `matches`, `predictions`, `users`).
- **Backend tests (`pytest`):** **`21 passed, 2 warnings`**.
- **Frontend tests (`npm test`):** **`5 test files passed, 12 tests passed`** (`api.test.ts`, `MatchCentre.test.tsx`, `PredictionsPanel.test.tsx`, `FanChatPanel.test.tsx`, `AskMatchPanel.test.tsx`).
- **Frontend lint (`npm run lint`):** **`0 errors`** (6 pre-existing React Compiler warnings).
- **Frontend build (`npm run build`):** **Passed** (`tsc -b && vite build`).
- **Live Render API / CORS / WebSocket:**
  - `GET /api/health` → `200 {"status":"ok"}` with `access-control-allow-origin: https://krik-buzz-one.vercel.app` and `access-control-allow-credentials: true`.
  - `OPTIONS /api/matches/demo/ask` → `200` with matching CORS origin.
  - `GET /api/matches` → `200` (live `demo` match advancing continuously).
  - `POST /api/matches/demo/ask` (deterministic) → `200` grounded DB answer.
  - Steady-state ball cadence on Render ↔ Supabase: **`2.41s–2.88s` (~`2.50s`)** (down from `4.6s–5.0s`).
  - **Live 50-client WS load test (after `e592173`):** `50/50` connected (`0` listener errors), **`50/50` ordered/gap-free/duplicate-free** across `seq 331–339` (catch-up `331–336` `mean=5.9ms, max=8.4ms`; live `337` `max=33.6ms`, `338` `max=863.0ms`, `339` `max=912.7ms`), and **5/5 reconnect replay** `[340..345]` (`ordered_no_gap=True`).
- **Live user browser screenshot verified:** `API Online`, logged in as `FanSana (FAN)`, live commentary ticking every ~3s (`16.1`, `16.2`), and real Leaderboard scoring (`#1 FanSana, 100.0%, 10 PTS`).

### Root Cause Found for Live Fan Chat `503`
- Earlier deploy fired a Gemini commentary call on **every 2.5s ball (~24 calls/min)** nonstop (`1,000+` balls), exhausting `gemini-flash-lite-latest` quota (**`HTTP 429 Too Many Requests`**).
- Because `moderation.py` fails closed on Gemini errors, Fan Chat returned `503 Moderation service temporarily unavailable. Please retry.` and non-deterministic Ask returned `"AI assistant is temporarily unavailable. Please retry."`.
- **Tested on the same key:**
  - `gemini-flash-lite-latest` → `429`
  - **`gemini-3.1-flash-lite`** → **`200 OK`** (also the fastest model benchmarked: `~1.38s`)
  - `gemini-3-flash-preview` → `200 OK` (`~2.19s`)
- **Security issue caught & fixed:** `httpx.HTTPStatusError` text included `?key=...` inside `ball.commentary_error` and was exposed via `serialize_ball`. Fixed in `bb2dad5` (stores only `HTTP <code>` / exception class name; field removed from public `serialize_ball`). Previously scrubbed 3 rows in Supabase.

---

## 3. Currently In Progress

1. **Render auto-deploy of commit `bb2dad5`** (pushed to `origin/main`):
   - At the last check (`01:56 IST`), Render was still serving `2a0e49b` (`gemini-flash-lite-latest` returning `429`, `commentary_error` still visible on `seq 1182`).
   - Wait for Render Dashboard → `krikbuzz-live-api` → **Events** to show **`bb2dad5` is Live** (or trigger **Manual Deploy → Deploy latest commit**).
2. **One-time Supabase scrub after `bb2dad5` is Live** (see Section 4, step 2).

---

## 4. What Is Left Tomorrow (Action Checklist)

### High Priority
1. **Confirm Render is live on `bb2dad5`** (`gemini-3.1-flash-lite`, `60s` commentary rate-gate, redacted `commentary_error`).
   - Check `GET https://krikbuzz-55wh.onrender.com/api/matches/demo/balls?since=0` — confirm latest balls **do NOT** contain a `commentary_error` field and show `commentary_status` of `skipped` / `completed`.
2. **Scrub any remaining leaked `commentary_error` rows in Supabase** (written by `2a0e49b` before `bb2dad5` rolled out):
   - In Supabase SQL Editor run:
     ```sql
     UPDATE balls
     SET commentary_error = 'HTTP 429'
     WHERE commentary_error LIKE '%key=%';
     ```
3. **Rotate exposed credentials (Security — important!):**
   - **Gemini API key** (was pasted in chat & briefly stored in `commentary_error`): create a new key in Google AI Studio, delete the old one, and update `GEMINI_API_KEY` in **Render** and local **`backend/.env`**.
   - **Supabase DB password** (was pasted in chat): reset under Supabase → **Project Settings → Database**, and update `DATABASE_URL` in **Render** and local **`backend/.env`**.
4. **Re-verify live Fan Chat & Ask the Match** on `https://krik-buzz-one.vercel.app/`:
   - Send `"hi"` in Fan Chat → must succeed (`201 Created`) and appear live.
   - Send an abusive message → must reject with **`422`** (not saved/broadcast).
   - Send >5 messages within 10s → 6th must return **`429`**.
   - Ask `"What is the current score and run rate?"` → grounded DB answer.
   - Ask `"Summarize the match mood briefly."` → real Gemini answer (not `"temporarily unavailable"`).
   - Ask `"What is the stadium weather?"` → `"Insufficient match data..."`.
   - *(Note: earlier verification created test user `verify-chat-check@example.com` in Supabase — safe to delete in Supabase `users` table if desired.)*

### Nice-to-Have / Optional
5. **Update demo docs** (`docs/VIDEO_SCRIPT.md`, `docs/END_TO_END_WORKFLOW.md`, `docs/VIDEO_WALKTHROUGH_AND_DEPLOY.md`) so they mention:
   - `21` backend pytest tests + `12` frontend Vitest tests (instead of `16`).
   - Upgraded WS replay (`e592173`: DB replay outside `get_match_lock` + 256-ball ring-buffer catch-up).
   - PostgreSQL advisory lock (`pg_try_advisory_xact_lock`) and `commentary_status`/retry tracking.
6. **Optional: Admin user on Supabase** — run `backend/scripts/create_admin.py` only if you want to demo `POST /api/matches/{id}/simulate` as admin on the live link.
7. **Optional: Upstash Redis (`REDIS_URL` on Render)** — code is built and tested; only needed when scaling to **2+ backend instances**.
8. **Optional cleanup:** Rename `AGENTS (5).md` to `AGENTS.md` if desired (check links first).

---

## 5. Quick Setup on the Other Laptop

### 1. Clone or Pull the Repo
```powershell
git clone https://github.com/Shaik-SanaSamreen/KrikBuzz.git
cd KrikBuzz
# (or if already cloned:)
git pull origin main
```

### 2. Recreate Local Env Files (Not Tracked by Git)
**`backend/.env`** (copy from `backend/.env.example`):
```env
APP_NAME=Krikbuzz Live API
APP_ENV=development
DEBUG=true
HOST=0.0.0.0
PORT=8001
DATABASE_URL=postgresql+asyncpg://postgres.hbuodjhuhnhnctopprsi:<YOUR_SUPABASE_PASSWORD>@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?ssl=require
JWT_SECRET=<YOUR_RANDOM_32_PLUS_CHAR_SECRET>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
GEMINI_API_KEY=<YOUR_NEW_GEMINI_API_KEY>
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_COMMENTARY_MIN_INTERVAL_SECONDS=60
REDIS_URL=
FRONTEND_ORIGIN=http://127.0.0.1:5173
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

**`frontend/.env.local`**:
```env
VITE_API_BASE_URL=http://127.0.0.1:8001
```

### 3. Install & Verify Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pytest.exe -q
```
*(Expected: `21 passed`.)*

### 4. Install & Verify Frontend
```powershell
cd frontend
npm install
npm test
npm run lint
npm run build
```
*(Expected: `5 passed (12 tests)`, `0 errors` lint, build succeeded.)*

### 5. Render Production Env Vars Reference
| Key | Value |
|---|---|
| `DATABASE_URL` | Supabase Session pooler `postgresql+asyncpg://...` with `?ssl=require` |
| `JWT_SECRET` | Strong random 32+ char secret |
| `JWT_ALGORITHM` | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `DEBUG` | `false` |
| `GEMINI_API_KEY` | New rotated Gemini API key |
| `GEMINI_MODEL` | *(optional — defaults to `gemini-3.1-flash-lite`)* |
| `GEMINI_COMMENTARY_MIN_INTERVAL_SECONDS` | *(optional — defaults to `60`)* |
| `REDIS_URL` | *(blank unless scaling to 2+ instances)* |
| `FRONTEND_ORIGIN` | `https://krik-buzz-one.vercel.app` *(no trailing slash)* |
