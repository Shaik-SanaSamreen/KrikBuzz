import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ball import Ball
from app.models.prediction import Prediction
from app.services.scoring import bucket_for_over_runs, score_prediction


async def score_completed_over(
    db: AsyncSession,
    *,
    match_id: str,
    innings_id: uuid.UUID,
    innings_number: int,
    over_number: int,
) -> int:
    """
    Idempotently score all unscored predictions (points IS NULL) for a completed over.
    Returns the number of predictions scored.
    """
    runs_res = await db.execute(
        select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
            Ball.innings_id == innings_id,
            Ball.over_number == over_number,
        )
    )
    over_runs = int(runs_res.scalar_one())
    actual_bucket = bucket_for_over_runs(over_runs)

    preds_res = await db.execute(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.innings_number == innings_number,
            Prediction.over_number == over_number,
            Prediction.points.is_(None),
        )
    )
    unscored = preds_res.scalars().all()
    if not unscored:
        return 0

    for pred in unscored:
        pred.points = score_prediction(pred.bucket, actual_bucket)

    await db.commit()
    return len(unscored)
