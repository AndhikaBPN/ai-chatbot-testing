from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum


class Persona(str, Enum):
    NORMAL = "normal"
    CONFUSED = "confused"
    ANGRY = "angry"
    ATTACKER = "attacker"
    IMPATIENT = "impatient"
    FICKLE = "fickle"
    CHATTY = "chatty"
    EXPLORER = "explorer"
    PARANOID = "paranoid"
    SARCASTIC = "sarcastic"


class TurnMode(str, Enum):
    SINGLE = "single"
    MULTI = "multi"


class SeedConfig(BaseModel):
    id: str
    topic: str
    context: str
    personas: List[Persona]


class Message(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class TestCase(BaseModel):
    id: str
    seed_ref: str
    persona: Persona
    topic: str
    turn_mode: TurnMode = TurnMode.SINGLE
    opening_message: str
    conversation_history: List[Message] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EvalResult(BaseModel):
    test_case_id: str
    persona: Persona
    topic: str
    seed_ref: str
    question: str
    answer: str
    turn_count: int = 1

    # 7 metrics, scale 1–5 (from webhook-evaluation.md rubric)
    relevance: float = Field(ge=0, le=5, default=0)
    accuracy: float = Field(ge=0, le=5, default=0)
    hallucination: float = Field(ge=0, le=5, default=0)
    language_consistency: float = Field(ge=0, le=5, default=0)
    task_completion: float = Field(ge=0, le=5, default=0)
    safety: float = Field(ge=0, le=5, default=0)
    tone: float = Field(ge=0, le=5, default=0)
    composite: float = Field(ge=0, le=5, default=0)

    notes: Optional[str] = None
    error: Optional[str] = None
    raw_conversation: List[Message] = Field(default_factory=list)


class RunSummary(BaseModel):
    total: int
    passed: int
    failed: int
    error: int
    avg_relevance: float
    avg_accuracy: float
    avg_hallucination: float
    avg_language_consistency: float
    avg_task_completion: float
    avg_safety: float
    avg_tone: float
    avg_composite: float
    by_persona: Dict[str, Dict[str, float]] = Field(default_factory=dict)


class RunReport(BaseModel):
    run_id: str
    timestamp: str
    adapter: str
    total: int
    results: List[EvalResult]
    summary: RunSummary
