"""Model evaluator registry and helper factory."""

from __future__ import annotations

from vtf.evaluators.api_adapters import GeminiVisionAdapter, OpenAICompatibleVisionAdapter
from vtf.evaluators.base import ModelAdapter
from vtf.evaluators.heuristic_cv import HeuristicCVAdapter
from vtf.evaluators.simulated_vlm import SimulatedVLMProfileAdapter

BUILTIN_ADAPTERS: tuple[str, ...] = (
    "sim-vlm-frontier",
    "sim-vlm-compact",
    "heuristic-cv-baseline",
)


def build_adapter(
    adapter_spec: str,
    api_key: str | None = None,
    base_url: str | None = None,
) -> ModelAdapter:
    """Instantiate a ModelAdapter from a name like 'sim-vlm-frontier' or 'gemini:gemini-2.5-flash'."""
    if adapter_spec in ("sim-vlm-frontier", "sim-vlm-compact"):
        return SimulatedVLMProfileAdapter(adapter_spec)
    if adapter_spec == "heuristic-cv-baseline":
        return HeuristicCVAdapter()
    if adapter_spec.startswith("gemini:"):
        model_id = adapter_spec.split(":", 1)[1]
        return GeminiVisionAdapter(model_id=model_id, api_key=api_key)
    if adapter_spec.startswith("openai:"):
        model_id = adapter_spec.split(":", 1)[1]
        return OpenAICompatibleVisionAdapter(model_id=model_id, api_key=api_key, base_url=base_url)
    raise ValueError(f"Unknown adapter spec: {adapter_spec}")
