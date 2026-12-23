import asyncio
import logging
import time
import uuid
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.match_event import MatchEvent
from app.services.scoring import calculate_run_rate, format_overs
from app.websocket.manager import manager

logger = logging.getLogger(__name__)
_last_commentary_call_at: float = 0.0


def _build_ball_prompt(ball: Ball) -> str:
    return (
        "Write ONE concise cricket commentary sentence (max 20 words) using ONLY these facts. "
        "Do not invent player names or facts not listed.\n"
        f"Over: {ball.over_number}.{ball.ball_number}, "
        f"Batsman runs: {ball.batsman_runs}, Extra runs: {ball.extra_runs}, "
        f"Total runs: {ball.total_runs}, Legal delivery: {ball.is_legal}, "
        f"Wicket: {ball.wicket}, Wicket type: {ball.wicket_type or 'none'}."
    )


async def _enrich_ball_commentary(
    ball_id: uuid.UUID,
    session_maker: async_sessionmaker[AsyncSession],
    *,
    max_attempts: int = 2,
) -> None:
    settings = get_settings()
    if not settings.gemini_api_key:
        async with session_maker() as db:
            result = await db.execute(select(Ball).where(Ball.id == ball_id))
            ball = result.scalar_one_or_none()
            if ball is not None and ball.commentary_status == "pending":
                ball.commentary_status = "skipped"
                ball.commentary_error = None
                await db.commit()
        return

    async with session_maker() as db:
        result = await db.execute(select(Ball).where(Ball.id == ball_id))
        ball = result.scalar_one_or_none()
        if ball is None or ball.commentary_status == "completed":
            return
        prompt = _build_ball_prompt(ball)
        match_id = ball.match_id
        seq = ball.seq

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key.strip()}"
    )

    text = ""
    last_error: str | None = None
    for attempt in range(max(1, max_attempts)):
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text:
                    last_error = None
                    break
                last_error = "Empty commentary returned by AI provider."
        except httpx.HTTPStatusError as exc:
            last_error = f"HTTP {exc.response.status_code}"
            logger.warning(
                "Gemini ball commentary attempt %d failed: %s",
                attempt + 1,
                last_error,
            )
            if attempt + 1 < max_attempts:
                await asyncio.sleep(0.5)
        except Exception as exc:
            # Never persist raw exception text (may contain request URL with API key).
            last_error = type(exc).__name__
            logger.warning(
                "Gemini ball commentary attempt %d failed: %s",
                attempt + 1,
                last_error,
            )
            if attempt + 1 < max_attempts:
                await asyncio.sleep(0.5)

    async with session_maker() as db:
        result = await db.execute(select(Ball).where(Ball.id == ball_id))
        ball = result.scalar_one_or_none()
        if ball is None or ball.commentary_status == "completed":
            return
        if text:
            ball.commentary = text
            ball.commentary_status = "completed"
            ball.commentary_error = None
            await db.commit()
            manager.broadcast_to_match(
                match_id,
                {
                    "type": "commentary_update",
                    "ball_id": str(ball_id),
                    "seq": seq,
                    "commentary": text,
                    "commentary_status": "completed",
                },
            )
        else:
            ball.commentary_status = "failed"
            ball.commentary_error = last_error or "Unknown commentary generation error."
            await db.commit()


def should_schedule_ball_commentary() -> bool:
    """
    Rate-gate background AI commentary so continuous demo simulation never
    exhausts free-tier Gemini RPM quota needed for Fan Chat moderation and
    Ask the Match.
    """
    global _last_commentary_call_at
    settings = get_settings()
    if not settings.gemini_api_key or not settings.gemini_api_key.strip():
        return False
    interval = max(0.0, settings.gemini_commentary_min_interval_seconds)
    now = time.monotonic()
    if interval > 0 and _last_commentary_call_at > 0 and (now - _last_commentary_call_at) < interval:
        return False
    return True


def schedule_ball_commentary(
    ball_id: uuid.UUID,
    session_maker: async_sessionmaker[AsyncSession],
) -> bool:
    """Schedule non-blocking AI commentary generation after ball commit/broadcast."""
    global _last_commentary_call_at
    if not should_schedule_ball_commentary():
        return False
    _last_commentary_call_at = time.monotonic()
    asyncio.create_task(_enrich_ball_commentary(ball_id, session_maker))
    return True


async def gather_match_facts(db: AsyncSession, match_id: str) -> dict[str, Any] | None:
    """Retrieve authoritative match statistics and recent deliveries from the database."""
    match_res = await db.execute(select(Match).where(Match.id == match_id))
    match = match_res.scalar_one_or_none()
    if match is None:
        return None

    inn_res = await db.execute(
        select(Innings)
        .where(Innings.match_id == match_id)
        .order_by(Innings.innings_number.asc())
    )
    innings_list = inn_res.scalars().all()
    current_innings = next(
        (inn for inn in innings_list if inn.innings_number == match.current_innings),
        innings_list[-1] if innings_list else None,
    )

    agg_res = await db.execute(
        select(
            func.count(Ball.id),
            func.coalesce(func.sum(Ball.total_runs), 0),
        ).where(Ball.match_id == match_id)
    )
    ball_count, total_match_runs = agg_res.one()

    recent_res = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id)
        .order_by(Ball.seq.desc())
        .limit(6)
    )
    recent_balls = list(reversed(recent_res.scalars().all()))

    return {
        "match_id": match.id,
        "team_a": match.team_a,
        "team_b": match.team_b,
        "status": match.status,
        "current_innings": match.current_innings,
        "innings": current_innings,
        "total_balls_recorded": int(ball_count),
        "total_match_runs": int(total_match_runs),
        "recent_balls": recent_balls,
    }


