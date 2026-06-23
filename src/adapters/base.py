from abc import ABC, abstractmethod
from typing import Optional


class ChatbotAdapter(ABC):
    """Abstract adapter — one impl per target chatbot type."""

    @abstractmethod
    def send_message(self, message: str, session_id: str) -> str:
        """Send single message, return bot response text."""
        ...

    @abstractmethod
    def start_session(self, session_id: str) -> None:
        """Initialize session / connection."""
        ...

    @abstractmethod
    def end_session(self, session_id: str) -> None:
        """Clean up session / connection."""
        ...

    def health_check(self) -> bool:
        return True
