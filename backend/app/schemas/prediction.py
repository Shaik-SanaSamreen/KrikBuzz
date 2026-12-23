from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PredictionBucket = Literal["0-5", "6-10", "11+"]


class PredictionCreate(BaseModel):
    match_id: str = Field(..., min_length=1, max_length=64)
    innings_number: int = Field(..., ge=1)
    over_number: int = Field(..., ge=1)
    bucket: PredictionBucket


class PredictionRead(BaseModel):
    id: UUID
    user_id: UUID
    match_id: str
    innings_number: int
    over_number: int
    bucket: PredictionBucket
    points: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeaderboardEntrySchema(BaseModel):
    rank: int = Field(..., ge=1)
    user_id: UUID
    name: str
    total_points: int = Field(..., ge=0)
    scored_predictions: int = Field(..., ge=0)
    correct_predictions: int = Field(..., ge=0)
    accuracy_percent: float = Field(..., ge=0.0, le=100.0)
