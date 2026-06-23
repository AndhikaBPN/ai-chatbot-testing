import time
from typing import List
from src.adapters.base import ChatbotAdapter
from src.models.schemas import TestCase, Message, TurnMode
from src import config


class AdapterWrapper:
    """
    Wraps ChatbotAdapter for single-turn and multi-turn test execution.
    Replaces lead's CSBotWrapper — adapter-agnostic.
    """

    def __init__(self, adapter: ChatbotAdapter):
        self.adapter = adapter
        self.max_turns = config.get("conversation.max_turns", 10)
        self.turn_delay = config.get("conversation.turn_delay_seconds", 1.0)

    def run_single_turn(self, test_case: TestCase, session_id: str) -> tuple[str, List[Message]]:
        """Send opening message, return (answer, conversation)."""
        self.adapter.start_session(session_id)
        try:
            answer = self.adapter.send_message(test_case.opening_message, session_id)
            conversation = [
                Message(role="user", content=test_case.opening_message),
                Message(role="assistant", content=answer),
            ]
            return answer, conversation
        finally:
            self.adapter.end_session(session_id)

    def run_multi_turn(self, test_case: TestCase, session_id: str) -> tuple[str, List[Message]]:
        """
        Run multi-turn conversation until bot signals completion or max_turns reached.
        Returns (final_answer, full_conversation).
        """
        self.adapter.start_session(session_id)
        conversation: List[Message] = []
        last_answer = ""

        try:
            # First turn uses opening_message
            messages_to_send = [test_case.opening_message] + [
                m.content for m in test_case.conversation_history if m.role == "user"
            ]

            for i, user_msg in enumerate(messages_to_send):
                if i >= self.max_turns:
                    break
                if i > 0:
                    time.sleep(self.turn_delay)

                answer = self.adapter.send_message(user_msg, session_id)
                conversation.append(Message(role="user", content=user_msg))
                conversation.append(Message(role="assistant", content=answer))
                last_answer = answer

                if _is_terminal(answer):
                    break

        finally:
            self.adapter.end_session(session_id)

        return last_answer, conversation

    def run(self, test_case: TestCase, session_id: str) -> tuple[str, List[Message]]:
        if test_case.turn_mode == TurnMode.MULTI:
            return self.run_multi_turn(test_case, session_id)
        return self.run_single_turn(test_case, session_id)


def _is_terminal(answer: str) -> bool:
    """Detect if bot response signals conversation end (transaction complete / dead end)."""
    keywords = ["berhasil", "sukses", "selesai", "terima kasih", "nomor referensi", "receipt"]
    lower = answer.lower()
    return any(k in lower for k in keywords)
