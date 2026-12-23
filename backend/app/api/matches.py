from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_admin
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.user import User
from app.services.scoring import calculate_run_rate, format_overs
from app.services.simulator import (
    generate_next_ball,
    serialize_ball,
    simulator_controller,
)

router = APIRouter()


class SimulateRequest(BaseModel):
    action: Literal["start", "stop", "step"] = "step"


@router.get("")
async def list_matches(db: AsyncSession = Depends(get_db)) -> list[dict]:
    """List all matches with their current innings scoreboard summary."""
    result = await db.execute(select(Match).order_by(Match.created_at.asc()))
    matches = result.scalars().all()

    items: list[dict] = []
    for match in matches:
        inn_res = await db.execute(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.innings_number == match.current_innings,
            )
        )
        innings = inn_res.scalar_one_or_none()
        items.append(
            {
                "id": match.id,
                "team_a": match.team_a,
                "team_b": match.team_b,
                "status": match.status,
                "current_innings": match.current_innings,
                "created_at": match.created_at.isoformat(),
                "updated_at": match.updated_at.isoformat(),
                "scoreboard": (
                    {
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
                    if innings is not None
                    else None
                ),
            }
        )
    return items


@router.get("/{match_id}/balls")
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict[str, list[dict]]:
    """Return every persisted ball for a match with seq > since in ascending order."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    balls_res = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    balls = balls_res.scalars().all()
    return {"balls": [serialize_ball(ball) for ball in balls]}


@router.post("/{match_id}/simulate")
async def simulate_match(
    match_id: str,
    payload: SimulateRequest | None = None,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Admin-only endpoint to control or step the match simulator."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    action = payload.action if payload else "step"
    if action == "start":
        started = await simulator_controller.start()
        return {"status": "running", "started": started, "match_id": match_id}
    if action == "stop":
        stopped = await simulator_controller.stop()
        return {"status": "stopped", "stopped": stopped, "match_id": match_id}

    event = await generate_next_ball(match_id)
    return {"status": "stepped", "event": event}
