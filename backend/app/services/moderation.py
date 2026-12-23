import asyncio
import logging
import re
from datetime import timedelta

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import utc_now
from app.models.chat_message import ChatMessage

logger = logging.getLogger(__name__)

RATE_LIMIT_MAX_MESSAGES = 5
RATE_LIMIT_WINDOW_SECONDS = 10

_ABUSIVE_PATTERNS = (
    r"\bfuck\w*\b",
    r"\bshit\w*\b",
    r"\bbitch\w*\b",
    r"\basshole\w*\b",
    r"\bslut\b",
    r"\bwhore\b",
    r"\bkill\s+yourself\b",
    r"\bkys\b",
)
_COMPILED_PATTERNS = [re.compile(pat, re.IGNORECASE) for pat in _ABUSIVE_PATTERNS]


async def enforce_chat_rate_limit(db: AsyncSession, user_id) -> None:
    """Enforce max 5 messages per user in any rolling 10-second window using persistent DB."""
    cutoff = utc_now() - timedelta(seconds=RATE_LIMIT_WINDOW_SECONDS)
    result = await db.execute(
        select(func.count(ChatMessage.id)).where(
            ChatMessage.user_id == user_id,
            ChatMessage.created_at >= cutoff,
        )
    )
    recent_count = int(result.scalar_one())
    if recent_count >= RATE_LIMIT_MAX_MESSAGES:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded: maximum 5 messages per 10 seconds.",
        )


async def moderate_chat_message(text: str) -> None:
    """
    Validate and moderate fan chat text.
    - Rejects abusive content with HTTP 422.
    - Uses Gemini moderation when GEMINI_API_KEY is configured; fails closed (HTTP 503) on timeout/error.
    """
    for pattern in _COMPILED_PATTERNS:
        if pattern.search(text):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Message rejected by moderation: abusive or offensive language is not allowed.",
            )

    settings = get_settings()
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key:
        return

    prompt = (
        "Classify the following sports fan chat message as SAFE or ABUSIVE. "
        "Reply with only one word: SAFE or ABUSIVE.\n\n"
        f"Message: {text}"
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={api_key}"
    )
    verdict: str | None = None
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    url,
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                resp.raise_for_status()
                data = resp.json()
                verdict = (
                    data["candidates"][0]["content"]["parts"][0]["text"]
                    .strip()
                    .upper()
                )
                break
        except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
            last_exc = exc
            status_code = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else None
            )
            logger.warning(
                "Gemini moderation attempt %d failed (status=%s, error=%s)",
                attempt + 1,
                status_code,
                type(exc).__name__,
            )
            if attempt == 0:
                await asyncio.sleep(0.5)

    if verdict is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Moderation service temporarily unavailable. Please retry.",
        ) from last_exc

    if "ABUSIVE" in verdict:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Message rejected by AI moderation.",
        )
