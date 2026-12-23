import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.scoring import DeliveryOutcome, bucket_for_over_runs, score_prediction
from app.services.simulator import ensure_demo_match, generate_next_ball


def test_bucket_mapping_and_scoring_rules() -> None:
    assert bucket_for_over_runs(0) == "0-5"
    assert bucket_for_over_runs(5) == "0-5"
    assert bucket_for_over_runs(6) == "6-10"
    assert bucket_for_over_runs(10) == "6-10"
    assert bucket_for_over_runs(11) == "11+"

    assert score_prediction("0-5", "0-5") == 10
    assert score_prediction("0-5", "6-10") == 3
    assert score_prediction("0-5", "11+") == 0
    assert score_prediction("6-10", "11+") == 3
    assert score_prediction("11+", "0-5") == 0


@pytest.mark.asyncio
async def test_prediction_lifecycle_lock_duplicate_and_leaderboard(
    client: AsyncClient,
    db_session: AsyncSession,
    test_session_maker,
) -> None:
    await ensure_demo_match(db_session)

    fan1 = await client.post(
        "/api/auth/signup",
        json={"email": "p1@example.com", "password": "StrongPassword123", "name": "Alice"},
    )
    fan2 = await client.post(
        "/api/auth/signup",
        json={"email": "p2@example.com", "password": "StrongPassword123", "name": "Bob"},
    )
    t1 = fan1.json()["token"]
    t2 = fan2.json()["token"]

    # Both fans predict over 1 before any ball is bowled
    r1 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert r1.status_code == 201

    # Duplicate prediction by Alice for over 1 must fail (409)
    dup = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert dup.status_code == 409

    r2 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers={"Authorization": f"Bearer {t2}"},
    )
    assert r2.status_code == 201

    # Bowl 1st ball -> over 1 is now locked for new predictions
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(2, 0, 2, False, None, True, "Two runs"),
    )
    fan3 = await client.post(
        "/api/auth/signup",
        json={"email": "p3@example.com", "password": "StrongPassword123", "name": "Charlie"},
    )
    locked = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers={"Authorization": f"Bearer {fan3.json()['token']}"},
    )
    assert locked.status_code == 409

    # Complete over 1 with 5 more singles (total 2 + 5 = 7 runs -> bucket '6-10')
    for _ in range(5):
        await generate_next_ball(
            "demo",
            session_maker=test_session_maker,
            outcome=DeliveryOutcome(1, 0, 1, False, None, True, "Single"),
        )

    lb_resp = await client.get("/api/matches/demo/leaderboard")
    assert lb_resp.status_code == 200
    lb = lb_resp.json()
    assert len(lb) == 2
    assert lb[0]["name"] == "Alice"
    assert lb[0]["points"] == 10
    assert lb[0]["accuracy_percent"] == 100.0
    assert lb[1]["name"] == "Bob"
    assert lb[1]["points"] == 3
    assert lb[1]["accuracy_percent"] == 0.0
