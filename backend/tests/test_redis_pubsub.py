import asyncio
import json

import pytest

from app.websocket.manager import MatchConnectionManager
from app.websocket.redis_pubsub import RedisPubSubBridge


class _FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_json(self, data: dict) -> None:
        self.sent.append(data)


@pytest.mark.asyncio
async def test_two_instance_redis_pubsub_routing_avoids_duplicates() -> None:
    manager_a = MatchConnectionManager()
    manager_b = MatchConnectionManager()

    bridge_a = RedisPubSubBridge(local_dispatch=manager_a.dispatch_local)
    bridge_b = RedisPubSubBridge(local_dispatch=manager_b.dispatch_local)

    ws_a = _FakeWebSocket()
    ws_b = _FakeWebSocket()
    sub_a = await manager_a.register_client(ws_a, "demo", last_replayed_seq=0)  # type: ignore[arg-type]
    sub_b = await manager_b.register_client(ws_b, "demo", last_replayed_seq=0)  # type: ignore[arg-type]

    # Simulate Redis Pub/Sub fan-out between two instances
    async def _simulated_publish(match_id: str, payload: dict) -> None:
        raw = json.dumps(
            {
                "origin_instance": bridge_a.instance_id,
                "match_id": match_id,
                "payload": payload,
            }
        )
        # Both instances receive the Redis message; only B should forward it
        assert bridge_a.handle_raw_message(raw) is False
        assert bridge_b.handle_raw_message(raw) is True

    manager_a.set_publish_hook(_simulated_publish)
    event = {"type": "ball", "seq": 1, "ball": {"seq": 1}}
    manager_a.broadcast_to_match("demo", event)

    await asyncio.sleep(0.05)

    assert len(ws_a.sent) == 1
    assert len(ws_b.sent) == 1
    assert ws_a.sent[0]["seq"] == 1
    assert ws_b.sent[0]["seq"] == 1

    await manager_a.unregister_client(sub_a)
    await manager_b.unregister_client(sub_b)
