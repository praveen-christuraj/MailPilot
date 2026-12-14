"""Pydantic contracts for local AI output. Invalid output -> needs_review fallback, never a write."""
from __future__ import annotations
from pydantic import BaseModel, Field

CATEGORIES = ["work", "personal", "finance", "receipt", "newsletter", "promotion", "notification", "security", "other", "needs_review"]
PRIORITIES = ["urgent", "high", "normal", "low", "needs_review"]

class ClassificationResult(BaseModel):
    category: str = "needs_review"
    priority: str = "needs_review"
    requires_reply: bool = False
    action_items: list[str] = []
    cleanup_candidate: bool = False
    cleanup_reason: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: list[str] = []

    def is_valid(self) -> bool:
        return self.category in CATEGORIES and self.priority in PRIORITIES and 0.0 <= self.confidence <= 1.0

class SummaryResult(BaseModel):
    summary: str = ""
    key_points: list[str] = []
    action_items: list[str] = []

class DraftResult(BaseModel):
    draft_body: str = ""
    tone: str = "neutral"

class ActionItem(BaseModel):
    text: str = ""
    due: str | None = None
    owner: str | None = None

class ExtractionResult(BaseModel):
    action_items: list[ActionItem] = []
    deadlines: list[str] = []
    summary: str = ""

class AgentStep(BaseModel):
    intent: str
    parameters: dict = {}
    reason: str = ""

class AgentPlan(BaseModel):
    steps: list[AgentStep] = []
    explanation: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    needs_clarification: bool = False
    clarification: str = ""

    def is_valid(self) -> bool:
        return bool(self.steps) and 0.0 <= self.confidence <= 1.0

class AgentInterpretation(BaseModel):
    answer: str = ""
    highlights: list[str] = []
    suggested_next: str | None = None
