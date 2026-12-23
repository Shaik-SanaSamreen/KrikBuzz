import asyncio
import contextlib
import random
import time
import zlib
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.services.scoring import (
    DeliveryOutcome,
    apply_delivery,
    calculate_run_rate,
    format_overs,
)
from app.websocket.manager import manager

DEMO_MATCH_ID = "demo"

# Weighted realistic T20 delivery outcomes for the simulated demo match
_DELIVERY_TEMPLATES: list[tuple[int, DeliveryOutcome]] = [
    (28, DeliveryOutcome(0, 0, 0, False, None, True, "Good length outside off, defended solidly to cover.")),
    (30, DeliveryOutcome(1, 0, 1, False, None, True, "Tucked into the gap at mid-wicket for a brisk single.")),
    (12, DeliveryOutcome(2, 0, 2, False, None, True, "Driven through extra cover, they come back for two.")),
    (12, DeliveryOutcome(4, 0, 4, False, None, True, "Cracking shot! Pierces the infield and races to the boundary for FOUR.")),
    (6, DeliveryOutcome(6, 0, 6, False, None, True, "Launched high over long-on! Massive SIX into the stands.")),
    (5, DeliveryOutcome(0, 1, 1, False, None, False, "Wide down the leg side, extra run added to the total.")),
    (2, DeliveryOutcome(1, 1, 2, False, None, False, "No-ball for overstepping! Batter takes a single as well.")),
    (5, DeliveryOutcome(0, 0, 0, True, "caught", True, "OUT! Edged and safely pouched behind the stumps!")),
]

_WEIGHTS = [w for w, _ in _DELIVERY_TEMPLATES]
_OUTCOMES = [o for _, o in _DELIVERY_TEMPLATES]


def pick_simulated_outcome(rng: random.Random | None = None) -> DeliveryOutcome:
    chooser = rng or random
    return chooser.choices(_OUTCOMES, weights=_WEIGHTS, k=1)[0]


async def ensure_demo_match(db: AsyncSession) -> Match:
    """Idempotently create the always-live 'demo' match if it does not exist."""
    result = await db.execute(select(Match).where(Match.id == DEMO_MATCH_ID))
    match = result.scalar_one_or_none()
    if match is None:
        match = Match(
            id=DEMO_MATCH_ID,
            team_a="India XI",
            team_b="Australia XI",
            status="live",
            current_innings=1,
        )
        db.add(match)
        await db.flush()

        innings_one = Innings(
            match_id=DEMO_MATCH_ID,
            innings_number=1,
            batting_team=match.team_a,
            bowling_team=match.team_b,
        )
        db.add(innings_one)
        await db.commit()
        await db.refresh(match)
    return match


def serialize_ball(ball: Ball) -> dict[str, Any]:
    return {
        "id": str(ball.id),
        "match_id": ball.match_id,
        "innings_id": str(ball.innings_id),
        "seq": ball.seq,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "batsman_runs": ball.batsman_runs,
        "extra_runs": ball.extra_runs,
        "total_runs": ball.total_runs,
        "wicket": ball.wicket,
        "wicket_type": ball.wicket_type,
        "is_legal": ball.is_legal,
        "commentary": ball.commentary,
        "commentary_status": ball.commentary_status,
        "commentary_error": ball.commentary_error,
        "created_at": ball.created_at.isoformat(),
    }


def serialize_scoreboard(match: Match, innings: Innings) -> dict[str, Any]:
    return {
        "match_id": match.id,
        "team_a": match.team_a,
        "team_b": match.team_b,
        "status": match.status,
        "current_innings": match.current_innings,
        "innings_number": innings.innings_number,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
        "total_runs": innings.total_runs,
        "wickets": innings.wickets,
        "legal_balls": innings.legal_balls,
        "overs": format_overs(innings.legal_balls),
        "extras": innings.extras,
        "run_rate": calculate_run_rate(innings.total_runs, innings.legal_balls),
    }


def _match_advisory_lock_key(match_id: str) -> int:
    """Return a deterministic positive 32-bit key for PostgreSQL advisory locking."""
    return zlib.crc32(f"krikbuzz:sim:{match_id}".encode("utf-8")) & 0x7FFFFFFF


