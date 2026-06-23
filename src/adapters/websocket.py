import asyncio
import websockets
from src.adapters.base import ChatbotAdapter
from src import config


class WebSocketAdapter(ChatbotAdapter):
    def __init__(self):
        ws_cfg = config.get("adapter.websocket")
        self.url = ws_cfg["url"]
        self.timeout = ws_cfg.get("timeout", 30)
        self._connections: dict = {}

    def start_session(self, session_id: str) -> None:
        self._connections[session_id] = None  # lazy connect on first send

    def end_session(self, session_id: str) -> None:
        ws = self._connections.pop(session_id, None)
        if ws:
            asyncio.get_event_loop().run_until_complete(ws.close())

    def send_message(self, message: str, session_id: str) -> str:
        return asyncio.get_event_loop().run_until_complete(
            self._async_send(message, session_id)
        )

    async def _async_send(self, message: str, session_id: str) -> str:
        async with websockets.connect(self.url) as ws:
            await ws.send(message)
            reply = await asyncio.wait_for(ws.recv(), timeout=self.timeout)
            return str(reply)