async def answer_match_question(db: AsyncSession, match_id: str, question: str) -> str:
    """
    Answer 'Ask the Match' strictly from stored database facts.
    Never invents statistics; refuses unsupported questions clearly.
    """
    facts = await gather_match_facts(db, match_id)
    if facts is None:
        return f"Insufficient match data: match '{match_id}' was not found."

    innings: Innings | None = facts["innings"]
    q_lower = question.lower()

    if innings is None or facts["total_balls_recorded"] == 0:
        return (
            f"Match {facts['team_a']} vs {facts['team_b']} is currently '{facts['status']}', "
            "and no deliveries have been recorded yet."
        )

    overs_str = format_overs(innings.legal_balls)
    run_rate = calculate_run_rate(innings.total_runs, innings.legal_balls)

    # Deterministic answers for core match stats
    if any(k in q_lower for k in ("score", "runs", "wickets", "status", "winning", "overs", "run rate")):
        return (
            f"{innings.batting_team} are {innings.total_runs}/{innings.wickets} in {overs_str} overs "
            f"against {innings.bowling_team} (Innings {innings.innings_number}, "
            f"current run rate {run_rate:.2f}, extras {innings.extras})."
        )

    if any(k in q_lower for k in ("last", "recent", "ball", "commentary", "over")):
        summary = "; ".join(
            f"{b.over_number}.{b.ball_number}: {b.total_runs} run(s)"
            + (" (WICKET)" if b.wicket else "")
            for b in facts["recent_balls"]
        )
        return f"Most recent deliveries for {innings.batting_team}: {summary}."

    settings = get_settings()
    if settings.gemini_api_key:
        fact_block = (
            f"Match: {facts['team_a']} vs {facts['team_b']} (status: {facts['status']})\n"
            f"Current innings {innings.innings_number}: {innings.batting_team} "
            f"{innings.total_runs}/{innings.wickets} in {overs_str} overs, "
            f"CRR {run_rate:.2f}, extras {innings.extras}\n"
            f"Recent balls: "
            + ", ".join(
                f"{b.over_number}.{b.ball_number} -> {b.total_runs}r" + (" W" if b.wicket else "")
                for b in facts["recent_balls"]
            )
        )
        prompt = (
            "You are a cricket match assistant. Answer ONLY using the facts below. "
            "If the facts cannot answer the question, reply: "
            "'Insufficient match data to answer that question.' Never invent stats or names.\n\n"
            f"FACTS:\n{fact_block}\n\nQUESTION: {question}"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception:
            return "AI assistant is temporarily unavailable. Please retry."

    return (
        "Insufficient match data to answer that question. "
        f"Available facts: {innings.batting_team} are {innings.total_runs}/{innings.wickets} "
        f"in {overs_str} overs (CRR {run_rate:.2f})."
    )


async def generate_innings_summary(
    match_id: str,
    innings_id: uuid.UUID,
    session_maker: async_sessionmaker[AsyncSession],
) -> list[str]:
    """
    Generate and persist a 3-highlight innings summary grounded in stored DB data,
    then broadcast it to match WebSocket subscribers.
    """
    async with session_maker() as db:
        inn_res = await db.execute(select(Innings).where(Innings.id == innings_id))
        innings = inn_res.scalar_one_or_none()
        if innings is None:
            return []

        balls_res = await db.execute(
            select(Ball).where(Ball.innings_id == innings_id).order_by(Ball.seq.asc())
        )
        balls = balls_res.scalars().all()

        fours = sum(1 for b in balls if b.batsman_runs == 4 and b.is_legal)
        sixes = sum(1 for b in balls if b.batsman_runs == 6 and b.is_legal)
        overs_str = format_overs(innings.legal_balls)
        run_rate = calculate_run_rate(innings.total_runs, innings.legal_balls)

        highlights = [
            f"{innings.batting_team} finished Innings {innings.innings_number} at "
            f"{innings.total_runs}/{innings.wickets} in {overs_str} overs (RR {run_rate:.2f}).",
            f"Boundary count: {fours} four(s) and {sixes} six(es), with {innings.extras} extra(s).",
            f"{innings.bowling_team} claimed {innings.wickets} wicket(s) across {len(balls)} deliveries.",
        ]

        settings = get_settings()
        if settings.gemini_api_key:
            prompt = (
                "Write exactly 3 concise cricket innings highlights (one per line, no numbering) "
                "using ONLY these facts:\n" + "\n".join(highlights)
            )
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    resp = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                    resp.raise_for_status()
                    raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    parsed = [line.lstrip("-• ").strip() for line in raw.splitlines() if line.strip()]
                    if len(parsed) >= 3:
                        highlights = parsed[:3]
            except Exception:
                pass

        event = MatchEvent(
            match_id=match_id,
            event_type="innings_summary",
            event_data={
                "innings_number": innings.innings_number,
                "highlights": highlights,
            },
        )
        db.add(event)
        await db.commit()

        manager.broadcast_to_match(
            match_id,
            {
                "type": "innings_summary",
                "innings_number": innings.innings_number,
                "highlights": highlights,
            },
        )
        return highlights


def schedule_innings_summary(
    match_id: str,
    innings_id: uuid.UUID,
    session_maker: async_sessionmaker[AsyncSession],
) -> None:
    """Schedule non-blocking innings summary generation after an innings completes."""
    asyncio.create_task(generate_innings_summary(match_id, innings_id, session_maker))

