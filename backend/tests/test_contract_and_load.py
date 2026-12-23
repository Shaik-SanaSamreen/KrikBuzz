import asyncio
import json
import socket
import statistics
import time

import pytest
import uvicorn
import websockets

import app.api.ws as ws_module
import main as main_module
from app.core.database import get_db
from app.services.scoring import DeliveryOutcome
from app.services.simulator import ensure_demo_match, generate_next_ball, simulator_controller
from main import app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.asyncio
async def test_50_client_websocket_fanout_and_reconnect_load(test_session_maker) -> None:
    async with test_session_maker() as db:
        await ensure_demo_match(db)

    async def _override_get_db():
        async with test_session_maker() as session:
            yield session

    orig_session_local = ws_module.AsyncSessionLocal
    orig_main_session = main_module.AsyncSessionLocal
    ws_module.AsyncSessionLocal = test_session_maker
    main_module.AsyncSessionLocal = test_session_maker
    app.dependency_overrides[get_db] = _override_get_db

    # Prevent lifespan from running background demo simulator against unconfigured PostgreSQL
    orig_start = simulator_controller.start

    async def _noop_start() -> bool:
        return False

    simulator_controller.start = _noop_start  # type: ignore[method-assign]

    port = _find_free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    try:
        # Wait for Uvicorn to bind
        for _ in range(50):
            if server.started:
                break
            await asyncio.sleep(0.05)
        assert server.started

        import httpx

        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as http:
            health = await http.get("/api/health")
            assert health.status_code == 200
            assert health.json() == {"status": "ok"}

            signup = await http.post(
                "/api/auth/signup",
                json={
                    "email": "loadfan@example.com",
                    "password": "StrongPassword123",
                    "name": "Load Fan",
                },
            )
            assert signup.status_code == 201
            token = signup.json()["token"]

        ws_url = f"ws://127.0.0.1:{port}/ws?matchId=demo&since=0"
        clients = await asyncio.gather(*[websockets.connect(ws_url) for _ in range(50)])

        try:
            # Wait until all 50 sockets finish initial replay and register in the live hub
            from app.websocket.manager import manager

            for _ in range(100):
                if len(manager._clients.get("demo", ())) == 50:
                    break
                await asyncio.sleep(0.02)
            assert len(manager._clients.get("demo", ())) == 50

            # Trigger ball seq=1 and measure delivery latency across all 50 clients
            t_start = time.perf_counter()
            await generate_next_ball(
                "demo",
                session_maker=test_session_maker,
                outcome=DeliveryOutcome(4, 0, 4, False, None, True, "Load test boundary!"),
            )

            async def _recv_with_latency(ws) -> tuple[int, float]:
                raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                dt = time.perf_counter() - t_start
                data = json.loads(raw)
                return data["seq"], dt

            results = await asyncio.gather(*[_recv_with_latency(ws) for ws in clients])
            seqs = [r[0] for r in results]
            latencies_ms = [r[1] * 1000.0 for r in results]

            assert all(s == 1 for s in seqs)
            assert max(latencies_ms) < 1000.0
            print(
                f"\n[50-Client WS Fanout] min={min(latencies_ms):.2f}ms, "
                f"mean={statistics.mean(latencies_ms):.2f}ms, max={max(latencies_ms):.2f}ms"
            )

            # Disconnect 10 clients, emit ball seq=2, reconnect those 10 with since=1
            for ws in clients[:10]:
                await ws.close()

            await generate_next_ball(
                "demo",
                session_maker=test_session_maker,
                outcome=DeliveryOutcome(6, 0, 6, False, None, True, "Load test six!"),
            )

            # Remaining 40 receive seq=2 live
            live_msgs = await asyncio.gather(
                *[asyncio.wait_for(ws.recv(), timeout=2.0) for ws in clients[10:]]
            )
            assert all(json.loads(m)["seq"] == 2 for m in live_msgs)

            # Reconnect 10 clients with since=1 -> must replay seq=2 cleanly
            reconnect_url = f"ws://127.0.0.1:{port}/ws?matchId=demo&since=1&token={token}"
            reconnected = await asyncio.gather(*[websockets.connect(reconnect_url) for _ in range(10)])
            try:
                replayed = await asyncio.gather(
                    *[asyncio.wait_for(ws.recv(), timeout=2.0) for ws in reconnected]
                )
                assert all(json.loads(m)["seq"] == 2 for m in replayed)
            finally:
                await asyncio.gather(*[ws.close() for ws in reconnected])
        finally:
            await asyncio.gather(*[ws.close() for ws in clients[10:]], return_exceptions=True)
    finally:
        server.should_exit = True
        await server_task
        simulator_controller.start = orig_start  # type: ignore[method-assign]
        ws_module.AsyncSessionLocal = orig_session_local
        main_module.AsyncSessionLocal = orig_main_session
        app.dependency_overrides.clear()
