from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MatchStatus = Literal["upcoming", "live", "innings_break", "completed", "delayed"]


class MatchBase(BaseModel):
    team_a: str = Field(..., min_length=1, max_length=100)
    team_b: str = Field(..., min_length=1, max_length=100)
    status: MatchStatus = "upcoming"
    current_innings: int = Field(default=1, ge=1)


class MatchCreate(MatchBase):
    id: str = Field(..., min_length=1, max_length=64)


class MatchRead(MatchBase):
    id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
