import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ball import Ball
from app.services.ai_service import _enrich_ball_commentary
from app.services.scoring import DeliveryOutcome
from app.services.simulator import (
    _acquire_distributed_ball_lock,
    _match_advisory_lock_key,
    ensure_demo_match,
    generate_next_ball,
)


def test_advisory_lock_key_is_deterministic_positive_int32() -> None:
    k1 = _match_advisory_lock_key("demo")
    k2 = _match_advisory_lock_key("demo")
    k3 = _match_advisory_lock_key("match-2")
    assert k1 == k2
    assert k1 != k3
    assert 0 <= k1 <= 0x7FFFFFFF


@pytest.mark.asyncio
async def test_distributed_advisory_lock_respects_postgres_response() -> None:
    fake_db = MagicMock()
    fake_bind = MagicMock()
    fake_bind.dialect.name = "postgresql"
    fake_db.get_bind.return_value = fake_bind

    fake_result = MagicMock()
    fake_result.scalar_one.return_value = False
    fake_db.execute = AsyncMock(return_value=fake_result)

    acquired = await _acquire_distributed_ball_lock(fake_db, "demo", try_only=True)
    assert acquired is False
    fake_db.execute.assert_awaited_once()
    assert "pg_try_advisory_xact_lock" in str(fake_db.execute.call_args.args[0])

    fake_result.scalar_one.return_value = True
    acquired_ok = await _acquire_distributed_ball_lock(fake_db, "demo", try_only=True)
    assert acquired_ok is True


@pytest.mark.asyncio
async def test_commentary_status_skipped_when_no_gemini_key(
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    await ensure_demo_match(db_session)
    fake_settings = MagicMock(gemini_api_key=None, gemini_model="gemini-flash-lite-latest")
    with patch("app.services.ai_service.get_settings", return_value=fake_settings):
        with patch("app.services.simulator.get_settings", return_value=fake_settings):
            event = await generate_next_ball(
                "demo",
                session_maker=test_session_maker,
                outcome=DeliveryOutcome(1, 0, 1, False, None, True, "Single to mid-on."),
            )
            assert event is not None
            ball_id = uuid.UUID(event["ball"]["id"])
            assert event["ball"]["commentary_status"] == "skipped"

            await _enrich_ball_commentary(ball_id, test_session_maker)
            res = await db_session.execute(select(Ball).where(Ball.id == ball_id))
            ball = res.scalar_one()
            assert ball.commentary_status == "skipped"
            assert ball.commentary_error is None


@pytest.mark.asyncio
async def test_commentary_retries_then_completes_and_is_idempotent(
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    await ensure_demo_match(db_session)
    event = await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(4, 0, 4, False, None, True, "Default four."),
    )
    assert event is not None
    ball_id = uuid.UUID(event["ball"]["id"])

    fake_settings = MagicMock(gemini_api_key="fake-key", gemini_model="gemini-flash-lite-latest")

    ok_resp = MagicMock()
    ok_resp.raise_for_status = MagicMock()
    ok_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "Crisp cover drive for four!"}]}}]
    }

    mock_client = MagicMock()
    mock_client.post = AsyncMock(side_effect=[RuntimeError("transient"), ok_resp])
    mock_client_cm = MagicMock()
    mock_client_cm.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_cm.__aexit__ = AsyncMock(return_value=False)

    with (
        patch("app.services.ai_service.get_settings", return_value=fake_settings),
        patch("app.services.ai_service.httpx.AsyncClient", return_value=mock_client_cm),
        patch("app.services.ai_service.asyncio.sleep", new=AsyncMock()),
    ):
        await _enrich_ball_commentary(ball_id, test_session_maker, max_attempts=2)

    async with test_session_maker() as check_db:
        res = await check_db.execute(select(Ball).where(Ball.id == ball_id))
        ball = res.scalar_one()
        assert ball.commentary_status == "completed"
        assert ball.commentary == "Crisp cover drive for four!"
        assert ball.commentary_error is None

    # Idempotency: calling again must NOT overwrite or call Gemini again
    second_client = MagicMock()
    second_client.post = AsyncMock()
    with (
        patch("app.services.ai_service.get_settings", return_value=fake_settings),
        patch("app.services.ai_service.httpx.AsyncClient", return_value=second_client),
    ):
        await _enrich_ball_commentary(ball_id, test_session_maker, max_attempts=2)
    second_client.post.assert_not_called()


@pytest.mark.asyncio
async def test_commentary_marks_failed_with_error_after_retries(
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    await ensure_demo_match(db_session)
    event = await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(0, 0, 0, False, None, True, "Dot ball."),
    )
    assert event is not None
    ball_id = uuid.UUID(event["ball"]["id"])

    fake_settings = MagicMock(gemini_api_key="fake-key", gemini_model="gemini-flash-lite-latest")
    mock_client = MagicMock()
    mock_client.post = AsyncMock(side_effect=RuntimeError("provider down"))
    mock_client_cm = MagicMock()
    mock_client_cm.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_cm.__aexit__ = AsyncMock(return_value=False)

    with (
        patch("app.services.ai_service.get_settings", return_value=fake_settings),
        patch("app.services.ai_service.httpx.AsyncClient", return_value=mock_client_cm),
        patch("app.services.ai_service.asyncio.sleep", new=AsyncMock()),
    ):
        await _enrich_ball_commentary(ball_id, test_session_maker, max_attempts=2)

    async with test_session_maker() as check_db:
        res = await check_db.execute(select(Ball).where(Ball.id == ball_id))
        ball = res.scalar_one()
        assert ball.commentary_status == "failed"
        assert "provider down" in (ball.commentary_error or "")
        assert ball.commentary == "Dot ball."
