from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BallBase(BaseModel):
    match_id: str = Field(..., min_length=1, max_length=64)
    innings_id: UUID
    seq: int = Field(..., ge=1)
    over_number: int = Field(..., ge=1)
    ball_number: int = Field(..., ge=1)
    batsman_runs: int = Field(default=0, ge=0)
    extra_runs: int = Field(default=0, ge=0)
    total_runs: int = Field(default=0, ge=0)
    wicket: bool = False
    wicket_type: str | None = Field(default=None, max_length=50)
    is_legal: bool = True
    commentary: str = Field(..., min_length=1)
    commentary_status: str = Field(default="pending", max_length=20)
    commentary_error: str | None = None


class BallCreate(BallBase):
    pass


class BallRead(BallBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
