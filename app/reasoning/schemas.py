from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Fact:
    subject: str
    predicate: str
    value: Any
    evidence_ids: tuple[str, ...] = ()
    confidence: float = 0.0

    def to_dict(self):
        return {
            "subject": self.subject,
            "predicate": self.predicate,
            "value": self.value,
            "evidence_ids": list(self.evidence_ids),
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class Inference:
    conclusion: str
    confidence: float
    rule_name: str = ""

    def to_dict(self):
        return {
            "conclusion": self.conclusion,
            "confidence": self.confidence,
            "rule_name": self.rule_name,
        }


@dataclass
class Contradiction:
    subject: str
    predicate: str
    value_a: Any
    value_b: Any
    evidence_id_a: str
    evidence_id_b: str
    confidence: float = 0.0

    def to_dict(self):
        return {
            "subject": self.subject,
            "predicate": self.predicate,
            "value_a": self.value_a,
            "value_b": self.value_b,
            "evidence_id_a": self.evidence_id_a,
            "evidence_id_b": self.evidence_id_b,
            "confidence": self.confidence,
        }


@dataclass
class ReasoningResult:
    status: str
    facts: list[Fact] = field(default_factory=list)
    inferences: list[Inference] = field(default_factory=list)
    contradictions: list[Contradiction] = field(default_factory=list)
    confidence: float = 0.0
    explanation: str = ""
    blocked_reason: str | None = None

    def to_dict(self):
        return {
            "status": self.status,
            "facts": [x.to_dict() for x in self.facts],
            "inferences": [x.to_dict() for x in self.inferences],
            "contradictions": [x.to_dict() for x in self.contradictions],
            "confidence": self.confidence,
            "explanation": self.explanation,
            "blocked_reason": self.blocked_reason,
        }