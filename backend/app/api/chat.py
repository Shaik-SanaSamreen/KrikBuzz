from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_fan
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.services.moderation import enforce_chat_rate_limit, moderate_chat_message
from app.websocket.manager import manager

router = APIRouter()


class ChatPostRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Chat message cannot be empty.")
        return stripped


@router.get("/{match_id}/chat")
async def get_chat_messages(
    match_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Return approved chat messages for a match ordered chronologically."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    stmt = (
        select(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .where(
            ChatMessage.match_id == match_id,
            ChatMessage.moderation_status == "approved",
        )
        .order_by(ChatMessage.created_at.asc())
        .limit(100)
    )
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(msg.id),
            "match_id": msg.match_id,
            "user_id": str(msg.user_id),
            "username": username,
            "text": msg.text,
            "moderation_status": msg.moderation_status,
            "created_at": msg.created_at.isoformat(),
        }
        for msg, username in rows
    ]


@router.post("/{match_id}/chat", status_code=status.HTTP_201_CREATED)
async def post_chat_message(
    match_id: str,
    payload: ChatPostRequest,
    current_user: User = Depends(require_fan),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Send a moderated, rate-limited chat message to a match room."""
    match_res = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    await enforce_chat_rate_limit(db, current_user.id)
    await moderate_chat_message(payload.text)

    message = ChatMessage(
        match_id=match_id,
        user_id=current_user.id,
        text=payload.text,
        moderation_status="approved",
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)

    serialized = {
        "id": str(message.id),
        "match_id": message.match_id,
        "user_id": str(message.user_id),
        "username": current_user.name,
        "text": message.text,
        "moderation_status": message.moderation_status,
        "created_at": message.created_at.isoformat(),
    }
    manager.broadcast_to_match(match_id, {"type": "chat", "message": serialized})
    return serialized
