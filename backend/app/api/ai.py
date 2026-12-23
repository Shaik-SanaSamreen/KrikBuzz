from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.match import Match
from app.services.ai_service import answer_match_question

router = APIRouter()


class AskMatchRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Question cannot be empty.")
        return stripped


class AskMatchResponse(BaseModel):
    answer: str


@router.post("/{match_id}/ask", response_model=AskMatchResponse)
async def ask_the_match(
    match_id: str,
    payload: AskMatchRequest,
    db: AsyncSession = Depends(get_db),
) -> AskMatchResponse:
    """Answer a question grounded strictly in stored match data."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    answer = await answer_match_question(db, match_id, payload.question)
    return AskMatchResponse(answer=answer)
