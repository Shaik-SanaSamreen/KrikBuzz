import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.scoring import DeliveryOutcome
from app.services.simulator import ensure_demo_match, generate_next_ball


@pytest.mark.asyncio
async def test_chat_moderation_422_and_rate_limit_429(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await ensure_demo_match(db_session)

    signup = await client.post(
        "/api/auth/signup",
        json={"email": "chatter@example.com", "password": "StrongPassword123", "name": "Chatter"},
    )
    token = signup.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Abusive content -> 422 and not persisted
    bad = await client.post(
        "/api/matches/demo/chat",
        json={"text": "You are an asshole"},
        headers=headers,
    )
    assert bad.status_code == 422

    # 5 valid messages succeed, 6th within 10s -> 429
    for i in range(5):
        ok = await client.post(
            "/api/matches/demo/chat",
            json={"text": f"Great shot #{i + 1}!"},
            headers=headers,
        )
        assert ok.status_code == 201

    limited = await client.post(
        "/api/matches/demo/chat",
        json={"text": "Sixth message"},
        headers=headers,
    )
    assert limited.status_code == 429

    # Only the 5 approved messages are persisted
    history = await client.get("/api/matches/demo/chat")
    assert history.status_code == 200
    assert len(history.json()) == 5


@pytest.mark.asyncio
async def test_ask_the_match_grounded_and_refusal(
    client: AsyncClient,
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    await ensure_demo_match(db_session)
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(4, 0, 4, False, None, True, "Boundary!"),
    )

    # Known score fact
    score_q = await client.post(
        "/api/matches/demo/ask",
        json={"question": "What is the current score and run rate?"},
    )
    assert score_q.status_code == 200
    assert "4/0" in score_q.json()["answer"]

    # Unsupported external question must refuse rather than invent
    unknown_q = await client.post(
        "/api/matches/demo/ask",
        json={"question": "What is the stadium weather temperature in Celsius?"},
    )
    assert unknown_q.status_code == 200
    assert "Insufficient match data" in unknown_q.json()["answer"]


@pytest.mark.asyncio
async def test_innings_summary_generates_three_grounded_highlights(
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    from sqlalchemy import select

    from app.models.innings import Innings
    from app.models.match_event import MatchEvent
    from app.services.ai_service import generate_innings_summary

    await ensure_demo_match(db_session)
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(4, 0, 4, False, None, True, "Boundary!"),
    )
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(6, 0, 6, False, None, True, "Maximum!"),
    )
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(0, 0, 0, True, "caught", True, "Wicket!"),
    )

    inn_res = await db_session.execute(
        select(Innings).where(Innings.match_id == "demo", Innings.innings_number == 1)
    )
    innings = inn_res.scalar_one()

    highlights = await generate_innings_summary("demo", innings.id, test_session_maker)
    assert len(highlights) == 3
    assert "10/1" in highlights[0]
    assert "1 four(s) and 1 six(es)" in highlights[1]
    assert "1 wicket(s)" in highlights[2]

    evt_res = await db_session.execute(
        select(MatchEvent).where(
            MatchEvent.match_id == "demo",
            MatchEvent.event_type == "innings_summary",
        )
    )
    event = evt_res.scalar_one_or_none()
    assert event is not None
    assert event.event_data["innings_number"] == 1
    assert len(event.event_data["highlights"]) == 3
