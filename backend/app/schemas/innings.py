from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InningsBase(BaseModel):
    match_id: str = Field(..., min_length=1, max_length=64)
    innings_number: int = Field(..., ge=1)
    batting_team: str = Field(..., min_length=1, max_length=100)
    bowling_team: str = Field(..., min_length=1, max_length=100)
    total_runs: int = Field(default=0, ge=0)
    wickets: int = Field(default=0, ge=0, le=10)
    legal_balls: int = Field(default=0, ge=0)
    extras: int = Field(default=0, ge=0)


class InningsCreate(InningsBase):
    pass


class InningsRead(InningsBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)
