from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MatchEventCreate(BaseModel):
    match_id: str = Field(..., min_length=1, max_length=64)
    event_type: str = Field(..., min_length=1, max_length=64)
    event_data: dict[str, Any] = Field(default_factory=dict)


class MatchEventRead(MatchEventCreate):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
