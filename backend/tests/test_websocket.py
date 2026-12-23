import time

import pytest
from starlette.testclient import TestClient

from app.core.database import get_db
from app.services.scoring import DeliveryOutcome
from app.services.simulator import ensure_demo_match, generate_next_ball
from main import app


@pytest.mark.asyncio
async def test_websocket_auth_replay_and_fanout(test_session_maker) -> None:
    async with test_session_maker() as db:
        await ensure_demo_match(db)

    # Pre-seed 2 balls before client connects
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(1, 0, 1, False, None, True, "Ball 1"),
    )
    await generate_next_ball(
        "demo",
        session_maker=test_session_maker,
        outcome=DeliveryOutcome(4, 0, 4, False, None, True, "Ball 2"),
    )

    async def _override_get_db():
        async with test_session_maker() as session:
            yield session

    # Patch AsyncSessionLocal used by ws.py for this test
    import app.api.ws as ws_module

    orig_session_local = ws_module.AsyncSessionLocal
    ws_module.AsyncSessionLocal = test_session_maker
    app.dependency_overrides[get_db] = _override_get_db

    try:
        with TestClient(app) as sync_client:
            signup = sync_client.post(
                "/api/auth/signup",
                json={"email": "wsfan@example.com", "password": "StrongPassword123", "name": "WS Fan"},
            )
            token = signup.json()["token"]

            # Invalid token WS rejected
            with pytest.raises(Exception):
                with sync_client.websocket_connect("/ws?matchId=demo&since=0&token=invalid-jwt"):
                    pass

            # Connect with since=1 (public or authenticated) -> replays seq=2, then ping/pong works
            with sync_client.websocket_connect(f"/ws?matchId=demo&since=1&token={token}") as ws:
                replayed = ws.receive_json()
                assert replayed["type"] == "ball"
                assert replayed["seq"] == 2

                ws.send_text("ping")
                pong = ws.receive_json()
                assert pong == {"type": "pong"}

                # Measure fan-out latency for live ball seq=3
                t0 = time.perf_counter()
                await generate_next_ball(
                    "demo",
                    session_maker=test_session_maker,
                    outcome=DeliveryOutcome(6, 0, 6, False, None, True, "Ball 3"),
                )
                live_msg = ws.receive_json()
                elapsed = time.perf_counter() - t0
                assert live_msg["type"] == "ball"
                assert live_msg["seq"] == 3
                assert elapsed < 1.0
    finally:
        ws_module.AsyncSessionLocal = orig_session_local
        app.dependency_overrides.clear()
