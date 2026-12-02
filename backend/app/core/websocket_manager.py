"""Thread-safe WebSocket connection manager for real-time parking broadcasts."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ConnectedClient:
    websocket: WebSocket
    user_id: int
    role: str


class WebSocketManager:
    """Manages active WebSocket subscribers and broadcasts normalized real-time events."""

    def __init__(self) -> None:
        self._clients: Set[ConnectedClient] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: int, role: str) -> ConnectedClient:
        await websocket.accept()
        client = ConnectedClient(websocket=websocket, user_id=user_id, role=role)
        async with self._lock:
            self._clients.add(client)
        return client

    async def disconnect(self, client: ConnectedClient) -> None:
        async with self._lock:
            self._clients.discard(client)

    async def broadcast(
        self,
        event: str,
        payload: dict[str, Any],
        roles: Optional[Set[str]] = None,
        target_user_id: Optional[int] = None,
    ) -> None:
        """Broadcast an event envelope matching shared/schemas/websocket_events.json."""
        envelope = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        async with self._lock:
            clients = list(self._clients)

        stale: list[ConnectedClient] = []
        for client in clients:
            if roles is not None and client.role not in roles:
                if target_user_id is None or client.user_id != target_user_id:
                    continue
            elif target_user_id is not None and client.user_id != target_user_id and client.role == "user":
                continue

            try:
                await client.websocket.send_json(envelope)
            except Exception as exc:  # pragma: no cover - network drop cleanup
                logger.debug("WebSocket client send failed, disconnecting: %s", exc)
                stale.append(client)

        if stale:
            async with self._lock:
                for client in stale:
                    self._clients.discard(client)

    @property
    def active_connections(self) -> int:
        return len(self._clients)


ws_manager = WebSocketManager()
