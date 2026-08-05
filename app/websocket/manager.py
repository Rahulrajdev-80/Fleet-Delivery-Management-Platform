import uuid
from typing import Dict, List

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[uuid.UUID, List[WebSocket]] = {}

    async def connect(self, delivery_id: uuid.UUID, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.setdefault(delivery_id, []).append(websocket)

    def disconnect(self, delivery_id: uuid.UUID, websocket: WebSocket):
        connections = self.active_connections.get(delivery_id, [])
        if websocket in connections:
            connections.remove(websocket)
        if not connections and delivery_id in self.active_connections:
            del self.active_connections[delivery_id]

    async def broadcast(self, delivery_id: uuid.UUID, message: dict):
        connections = self.active_connections.get(delivery_id, [])
        stale = []
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for conn in stale:
            self.disconnect(delivery_id, conn)


manager = ConnectionManager()
