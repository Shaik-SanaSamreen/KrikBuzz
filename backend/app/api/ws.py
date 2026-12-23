from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.deps import authenticate_token
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.services.simulator import serialize_ball, serialize_scoreboard
from app.websocket.manager import manager

router = APIRouter()


def _extract_ws_token(websocket: WebSocket, token_query: str | None) -> str | None:
    if token_query:
        return token_query
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str | None = Query(default=None),
    since: int = Query(default=0),
    token: str | None = Query(default=None),
) -> None:
    """
    Authenticated real-time WebSocket stream with atomic replay + live handoff.
    Contract: /ws?matchId=<id>&since=<seq>
    """
    if not matchId or since < 0:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid matchId or since.")
        return

    raw_token = _extract_ws_token(websocket, token)

    async with AsyncSessionLocal() as db:
        if raw_token:
            try:
                await authenticate_token(raw_token, db)
            except HTTPException:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token.")
                return

        match_res = await db.execute(select(Match).where(Match.id == matchId))
        match = match_res.scalar_one_or_none()
        if match is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Match not found.")
            return

    await websocket.accept()

    sub = None
    try:
        # Hold per-match lock across DB replay query + client registration so no ball
        # committed concurrently can be missed or delivered out of order.
        async with manager.get_match_lock(matchId):
            async with AsyncSessionLocal() as db:
                match_res = await db.execute(select(Match).where(Match.id == matchId))
                match = match_res.scalar_one()
                inn_res = await db.execute(
                    select(Innings).where(
                        Innings.match_id == matchId,
                        Innings.innings_number == match.current_innings,
                    )
                )
                innings = inn_res.scalar_one_or_none()
                scoreboard = serialize_scoreboard(match, innings) if innings else None

                balls_res = await db.execute(
                    select(Ball)
                    .where(Ball.match_id == matchId, Ball.seq > since)
                    .order_by(Ball.seq.asc())
                )
                missed_balls = balls_res.scalars().all()

            last_replayed_seq = since
            for ball in missed_balls:
                await websocket.send_json(
                    {
                        "type": "ball",
                        "seq": ball.seq,
                        "ball": serialize_ball(ball),
                        "scoreboard": scoreboard,
                    }
                )
                last_replayed_seq = ball.seq

            sub = await manager.register_client(websocket, matchId, last_replayed_seq)

        # Keep connection open and respond to client heartbeats
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        if sub is not None:
            await manager.unregister_client(sub)
