import logging
from collections import defaultdict

from fastapi import WebSocket
from starlette.websockets import WebSocketDisconnect

logger = logging.getLogger(__name__)


class VesselWebSocketManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, port_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[port_id].add(websocket)

    def disconnect(self, port_id: str, websocket: WebSocket) -> None:
        connections = self._connections.get(port_id)
        if connections is None:
            return
        connections.discard(websocket)
        if not connections:
            self._connections.pop(port_id, None)

    async def broadcast(self, port_id: str, message: dict[str, object]) -> None:
        for websocket in tuple(self._connections.get(port_id, ())):
            try:
                await websocket.send_json(message)
            except (WebSocketDisconnect, OSError, RuntimeError):
                logger.debug("Removing an unavailable vessel WebSocket client")
                self.disconnect(port_id, websocket)

    @property
    def connection_count(self) -> int:
        return sum(len(connections) for connections in self._connections.values())
