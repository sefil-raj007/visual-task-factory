"""Core data models for Visual Task Factory."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Difficulty = Literal["easy", "medium", "hard"]
AnswerType = Literal[
    "exact_string",
    "numeric",
    "time_hhmm",
    "boolean",
    "multiple_choice",
]


@dataclass
class GroundTruth:
    """Programmatically derived ground truth for a synthetic visual task."""

    answer: str
    answer_type: AnswerType
    tolerance: float = 0.0
    aliases: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GroundTruth:
        return cls(**data)


@dataclass
class VisualTask:
    """A self-contained visual evaluation task with image path and verified answer."""

    task_id: str
    category: str
    subtype: str
    difficulty: Difficulty
    seed: int
    question: str
    image_path: str
    ground_truth: GroundTruth
    choices: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    spec: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["ground_truth"] = self.ground_truth.to_dict()
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VisualTask:
        gt = GroundTruth.from_dict(data["ground_truth"])
        copied = dict(data)
        copied["ground_truth"] = gt
        return cls(**copied)


@dataclass
class ModelPrediction:
    """Raw output produced by a multimodal model or baseline solver."""

    task_id: str
    model_name: str
    raw_response: str
    latency_ms: float
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VerificationResult:
    """Outcome of independent deterministic verification on a model prediction."""

    task_id: str
    model_name: str
    category: str
    subtype: str
    difficulty: Difficulty
    is_correct: bool
    score: float
    expected_answer: str
    extracted_answer: str
    raw_response: str
    error_type: str
    numeric_error: float | None = None
    latency_ms: float = 0.0
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