async def _acquire_distributed_ball_lock(db: AsyncSession, match_id: str, *, try_only: bool) -> bool:
    """
    Acquire a transaction-scoped PostgreSQL advisory lock so at most one backend
    instance generates a delivery for a match at a time across replicas.
    Automatically released on COMMIT/ROLLBACK/disconnect; no-op on SQLite tests.
    """
    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return True
    lock_key = _match_advisory_lock_key(match_id)
    if try_only:
        res = await db.execute(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": lock_key})
        return bool(res.scalar_one())
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
    return True


async def generate_next_ball(
    match_id: str,
    session_maker: async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    outcome: DeliveryOutcome | None = None,
    *,
    max_overs: int = 20,
    try_leader_lock: bool = False,
) -> dict[str, Any] | None:
    """
    Transactionally persist the next delivery for a match and broadcast it
    only after the database commit succeeds. When try_leader_lock=True, returns
    None immediately if another replica holds the PostgreSQL advisory lock.
    """
    chosen = outcome or pick_simulated_outcome()
    lock = manager.get_match_lock(match_id)

    async with lock:
        async with session_maker() as db:
            if not await _acquire_distributed_ball_lock(db, match_id, try_only=try_leader_lock):
                return None

            match_res = await db.execute(select(Match).where(Match.id == match_id))
            match = match_res.scalar_one_or_none()
            if match is None:
                raise ValueError(f"Match '{match_id}' does not exist.")

            if match.status != "live":
                match.status = "live"

            inn_res = await db.execute(
                select(Innings).where(
                    Innings.match_id == match_id,
                    Innings.innings_number == match.current_innings,
                )
            )
            innings = inn_res.scalar_one_or_none()
            if innings is None:
                is_odd = match.current_innings % 2 == 1
                innings = Innings(
                    match_id=match_id,
                    innings_number=match.current_innings,
                    batting_team=match.team_a if is_odd else match.team_b,
                    bowling_team=match.team_b if is_odd else match.team_a,
                )
                db.add(innings)
                await db.flush()

            max_seq_res = await db.execute(
                select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
            )
            next_seq = int(max_seq_res.scalar_one()) + 1

            over_number, ball_number, innings_completed = apply_delivery(
                innings, chosen, max_overs=max_overs
            )

            want_ai_commentary = False
            with contextlib.suppress(ImportError):
                from app.services.ai_service import should_schedule_ball_commentary

                want_ai_commentary = should_schedule_ball_commentary()

            ball = Ball(
                match_id=match_id,
                innings_id=innings.id,
                seq=next_seq,
                over_number=over_number,
                ball_number=ball_number,
                batsman_runs=chosen.batsman_runs,
                extra_runs=chosen.extra_runs,
                total_runs=chosen.total_runs,
                wicket=chosen.wicket,
                wicket_type=chosen.wicket_type,
                is_legal=chosen.is_legal,
                commentary=chosen.commentary,
                commentary_status="pending" if want_ai_commentary else "skipped",
            )
            db.add(ball)

            completed_over_number: int | None = None
            completed_innings_number = innings.innings_number
            if chosen.is_legal and innings.legal_balls % 6 == 0:
                completed_over_number = over_number

            if innings_completed:
                # Continuous loop for demo match without deleting historical balls/innings
                next_innings_num = match.current_innings + 1
                match.current_innings = next_innings_num
                is_odd = next_innings_num % 2 == 1
                next_innings = Innings(
                    match_id=match_id,
                    innings_number=next_innings_num,
                    batting_team=match.team_a if is_odd else match.team_b,
                    bowling_team=match.team_b if is_odd else match.team_a,
                )
                db.add(next_innings)

            await db.commit()
            await db.refresh(ball)
            await db.refresh(innings)
            await db.refresh(match)

            # Score predictions idempotently if an over just finished (Phase 6 service)
            if completed_over_number is not None:
                with contextlib.suppress(ImportError):
                    from app.services.predictions import score_completed_over

                    await score_completed_over(
                        db,
                        match_id=match_id,
                        innings_id=innings.id,
                        innings_number=completed_innings_number,
                        over_number=completed_over_number,
                    )

            ball_payload = serialize_ball(ball)
            scoreboard_payload = serialize_scoreboard(match, innings)
            ws_message = {
                "type": "ball",
                "seq": ball.seq,
                "ball": ball_payload,
                "scoreboard": scoreboard_payload,
            }

        manager.broadcast_to_match(match_id, ws_message)

        # Fire-and-forget non-blocking AI commentary enrichment (Phase 8 service)
        with contextlib.suppress(ImportError):
            from app.services.ai_service import (
                schedule_ball_commentary,
                schedule_innings_summary,
            )

            if want_ai_commentary:
                schedule_ball_commentary(ball.id, session_maker)
            if innings_completed:
                schedule_innings_summary(match_id, innings.id, session_maker)

        return ws_message


class DemoSimulatorController:
    """Single-leader background loop controller for the always-live 'demo' match."""

    def __init__(self, interval_seconds: float = 2.5) -> None:
        self.interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._start_lock = asyncio.Lock()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> bool:
        async with self._start_lock:
            if self.is_running:
                return False
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run_loop())
            return True

    async def stop(self) -> bool:
        async with self._start_lock:
            if not self.is_running:
                return False
            self._stop_event.set()
            if self._task is not None:
                self._task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self._task
                self._task = None
            return True

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            started = time.monotonic()
            try:
                await generate_next_ball(DEMO_MATCH_ID, try_leader_lock=True)
            except asyncio.CancelledError:
                raise
            except Exception:
                # Keep simulator alive across transient DB errors
                pass
            remaining = max(0.1, self.interval_seconds - (time.monotonic() - started))
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=remaining)
            except asyncio.TimeoutError:
                continue


simulator_controller = DemoSimulatorController(interval_seconds=2.5)
