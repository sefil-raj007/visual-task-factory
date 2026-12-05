"""Live multimodal API adapters (Gemini REST & OpenAI-compatible Vision endpoints)."""

from __future__ import annotations

import base64
import os
import time
from pathlib import Path

import requests

from vtf.evaluators.base import ModelAdapter
from vtf.models import ModelPrediction, VisualTask

SYSTEM_INSTRUCTION = (
    "You are being evaluated on a visual understanding benchmark. "
    "Look carefully at the image and answer concisely with the exact requested value, "
    "label, number, time, or coordinate."
)


def _encode_image_b64(image_path: str) -> str:
    return base64.b64encode(Path(image_path).read_bytes()).decode("ascii")


class GeminiVisionAdapter(ModelAdapter):
    """Calls Google Gemini generateContent REST API with inline PNG image."""

    def __init__(
        self,
        model_id: str = "gemini-2.5-flash",
        api_key: str | None = None,
        timeout_s: float = 45.0,
    ) -> None:
        self.model_id = model_id
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.timeout_s = timeout_s
        self.name = f"gemini:gemini-3.5-flash-lite"
        self.description = f"Live Google Gemini Vision API adapter ({model_id})."

    def predict(self, task: VisualTask) -> ModelPrediction:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_id}:generateContent"
        )

        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": [
                {
                    "parts": [
                        {"text": task.question},
                        {
                            "inlineData": {
                                "mimeType": "image/png",
                                "data": _encode_image_b64(task.image_path),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 128},
        }
        t0 = time.perf_counter()
        resp = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=self.timeout_s
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        if not resp.ok:
            detail = resp.text
            if self.api_key:
                detail = detail.replace(self.api_key, "[REDACTED]")
            raise RuntimeError(
                f"Gemini API Error {resp.status_code}: {detail}"
            )
        data = resp.json()
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return ModelPrediction(
            task_id=task.task_id,
            model_name=self.name,
            raw_response=text,
            latency_ms=round(latency_ms, 1),
            metadata={"provider": "gemini", "model_id": self.model_id},
        )


class OpenAICompatibleVisionAdapter(ModelAdapter):
    """Calls any OpenAI-compatible /v1/chat/completions vision endpoint (OpenAI, OpenRouter, Ollama)."""

    def __init__(
        self,
        model_id: str = "gpt-4o-mini",
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_s: float = 45.0,
    ) -> None:
        self.model_id = model_id
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.timeout_s = timeout_s
        self.name = f"openai-compat:{model_id}"
        self.description = f"Live OpenAI-compatible Vision API adapter ({model_id} @ {self.base_url})."

    def predict(self, task: VisualTask) -> ModelPrediction:
        b64 = _encode_image_b64(task.image_path)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model_id,
            "temperature": 0.0,
            "max_tokens": 128,
            "messages": [
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": task.question},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                },
            ],
        }
        t0 = time.perf_counter()

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=self.timeout_s
        )

        latency_ms = (time.perf_counter() - t0) * 1000.0

        if not resp.ok:
            detail = resp.text
            if self.api_key:
                detail = detail.replace(self.api_key, "[REDACTED]")
            raise RuntimeError(
                f"OpenAI API Error {resp.status_code}: {detail}"
            )

        data = resp.json()
        text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        return ModelPrediction(
            task_id=task.task_id,
            model_name=self.name,
            raw_response=text,
            latency_ms=round(latency_ms, 1),
            metadata={"provider": "openai_compatible", "model_id": self.model_id},
        )
