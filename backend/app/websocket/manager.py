import asyncio
import contextlib
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from fastapi import WebSocket

RECENT_BALL_BUFFER_SIZE = 256


@dataclass(eq=False)
class ClientSubscription:
    """Per-connection isolated send queue and sequence watermark."""

    websocket: WebSocket
    match_id: str
    last_sent_seq: int = 0
    queue: asyncio.Queue[dict[str, Any]] = field(default_factory=lambda: asyncio.Queue(maxsize=256))
    sender_task: asyncio.Task[None] | None = None


class MatchConnectionManager:
    """
    WebSocket fan-out manager with per-match locking for atomic replay + live handoff
    and per-client queues so slow clients never block healthy subscribers.
    """

    def __init__(self) -> None:
        self._match_locks: dict[str, asyncio.Lock] = {}
        self._clients: dict[str, set[ClientSubscription]] = {}
        self._recent_balls: dict[str, deque[dict[str, Any]]] = {}
        self._publish_hook: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None

    def set_publish_hook(
        self,
        hook: Callable[[str, dict[str, Any]], Awaitable[None]] | None,
    ) -> None:
        self._publish_hook = hook

    def get_match_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._match_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._match_locks[match_id] = lock
        return lock

    async def register_client(
        self,
        websocket: WebSocket,
        match_id: str,
        last_replayed_seq: int,
    ) -> ClientSubscription:
        """Register an already-replayed client and start its isolated sender loop."""
        sub = ClientSubscription(
            websocket=websocket,
            match_id=match_id,
            last_sent_seq=last_replayed_seq,
        )
        self._clients.setdefault(match_id, set()).add(sub)
        sub.sender_task = asyncio.create_task(self._client_sender_loop(sub))
        return sub

    def try_register_client_with_catchup(
        self,
        websocket: WebSocket,
        match_id: str,
        last_replayed_seq: int,
    ) -> ClientSubscription | None:
        """
        Register a client without awaiting I/O inside the per-match lock.
        If newer committed balls entered the ring buffer during DB replay,
        enqueue them onto the client's isolated queue before attaching it to
        live fan-out. Returns None if the ring buffer evicted a gap so the
        caller can catch up from the DB outside the lock.
        """
        buf = self._recent_balls.get(match_id)
        missed: list[dict[str, Any]] = []
        if buf:
            earliest_seq = int(buf[0].get("seq", 0))
            if earliest_seq > last_replayed_seq + 1:
                return None
            missed = sorted(
                (p for p in buf if int(p.get("seq", 0)) > last_replayed_seq),
                key=lambda p: int(p.get("seq", 0)),
            )

        sub = ClientSubscription(
            websocket=websocket,
            match_id=match_id,
            last_sent_seq=last_replayed_seq,
        )
        for payload in missed:
            with contextlib.suppress(asyncio.QueueFull):
                sub.queue.put_nowait(payload)
        self._clients.setdefault(match_id, set()).add(sub)
        sub.sender_task = asyncio.create_task(self._client_sender_loop(sub))
        return sub

    async def unregister_client(self, sub: ClientSubscription) -> None:
        """Remove client subscription and cancel its sender task."""
        clients = self._clients.get(sub.match_id)
        if clients and sub in clients:
            clients.discard(sub)
            if not clients:
                self._clients.pop(sub.match_id, None)

        if sub.sender_task and not sub.sender_task.done():
            sub.sender_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sub.sender_task

    async def _client_sender_loop(self, sub: ClientSubscription) -> None:
        try:
            while True:
                payload = await sub.queue.get()
                if payload.get("type") == "ball":
                    seq = payload.get("seq", 0)
                    if seq <= sub.last_sent_seq:
                        continue
                    sub.last_sent_seq = seq
                await asyncio.wait_for(sub.websocket.send_json(payload), timeout=2.0)
        except (asyncio.CancelledError, Exception):
            pass

    def dispatch_local(self, match_id: str, payload: dict[str, Any]) -> None:
        """Record committed ball events in the ring buffer and enqueue to local subscribers."""
        if payload.get("type") == "ball":
            seq = payload.get("seq")
            if isinstance(seq, int):
                buf = self._recent_balls.setdefault(
                    match_id, deque(maxlen=RECENT_BALL_BUFFER_SIZE)
                )
                if not buf or seq > int(buf[-1].get("seq", 0)):
                    buf.append(payload)
        clients = list(self._clients.get(match_id, ()))
        for sub in clients:
            try:
                sub.queue.put_nowait(payload)
            except asyncio.QueueFull:
                if sub.sender_task and not sub.sender_task.done():
                    sub.sender_task.cancel()
                self._clients.get(match_id, set()).discard(sub)

    def broadcast_to_match(self, match_id: str, payload: dict[str, Any]) -> None:
        """
        Fan out to local subscribers immediately and publish to Redis Pub/Sub
        (if configured) for multi-instance delivery.
        """
        self.dispatch_local(match_id, payload)
        if self._publish_hook is not None:
            with contextlib.suppress(RuntimeError):
                asyncio.create_task(self._publish_hook(match_id, payload))

    async def close_all(self) -> None:
        """Gracefully close all active subscriptions on application shutdown."""
        all_subs = [sub for subs in self._clients.values() for sub in subs]
        for sub in all_subs:
            await self.unregister_client(sub)


manager = MatchConnectionManager()
