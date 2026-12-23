import asyncio
import contextlib
import json
import uuid
from typing import Any, Callable

import redis.asyncio as aioredis

from app.core.config import get_settings

CHANNEL_PREFIX = "krikbuzz:match:"


class RedisPubSubBridge:
    """
    Optional Redis Pub/Sub bridge for multi-instance WebSocket fan-out.
    - PostgreSQL remains the durable source of truth (reconnect replay queries DB by seq).
    - Uses origin_instance ID so the publishing instance does not duplicate local delivery.
    - Degrades gracefully to local-only fan-out if REDIS_URL is unset or Redis is unreachable.
    """

    def __init__(
        self,
        local_dispatch: Callable[[str, dict[str, Any]], None],
        redis_url: str | None = None,
    ) -> None:
        self.instance_id = uuid.uuid4().hex
        self._local_dispatch = local_dispatch
        self._redis_url = redis_url
        self._client: aioredis.Redis | None = None
        self._listener_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    def _effective_url(self) -> str | None:
        return self._redis_url or get_settings().redis_url

    async def start(self) -> bool:
        url = self._effective_url()
        if not url:
            return False
        self._stop_event.clear()
        self._client = aioredis.from_url(url, decode_responses=True)
        self._listener_task = asyncio.create_task(self._listen_loop())
        return True

    async def stop(self) -> None:
        self._stop_event.set()
        if self._listener_task and not self._listener_task.done():
            self._listener_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._listener_task
            self._listener_task = None
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def publish_event(self, match_id: str, payload: dict[str, Any]) -> None:
        """Publish a committed match event to Redis if configured; ignore transient Redis errors."""
        if self._client is None:
            return
        envelope = {
            "origin_instance": self.instance_id,
            "match_id": match_id,
            "payload": payload,
        }
        try:
            await self._client.publish(f"{CHANNEL_PREFIX}{match_id}", json.dumps(envelope))
        except Exception:
            # Local clients already received the event; remote instances fall back to DB replay on reconnect.
            pass

    def handle_raw_message(self, raw_data: str) -> bool:
        """
        Parse an incoming Redis Pub/Sub message and forward to local subscribers
        unless it originated from this same instance. Returns True if forwarded.
        """
        try:
            envelope = json.loads(raw_data)
            if envelope.get("origin_instance") == self.instance_id:
                return False
            match_id = envelope.get("match_id")
            payload = envelope.get("payload")
            if isinstance(match_id, str) and isinstance(payload, dict):
                self._local_dispatch(match_id, payload)
                return True
        except Exception:
            return False
        return False

    async def _listen_loop(self) -> None:
        backoff = 1.0
        while not self._stop_event.is_set() and self._client is not None:
            pubsub = self._client.pubsub()
            try:
                await pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
                backoff = 1.0
                while not self._stop_event.is_set():
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if message and isinstance(message.get("data"), str):
                        self.handle_raw_message(message["data"])
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 15.0)
            finally:
                with contextlib.suppress(Exception):
                    await pubsub.punsubscribe(f"{CHANNEL_PREFIX}*")
                    await pubsub.aclose()
