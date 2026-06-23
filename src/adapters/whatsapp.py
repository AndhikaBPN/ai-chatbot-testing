import httpx
import time
import threading
import uuid
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from src.adapters.base import ChatbotAdapter
from src import config


_REPLY_STORE: dict[str, list[str]] = {}
_STORE_LOCK = threading.Lock()
_mock_server_started = False


class _MockWASenderHandler(BaseHTTPRequestHandler):
    """Capture outgoing WA Cloud API calls from the bot under test."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length))
            wa_to = str(body.get("to", ""))
            text = body.get("text", {}).get("body", "")
            if wa_to and text:
                with _STORE_LOCK:
                    _REPLY_STORE.setdefault(wa_to, []).append(text)
        except Exception:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"messages":[{"id":"mock-wamid"}],"messaging_product":"whatsapp"}')

    def log_message(self, *args):
        pass


def _start_mock_server(port: int) -> None:
    global _mock_server_started
    if _mock_server_started:
        return
    server = HTTPServer(("127.0.0.1", port), _MockWASenderHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    _mock_server_started = True


class WhatsAppAdapter(ChatbotAdapter):
    """
    Sends test messages to POST /linkit/webhook in Meta Cloud API format.
    Captures bot's async WA reply via local mock sender server.

    Bot must be configured with:
      WHATSAPP_API_URL=http://127.0.0.1:<mock_wa_port>
    to redirect outgoing messages to the capture server.
    """

    def __init__(self):
        wa_cfg = config.get("adapter.whatsapp") or {}
        self.bot_base_url = config.env("BOT_BASE_URL") or wa_cfg.get("bot_base_url", "http://localhost:3141")
        self.test_wa_number = config.test_wa_number() or wa_cfg.get("test_wa_number", "")
        self.mock_wa_port = wa_cfg.get("mock_wa_port", 9876)
        self.reply_timeout = wa_cfg.get("reply_timeout_seconds", 15)
        _start_mock_server(self.mock_wa_port)

    def start_session(self, _session_id: str) -> None:
        with _STORE_LOCK:
            _REPLY_STORE.pop(self.test_wa_number, None)

    def end_session(self, session_id: str) -> None:
        pass

    def send_message(self, message: str, session_id: str) -> str:
        payload = self._build_wa_payload(message, session_id)
        with httpx.Client(timeout=10) as client:
            resp = client.post(f"{self.bot_base_url}/linkit/webhook", json=payload)
            resp.raise_for_status()
        return self._wait_for_reply(timeout=self.reply_timeout)

    def _build_wa_payload(self, message: str, session_id: str) -> dict:
        return {
            "object": "whatsapp_business_account",
            "entry": [{
                "changes": [{
                    "value": {
                        "contacts": [{"profile": {"name": "TestUser"}}],
                        "messages": [{
                            "from": self.test_wa_number,
                            "id": f"wamid.{session_id[:8]}_{uuid.uuid4().hex[:8]}",
                            "type": "text",
                            "text": {"body": message}
                        }]
                    }
                }]
            }]
        }

    def _wait_for_reply(self, timeout: int) -> str:
        deadline = time.time() + timeout
        while time.time() < deadline:
            with _STORE_LOCK:
                queue = _REPLY_STORE.get(self.test_wa_number, [])
                if queue:
                    return queue.pop(0)
            time.sleep(0.3)
        return "[NO_REPLY_TIMEOUT]"

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.bot_base_url}/health")
                return resp.status_code < 400
        except Exception:
            return False
