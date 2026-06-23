"""
PPOBDirectAdapter — imports PPOB V2 bot directly via sys.path,
monkey-patches whatsapp_sender to capture replies without real WA API calls.

Bot env vars are set BEFORE any PPOB import so pydantic Settings picks them up.
"""

import sys
import os
import asyncio
import concurrent.futures
from src.adapters.base import ChatbotAdapter
from src import config

_PATCHED = False
_CAPTURED: list[str] = []


def _patch_sender() -> None:
    global _PATCHED
    if _PATCHED:
        return

    import whatsapp_sender  # type: ignore[import]
    import handlers.message_handler as mh  # type: ignore[import]

    async def _mock_send_message(to: str, text: str) -> dict:
        _CAPTURED.append(text)
        return {"messages": [{"id": "mock-wamid"}]}

    async def _mock_send_image(to: str, image_url: str, caption: str = "") -> dict:
        _CAPTURED.append(f"[IMAGE]{(' ' + caption) if caption else ''}\n{image_url}")
        return {"messages": [{"id": "mock-img-id"}]}

    async def _mock_mark_read(message_id: str) -> None:
        pass

    # Patch module-level functions + re-exported references in message_handler
    whatsapp_sender.send_whatsapp_message = _mock_send_message
    whatsapp_sender.send_whatsapp_image = _mock_send_image
    whatsapp_sender.mark_message_as_read = _mock_mark_read
    mh.send_whatsapp_message = _mock_send_message
    mh.send_whatsapp_image = _mock_send_image

    _PATCHED = True


class PPOBDirectAdapter(ChatbotAdapter):
    """
    Calls PPOB V2 LangGraph agent directly (no HTTP layer).
    Each send_message() = one process_user_message() async call.
    """

    def __init__(self):
        ppob_path = config.ppob_repo_path()
        if not ppob_path:
            raise RuntimeError("PPOB_REPO_PATH not set. Add it to your .env file.")

        # Set PPOB V2 env vars BEFORE any import so pydantic Settings reads them
        os.environ.setdefault("LLM_BASE_URL", config.llm_base_url())
        os.environ.setdefault("LLM_API_KEY", config.maia_api_key())
        os.environ.setdefault("LLM_MODEL", config.get("adapter.ppob.llm_model", "Qwen3.6-27B"))
        os.environ.setdefault("LLM_ENABLE_THINKING", "false")
        os.environ.setdefault("DEBOUNCE_DELAY_SECONDS", "0")
        os.environ.setdefault("DEBOUNCE_TAIL_SECONDS", "0")
        os.environ.setdefault("TEST_PRICE_OVERRIDE", "1000")

        self._ppob_path = ppob_path
        if ppob_path not in sys.path:
            sys.path.insert(0, ppob_path)

        self.test_wa_number = config.test_wa_number()
        self._setup_done = False

    def _setup(self) -> None:
        if self._setup_done:
            return
        _patch_sender()
        self._init_agent()
        self._setup_done = True

    def _init_agent(self) -> None:
        """Replicate PPOB V2 lifespan startup without FastAPI."""
        from langchain.agents import create_agent  # type: ignore[import]
        from langgraph.checkpoint.memory import InMemorySaver  # type: ignore[import]
        from services.agent_model import CustomAgentState, trim_messages, wrap_reply_language_lock  # type: ignore[import]
        from services.llm_factory import build_chat_model  # type: ignore[import]
        from services.agent_registry import set_app  # type: ignore[import]
        from tools.ppob_tools import (  # type: ignore[import]
            list_products, payment, list_transactions,
            check_transaction_status, request_refund, check_refund_status,
            register_typing_callback,
        )

        model = build_chat_model()
        ppob_tools = [
            list_products, payment, list_transactions,
            check_transaction_status, request_refund, check_refund_status,
        ]
        memory = InMemorySaver()
        langgraph_app = create_agent(
            model,
            tools=ppob_tools,
            checkpointer=memory,
            context_schema=CustomAgentState,
            middleware=[trim_messages, wrap_reply_language_lock],
        )
        set_app(langgraph_app)

        # No-op typing callback (no real WA sender)
        register_typing_callback(lambda user_id, user_message="": None)

    def start_session(self, _session_id: str) -> None:
        self._setup()
        _CAPTURED.clear()

    def end_session(self, _session_id: str) -> None:
        pass

    def send_message(self, message: str, session_id: str) -> str:
        self._setup()
        _CAPTURED.clear()

        from handlers.message_handler import process_user_message  # type: ignore[import]

        # Use session_id suffix as unique sender to isolate session state per test
        wa_number = self.test_wa_number

        def _run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(process_user_message(wa_number, message, "TestUser"))
            finally:
                loop.close()

        try:
            asyncio.run(process_user_message(wa_number, message, "TestUser"))
        except RuntimeError as e:
            if "running event loop" in str(e) or "cannot run nested" in str(e).lower():
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(_run).result()
            else:
                raise

        return "\n".join(_CAPTURED) if _CAPTURED else "[NO_REPLY]"

    def health_check(self) -> bool:
        return self._ppob_path in sys.path
