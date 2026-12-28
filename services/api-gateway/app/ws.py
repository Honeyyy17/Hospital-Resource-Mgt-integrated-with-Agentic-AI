"""WebSocket connection manager for live operational updates (/ws/live)."""

from typing import Any

from fastapi import WebSocket


class LiveHub:
    def __init__(self) -> None:
        self.connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.connections:
            self.connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        message = {"type": event_type, "payload": payload}
        for ws in list(self.connections):
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws)


live_hub = LiveHub()
