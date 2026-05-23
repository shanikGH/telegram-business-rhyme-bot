from __future__ import annotations

import asyncio
from dataclasses import dataclass

from aiogram.types import BusinessConnection


@dataclass(slots=True)
class BusinessConnectionSnapshot:
    id: str
    user_id: int
    user_chat_id: int
    is_enabled: bool
    can_reply: bool | None


class BusinessConnectionRegistry:
    def __init__(self) -> None:
        self._connections: dict[str, BusinessConnectionSnapshot] = {}
        self._lock = asyncio.Lock()

    async def upsert(self, connection: BusinessConnection) -> None:
        snapshot = BusinessConnectionSnapshot(
            id=connection.id,
            user_id=connection.user.id,
            user_chat_id=connection.user_chat_id,
            is_enabled=connection.is_enabled,
            can_reply=getattr(connection, "can_reply", None),
        )
        async with self._lock:
            self._connections[connection.id] = snapshot

    async def get(self, connection_id: str) -> BusinessConnectionSnapshot | None:
        async with self._lock:
            return self._connections.get(connection_id)

    async def remove(self, connection_id: str) -> None:
        async with self._lock:
            self._connections.pop(connection_id, None)
