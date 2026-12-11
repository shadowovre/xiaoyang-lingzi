"""WebSocket 连接管理：按用户维护连接，用于定时提醒 / 漏服告警实时推送。"""
from __future__ import annotations

import asyncio
from collections import defaultdict

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._connections[user_id].add(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        self._connections[user_id].discard(ws)

    def online_count(self, user_id: int) -> int:
        return len(self._connections.get(user_id, ()))

    async def send_to_user(self, user_id: int, payload: dict) -> int:
        sent = 0
        for ws in list(self._connections.get(user_id, ())):
            try:
                await ws.send_json(payload)
                sent += 1
            except Exception:  # 连接已断开
                self.disconnect(user_id, ws)
        return sent

    async def broadcast(self, payload: dict) -> None:
        for uid in list(self._connections):
            await self.send_to_user(uid, payload)

    async def close_all(self) -> None:
        for conns in self._connections.values():
            for ws in list(conns):
                try:
                    await ws.close()
                except Exception:
                    pass
        self._connections.clear()


manager = ConnectionManager()


def fire_and_forget(coro) -> None:
    """在同步/异步上下文中安全地调度协程。"""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(coro)
    except RuntimeError:
        asyncio.run(coro)