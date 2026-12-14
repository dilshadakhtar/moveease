import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List
from fastapi import WebSocket


class AgentEventBus:
    """Broadcasts structured real-time agent activity events over WebSocket to UI clients."""

    def __init__(self) -> None:
        self._connections: Dict[str, List[WebSocket]] = {}
        self._history: Dict[str, List[Dict[str, Any]]] = {}

    async def connect(self, case_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(case_id, []).append(websocket)
        for past_event in self._history.get(case_id, []):
            await websocket.send_json(past_event)

    def disconnect(self, case_id: str, websocket: WebSocket) -> None:
        if case_id in self._connections and websocket in self._connections[case_id]:
            self._connections[case_id].remove(websocket)

    async def emit(
        self,
        case_id: str,
        agent_name: str,
        event_type: str,
        summary: str,
        tool_name: str | None = None,
        details: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "case_id": case_id,
            "agent_name": agent_name,
            "event_type": event_type,
            "summary": summary,
            "tool_name": tool_name,
            "details": details or {},
        }
        self._history.setdefault(case_id, []).append(payload)
        dead: List[WebSocket] = []
        for ws in self._connections.get(case_id, []):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(case_id, ws)
        return payload

    def emit_sync(
        self,
        case_id: str,
        agent_name: str,
        event_type: str,
        summary: str,
        tool_name: str | None = None,
        details: Dict[str, Any] | None = None,
    ) -> None:
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.emit(case_id, agent_name, event_type, summary, tool_name, details))
        except RuntimeError:
            payload = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "case_id": case_id,
                "agent_name": agent_name,
                "event_type": event_type,
                "summary": summary,
                "tool_name": tool_name,
                "details": details or {},
            }
            self._history.setdefault(case_id, []).append(payload)


event_bus = AgentEventBus()
