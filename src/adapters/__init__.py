from src.adapters.base import ChatbotAdapter
from src.adapters.rest_api import RestApiAdapter
from src.adapters.whatsapp import WhatsAppAdapter
from src.adapters.websocket import WebSocketAdapter
from src.adapters.ppob_direct import PPOBDirectAdapter

ADAPTER_MAP = {
    "rest": RestApiAdapter,
    "whatsapp": WhatsAppAdapter,
    "websocket": WebSocketAdapter,
    "ppob": PPOBDirectAdapter,
}


def get_adapter(name: str) -> ChatbotAdapter:
    cls = ADAPTER_MAP.get(name)
    if not cls:
        raise ValueError(f"Unknown adapter: {name!r}. Choose from {list(ADAPTER_MAP)}")
    return cls()
