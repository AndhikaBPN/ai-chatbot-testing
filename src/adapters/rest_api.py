import httpx
from src.adapters.base import ChatbotAdapter
from src import config


class RestApiAdapter(ChatbotAdapter):
    def __init__(self):
        cfg = config.get("adapter.rest")
        self.base_url = cfg["base_url"]
        self.send_endpoint = cfg.get("send_endpoint", "/chat")
        self.timeout = cfg.get("timeout", 30)
        self.headers = cfg.get("headers", {"Content-Type": "application/json"})
        self._sessions: dict = {}

    def start_session(self, session_id: str) -> None:
        self._sessions[session_id] = []

    def end_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def send_message(self, message: str, session_id: str) -> str:
        url = f"{self.base_url}{self.send_endpoint}"
        payload = {
            "message": message,
            "session_id": session_id,
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, json=payload, headers=self.headers)
            resp.raise_for_status()
            data = resp.json()

        # Normalize: support {"reply": "..."} or {"message": "..."} or {"response": "..."}
        for key in ("reply", "message", "response", "text", "content"):
            if key in data:
                return str(data[key])
        raise ValueError(f"Unexpected response shape: {list(data.keys())}")

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/health")
                return resp.status_code < 400
        except Exception:
            return False
