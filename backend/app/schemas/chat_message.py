from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ModerationStatus = Literal["pending", "approved", "flagged", "removed"]


class ChatMessageCreate(BaseModel):
    match_id: str = Field(..., min_length=1, max_length=64)
    text: str = Field(..., min_length=1, max_length=1000)


class ChatMessageRead(BaseModel):
    id: UUID
    match_id: str
    user_id: UUID
    text: str
    moderation_status: ModerationStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
