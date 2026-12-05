"""Abstract interface for model evaluation adapters."""

from __future__ import annotations

import abc

from vtf.models import ModelPrediction, VisualTask


class ModelAdapter(abc.ABC):
    """Base adapter that takes a VisualTask (image + question) and returns a prediction."""

    name: str = "base-adapter"
    description: str = ""

    @abc.abstractmethod
    def predict(self, task: VisualTask) -> ModelPrediction:
        """Run inference on the visual task using ONLY task.image_path and task.question."""
