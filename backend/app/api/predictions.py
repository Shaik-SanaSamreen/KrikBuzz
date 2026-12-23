from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_fan
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import PredictionBucket, PredictionRead

router = APIRouter()


class SubmitPredictionRequest(BaseModel):
    innings: int = Field(..., ge=1)
    over: int = Field(..., ge=1)
    bucket: PredictionBucket


@router.post("/{match_id}/predictions", response_model=PredictionRead, status_code=status.HTTP_201_CREATED)
async def submit_prediction(
    match_id: str,
    payload: SubmitPredictionRequest,
    current_user: User = Depends(require_fan),
    db: AsyncSession = Depends(get_db),
) -> PredictionRead:
    """
    Submit an over prediction (0-5, 6-10, 11+) before the target over begins.
    Server-enforced lock and one-prediction-per-over uniqueness.
    """
    match_res = await db.execute(select(Match).where(Match.id == match_id))
    match = match_res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    if payload.innings < match.current_innings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Predictions are locked for completed innings.",
        )

    inn_res = await db.execute(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.innings_number == payload.innings,
        )
    )
    innings = inn_res.scalar_one_or_none()
    if innings is not None:
        current_over = (innings.legal_balls // 6) + 1
        # Check if target over has already started (either past over or any ball bowled in target over)
        ball_started_res = await db.execute(
            select(Ball.id)
            .where(Ball.innings_id == innings.id, Ball.over_number == payload.over)
            .limit(1)
        )
        over_already_started = payload.over < current_over or ball_started_res.scalar_one_or_none() is not None
        if over_already_started:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Predictions for over {payload.over} are locked because the over has already started.",
            )

    existing_res = await db.execute(
        select(Prediction.id).where(
            Prediction.user_id == current_user.id,
            Prediction.match_id == match_id,
            Prediction.innings_number == payload.innings,
            Prediction.over_number == payload.over,
        )
    )
    if existing_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this over.",
        )

    prediction = Prediction(
        user_id=current_user.id,
        match_id=match_id,
        innings_number=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
        points=None,
    )
    db.add(prediction)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this over.",
        ) from exc

    await db.refresh(prediction)
    return PredictionRead.model_validate(prediction)


@router.get("/{match_id}/leaderboard")
async def get_match_leaderboard(
    match_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Return fan leaderboard for a match derived strictly from persisted prediction scores."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    total_pts_expr = func.coalesce(func.sum(Prediction.points), 0).label("total_points")
    scored_expr = func.count(Prediction.points).label("scored_predictions")
    exact_expr = func.coalesce(
        func.sum(case((Prediction.points == 10, 1), else_=0)),
        0,
    ).label("correct_predictions")

    stmt = (
        select(
            User.id.label("user_id"),
            User.name.label("name"),
            total_pts_expr,
            scored_expr,
            exact_expr,
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match_id, Prediction.points.is_not(None))
        .group_by(User.id, User.name)
        .order_by(
            total_pts_expr.desc(),
            exact_expr.desc(),
            scored_expr.asc(),
            User.name.asc(),
        )
    )
    rows = (await db.execute(stmt)).all()

    leaderboard: list[dict] = []
    for idx, row in enumerate(rows, start=1):
        scored = int(row.scored_predictions)
        correct = int(row.correct_predictions)
        accuracy = round((correct / scored) * 100, 1) if scored > 0 else 0.0
        leaderboard.append(
            {
                "rank": idx,
                "user_id": str(row.user_id),
                "name": row.name,
                "points": int(row.total_points),
                "scored_predictions": scored,
                "correct_predictions": correct,
                "accuracy_percent": accuracy,
            }
        )
    return leaderboard
